"""Managed Android APK and signed staff package. No installation or promotion."""

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile

import catalogue as cat
import nsis_cache
import windows_sdk

ROOT = cat.ROOT
sys.path.insert(0, str(ROOT / "mobile/tool"))
import release_try_on as android

PLAN_KEYS = {
    "api",
    "identity",
    "publishable",
    "androidSigner",
    "androidCode",
    "windowsPublisher",
    "windowsVersion",
    "timestamp",
    "previousAndroid",
    "previousWindows",
    "paired",
    "outfits",
}
APP = "fashionvision-staff.exe"
WIN = "staff-signed.json"
APK = "fashionvision-store.apk"
RECORD = "build.json"
PROFILE = "managed-store-native-v1"


def checked(value, message):
    if not value:
        raise ValueError(message)


def unique(pairs):
    checked(len(dict(pairs)) == len(pairs), "Duplicate field")
    return dict(pairs)


def trusted(path, expected):
    cat.regular(path)
    checked(path.is_file() and path.stat().st_size <= 65536, "Invalid evidence")
    raw = path.read_bytes()
    checked(cat.digest(raw) == expected, "Approval digest mismatch")
    item = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    checked(isinstance(item, dict), "Expected evidence object")
    return item


def version(value):
    checked(
        isinstance(value, str)
        and re.fullmatch(r"(0|[1-9]\d{0,4})(\.(0|[1-9]\d{0,4})){2}", value, re.ASCII),
        "Invalid release version",
    )
    parts = tuple(map(int, value.split(".")))
    checked(max(parts) <= 65535, "Windows version overflow")
    return parts


def origin(value):
    checked(
        isinstance(value, str)
        and len(value) <= 120
        and re.fullmatch(
            r"https://(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", value
        )
        and not re.search(
            r"(^|\.)(invalid|test|localhost|local|example|example\.com|example\.org|example\.net)$",
            value[8:],
        ),
        "Invalid release host",
    )


def validate_survey(value):
    checked(
        isinstance(value, str)
        and re.fullmatch(r"[1-9][0-9]{0,4}(,[1-9][0-9]{0,4}){4}", value),
        "Invalid survey",
    )
    ref, line, dr, dz, ppm = map(int, value.split(","))
    checked(
        1500 <= ref <= 3000
        and 1500 <= line <= 3000
        and abs(ref - line) <= 300
        and dr < ref
        and dz < line,
        "Station geometry out of range",
    )
    ratio = line / ref
    low = (line - dz) / (ref + dr) * (1 - ppm / 1e6)
    high = (line + dz) / (ref - dr) * (1 + ppm / 1e6)
    checked(
        max(1 - low / ratio, high / ratio - 1) <= 0.01,
        "Station uncertainty exceeds budget",
    )


def validate(p):
    checked(
        PLAN_KEYS <= set(p) <= PLAN_KEYS | {"station", "services"},
        "Missing or unexpected native plan key",
    )
    if "services" in p:
        spec = p["services"]
        checked(
            isinstance(spec, dict)
            and set(spec) == ({"preview"} if p["paired"] else set()),
            "Invalid service profile",
        )
        if p["paired"]:
            origin(spec["preview"])
            checked(
                spec["preview"] not in (p["api"], p["identity"]),
                "Use separate preview origin",
            )
    if "station" in p:
        s = p["station"]
        checked(
            "services" in p
            and isinstance(s, dict)
            and set(s) == {"survey", "rigSha256"},
            "Invalid station profile",
        )
        checked(
            isinstance(s["rigSha256"], str)
            and re.fullmatch("[0-9a-f]{64}", s["rigSha256"])
            and int(s["rigSha256"], 16),
            "Invalid rig digest",
        )
        validate_survey(s["survey"])
    for key in ("api", "identity", "timestamp"):
        origin(p[key])
    checked(
        p["api"] != p["identity"], "Staff authentication requires a distinct origin"
    )
    checked(
        isinstance(p["publishable"], str)
        and re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]{8,160}", p["publishable"])
        and p["publishable"]
        not in {"sb_publishable_public_fixture", "sb_publishable_OfflineOnly"},
        "Invalid public configuration",
    )
    for key, pattern in (
        ("windowsPublisher", r"[0-9A-F]{40}"),
        ("androidSigner", r"[0-9a-f]{64}"),
    ):
        checked(
            isinstance(p[key], str)
            and re.fullmatch(pattern, p[key])
            and int(p[key], 16),
            "Invalid signing identity",
        )
    checked(
        all(type(p[k]) is bool for k in ("paired", "outfits")),
        "Feature switches must be boolean",
    )
    checked(
        all(type(p[k]) is int for k in ("androidCode", "previousAndroid"))
        and 0 <= p["previousAndroid"] < p["androidCode"] <= 2100000000,
        "Android version must increase",
    )
    checked(
        version(p["windowsVersion"]) > version(p["previousWindows"]),
        "Windows version must increase",
    )
    win = cat.read(ROOT / "staff/src-tauri/tauri.conf.json")
    checked(
        win["identifier"] == "ai.fashionvision.staff"
        and not win["bundle"]["windows"]["allowDowngrades"]
        and win["version"] == p["windowsVersion"],
        "Windows project mismatch",
    )
    android_version(p)
    return p


