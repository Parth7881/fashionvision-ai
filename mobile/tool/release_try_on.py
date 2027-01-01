"""Build the arm64 paired client and verify a separately signed APK on Windows."""

import argparse
import base64
import hashlib
import json
import os
import re
import secrets
import subprocess
import tempfile
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from check_android import ANDROID, MOBILE, check_store_manifest

UNSIGNED = MOBILE / "build/app/outputs/apk/release/app-release-unsigned.apk"


def defines(api, staff, key, *, rehearsal=False):
    for host in (api, staff):
        if not re.fullmatch(r"https://(?:[a-z0-9][a-z0-9-]*\.)+[a-z]{2,63}", host):
            raise ValueError("Expected canonical HTTPS host")
        if not rehearsal and host.endswith(
            (".invalid", ".test", ".localhost", ".example")
        ):
            raise ValueError("Test endpoint")
    if api == staff or not re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]{8,}", key):
        raise ValueError("Separate staff login and public key required")
    return ",".join(
        base64.b64encode(x.encode()).decode()
        for x in (
            "FV_PAIRED_TRY_ON=true",
            "FV_API_URL=" + api,
            "FV_STAFF_URL=" + staff,
            "FV_STAFF_PUBLISHABLE_KEY=" + key,
        )
    )


def build(flags, *, store=False, survey=None):
    if survey is not None and (not store or not re.fullmatch(r"[1-9][0-9]{0,4}(,[1-9][0-9]{0,4}){4}", survey)):
        raise ValueError("Invalid managed survey")
    android = MOBILE / "android"
    subprocess.run(
        [
            android / "gradlew.bat",
            "--offline",
            "--no-daemon",
            "--max-workers=1",
            "-Pdart-defines=" + flags,
            "-Ptarget=lib/store_release.dart" if store else "-Ptarget=lib/pilot.dart",
            *(["-PfvStation="+survey] if survey is not None else []),
            "-Ptarget-platform=android-arm64",
            ":app:assembleRelease",
        ],
        cwd=android,
        check=True,
        timeout=900,
    )
    if not UNSIGNED.is_file():
        raise ValueError("Build output missing")
    return hashlib.sha256(UNSIGNED.read_bytes()).hexdigest()


def run(*args, cwd=None, env=None):
    return subprocess.run(
        args, cwd=cwd, env=env, check=True, capture_output=True, timeout=120
    ).stdout


def signer(*args, **kw):
    jar = Path(os.environ["ANDROID_HOME"]) / "build-tools/36.0.0/lib/apksigner.jar"
    return run(Path(os.environ["JAVA_HOME"]) / "bin/java.exe", "-jar", jar, *args, **kw)


STATION_MODELS = {
    "assets/models/pose_detector.tflite":"46837eb883e6ec75b52c5f5ff6a9b78bd35e66c13f95e8c3566c582d146cb1d9",
    "assets/models/pose_landmarks_detector.tflite":"ad6cfd3c903eb31a4ee788b809e45ecf9fa69923b69b9f3f2d9ae616ff433e58",
    "assets/pose.bin":"bc2a90ae7dc493198e50b074416cdbc7703ac0cfab0003ebfc74c427654b3f7f",
}


def check_models(archive,station):
    expected=STATION_MODELS if station else {}
    names=[n for n in archive.namelist() if n.lower().endswith((".tflite","/pose.bin",".task",".rgb"))]
    if sorted(names)!=sorted(expected) or any(hashlib.sha256(archive.read(n)).hexdigest()!=expected[n] for n in names):
        raise ValueError("Unexpected camera assets or model digest")


def verify(apk, pin, previous, *, station=False):
    sdk = Path(os.environ["ANDROID_HOME"])
    if previous < 0 or not re.fullmatch("[0-9a-f]{64}", pin):
        raise ValueError("Expected trusted signing certificate and prior version")
    # Fixed filenames keep arbitrary input paths out of Windows batch parsing.
    with tempfile.TemporaryDirectory() as directory:
        file = Path(directory) / "candidate.apk"
        data = apk.read_bytes()
        file.write_bytes(data)
        report = signer("verify", "--verbose", "--print-certs", file).decode()
        certs = re.findall(
            r"^Signer #\d+ certificate SHA-256 digest: ([a-fA-F0-9]{64})\s*$",
            report,
            re.MULTILINE,
        )
        if certs != [pin] or not re.search(
            r"Verified using v[23] scheme .*: true", report
        ):
            raise ValueError("Unexpected signer or legacy signature")
        run(sdk / "build-tools/36.0.0/zipalign.exe", "-c", "-P", "16", "4", file)
        xml = run(
            sdk / "cmdline-tools/latest/bin/apkanalyzer.bat",
            "manifest",
            "print",
            file.name,
            cwd=directory,
        )
        root = ElementTree.fromstring(xml)
        check_store_manifest(root, release=True, station=station)
        version = int(root.attrib[ANDROID + "versionCode"])
        if version <= previous:
            raise ValueError("Version code must increase")
        with ZipFile(file) as z:
            check_models(z,station)
            entries = z.namelist()
            if (
                len(entries) != len(set(entries))
                or "lib/arm64-v8a/libapp.so" not in entries
            ):
                raise ValueError("Unexpected APK layout")
            if any(
                f.endswith((".pem", ".p12", ".jks", ".env"))
                or "PROJECT_MEMORY/" in f
                for f in entries
            ):
                raise ValueError("Unexpected packaged data")
        return {
            "apk": hashlib.sha256(data).hexdigest(),
            "version": version,
            "signer": pin,
        }


