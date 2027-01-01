"""Isolated release controller. All signing keys here are temporary fixtures."""

import contextlib
import io
import os
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import approval as a
import catalogue as c
import release_inventory as ri
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from test_native import BASE, write


class Gate(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=c.ROOT / "tmp")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.args = SimpleNamespace(
            **{
                name: root / name
                for name in ("state", "evidence", "policy", "plan", "native", "linux")
            }
        )
        self.args.action = "prepare"
        self.keys = [Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()]
        self.now = int(time.time())
        self.p = dict.fromkeys(a.PINS, "1" * 64)
        self.p.update(
            environment="store-prod",
            operation="pair",
            revision="e" * 40,
            builder="builder-a",
            reviewer="review-b",
            notBefore=self.now - 10,
            expires=self.now + 3600,
            builderKey=self.keys[0].public_key().public_bytes_raw().hex(),
            reviewerKey=self.keys[1].public_key().public_bytes_raw().hex(),
            previous=write(self.args.state, {"generation": 0}),
            plan=write(self.args.plan, BASE),
            compatibility=a.fingerprint(c.compatibility()),
        )
        self.args.pin = write(self.args.policy, self.p)

    def signed(self):
        with (
            patch.object(a, "collect", return_value=a.quality.expected()),
            patch.object(a, "inspect"),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            a.run(self.args)
        for name, key in zip([a.DOC, a.REVIEW], self.keys):
            body = (self.args.evidence / name).read_bytes()
            (self.args.evidence / (name + ".sig")).write_bytes(key.sign(body))
        self.args.action = "verify"

    def test_approval_once(self):
        self.signed()
        with patch.object(a, "inspect"), contextlib.redirect_stdout(io.StringIO()):
            a.run(self.args)
            self.assertEqual(c.read(self.args.state), {"generation": 0})
            self.args.action = "record"
            a.run(self.args)
            self.assertEqual(c.read(self.args.state)["generation"], 1)
            with self.assertRaises(ValueError):
                a.run(self.args)

    def test_approval_requires_both(self):
        self.signed()
        for file in (a.DOC, a.REVIEW, a.DOC + ".sig", a.REVIEW + ".sig"):
            path = self.args.evidence / file
            body = path.read_bytes()
            path.rename(path.with_suffix(".absent"))
            with self.assertRaises(ValueError):
                a.run(self.args)
            path.with_suffix(".absent").rename(path)
            path.write_bytes(body[:-1] + bytes([body[-1] ^ 1]))
            with self.assertRaises(ValueError):
                a.run(self.args)
            path.write_bytes(body)

    def test_builder_cannot_approve(self):
        self.signed()
        (self.args.evidence / (a.REVIEW + ".sig")).write_bytes(
            self.keys[0].sign((self.args.evidence / a.REVIEW).read_bytes())
        )
        with self.assertRaisesRegex(ValueError, "Signature"):
            a.run(self.args)

    def test_no_mixed_approvals(self):
        self.signed()
        for field, value in [
            ("image", "f" * 64),
            ("inventory", "f" * 64),
            ("context", "f" * 64),
            ("revision", "b" * 40),
            ("native", "2" * 64),
            ("reviewer", "c"),
            ("environment", "other"),
            ("expires", self.now + 2000),
        ]:
            self.args.pin = write(self.args.policy, {**self.p, field: value})
            with self.subTest(field=field), self.assertRaises(ValueError):
                a.run(self.args)

    def test_policy_trust(self):
        self.signed()
        write(self.args.policy, dict(self.p, expires=self.now + 15))
        with self.assertRaisesRegex(ValueError, "digest"):
            a.run(self.args)
        for bad in [
            {"expires": self.now},
            {"notBefore": self.now + 10},
            {"expires": self.now + 90000},
            {"notBefore": True},
            {"extra": True},
            {"operation": "deploy"},
            {"revision": "latest"},
            {"builderKey": self.p["reviewerKey"]},
            {"builder": "review-b"},
        ]:
            with self.assertRaises(ValueError):
                a.validate({**self.p, **bad}, self.now)

    def test_race_and_expiry(self):
        self.signed()
        self.args.action = "record"
        with (
            patch.object(
                a,
                "inspect",
                side_effect=lambda *_: write(self.args.state, {"generation": 99}),
            ),
            self.assertRaises(ValueError),
        ):
            a.run(self.args)
        self.assertEqual(c.read(self.args.state), {"generation": 99})
        write(self.args.state, a.INITIAL)
        with (
            patch.object(a, "inspect"),
            patch.object(
                a.time, "time", side_effect=[self.now, self.now, self.now + 3600]
            ),
            self.assertRaises(ValueError),
        ):
            a.run(self.args)
        self.assertEqual(c.read(self.args.state), a.INITIAL)
        self.args.state.with_name("state.lock").touch()
        with patch.object(a, "inspect"), self.assertRaises(FileExistsError):
            a.run(self.args)

    def test_rollback_targets_and_native_floor(self):
        first = a.transition(self.p, a.INITIAL, BASE)
        nxt = dict(
            self.p, operation="backend", previous=a.fingerprint(first), image="2" * 64
        )
        second = a.transition(nxt, first, BASE)
        recovery = dict(self.p, operation="rollback", previous=a.fingerprint(second))
        self.assertEqual(a.transition(recovery, second, BASE)["generation"], 3)
        for bad in [
            {"image": "4" * 64},
            {"operation": "backend"},
            {"native": "9" * 64},
            {"plan": "4" * 64},
            {"environment": "other"},
            {"compatibility": "e" * 64},
            {"operation": "pair", "native": "e" * 64},
        ]:
            with self.assertRaises(ValueError):
                a.transition({**recovery, **bad}, second, BASE)
        self.assertEqual(
            a.transition(
                dict(recovery, operation="pair", native="7" * 64),
                second,
                dict(
                    BASE,
                    previousAndroid=BASE["androidCode"],
                    previousWindows=BASE["windowsVersion"],
                    androidCode=BASE["androidCode"] + 1,
                    windowsVersion="1.1.0",
                ),
            )["priorImage"],
            None,
        )

    def test_changed_file_or_context_cannot_be_recorded(self):
        self.signed()
        args = self.args
        args.action = "record"
        args.linux.mkdir()
        for f in ["image.tar", "image.id", "input.tar"]:
            (args.linux / f).write_bytes(b"file")

        def package(command, **kw):
            command[4].write_bytes(b"changed")

        with (
            patch.object(a.subprocess, "run", side_effect=package),
            self.assertRaisesRegex(ValueError, "context"),
        ):
            a.run(args)
        self.assertEqual(c.read(args.state), a.INITIAL)

    def test_assembler_verification_order(self):
        args = self.args
        args.native.mkdir()
        args.linux.mkdir()
        for f in ["image.tar", "image.id", "input.tar"]:
            (args.linux / f).write_bytes(b"fixture")
        digest = c.digest(b"fixture")
        names = [a.native.APK, a.native.APP, a.native.installer(BASE)]
        self.p["native"] = write(
            args.native / c.KEY,
            {
                "profile": a.native.PROFILE,
                "plan": self.p["plan"],
                "files": dict.fromkeys(names, digest),
            },
        )
        details = {
            "artifacts": dict.fromkeys(
                ["context", "android", "windows", "installer", "archive", "id"], digest
            ),
            "linux": {"platform": {"image": "sha256:" + self.p["image"]}},
        }
        self.p.update(inventory=a.fingerprint(details), context=digest)
        args.pin = write(args.policy, self.p)
        self.signed()
        args.action = "record"
        with (
            patch.object(
                a.subprocess,
                "run",
                side_effect=lambda cmd, **kw: cmd[4].write_bytes(b"fixture"),
            ),
            patch.object(ri, "inventory", return_value=details),
            patch.object(
                a.native, "main", side_effect=ValueError("unsigned")
            ) as verify,
        ):
            with self.assertRaisesRegex(ValueError, "unsigned"):
                a.run(args)
            verify.assert_called_once_with(
                [
                    str(args.plan),
                    self.p["plan"],
                    "verify",
                    str(args.native),
                    self.p["native"],
                ]
            )
            self.assertEqual(c.read(args.state), a.INITIAL)
            details["artifacts"]["windows"] = "b" * 64
            with self.assertRaisesRegex(ValueError, "inventory"):
                a.run(args)

    def test_sdk_cleanup_preserves_rejection(self):
        sdk = a.native.windows_sdk
        busy = PermissionError("busy")
        busy.winerror = 32
        with (
            patch.object(sdk, "TemporaryDirectory") as temp,
            patch.object(sdk.time, "sleep"),
        ):
            cleanup = temp.return_value.cleanup
            cleanup.side_effect = [busy, None]
            with (
                self.assertRaisesRegex(ValueError, "rehearsal"),
                sdk.workspace(self.args.state.parent),
            ):
                raise ValueError("rehearsal")
            self.assertEqual(cleanup.call_count, 2)
            cleanup.side_effect = busy
            with (
                self.assertRaises(PermissionError),
                sdk.workspace(self.args.state.parent),
            ):
                pass

    def test_unpinned_scanner(self):
        with (
            patch.dict(os.environ, FV_SYFT=str(self.args.plan)),
            self.assertRaises(ValueError),
        ):
            ri.tool("FV_SYFT", ri.SYFT)

    def test_os_and_reader_overlay(self):
        image = {"os": "linux", "imageID": "1"}
        locks = {
            "components": [
                {"name": name, "version": "1", "properties": [{"value": name}]}
                for name in ["linux", "reader"]
            ]
        }

        def item(name, path):
            return {
                "name": name,
                "version": "1",
                "type": "python",
                "locations": [{"path": path}],
            }

        scan = {
            "descriptor": {"version": "1.58.0"},
            "distro": {
                "id": "debian",
                "versionID": "12",
                "versionCodename": "bookworm",
            },
            "source": {"metadata": dict(image)},
            "artifacts": [
                item("reader", "/opt/reader/a.dist-info/METADATA"),
                item(
                    "linux",
                    "/opt/runtime/lib/python3.12/site-packages/b.dist-info/METADATA",
                ),
                {"name": "base", "version": "2", "type": "deb"},
            ],
        }
        self.assertEqual(len(ri.packages(scan, image, locks)["packages"]), 3)
        for idx in range(3):
            copy = scan["artifacts"].copy()
            copy.pop(idx)
            with self.assertRaises(ValueError):
                ri.packages(dict(scan, artifacts=copy), image, locks)
        with self.assertRaises(ValueError):
            ri.packages(scan, dict(image, imageID="x"), locks)


if __name__ == "__main__":
    unittest.main(verbosity=2)
