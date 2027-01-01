"""Counterexamples against a disposable two-slot local controller."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main

import catalogue as cat


class Release(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.policy = cat.compatibility()
        self.ids = {}
        for name in ("blue", "green"):
            folder = self.root / name
            folder.mkdir()
            (folder / "application").write_bytes(name.encode())
            self.ids[name] = cat.seal(folder, self.policy, {})

    def switch(self, name, previous=None):
        return cat.transition(self.root, name, self.ids[name], previous, self.policy)

    def test_rollback_and_stale_writer(self):
        a = self.switch("blue")
        b = self.switch("green", a)
        restored = self.switch("blue", b)
        self.assertEqual(restored["generation"], 3)
        with self.assertRaises(ValueError):
            self.switch("green", a)
        self.assertEqual(cat.read(self.root / "active.json"), restored)

    def test_damaged_rollback_refused(self):
        b = self.switch("green")
        (self.root / "blue/application").write_bytes(b"fake")
        with self.assertRaises(ValueError):
            self.switch("blue", b)
        self.assertEqual(cat.read(self.root / "active.json"), b)

    def test_unexpected_extra(self):
        (self.root / "blue" / ".env").write_bytes(b"unexpected")
        with self.assertRaises(ValueError):
            self.switch("blue")

    def test_different_schema_and_substitution(self):
        with self.assertRaises(ValueError):
            cat.verify(
                self.root / "green",
                self.ids["green"],
                dict(self.policy, schema="changed"),
            )
        with self.assertRaises(ValueError):
            cat.verify(self.root / "green", self.ids["blue"], self.policy)

    def test_exclusive_and_no_traversal(self):
        with self.assertRaises(ValueError):
            cat.transition(self.root, "../blue", "", None, self.policy)
        (self.root / "switch.lock").touch()
        with self.assertRaises(FileExistsError):
            self.switch("blue")
        self.assertFalse((self.root / "active.json").exists())

    def test_inventory(self):
        items = cat.inventory()["components"]
        self.assertEqual(
            {x["properties"][0]["value"] for x in items},
            {"linux", "reader", "npm", "cargo", "pub", "flutter-sdk"},
        )


if __name__ == "__main__":
    main(verbosity=2)
