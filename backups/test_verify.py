"""No network or private records required."""

import hashlib
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import verify


class ArchiveCheck(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root / "manifest.json"
        self.volume = self.root / "01-history-001.zip.gpg"
        self.volume.write_bytes(b"abc")
        self.row = {
            "asset": self.volume.name,
            "files": 1,
            "stored_bytes": 3,
            "source_bytes": 1,
            "sha256": hashlib.sha256(b"abc").hexdigest(),
        }
        self.data = {
            "tag": "fixture",
            "release_id": 1,
            "assets": [self.row],
            "files": 1,
            "stored_bytes": 3,
            "source_bytes": 1,
            "volumes": 1,
        }
        self.path.write_text(json.dumps(self.data))

    def run_check(self, *args):
        with (
            patch.object(sys, "argv", ["verify", str(self.path), *args]),
            patch("builtins.print"),
        ):
            verify.main()

    def test_missing_or_changed(self):
        args = ["--directory", str(self.root)]
        self.run_check(*args)
        self.volume.write_bytes(b"xyz")
        with self.assertRaises(SystemExit):
            self.run_check(*args)
        self.volume.unlink()
        with self.assertRaises(SystemExit):
            self.run_check(*args)

    def test_duplicate_or_unsafe(self):
        for items in ([self.row, self.row], [self.row | {"asset": "../a"}]):
            self.path.write_text(json.dumps(self.data | {"assets": items}))
            with self.assertRaises(ValueError):
                verify.index(self.path)

    def test_group_must_exist(self):
        with self.assertRaises(SystemExit), patch("sys.stderr"):
            self.run_check("--directory", str(self.root), "--group", "xx")

    def test_metadata_checks(self):
        good = {
            "name": self.volume.name,
            "state": "uploaded",
            "size": 3,
            "digest": "sha256:" + self.row["sha256"],
        }
        repo = {"private": True, "id": 1520232814}
        release = {"tag_name": "fixture", "draft": True}
        pending = good | {"state": "starter", "name": "08-build-001.zip.gpg"}
        with patch.object(verify, "api", side_effect=[repo, release, [good, pending]]):
            self.run_check("--github", "--group", "01")
        with (
            patch.object(verify, "api", side_effect=[repo, release, [good, pending]]),
            self.assertRaises(ValueError),
        ):
            self.run_check("--github")
        with (
            patch.object(
                verify,
                "api",
                side_effect=[repo, release, [good | {"state": "starter"}]],
            ),
            self.assertRaises(ValueError),
        ):
            self.run_check("--github", "--group", "01")
        for batch in ([good], [], [good | {"digest": None}], [good | {"size": 100}]):
            with patch.object(verify, "api", side_effect=[repo, release, batch]):
                if batch == [good]:
                    self.run_check("--github")
                else:
                    with self.assertRaises(SystemExit):
                        self.run_check("--github")
        with (
            patch.object(verify, "api", return_value=repo | {"private": False}),
            self.assertRaises(ValueError),
        ):
            self.run_check("--github")


if __name__ == "__main__":
    unittest.main()
