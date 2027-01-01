"""The same inputs must produce the same bytes, with no workspace files."""

import hashlib
import json
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

from package_try_on import BASE, inventory, pack

sys.path.insert(0, str(BASE.parent / "mobile/tool"))
from release_try_on import defines

WHEELS = BASE.parent / "tmp/p7-wheelhouse"


class Packaging(unittest.TestCase):
    def test_bad_mobile_config(self):
        api = "https://api.invalid"
        staff = "https://login.invalid"
        key = "sb_publishable_DummyValue"
        with self.assertRaises(ValueError):
            defines(api, staff, key)
        for entry in [
            (api, api, key),
            ("http://api.invalid", staff, key),
            (api, staff, "server_token"),
        ]:
            with self.assertRaises(ValueError):
                defines(*entry, rehearsal=True)

    def test_missing_and_changed_wheel(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with self.assertRaises(ValueError):
                inventory(root)
            (root / "fastapi-0.162.5-py3-none-any.whl").write_bytes(b"unexpected")
            with self.assertRaises(ValueError):
                inventory(root)

    def test_inventory_matches_top_level(self):
        packages = (BASE / "requirements-linux.lock").read_text().splitlines()
        for name in ("requirements.txt", "requirements-preview.txt"):
            for line in (BASE / name).read_text().splitlines():
                if "==" in line:
                    dep, ver = line.split("==")
                    prefix = dep.split("[")[0].lower() + "==" + ver + " --hash=sha256:"
                    self.assertEqual(sum(p.startswith(prefix) for p in packages), 1)

    def test_repeat_and_verify_contents(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            first = root / "one.tar"
            second = root / "two.tar"
            report = pack(WHEELS, first)
            self.assertEqual(pack(WHEELS, second), report)
            with self.assertRaises(FileExistsError):
                pack(WHEELS, first)
            with tarfile.open(first) as tar:
                manifest = json.load(tar.extractfile("manifest.json"))
                self.assertEqual(len(tar.getnames()), len(manifest) + 1)
                for name, expected in manifest.items():
                    self.assertTrue(
                        name in ("Dockerfile", "requirements-linux.lock")
                        or name.startswith(("wheels/", "fashion_api/"))
                    )
                    self.assertFalse(
                        name.endswith(
                            (".jpg", ".env", ".txt", ".pem", ".mp4", "try_desk.py")
                        )
                    )
                    self.assertNotIn("..", name)
                    self.assertEqual(
                        hashlib.sha256(tar.extractfile(name).read()).hexdigest(),
                        expected,
                    )
                for name in (
                    "try_on.js",
                    "try_on.html",
                    "try_on.py",
                    "try_release.py",
                    "main.py",
                    "sync.py",
                    "guest.py",
                    "customer.py",
                    "guest.html",
                    "guest.css",
                    "guest.js",
                    "expiry.py",
                ):
                    self.assertIn("fashion_api/" + name, manifest)


if __name__ == "__main__":
    unittest.main(verbosity=2)