def android_version(p):
    matches = re.findall(
        r"(?m)^version: ([0-9]+\.[0-9]+\.[0-9]+)\+([0-9]+)$",
        (ROOT / "mobile/pubspec.yaml").read_text(),
    )
    checked(
        len(matches) == 1 and matches[0][1] == str(p["androidCode"]),
        "Android project mismatch",
    )
    return matches[0][0]


def check_flutter(path, name, code):
    # Direct Gradle builds take both values from Flutter's generated properties.
    values = path.read_text(encoding="utf-8").splitlines()
    for key, expected in (("versionCode", str(code)), ("versionName", name)):
        prefix = f"flutter.{key}"
        checked(
            [v for v in values if v.lstrip().startswith(prefix)]
            == [prefix + "=" + expected],
            "Refresh Flutter Android version properties before signing",
        )


def public_digest(plan):
    values = [plan[k] for k in ("api", "identity", "publishable")]
    return cat.digest(json.dumps(values, separators=(",", ":")).encode())


def flags(plan, approval):
    items = {
        "FV_API_URL": plan["api"],
        "FV_STAFF_URL": plan["identity"],
        "FV_STAFF_PUBLISHABLE_KEY": plan["publishable"],
        "FV_RELEASE_CONFIG": approval,
        "FV_PAIRED_TRY_ON": str(plan["paired"]).lower(),
        "FV_OUTFIT_RANKING": str(plan["outfits"]).lower(),
    }
    if "station" in plan:
        validate_survey(plan["station"]["survey"])
        items.update(FV_STORE_DEPTH="true", FV_STATION_SURVEY=plan["station"]["survey"])
    return ",".join(
        base64.b64encode(f"{k}={v}".encode()).decode() for k, v in items.items()
    )


def check_android_build(path, p, approval):
    with ZipFile(path) as archive:
        binary = archive.read("lib/arm64-v8a/libapp.so")
        android.check_models(archive, "station" in p)
        if "station" in p:
            survey = p["station"]["survey"].encode("ascii")
            checked(
                survey in binary
                and any(
                    survey in archive.read(n)
                    for n in archive.namelist()
                    if re.fullmatch(r"classes[0-9]*[.]dex", n)
                ),
                "Compiled station survey mismatch",
            )
        for value in (p["api"], p["identity"], p["publishable"], approval):
            checked(
                value.encode("ascii") in binary, "Compiled store configuration mismatch"
            )
        checked(
            all(
                not n.startswith("lib/") or n.startswith("lib/arm64-v8a/")
                for n in archive.namelist()
            ),
            "Unexpected Android ABI",
        )


def installer(p):
    return f"Fashion Vision Staff_{p['windowsVersion']}_x64-setup.exe"


def files(folder, expected):
    cat.regular(folder)
    checked(
        {f.name for f in folder.iterdir()} == set(expected), "Unexpected native files"
    )
    return {name: cat.sha(folder / name) for name in expected}


def powershell(script, *args, env=None, timeout=120):
    subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-File",
            ROOT / script,
            *args,
        ],
        cwd=ROOT,
        env=env,
        timeout=timeout,
        check=True,
    )


