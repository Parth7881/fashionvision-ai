"""Independent receipt, parent and target failure cases. Disposable keys only."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import witness as w
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


class TestReceipt(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.key = Ed25519PrivateKey.generate()
        self.pub = self.key.public_key()
        self.receipt = {
            "version": 1,
            "source": "12345/store",
            "point": "fv_" + "a" * 32,
            "lsn": "0/4000028",
            "wal": "000000010000000000000004",
            "backup": "20261228-123456F",
            "base": 999,
            "at": 1000,
            "journal": "a" * 64,
            "previous": "0" * 64,
        }
        self.pin = w.issue(
            self.directory, self.receipt, self.key, self.pub, "0" * 64, 1001
        )

    def read(self, **opts):
        kw = {
            "root": self.directory,
            "pin": self.pin,
            "public": self.pub,
            "source": "12345/store",
            "now": 1100,
        }
        return w.read(**(kw | opts))

    def test_signature(self):
        self.assertEqual(self.read(), self.receipt)
        with self.assertRaises(ValueError):
            self.read(public=Ed25519PrivateKey.generate().public_key())

    def test_source(self):
        with self.assertRaises(ValueError):
            self.read(source="12346/store")

    def test_expiry(self):
        for now in (999, 1301):
            with self.assertRaises(ValueError):
                self.read(now=now)

    def test_replay(self):
        updated = dict(
            self.receipt,
            at=1005,
            lsn="0/5000028",
            point="fv_" + "b" * 32,
            previous=self.pin,
        )
        second = w.issue(self.directory, updated, self.key, self.pub, self.pin, 1006)
        self.assertEqual(self.read(pin=second), updated)
        with self.assertRaises(ValueError):
            self.read()
        with self.assertRaises(ValueError):
            w.issue(self.directory, self.receipt, self.key, self.pub, "0" * 64, 1100)

    def test_history(self):
        for changes in (
            {"lsn": "0/3000028"},
            {"wal": "000000020000000000000005"},
            {"source": "999/store"},
        ):
            with self.assertRaises(ValueError):
                w.issue(
                    self.directory,
                    dict(self.receipt, previous=self.pin, **changes),
                    self.key,
                    self.pub,
                    self.pin,
                    1100,
                )

    def test_tamper(self):
        (self.directory / self.pin).write_bytes(b"broken")
        with self.assertRaises(ValueError):
            self.read()


if __name__ == "__main__":
    unittest.main()
