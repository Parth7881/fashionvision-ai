"""Local candidate inventory, integrity verification and compare-and-swap rollback."""

import hashlib
import json
import os
import re
import tarfile
import zipfile
from pathlib import Path
from uuid import uuid4

try:
    import tomllib
except ImportError:
    from pip._vendor import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
KEY = "manifest.json"


def encode(item):
    return (
        json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        + "\n"
    ).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def regular(path):
    if path.is_symlink() or getattr(path.lstat(), "st_file_attributes", 0) & 1024:
        raise ValueError("Linked artifact refused")


def sha(file):
    regular(file)
    if not file.is_file() or not file.stat().st_size:
        raise ValueError("Missing artifact")
    h = hashlib.sha256()
    with file.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def entries(folder, top=True):
    regular(folder)
    for p in sorted(folder.iterdir()):
        regular(p)
        if p.is_dir():
            if not any(p.iterdir()):
                raise ValueError("Unexpected directory")
            yield from entries(p, False)
        elif not top or p.name != KEY:
            yield p


def hashes(folder):
    return {
        p.relative_to(folder).as_posix(): {"bytes": p.stat().st_size, "sha256": sha(p)}
        for p in entries(folder)
    }


def read(path):
    regular(path)
    return json.loads(path.read_bytes())


def inventory():
    components = []

    def record(kind, name, version, checksum=None):
        if not name or not version:
            raise ValueError("Incomplete package")
        part = {
            "type": "library",
            "name": name,
            "version": version,
            "properties": [{"name": "fv:lock", "value": kind}],
        }
        if checksum:
            if not re.fullmatch("[a-f0-9]{64}", checksum):
                raise ValueError("Bad checksum")
            part["hashes"] = [{"alg": "SHA-256", "content": checksum}]
        components.append(part)

    for group in ("linux", "reader"):
        for line in (
            (ROOT / f"backend/requirements-{group}.lock").read_text().splitlines()
        ):
            if line and not line.startswith("#"):
                name, version, checksum = re.fullmatch(
                    r"([^=]+)==(\S+) --hash=sha256:([a-f0-9]{64})", line
                ).groups()
                record(group, name, version, checksum)
    for key, pkg in read(ROOT / "staff/package-lock.json")["packages"].items():
        if key:
            record(
                "npm", pkg.get("name", key.split("node_modules/")[-1]), pkg["version"]
            )
    with (ROOT / "staff/src-tauri/Cargo.lock").open("rb") as f:
        for pkg in tomllib.load(f)["package"]:
            record("cargo", pkg["name"], pkg["version"], pkg.get("checksum"))
    lock = (ROOT / "mobile/pubspec.lock").read_text().split("\nsdks:")[0]
    chunks = re.split(r"(?m)^  ([a-zA-Z0-9_]+):\n", lock)
    if len(chunks) < 3 or len(chunks) // 2 != lock.count("    version:"):
        raise ValueError("Unsupported pub lock")
    for name, body in zip(chunks[1::2], chunks[2::2]):
        version = re.search(r'(?m)^    version: "([^"]+)"$', body)[1]
        if "    source: sdk" in body:
            record("flutter-sdk", name, version)
        else:
            record(
                "pub",
                name,
                version,
                re.search(r'(?m)^      sha256: "?([a-f0-9]{64})"?$', body)[1],
            )
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "components": components,
    }


def compatibility():
    sql = sorted((ROOT / "database/migrations").glob("*.sql"))
    specs = sorted((ROOT / "backend").glob("openapi*.json"))
    if [p.name[:3] for p in sql] != [f"{n:03}" for n in range(1, 39)] or len(
        specs
    ) != 9:
        raise ValueError("Review release compatibility policy")
    return {
        "schema": digest(encode({p.name: sha(p) for p in sql})),
        "contracts": {p.name: digest(encode(read(p))) for p in specs},
        "locks": {
            name: sha(ROOT / name)
            for name in [
                "mobile/pubspec.lock",
                "staff/package-lock.json",
                "staff/src-tauri/Cargo.lock",
                "backend/requirements-linux.lock",
                "backend/requirements-reader.lock",
            ]
        },
    }