def payload(apk):
    """Compare all uncompressed entries except JAR signature metadata."""
    result = {}
    with ZipFile(apk) as z:
        items = z.infolist()
        if len(items) > 30000 or sum(i.file_size for i in items) > 512 * 1024**2:
            raise ValueError("Oversized APK")
        if len(items) != len(set(z.namelist())):
            raise ValueError("Duplicate APK entry")
        for item in items:
            if re.fullmatch(
                r"META-INF/(?:MANIFEST\.MF|[A-Z0-9_-]{1,8}\.(?:SF|RSA|DSA|EC))",
                item.filename,
            ):
                continue
            result[item.filename] = hashlib.sha256(z.read(item)).hexdigest()
    if "lib/arm64-v8a/libapp.so" not in result or "AndroidManifest.xml" not in result:
        raise ValueError("Missing application payload")
    return hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()


def rehearse(*, store=False, survey=None):
    flags = defines(
        "https://store.invalid",
        "https://staff.invalid",
        "sb_publishable_OfflineOnly",
        rehearsal=True,
    )
    if store:
        flags += "," + ",".join(
            base64.b64encode(x.encode()).decode()
            for x in ("FV_RELEASE_CONFIG=" + "a" * 64, "FV_OUTFIT_RANKING=true")
        )
    if survey:
        flags += "," + ",".join(base64.b64encode(x.encode()).decode() for x in ("FV_STORE_DEPTH=true","FV_STATION_SURVEY="+survey))
    build(flags, store=store,survey=survey)
    with tempfile.TemporaryDirectory() as directory:
        keystore = Path(directory) / "ephemeral.p12"
        apk = keystore.with_suffix(".apk")
        env = dict(os.environ, FV_REHEARSE_PASS=secrets.token_hex(24))
        tool = Path(os.environ["JAVA_HOME"]) / "bin/keytool.exe"
        run(
            tool,
            "-genkeypair",
            "-keystore",
            keystore,
            "-storetype",
            "PKCS12",
            "-storepass:env",
            "FV_REHEARSE_PASS",
            "-alias",
            "offline",
            "-keyalg",
            "RSA",
            "-keysize",
            "2048",
            "-validity",
            "2",
            "-dname",
            "CN=Offline rehearsal",
            env=env,
        )
        cert = run(
            tool,
            "-exportcert",
            "-keystore",
            keystore,
            "-storepass:env",
            "FV_REHEARSE_PASS",
            "-alias",
            "offline",
            env=env,
        )
        pin = hashlib.sha256(cert).hexdigest()
        signer(
            "sign",
            "--ks",
            keystore,
            "--ks-pass",
            "env:FV_REHEARSE_PASS",
            "--out",
            apk,
            UNSIGNED,
            env=env,
        )
        result = verify(apk, pin, 0, station=bool(survey))
        if payload(apk) != payload(UNSIGNED):
            raise ValueError("Signed Android contents differ from build")
        for wrong, prior in [("0" * 64, 0), (pin, result["version"])]:
            try:
                verify(apk, wrong, prior,station=bool(survey))
            except ValueError:
                continue
            raise AssertionError("Unexpected approval")
        damaged = bytearray(apk.read_bytes())
        damaged[4096] ^= 1
        apk.write_bytes(damaged)
        try:
            verify(apk, pin, 0,station=bool(survey))
        except subprocess.CalledProcessError:
            return {
                "rehearsal_only": True,
                "version": result["version"],
                "refused": ["wrong signer", "stale version", "modified APK"],
            }
        raise AssertionError("Tampered output passed")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("build")
    sub.add_parser("rehearse")
    sub.add_parser("rehearse-store")
    sub.add_parser("rehearse-station")
    v = sub.add_parser("verify")
    v.add_argument("apk", type=Path)
    v.add_argument("--previous", type=int, required=True)
    a = p.parse_args()
    if a.command == "build":
        flags = defines(
            os.environ["FV_API_URL"],
            os.environ["FV_STAFF_URL"],
            os.environ["FV_STAFF_PUBLISHABLE_KEY"],
        )
        result = {"unsigned": build(flags)}
    elif a.command == "verify":
        result = verify(a.apk, os.environ["FV_ANDROID_CERT_SHA256"], a.previous)
    else:
        result = rehearse(store=a.command != "rehearse",survey="2100,2000,2,2,1000" if a.command=="rehearse-station" else None)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
