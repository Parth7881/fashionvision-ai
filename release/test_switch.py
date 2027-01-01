"""Controller failure cases and an isolated HTTPS drill with two distinct Linux images."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import approval
import test_approval
import traffic
from test_native import BASE, write


class Guard(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.previous = {
            "image": "a" * 64,
            "generation": 1,
            "environment": "store",
            "compatibility": "e" * 64,
            "native": "f" * 64,
        }
        self.target = dict(
            self.previous,
            image="b" * 64,
            generation=2,
            priorImage=self.previous["image"],
        )
        self.old = traffic.Route("blue", self.previous)
        self.new = traffic.Route("green", self.target)
        self.origin = "https://gateway:8443"
        self.render = lambda r: traffic.config(self.origin, "guest", r)
        self.file = self.root / "active.conf"
        self.file.write_bytes(self.render(self.old))

    def test_failure_before_reload(self):
        with self.assertRaises(ValueError):
            traffic.switch(
                self.root,
                self.render,
                self.old,
                self.new,
                lambda *_: (_ for _ in ()).throw(ValueError()),
                None,
            )
        self.assertEqual(self.file.read_bytes(), self.render(self.old))

    def test_fail_closed_on_lock_or_drift(self):
        (self.root / "switch.lock").touch()
        with self.assertRaises(FileExistsError):
            traffic.switch(self.root, self.render, self.old, self.new, None, None)
        (self.root / "switch.lock").unlink()
        self.file.write_bytes(b"other")
        with self.assertRaises(ValueError):
            traffic.switch(self.root, self.render, self.old, self.new, None, None)

    def test_slot(self):
        with self.assertRaises(ValueError):
            traffic.Route("blue;extra", self.previous)

    def test_bad_generation(self):
        with self.assertRaises(ValueError):
            traffic.switch(
                self.root,
                self.render,
                self.old,
                traffic.Route("green", dict(self.target, generation=3)),
                None,
                None,
            )

    def test_abort_after_reload(self):
        driver = Mock()
        driver.probe.side_effect = [None, ValueError("unhealthy"), None]
        with self.assertRaises(ValueError):
            traffic.switch(
                self.root, self.render, self.old, self.new, lambda *_: None, driver
            )
        self.assertEqual(self.file.read_bytes(), self.render(self.old))
        self.assertEqual(driver.reload.call_count, 2)

    def test_ambiguous_abort_blocks_next_change(self):
        driver = Mock()
        driver.reload.side_effect = RuntimeError("lost control")
        with self.assertRaises(RuntimeError):
            traffic.switch(
                self.root, self.render, self.old, self.new, lambda *_: None, driver
            )
        self.assertTrue((self.root / "switch.lock").exists())

    def profile_driver(self, gate):
        gate.args.monitor, gate.args.router = "c" * 64, "d" * 64
        driver = Mock()
        for name, body in traffic.notifications.files(gate.p["environment"]).items():
            (self.root / name).write_bytes(body)
        lookup = {
            "prometheus.yml": self.root / "monitor.yml",
            "fv.yml": self.root / "router.yml",
            "alerts.yml": Path(traffic.__file__).with_name("alerts.yml"),
        }
        driver.docker.side_effect = lambda *cmd: (
            lookup[Path(cmd[-1]).name].read_bytes().decode().strip()
        )
        return driver

    def test_signed_transition_and_replay(self):
        gate = test_approval.Gate()
        gate.setUp()
        self.addCleanup(gate.doCleanups)
        state = approval.transition(gate.p, approval.INITIAL, BASE)
        self.file.write_bytes(self.render(traffic.Route("blue", state)))
        gate.p.update(
            operation="backend", image="d" * 64, previous=write(gate.args.state, state)
        )
        gate.args.pin = write(gate.args.policy, gate.p)
        gate.signed()
        driver = self.profile_driver(gate)
        with patch.object(approval, "inspect"):
            args = (gate.args, self.root, self.origin, "guest", "blue", driver)
            new = traffic.apply(*args)
            self.assertEqual(new["generation"], 2)
            self.assertEqual(new["image"], gate.p["image"])
            self.assertEqual(
                self.file.read_bytes(), self.render(traffic.Route("green", new))
            )
            with self.assertRaises(ValueError):
                traffic.apply(*args)
        self.assertEqual(driver.reload.call_count, 1)

    def test_changed_quality_after_drain_restores_route(self):
        gate = test_approval.Gate()
        gate.setUp()
        self.addCleanup(gate.doCleanups)
        state = approval.transition(gate.p, approval.INITIAL, BASE)
        previous = self.render(traffic.Route("blue", state))
        self.file.write_bytes(previous)
        gate.p.update(
            operation="backend", image="d" * 64, previous=write(gate.args.state, state)
        )
        gate.args.pin = write(gate.args.policy, gate.p)
        gate.signed()
        driver = self.profile_driver(gate)

        def change(*_):
            (gate.args.evidence / approval.DOC).write_bytes(b"{}")

        driver.drain.side_effect = change
        with (
            patch.object(approval, "inspect"),
            self.assertRaisesRegex(ValueError, "test evidence"),
        ):
            traffic.apply(gate.args, self.root, self.origin, "guest", "blue", driver)
        self.assertEqual(driver.reload.call_count, 2)
        self.assertEqual(self.file.read_bytes(), previous)
        self.assertEqual(approval.cat.read(gate.args.state), state)

    def test_modified_approval_cannot_route(self):
        gate = test_approval.Gate()
        gate.setUp()
        self.addCleanup(gate.doCleanups)
        state = approval.transition(gate.p, approval.INITIAL, BASE)
        self.file.write_bytes(self.render(traffic.Route("blue", state)))
        gate.p.update(
            operation="backend", image="e" * 64, previous=write(gate.args.state, state)
        )
        gate.args.pin = write(gate.args.policy, gate.p)
        gate.signed()
        (gate.args.evidence / (approval.REVIEW + ".sig")).write_bytes(bytes(64))
        driver = self.profile_driver(gate)
        with self.assertRaises(ValueError):
            traffic.apply(gate.args, self.root, self.origin, "guest", "blue", driver)
        driver.reload.assert_not_called()


if __name__ == "__main__":
    unittest.main()
