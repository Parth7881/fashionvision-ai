"""No credentials, account or network needed."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import handoff as h


class Handoff(unittest.TestCase):
    def test_destination(self):
        user = {"id": 123, "login": "Parth7881"}
        repo = {
            "id": 1520232814,
            "full_name": h.REPO,
            "visibility": "private",
            "private": True,
            "owner": {"id": 123},
            "permissions": {"push": True},
            "archived": False,
            "default_branch": "main",
        }
        h.check_owner(repo, user)
        for wrong in (
            {"id": 2},
            {"visibility": "public"},
            {"owner": {"id": 321}},
            {"permissions": {"push": False}},
            {"archived": True},
            {"private": False},
        ):
            with self.assertRaises(ValueError):
                h.check_owner(repo | wrong, user)

    def test_paths(self):
        h.safe_paths(["PROJECT_MEMORY/PROGRESS.md", "mobile/lib/main.dart"])
        for path in [
            "tmp/test",
            "a/.env.prod",
            "a/pRivate/chat.txt",
            "mobile/key.jks",
            ".github/workflows/change.yml",
        ]:
            with self.assertRaises(ValueError):
                h.safe_paths([path])

    def test_destination_url(self):
        with (
            patch.object(
                h,
                "git",
                side_effect=["a" * 40, "refs/heads/main", "https://wrong.invalid"],
            ),
            self.assertRaises(ValueError),
        ):
            h.preflight("a" * 40, h.BASE)

    def test_dirty(self):
        with (
            patch.object(
                h,
                "git",
                side_effect=["a" * 40, "refs/heads/main", h.URL, h.URL, " M extra"],
            ),
            self.assertRaises(ValueError),
        ):
            h.preflight("a" * 40, h.BASE)

    def test_ciphertext(self):
        data = b"ABC"
        meta = {"state": "uploaded", "size": 3, "digest": "sha256:" + h.sha(data)}
        h.verify_asset(meta, data)
        for wrong in ({"state": "starter"}, {"size": 2}, {"digest": None}):
            with self.assertRaises(ValueError):
                h.verify_asset(meta | wrong, data)
        with self.assertRaises(ValueError):
            h.verify_asset(meta, b"ABD")

    def test_idempotence(self):
        uploaded = {}
        calls = []

        def run(*args):
            if args[1] == "api":
                if "/assets?" in args[-1]:
                    return json.dumps(
                        [
                            [
                                {
                                    "name": name,
                                    "state": "uploaded",
                                    "size": len(b),
                                    "digest": "sha256:" + h.sha(b),
                                }
                                for name, b in uploaded.items()
                            ]
                        ]
                    ).encode()
                return json.dumps([[{"tag_name": tag}]]).encode()
            if args[2] == "upload":
                p = Path(args[-1])
                uploaded[p.name] = p.read_bytes()
                calls.append(p.name)
                return b""
            self.assertEqual(args[2], "download")
            return uploaded[args[args.index("--pattern") + 1]]

        tag = "fv-history-" + h.datetime.now(h.timezone.utc).strftime("%Y-%m")
        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(h, "PRIVATE", Path(d)),
            patch.object(h, "run", side_effect=run),
            patch.object(
                h,
                "api",
                return_value={
                    "id": 1,
                    "tag_name": tag,
                    "prerelease": True,
                    "draft": False,
                },
            ),
            patch.object(
                h, "histories", return_value=[("chat.txt", b"fixture")]
            ) as history,
            patch.object(h, "encrypted", return_value=b"sealed"),
            patch.object(h, "confirm") as check,
            patch("builtins.print"),
        ):
            h.sync_chat(h.BASE)
            h.sync_chat(h.BASE)
            self.assertEqual(len(calls), 1)
            history.return_value = [("chat.txt", b"changed")]
            h.sync_chat(h.BASE)
            self.assertEqual(len(calls), 2)
            self.assertEqual(check.call_count, 3)


if __name__ == "__main__":
    unittest.main()
