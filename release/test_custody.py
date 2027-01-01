"""Temporary mounts and disposable authorities. No connection to a live cluster."""

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

import custody as c
import pitr
import recovery
import witness as w
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

HERE = Path(__file__).resolve().parent


class Custody(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        parent = Path(tmp.name)
        self.root, self.store, self.folder = [
            parent / x for x in ("witness", "pin", "authority")
        ]
        for path in (self.root, self.store, self.folder):
            path.mkdir()
        self.external = self.store / "pin"
        self.external.write_bytes(w.ZERO.encode())
        self.signer, self.auth = (Ed25519PrivateKey.generate() for _ in range(2))
        self.public = self.signer.public_key()
        self.key = bytes(range(32))
        self.source = "1234/fv"
        self.row = [str(uuid4()) for _ in range(3)] + ["1970-01-01T00:15:01+00:00"]
        self.report = {
            "incident": 1300,
            "through": 1350,
            "removed": [self.row],
            "writers_fenced": True,
            "complete": True,
        }
        self.backup = "20261228-123456F"
        self.info = [
            {
                "name": "fv",
                "status": {"code": 0},
                "db": [{"system-id": 1234, "version": 17, "id": 1}],
                "backup": [
                    {
                        "type": "full",
                        "database": {"id": 1},
                        "label": self.backup,
                        "error": False,
                        "timestamp": {"stop": 900},
                        "archive": {"stop": "00000001" + "0" * 16},
                    }
                ],
            }
        ]
        self.clock = patch("time.time", return_value=1000).start()
        self.addCleanup(patch.stopall)
        self.pin = self.publish()
        self.args = (self.root, self.pin, self.public, self.source, self.key, self.info)

    def create(self, previous):
        point = "fv_" + uuid4().hex
        journal = recovery.seal(
            self.root / point,
            self.key,
            b"fv-pitr-ledger-v1",
            json.dumps(
                {
                    "point": point,
                    "source": self.source,
                    "removed": [self.row],
                    "ledger": {},
                }
            ).encode(),
        )
        now = int(c.time.time())
        d = {
            "version": 1,
            "source": self.source,
            "point": point,
            "lsn": f"0/{now:X}",
            "wal": "00000001" + "0" * 15 + "4",
            "backup": self.backup,
            "base": 900,
            "at": now,
            "journal": journal,
            "previous": previous,
        }
        return w.issue(self.root, d, self.signer, self.public, previous, now)

    def publish(self, verify=lambda pin: None):
        return c.publish(
            self.root, self.store, self.public, self.source, self.create, verify
        )

    def grant(self, **changes):
        self.clock.return_value = 1400
        digest = c.attest(
            self.folder,
            self.auth,
            self.public,
            self.key,
            self.source,
            self.pin,
            self.report | changes,
        )
        self.clock.return_value = 2200
        return c.Incident(self.store, self.folder, self.auth.public_key(), digest)

    def probe(self):
        return c.probe(self.root, self.store, self.public, self.source)

    def test_age_boundary(self):
        self.clock.return_value = 1300
        self.assertEqual(self.probe(), 300)
        pitr.evidence(*self.args)
        for t in (999, 1301):
            self.clock.return_value = t
            with self.assertRaises(ValueError):
                self.probe()
            with self.assertRaises(ValueError):
                pitr.evidence(*self.args)

    def test_watch_exit_codes(self):
        keyfile = self.folder / "pub"
        keyfile.write_bytes(self.public.public_bytes_raw())
        argv = [
            "watch",
            "--root",
            str(self.root),
            "--custody",
            str(self.store),
            "--source",
            self.source,
            "--public",
            str(keyfile),
        ]
        with patch.object(sys, "argv", argv), patch("builtins.print"):
            self.clock.return_value = 1239
            c.main()
            for t in (1240, 1300):
                self.clock.return_value = t
                with self.assertRaises(SystemExit) as err:
                    c.main()
                self.assertEqual(err.exception.code, 2)

    def test_missing_external_pin(self):
        self.external.unlink()
        with self.assertRaises(ValueError):
            self.publish()
        self.assertFalse(self.external.exists())

    def test_lock_and_non_independent_storage(self):
        (self.store / "publishing").touch()
        with self.assertRaises(FileExistsError):
            self.publish()
        with self.assertRaises(ValueError):
            c.current(self.root, self.root)
        self.assertEqual(self.external.read_text(), self.pin)

    def test_crashed_update(self):
        self.clock.return_value = 1120
        with self.assertRaises(OSError):
            self.publish(lambda pin: (_ for _ in ()).throw(OSError()))
        self.assertEqual(self.external.read_text(), self.pin)
        with self.assertRaises(ValueError):
            self.probe()
        with self.assertRaises(ValueError):
            self.publish()

    def test_late_incident(self):
        grant = self.grant()
        self.assertEqual(pitr.evidence(*self.args, grant)[1]["removed"], [self.row])
        with self.assertRaises(ValueError):
            pitr.evidence(*self.args)
        for t in (1399, 1301 + c.LIMIT):
            self.clock.return_value = t
            with self.assertRaises(ValueError):
                pitr.evidence(*self.args, grant)

    def test_301_at_loss(self):
        with self.assertRaises(ValueError):
            pitr.evidence(*self.args, self.grant(incident=1301))

    def test_unfenced_or_uncovered(self):
        for changes in (
            {"through": 1299},
            {"complete": False},
            {"writers_fenced": False},
            {"incident": True},
            {"removed": [self.row, self.row]},
            {"through": 1401},
        ):
            with self.assertRaises(ValueError):
                self.grant(**changes)

    def test_missing_prior_deletion(self):
        with self.assertRaises(ValueError):
            pitr.evidence(*self.args, self.grant(removed=[]))

    def test_damage_and_witness_outage(self):
        grant = self.grant()
        for path in (
            self.root / "head",
            self.external,
            self.root / self.pin,
            self.folder / "history",
            self.folder / "incident",
        ):
            old = path.read_bytes()
            path.unlink()
            with self.assertRaises((ValueError, OSError)):
                pitr.evidence(*self.args, grant)
            path.write_bytes(old + b"x")
            with self.assertRaises((ValueError, OSError)):
                pitr.evidence(*self.args, grant)
            path.write_bytes(old)

    def test_different_authority(self):
        self.clock.return_value = 1400
        with self.assertRaises(ValueError):
            c.attest(
                self.folder,
                self.signer,
                self.public,
                self.key,
                self.source,
                self.pin,
                self.report,
            )
        grant = self.grant()
        grant.authority = Ed25519PrivateKey.generate().public_key()
        with self.assertRaises(InvalidSignature):
            pitr.evidence(*self.args, grant)

    def test_new_pin_invalidates_incident(self):
        grant = self.grant()
        self.assertNotEqual(self.pin, self.publish())
        with self.assertRaises(ValueError):
            pitr.evidence(*self.args, grant)

    def test_observer_checks_journal(self):
        record = w.read(self.root, self.pin, self.public, self.source, 1000)
        path = self.root / record["point"]
        self.assertEqual(
            hashlib.sha256(path.read_bytes()).hexdigest(), record["journal"]
        )
        path.write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            self.probe()

    def test_packaged_commands(self):
        for name, seconds in (("fv-checkpoint", 120), ("fv-receipt-watch", 30)):
            timer = (HERE / (name + ".timer")).read_text()
            self.assertIn(f"OnUnitActiveSec={seconds}s", timer)
            self.assertIn("Unit=" + name + ".service", timer)
            unit = (HERE / (name + ".service")).read_text()
            cmd = next(
                line for line in unit.splitlines() if line.startswith("ExecStart=")
            ).split()
            self.assertIn("AssertPathIsMountPoint=/srv/fv/custody", unit)
            if seconds == 30:
                self.assertNotIn("/secrets", unit)
                self.assertIn("PrivateNetwork=yes", unit)
            else:
                self.assertIn("--archive-info", cmd)
            result = subprocess.run(
                [sys.executable, "-B", str(HERE / Path(cmd[2]).name), *cmd[3:]],
                check=False,
                capture_output=True,
                timeout=15,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertNotIn(b"Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