def verify_windows(folder, p, manifest, tool):
    record = trusted(folder / WIN, manifest)
    expected = {
        "mode": "signed",
        "identifier": "ai.fashionvision.staff",
        "version": p["windowsVersion"],
        "installer": installer(p),
        "configSha256": public_digest(p),
        "lockSha256": cat.sha(ROOT / "staff/src-tauri/Cargo.lock"),
        "verifiedPublisher": p["windowsPublisher"],
        "appSha256": cat.sha(folder / APP),
        "installerSha256": cat.sha(folder / installer(p)),
    }
    checked(
        record == expected, "Windows identity, configuration, lock or file mismatch"
    )
    powershell(
        "staff/tools/verify-release.ps1",
        "-Manifest",
        folder / WIN,
        "-ApprovedManifestSha256",
        manifest,
        "-ApprovedPublisher",
        p["windowsPublisher"],
        "-App",
        folder / APP,
        "-Installer",
        folder / installer(p),
        "-ApprovedVersion",
        p["windowsVersion"],
    )
    for artifact in (APP, installer(p)):
        subprocess.run(
            [tool, "verify", "/pa", "/all", "/tw", folder / artifact],
            timeout=90,
            check=True,
        )


def build(p, approval, tool):
    # Only this explicit command may invoke the configured Windows signing service.
    run = uuid4().hex
    scratch = ROOT / "tmp" / ("release-" + run)
    checked(not scratch.exists(), "New build directory required")
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.upper().startswith(("VITE_", "TAURI_", "FV_"))
    }
    env.update(
        VITE_FV_API=p["api"],
        VITE_FV_IDENTITY=p["identity"],
        VITE_FV_PUBLISHABLE=p["publishable"],
        FV_NSIS_ARCHIVE=str(Path(os.environ["FV_NSIS_ARCHIVE"]).resolve(strict=True)),
        FV_WINDOWS_CERT=p["windowsPublisher"],
        FV_WINDOWS_TIMESTAMP=p["timestamp"],
        TAURI_WINDOWS_SIGNTOOL_PATH=str(tool),
    )
    check_flutter(
        ROOT / "mobile/android/local.properties", android_version(p), p["androidCode"]
    )
    policy = cat.compatibility()
    unsigned = android.build(
        flags(p, approval),
        store=True,
        **({"survey": p["station"]["survey"]} if "station" in p else {}),
    )
    scratch.mkdir()
    (scratch / "android").mkdir()
    apk = scratch / "android" / "unsigned.apk"
    shutil.copyfile(android.UNSIGNED, apk)
    checked(cat.sha(apk) == unsigned, "APK changed during build")
    body = android.payload(apk)
    check_android_build(apk, p, approval)
    powershell(
        "release/clients.ps1",
        "-Platform",
        "windows",
        "-Id",
        run,
        "-SignedStaff",
        env=env,
        timeout=3600,
    )
    windows = scratch / "windows"
    members = files(windows, [WIN, APP, installer(p)])
    verify_windows(windows, p, members[WIN], tool)
    checked(
        policy == cat.compatibility() and cat.sha(apk) == unsigned,
        "Inputs changed during packaging",
    )
    record = {
        "profile": PROFILE,
        "plan": approval,
        "compatibility": cat.digest(cat.encode(policy)),
        "unsigned": unsigned,
        "payload": body,
        "windows": members[WIN],
    }
    with (scratch / RECORD).open("xb") as f:
        f.write(cat.encode(record))
    print("AWAITING EXTERNAL APK SIGNING", scratch, cat.sha(scratch / RECORD))


def verify_files(folder, p, approval, record_sha, tool):
    before = files(folder, [WIN, APP, installer(p), APK, RECORD])
    r = trusted(folder / RECORD, record_sha)
    checked(
        set(r) == {"profile", "plan", "compatibility", "unsigned", "payload", "windows"}
        and r["profile"] == PROFILE
        and r["plan"] == approval
        and r["compatibility"] == cat.digest(cat.encode(cat.compatibility()))
        and re.fullmatch("[a-f0-9]{64}", r["unsigned"]),
        "Incompatible or unrelated native build",
    )
    verify_windows(folder, p, r["windows"], tool)
    result = android.verify(
        folder / APK,
        p["androidSigner"],
        p["previousAndroid"],
        **({"station": True} if "station" in p else {}),
    )
    check_android_build(folder / APK, p, approval)
    checked(
        result
        == {
            "version": p["androidCode"],
            "signer": p["androidSigner"],
            "apk": before[APK],
        }
        and android.payload(folder / APK) == r["payload"],
        "Wrong Android version, file or application contents",
    )
    checked(before == files(folder, before), "Native files changed during verification")
    return before


