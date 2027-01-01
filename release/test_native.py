"""Synthetic native approvals. Never instantiate a signing provider."""

import base64
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import catalogue as cat
import native as n
import windows_sdk

WINDOWS = cat.read(cat.ROOT / "staff/src-tauri/tauri.conf.json")["version"]
ANDROID = int(
    re.search(
        r"(?m)^version: [0-9.]+[+]([0-9]+)$",
        (cat.ROOT / "mobile/pubspec.yaml").read_text(),
    )[1]
)
BASE = {
    "api": "https://api.retailfixture.dev",
    "identity": "https://staff.retailfixture.dev",
    "publishable": "sb_publishable_ExamplePublic_123",
    "androidSigner": "ab" * 32,
    "androidCode": ANDROID,
    "windowsPublisher": "CD" * 20,
    "windowsVersion": WINDOWS,
    "timestamp": "https://time.retailfixture.dev",
    "previousAndroid": 0,
    "previousWindows": "0.0.0",
    "paired": True,
    "outfits": True,
}


def fake_apk(path, approval, code=b"one", signed=False):
    with ZipFile(path, "w") as z:
        z.writestr("AndroidManifest.xml", b"manifest")
        z.writestr(
            "lib/arm64-v8a/libapp.so",
            code
            + " ".join(
                [BASE[k] for k in ("api", "identity", "publishable")] + [approval]
            ).encode(),
        )
        if signed:
            z.writestr("META-INF/CERT.SF", b"synthetic")
            z.writestr("META-INF/CERT.RSA", b"synthetic")


def write(path, obj):
    path.write_bytes(cat.encode(obj))
    return cat.sha(path)


