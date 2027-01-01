"""Offline, allowlisted Linux image input. Never build using the project root."""

import argparse
import io
import json
import re
import tarfile
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

BASE = Path(__file__).resolve().parent
MODULES = [
    "__init__",
    "access",
    "camera",
    "chart_review",
    "contracts",
    "desk",
    "sync",
    "guest",
    "health",
    "scheduled",
    "customer",
    "imports",
    "receiving",
    "counter",
    "supplier_reader",
    "enrolment",
    "expiry",
    "fittings",
    "instrument",
    "main",
    "manual",
    "onboarding",
    "opposed",
    "outfit_ranking",
    "pairings",
    "preview_assets",
    "preview_engine",
    "preview_media",
    "preview_shapes",
    "preview_transport",
    "preview",
    "registered",
    "renewal",
    "sharing",
    "staff",
    "station_feed",
    "station",
    "try_on",
    "try_ops",
    "try_release",
    "try_review",
    "try_sessions",
    "try_vault",
    "try_worker",
]


def digest(path):
    h = sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def inventory(wheels, lock="requirements-linux.lock", prefix="wheels"):
    locked = {}
    for line in (BASE / lock).read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        match = re.fullmatch(
            r"([a-z0-9-]+)==([0-9.]+) --hash=sha256:([a-f0-9]{64})", line
        )
        if not match or match[1] in locked:
            raise ValueError("Invalid wheel lock")
        locked[match[1]] = (match[2], match[3])
    result = {}
    for file in sorted(wheels.glob("*.whl")):
        if file.is_symlink() or not re.fullmatch("[a-zA-Z0-9_.+-]+", file.name):
            raise ValueError("Unsafe wheel path")
        name, version, _ = file.name.split("-", 2)
        if locked.pop(name.replace("_", "-").replace(".", "-").lower(), None) != (
            version,
            digest(file),
        ):
            raise ValueError("Wrong or duplicate wheel")
        result[prefix + "/" + file.name] = file
    if locked or not result:
        raise ValueError("Missing wheels")
    return result


def pack(wheels, target, reader_wheels=None):
    inputs = inventory(wheels)
    inputs["Dockerfile"] = BASE / "Dockerfile.try-on"
    inputs["requirements-linux.lock"] = BASE / "requirements-linux.lock"
    if reader_wheels:
        inputs.update(
            inventory(reader_wheels, "requirements-reader.lock", "reader-wheels")
        )
        inputs["requirements-reader.lock"] = BASE / "requirements-reader.lock"
    for filename in [name + ".py" for name in MODULES] + [
        "try_on.html",
        "try_on.js",
        "guest.html",
        "guest.js",
        "guest.css",
    ]:
        path = BASE / "fashion_api" / filename
        if path.resolve() != path or not path.is_file():
            raise ValueError("Unexpected service file")
        inputs["fashion_api/" + filename] = path
    with TemporaryDirectory(dir=target.parent) as folder:
        output = Path(folder) / "build.tar"
        manifest = {}
        with tarfile.open(output, "w", format=tarfile.PAX_FORMAT) as tar:

            def add(name, content):
                info = tarfile.TarInfo(name)
                info.size = len(content)
                info.mode = 0o444
                tar.addfile(info, io.BytesIO(content))

            for name, path in sorted(inputs.items()):
                content = path.read_bytes()
                if name == "Dockerfile" and reader_wheels:
                    content = content.replace(b"\r\n", b"\n")
                    marker = b"FROM ${PYTHON_BASE}\n"
                    if content.count(marker) != 1:
                        raise ValueError("Unexpected Dockerfile layout")
                    content = content.replace(
                        marker,
                        b"""COPY requirements-reader.lock /build/requirements-reader.lock
COPY reader-wheels/ /build/reader-wheels/
RUN /opt/runtime/bin/python -m pip install --no-index --find-links=/build/reader-wheels --no-cache-dir --only-binary=:all: --no-deps --target=/opt/reader --require-hashes -r /build/requirements-reader.lock
FROM ${PYTHON_BASE}
COPY --from=deps /opt/reader /opt/reader
ENV FV_READER_DEPS=/opt/reader
""",
                    )
                checksum = sha256(content).hexdigest()
                if name.startswith("wheels/") and checksum != pinned_checksum(path):
                    raise ValueError("Wheel changed during packaging")
                if name.startswith("reader-wheels/") and checksum != pinned_checksum(
                    path, "requirements-reader.lock"
                ):
                    raise ValueError("Reader wheel changed during packaging")
                manifest[name] = checksum
                add(name, content)
            add(
                "manifest.json",
                json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode(),
            )
        # Same filesystem, exclusive handoff. Never overwrite an earlier release.
        target.hardlink_to(output)
    return {"files": len(manifest), "archive_sha256": digest(target)}


def pinned_checksum(path, lock="requirements-linux.lock"):
    name, version, _ = path.name.split("-", 2)
    prefix = (
        name.lower().replace("_", "-").replace(".", "-")
        + "=="
        + version
        + " --hash=sha256:"
    )
    for line in (BASE / lock).read_text().splitlines():
        if line.startswith(prefix):
            return line[len(prefix) :]
    raise ValueError("Unexpected wheel")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("wheels", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--reader-wheels", type=Path)
    a = p.parse_args()
    print(json.dumps(pack(a.wheels, a.output, a.reader_wheels)))
