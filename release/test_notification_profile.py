"""Isolation, file provenance and incorrect deployment cases."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock

import notification_profile as notifications
import traffic


class Profile(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.files = notifications.files("production")
        for name, data in self.files.items():
            (self.root / name).write_bytes(data)

    def test_no_implicit_environment(self):
        for name in ("", "prod", "Production", "store-prod-test", None, "staging\n"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                notifications.files(name)
        self.assertEqual(self.files, notifications.files("store-prod"))

    def test_bound_profile(self):
        notifications.verify(self.root, "production")
        p = self.files["router.yml"]
        self.assertIn(b'environment="production"', p)
        self.assertIn(b"environment: production", p)
        self.assertIn(b"https://fv-ops-production:9443/v1/alerts", p)
        self.assertIn(
            b"external_labels: {environment: production}", self.files["monitor.yml"]
        )
        for name in self.files:
            with self.subTest(name=name):
                (self.root / name).write_bytes(notifications.files("staging")[name])
                with self.assertRaises(ValueError):
                    notifications.verify(self.root, "production")
                (self.root / name).write_bytes(self.files[name])

    def test_identical_staging(self):
        expected = notifications.files("staging", routed=False)
        for name, template in [
            ("router.yml", "alertmanager.yml"),
            ("monitor.yml", "prometheus.yml"),
        ]:
            self.assertEqual(
                expected[name], (notifications.ROOT / template).read_text().encode()
            )

    def test_runtime_required(self):
        driver = Mock()
        args = SimpleNamespace(monitor=None, router=None)
        with self.assertRaises(ValueError):
            traffic.verify_alerts(self.root, args, driver, "production")
        args.monitor = args.router = "a" * 64
        with self.assertRaises(ValueError):
            traffic.verify_alerts(self.root, args, driver, "production")
        driver.docker.assert_not_called()
        args.router = "b" * 64
        driver.docker.return_value = (
            notifications.files("staging")["monitor.yml"].decode().strip()
        )
        with self.assertRaises(ValueError):
            traffic.verify_alerts(self.root, args, driver, "production")


if __name__ == "__main__":
    unittest.main()