class Native(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=cat.ROOT / "tmp")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        lock = Path("staff/src-tauri/Cargo.lock")
        (self.tmp / lock).parent.mkdir(parents=True)
        (self.tmp / lock).write_bytes((cat.ROOT / lock).read_bytes())
        self.plan = write(self.tmp / "plan", BASE)

    def test_android_version_before_signing(self):
        path = self.tmp / "local.properties"
        good = "flutter.versionCode=42\nflutter.versionName=1.2.3\n"
        path.write_text(good)
        n.check_flutter(path, "1.2.3", 42)
        for data in [
            good + good,
            good.replace("42", "43"),
            good.replace("1.2.3", "1.2.4"),
            "",
        ]:
            path.write_text(data)
            with self.assertRaisesRegex(ValueError, "Flutter"):
                n.check_flutter(path, "1.2.3", 42)

    def test_plan_and_flags(self):
        self.assertEqual(n.validate(n.trusted(self.tmp / "plan", self.plan)), BASE)
        decoded = [
            base64.b64decode(s).decode() for s in n.flags(BASE, self.plan).split(",")
        ]
        self.assertEqual(len(decoded), 6)
        self.assertIn("FV_RELEASE_CONFIG=" + self.plan, decoded)
        self.assertIn("FV_PAIRED_TRY_ON=true", decoded)
        self.assertIn("FV_OUTFIT_RANKING=true", decoded)
        self.assertNotIn("FV_STORE_DEPTH=true", decoded)

    def test_reject_plan(self):
        for key, bad in [
            ("api", "https://shop.example.org"),
            ("api", "https://demo.invalid"),
            ("api", BASE["identity"]),
            ("api", "https://127.0.0.1"),
            ("identity", "http://store.dev"),
            ("timestamp", "https://time.dev/?x=1"),
            ("androidCode", True),
            ("androidCode", ANDROID + 1),
            ("previousAndroid", ANDROID),
            ("previousAndroid", -1),
            ("windowsVersion", "0.0.0"),
            ("previousWindows", WINDOWS),
            ("previousWindows", "65535.65535.65535"),
            ("previousWindows", "00.0.0"),
            ("publishable", "sb_publishable_public_fixture"),
            ("publishable", "secret_token"),
            ("androidSigner", "0" * 64),
            ("windowsPublisher", "00" * 20),
            ("paired", "yes"),
            ("extra", True),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                n.validate(dict(BASE, **{key: bad}))

    def test_reject_changed_plan_or_duplicate(self):
        with self.assertRaises(ValueError):
            n.trusted(self.tmp / "plan", "a" * 64)
        duplicate = self.tmp / "ambiguous"
        duplicate.write_bytes(b'{"api":1,"api":2}')
        with self.assertRaises(ValueError):
            n.trusted(duplicate, cat.sha(duplicate))
        with self.assertRaises(ValueError):
            windows_sdk.prepare(duplicate, self.tmp / "bin")

    def test_payload_binding(self):
        a, b = self.tmp / "a", self.tmp / "b"
        fake_apk(a, self.plan)
        fake_apk(b, self.plan, signed=True)
        self.assertEqual(n.android.payload(a), n.android.payload(b))
        n.check_android_build(a, BASE, self.plan)
        with self.assertRaises(ValueError):
            n.check_android_build(a, BASE, "c" * 64)
        fake_apk(b, self.plan, b"two", True)
        self.assertNotEqual(n.android.payload(a), n.android.payload(b))
        with ZipFile(b, "a") as z:
            z.writestr("lib/x86/libapp.so", b"wrong")
        with self.assertRaises(ValueError):
            n.check_android_build(b, BASE, self.plan)

    def setup_candidate(self):
        s = self.tmp / "scratch"
        w = s / "windows"
        w.mkdir(parents=True)
        (s / "android").mkdir()
        unsigned = s / "android/unsigned.apk"
        fake_apk(unsigned, self.plan)
        signed = self.tmp / "signed.apk"
        fake_apk(signed, self.plan, signed=True)
        setup = n.installer(BASE)
        (w / n.APP).write_bytes(b"app")
        (w / setup).write_bytes(b"setup")
        manifest = write(
            w / n.WIN,
            {
                "mode": "signed",
                "identifier": "ai.fashionvision.staff",
                "installer": setup,
                "version": WINDOWS,
                "lockSha256": cat.sha(cat.ROOT / "staff/src-tauri/Cargo.lock"),
                "appSha256": cat.sha(w / n.APP),
                "installerSha256": cat.sha(w / setup),
                "verifiedPublisher": BASE["windowsPublisher"],
                "configSha256": n.public_digest(BASE),
            },
        )
        record = write(
            s / n.RECORD,
            {
                "profile": n.PROFILE,
                "plan": self.plan,
                "windows": manifest,
                "payload": n.android.payload(unsigned),
                "unsigned": cat.sha(unsigned),
                "compatibility": cat.digest(cat.encode(cat.compatibility())),
            },
        )
        return s, signed, record

    def test_build_dispatch(self):
        fixture, _, _ = self.setup_candidate()
        unsigned = fixture / "android/unsigned.apk"
        temp = self.tmp / "tmp"
        temp.mkdir()
        mobile = self.tmp / "mobile"
        (mobile / "android").mkdir(parents=True)
        shutil.copyfile(cat.ROOT / "mobile/pubspec.yaml", mobile / "pubspec.yaml")
        name = n.android_version(BASE)
        (mobile / "android/local.properties").write_text(
            f"flutter.versionCode={ANDROID}\nflutter.versionName={name}\n"
        )

        def windows(script, *args, env=None, timeout=120):
            if script == "release/clients.ps1":
                self.assertEqual(args[:3], ("-Platform", "windows", "-Id"))
                self.assertEqual(args[4:], ("-SignedStaff",))
                self.assertEqual(env["FV_WINDOWS_CERT"], BASE["windowsPublisher"])
                self.assertEqual(env["TAURI_WINDOWS_SIGNTOOL_PATH"], "signtool")
                self.assertNotIn("TAURI_CONFIG", env)
                self.assertNotIn("VITE_FV_OTHER", env)
                shutil.copytree(
                    fixture / "windows", temp / ("release-" + args[3]) / "windows"
                )
            else:
                self.assertEqual(script, "staff/tools/verify-release.ps1")

        with (
            patch.object(n, "ROOT", self.tmp),
            patch.dict(
                os.environ,
                {
                    "FV_NSIS_ARCHIVE": str(self.tmp / "plan"),
                    "TAURI_CONFIG": "junk",
                    "VITE_FV_OTHER": "junk",
                },
            ),
            patch.object(n.android, "UNSIGNED", unsigned),
            patch.object(n.android, "build", return_value=cat.sha(unsigned)) as builder,
            patch.object(n, "powershell", side_effect=windows) as calls,
            patch.object(subprocess, "run") as sdk,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            n.build(BASE, self.plan, "signtool")
            builder.assert_called_once_with(n.flags(BASE, self.plan), store=True)
            self.assertEqual(calls.call_count, 2)
            self.assertEqual(sdk.call_count, 2)
            record = cat.read(next(temp.iterdir()) / n.RECORD)
            self.assertEqual(record["plan"], self.plan)
            self.assertEqual(record["unsigned"], cat.sha(unsigned))

    def test_unknown_installer_tools(self):
        with self.assertRaisesRegex(ValueError, "NSIS"):
            n.nsis_cache.stage(self.tmp / "plan", self.tmp / ".tauri")
        self.assertFalse((self.tmp / ".tauri").exists())

    def test_incomplete_cache_never_used(self):
        target = self.tmp / ".tauri"

        def fail(archive, partial):
            partial.mkdir()
            (partial / "makensis.exe").write_bytes(b"partial")
            raise PermissionError("interrupted")

        with (
            patch.object(n.nsis_cache, "extract", side_effect=fail),
            self.assertRaises(PermissionError),
        ):
            n.nsis_cache.stage(self.tmp / "plan", target)
        self.assertFalse(target.exists())
        target.mkdir()
        with self.assertRaisesRegex(ValueError, "new NSIS"):
            n.nsis_cache.stage(self.tmp / "plan", target)

    def test_native_handoff(self):
        s, apk, record = self.setup_candidate()
        (self.tmp / "tmp").mkdir()
        with (
            patch.object(n, "ROOT", self.tmp),
            patch.object(n, "powershell") as win,
            patch.object(subprocess, "run") as sdk,
            patch.object(
                n.android,
                "verify",
                return_value={
                    "apk": cat.sha(apk),
                    "version": ANDROID,
                    "signer": BASE["androidSigner"],
                },
            ) as android,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            n.assemble(s, apk, BASE, self.plan, record, "signtool")
            ready = next((self.tmp / "tmp").iterdir())
            approval = cat.sha(ready / cat.KEY)
            n.verify(ready, BASE, self.plan, approval, "signtool")
            self.assertEqual(win.call_count, 2)
            self.assertEqual(sdk.call_count, 4)
            self.assertEqual(android.call_count, 2)
            with self.assertRaises(ValueError):
                n.verify(ready, BASE, self.plan, "0" * 64, "signtool")
            with self.assertRaises(ValueError):
                cat.verify(ready, approval, cat.compatibility())
            (ready / n.APP).write_bytes(b"substitution")
            with self.assertRaises(ValueError):
                n.verify(ready, BASE, self.plan, approval, "signtool")

    def test_swapped_signed_package(self):
        s, apk, record = self.setup_candidate()
        fake_apk(apk, self.plan, b"swapped", True)
        (self.tmp / "tmp").mkdir()
        with (
            patch.object(n, "ROOT", self.tmp),
            patch.object(n, "powershell"),
            patch.object(subprocess, "run"),
            patch.object(
                n.android,
                "verify",
                return_value={
                    "apk": cat.sha(apk),
                    "version": ANDROID,
                    "signer": BASE["androidSigner"],
                },
            ),
            self.assertRaisesRegex(ValueError, "Android version"),
        ):
            n.assemble(s, apk, BASE, self.plan, record, "signtool")
        self.assertEqual(list((self.tmp / "tmp").rglob(cat.KEY)), [])

    def test_rehearsal_and_substitution(self):
        s, apk, record = self.setup_candidate()
        w = s / "windows"
        for field, value in [
            ("mode", "rehearse"),
            ("verifiedPublisher", "A" * 40),
            ("configSha256", "e" * 64),
            ("identifier", "ai.fashionvision.staff.rehearsal"),
            ("installerSha256", "1" * 64),
        ]:
            evidence = json.loads((w / n.WIN).read_bytes())
            original = evidence[field]
            evidence[field] = value
            bad = write(w / n.WIN, evidence)
            with self.subTest(field=field), self.assertRaises(ValueError):
                n.verify_windows(w, BASE, bad, "signtool")
            evidence[field] = original
            write(w / n.WIN, evidence)
        (s / "android/unsigned.apk").write_bytes(b"substitution")
        with self.assertRaises(ValueError):
            n.assemble(s, apk, BASE, self.plan, record, "signtool")

    def test_explicit_preflight_blocks_unapproved(self):
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                n.ROOT / "release/pipeline.py",
                "native",
                self.tmp / "plan",
                "0" * 64,
                "preflight",
            ],
            capture_output=True,
            check=False,
            timeout=30,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"Approval digest mismatch", result.stderr)
        self.assertNotIn(BASE["publishable"].encode(), result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