def assemble(scratch, signed, p, approval, record_sha, tool):
    cat.regular(scratch)
    record = trusted(scratch / RECORD, record_sha)
    checked(record.get("plan") == approval, "Unexpected plan")
    cat.regular(scratch / "android")
    checked(
        files(scratch / "android", ["unsigned.apk"])["unsigned.apk"]
        == record["unsigned"]
        and android.payload(scratch / "android/unsigned.apk") == record["payload"],
        "Unsigned input changed",
    )
    files(scratch / "windows", [WIN, APP, installer(p)])
    cat.regular(signed)
    checked(
        signed.is_file() and 0 < signed.stat().st_size <= 512 * 1024**2, "Invalid APK"
    )
    out = ROOT / "tmp" / ("native-" + uuid4().hex)
    out.mkdir()
    for name in (WIN, APP, installer(p)):
        shutil.copyfile(scratch / "windows" / name, out / name)
    shutil.copyfile(signed, out / APK)
    shutil.copyfile(scratch / RECORD, out / RECORD)
    members = verify_files(out, p, approval, record_sha, tool)
    receipt = {
        "profile": PROFILE,
        "plan": approval,
        "build": record_sha,
        "files": members,
    }
    with (out / cat.KEY).open("xb") as f:
        f.write(cat.encode(receipt))
    print("AWAITING INDEPENDENT APPROVAL", out, cat.sha(out / cat.KEY))


def verify(folder, p, approval, approved, tool):
    receipt = trusted(folder / cat.KEY, approved)
    checked(
        set(receipt) == {"profile", "plan", "build", "files"}
        and receipt["profile"] == PROFILE
        and receipt["plan"] == approval,
        "Wrong release approval",
    )
    names = [WIN, APP, installer(p), APK, RECORD]
    before = files(folder, [*names, cat.KEY])
    checked(
        before.pop(cat.KEY) == approved and before == receipt["files"],
        "Changed release contents",
    )
    with TemporaryDirectory(dir=ROOT / "tmp") as temp:
        for name in names:
            shutil.copyfile(folder / name, Path(temp) / name)
        checked(
            verify_files(Path(temp), p, approval, receipt["build"], tool) == before,
            "Changed verifier inputs",
        )
    checked(
        files(folder, [*names, cat.KEY]) == {**before, cat.KEY: approved},
        "Changed release during verification",
    )
    print("NATIVE CHECKS PASSED. No installation or rollout.")


def main(args):
    cli = argparse.ArgumentParser()
    cli.add_argument("plan", type=Path)
    cli.add_argument("plan_sha256")
    cmd = cli.add_subparsers(dest="action", required=True)
    cmd.add_parser("preflight")
    cmd.add_parser("build")
    pack = cmd.add_parser("assemble")
    pack.add_argument("scratch", type=Path)
    pack.add_argument("build_sha256")
    pack.add_argument("apk", type=Path)
    final = cmd.add_parser("verify")
    final.add_argument("folder", type=Path)
    final.add_argument("manifest_sha256")
    opts = cli.parse_args(args)
    p = validate(trusted(opts.plan, opts.plan_sha256))
    with windows_sdk.workspace(ROOT / "tmp") as tmp:
        tool = windows_sdk.prepare(Path(os.environ["FV_SDK_NUGET"]), Path(tmp) / "bin")
        subprocess.run(
            [tool, "verify", "/pa", "/all", "/tw", tool], check=True, timeout=60
        )
        if opts.action == "build":
            build(p, opts.plan_sha256, tool)
        elif opts.action == "assemble":
            assemble(
                opts.scratch, opts.apk, p, opts.plan_sha256, opts.build_sha256, tool
            )
        elif opts.action == "verify":
            verify(opts.folder, p, opts.plan_sha256, opts.manifest_sha256, tool)
        else:
            nsis_cache.stage(Path(os.environ["FV_NSIS_ARCHIVE"]), Path(tmp) / ".tauri")
            check_flutter(
                ROOT / "mobile/android/local.properties",
                android_version(p),
                p["androidCode"],
            )
            print(
                "Plan, Flutter versions, SDK and NSIS verified. Signer availability has not been tested."
            )
