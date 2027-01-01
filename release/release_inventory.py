"""Offline inspection of the actual Linux image, ARM64 APK and Windows PE files."""

import json
import os
import re
import subprocess
import tarfile
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import catalogue as cat
from native import checked, unique

SYFT = "7d55c7fc2457822143dacde5233dba101e33a730839a4ec70bc73a3e78bbd1d7"
LLVM = "68f67a9285a798a470fba5b9ab8ecab80031d5a606d941e1f3310a1f7a268bec"


def tool(var, expected):
    path = Path(os.environ[var]).resolve(strict=True)
    checked(cat.sha(path) == expected, "Unexpected inventory tool")
    return path


def oci_linux(folder):
    image = cat.check_image(folder)
    with tarfile.open(folder / "image.tar", "r:") as archive:

        def metadata(digest):
            checked(
                re.fullmatch("sha256:[a-f0-9]{64}", digest), "Invalid OCI reference"
            )
            item = archive.getmember("blobs/sha256/" + digest[7:])
            checked(0 < item.size < 8 * 1024**2, "Unexpected OCI metadata")
            return json.loads(
                archive.extractfile(item).read(), object_pairs_hook=unique
            )

        index = metadata(image)
        if "manifests" in index:
            targets = [
                i
                for i in index["manifests"]
                if i.get("platform", {}).get("os") != "unknown"
            ]
            checked(len(targets) == 1, "Expected one runtime platform")
            manifest = targets[0]["digest"]
        else:
            manifest = image
        runtime = metadata(manifest)
        config = runtime["config"]["digest"]
        detail = metadata(config)
        checked(
            (detail["os"], detail["architecture"]) == ("linux", "amd64"),
            "Unsupported image platform",
        )
        checked(
            len(runtime["layers"]) == len(detail["rootfs"]["diff_ids"]) > 0,
            "Missing OCI layer",
        )
        for layer in runtime["layers"]:
            checked(
                re.fullmatch("sha256:[a-f0-9]{64}", layer["digest"]),
                "Bad layer identity",
            )
            item = archive.getmember("blobs/sha256/" + layer["digest"][7:])
            checked(item.size == layer["size"], "Wrong OCI layer size")
    return {
        "image": image,
        "manifestDigest": manifest,
        "imageID": config,
        "os": "linux",
        "architecture": "amd64",
    }


def packages(scan, image, locks):
    meta = scan["source"]["metadata"]
    checked(
        all(meta[k] == v for k, v in image.items() if k != "image"),
        "Scanner image mismatch",
    )
    checked(
        scan["descriptor"]["version"] == "1.58.0"
        and scan["distro"]["id"] == "debian"
        and scan["distro"]["versionCodename"] == "bookworm",
        "Unreviewed scanner or OS",
    )
    counts = Counter()
    installed = {"linux": set(), "reader": set()}
    for a in scan["artifacts"]:
        key = (a["type"], a["name"], a["version"])
        checked(
            all(isinstance(s, str) and 0 < len(s) <= 512 for s in key),
            "Incomplete package",
        )
        counts[key] += 1
        if a["type"] == "python":
            for label, base in (
                ("linux", "runtime/lib/python3.12/site-packages"),
                ("reader", "reader"),
            ):
                if any(i["path"].startswith(f"/opt/{base}/") for i in a["locations"]):
                    installed[label].add(
                        (re.sub("[-_.]+", "-", a["name"].lower()), a["version"])
                    )
    checked(any(k[0] == "deb" for k in counts), "Missing OS package inventory")
    for group, actual in installed.items():
        required = {
            (p["name"], p["version"])
            for p in locks["components"]
            if p["properties"][0]["value"] == group
        }
        checked(
            required
            and required <= actual
            and all(n == "pip" for n, _ in actual - required),
            "Python runtime differs from lock",
        )
    return {
        "platform": image,
        "debian": scan["distro"]["versionID"],
        "packages": [[*k, counts[k]] for k in sorted(counts)],
    }


def imports(tool, path, fmt):
    pe = fmt.startswith("COFF")
    output = subprocess.run(
        [tool, "--coff-imports" if pe else "--needed-libs", path.resolve()],
        timeout=45,
        check=True,
        capture_output=True,
    )
    doc = output.stdout.decode()
    checked(
        not output.stderr
        and re.findall(r"(?m)^Format: (\S+)$", "\n".join(doc.splitlines())) == [fmt],
        "Bad native architecture",
    )
    if pe:
        names = re.findall(r"(?m)^  Name: (\S+)\s*$", doc)
        checked(names, "No Windows imports")
        names = [n.lower() for n in names]
    else:
        match = re.search(r"NeededLibraries \[\s*([^\]]*)\]", doc)
        checked(match, "ELF library list missing")
        names = match[1].split()
    checked(
        all(re.fullmatch(r"[a-zA-Z0-9._+-]+", n) for n in names), "Bad library name"
    )
    return {"format": fmt, "requires": sorted(set(names)), "sha256": cat.sha(path)}


def inventory(linux, apk, app, setup):
    syft = tool("FV_SYFT", SYFT)
    llvm = tool("FV_LLVM_READOBJ", LLVM)
    paths = {
        "android": apk,
        "windows": app,
        "installer": setup,
        "archive": linux / "image.tar",
        "id": linux / "image.id",
        "context": linux / "input.tar",
    }

    def snapshot():
        return {k: cat.sha(p) for k, p in paths.items()}

    digests = snapshot()
    image = oci_linux(linux)
    locks = cat.inventory()
    android = {}
    with TemporaryDirectory(dir=cat.ROOT / "tmp") as directory:
        work = Path(directory).resolve()
        with ZipFile(apk) as z:
            libs = [
                e
                for e in z.infolist()
                if e.filename.startswith("lib/") and not e.is_dir()
            ]
            checked(
                len(libs) == len({e.filename for e in libs})
                and sum(e.file_size for e in libs) <= 512 * 1024**2,
                "Unexpected APK contents",
            )
            for item in libs:
                checked(
                    re.fullmatch(
                        r"lib/arm64-v8a/lib[\w.+-]+\.so", item.filename, re.ASCII
                    ),
                    "Unexpected APK ABI",
                )
                path = work / "scan.so"
                path.write_bytes(z.read(item))
                android[item.filename.split("/")[-1]] = imports(
                    llvm, path, "elf64-littleaarch64"
                )
        checked(
            {"libapp.so", "libflutter.so"} <= android.keys(), "Missing Flutter runtime"
        )
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "USERPROFILE"}
        }
        env.update(SYFT_CHECK_FOR_APP_UPDATE="false", SYFT_PARALLELISM="2")
        subprocess.run(
            [
                syft,
                "scan",
                "oci-archive:" + str(paths["archive"].resolve()),
                "--quiet",
                "-o",
                "syft-json=report.json",
            ],
            cwd=work,
            env=env,
            timeout=300,
            check=True,
        )
        report = json.loads((work / "report.json").read_bytes())
        result = {
            "version": 1,
            "tools": {"syft": SYFT, "llvm": LLVM},
            "artifacts": digests,
            "linux": packages(report, image, locks),
            "android": android,
            "locks": locks,
            "windows": {
                "app": imports(llvm, app, "COFF-x86-64"),
                "installer": imports(llvm, setup, "COFF-i386"),
            },
        }
    checked(snapshot() == digests, "Artifacts changed during inventory")
    return result