def check_image(folder):
    image = (folder / "image.id").read_text().strip()
    if not re.fullmatch("sha256:[a-f0-9]{64}", image):
        raise ValueError("Invalid image identity")
    with tarfile.open(folder / "image.tar", "r:") as archive:
        index = json.load(archive.extractfile("index.json"))
        if [m["digest"] for m in index["manifests"]] != [image]:
            raise ValueError("OCI release mismatch")
        names = set()
        for m in archive:
            if m.isdir() and m.name in {"blobs", "blobs/sha256"}:
                continue
            if not m.isfile() or m.name in names:
                raise ValueError("Invalid OCI member")
            names.add(m.name)
            if m.name in {"index.json", "manifest.json", "oci-layout"}:
                continue
            if not re.fullmatch("blobs/sha256/[a-f0-9]{64}", m.name):
                raise ValueError("Unexpected OCI path")
            h = hashlib.sha256()
            with archive.extractfile(m) as f:
                for block in iter(lambda: f.read(1048576), b""):
                    h.update(block)
            if h.hexdigest() != m.name.rsplit("/", 1)[1]:
                raise ValueError("Damaged OCI content")
        if "blobs/sha256/" + image[7:] not in names:
            raise ValueError("Missing index")
    return image


def inspect_build(folder):
    for sub in ("windows", "android", "linux"):
        regular(folder / sub)
        list(entries(folder / sub))
    info = read(folder / "windows/staff-rehearse.json")
    installer = info["installer"]
    if not re.fullmatch(
        r"Fashion Vision Staff Rehearsal_[0-9.]+_x64-setup\.exe", installer
    ):
        raise ValueError("Unexpected installer")
    expected = {
        "windows/staff-rehearse.json",
        "windows/fashionvision-staff.exe",
        "windows/" + installer,
        "linux/input.tar",
        "linux/image.id",
        "linux/image.tar",
        "android/app-release.aab",
    }
    if {p.relative_to(folder).as_posix() for p in entries(folder)} != expected or (
        folder / KEY
    ).exists():
        raise ValueError("Unexpected build contents")
    if (
        info["mode"] != "rehearse"
        or info["verifiedPublisher"] is not None
        or info["lockSha256"] != sha(ROOT / "staff/src-tauri/Cargo.lock")
        or info["appSha256"] != sha(folder / "windows/fashionvision-staff.exe")
        or info["installerSha256"] != sha(folder / "windows" / installer)
    ):
        raise ValueError("Desktop evidence mismatch")
    with zipfile.ZipFile(folder / "android/app-release.aab") as bundle:
        if len(set(bundle.namelist())) != len(bundle.namelist()) or bundle.testzip():
            raise ValueError("Damaged Android artifact")
        models = {
            p: digest(bundle.read(p))
            for p in bundle.namelist()
            if p.endswith((".task", ".tflite", ".onnx"))
        }
    return {"oci": check_image(folder / "linux"), "android_models": models}


def seal(folder, policy, details):
    manifest = {
        "profile": "local-rehearsal-only",
        "compatibility": policy,
        "details": details,
        "files": hashes(folder),
    }
    with (folder / KEY).open("xb") as f:
        f.write(encode(manifest))
    return sha(folder / KEY)


def verify(folder, approved, policy):
    regular(folder)
    file = folder / KEY
    if sha(file) != approved:
        raise ValueError("Unapproved manifest")
    spec = read(file)
    if spec["profile"] != "local-rehearsal-only" or spec["compatibility"] != policy:
        raise ValueError("Incompatible release")
    if spec["files"] != hashes(folder):
        raise ValueError("Candidate contents changed")
    return spec


def transition(root, slot, approved, current, policy):
    """Rehearse a metadata switch under a single writer. Never touch a store or its database."""
    if slot not in ("blue", "green"):
        raise ValueError("Invalid slot")
    regular(root)
    state = root / "active.json"
    lock = root / "switch.lock"
    lock.touch(exist_ok=False)
    try:
        prior = read(state) if state.exists() else None
        if prior != current or (prior and prior["slot"] == slot):
            raise ValueError("Stale or repeated transition")
        verify(root / slot, approved, policy)
        result = {
            "slot": slot,
            "digest": approved,
            "generation": 1 if not prior else prior["generation"] + 1,
        }
        scratch = root / uuid4().hex
        with scratch.open("xb") as f:
            f.write(encode(result))
            f.flush()
            os.fsync(f.fileno())
        os.replace(scratch, state)
        return result
    finally:
        lock.unlink()
