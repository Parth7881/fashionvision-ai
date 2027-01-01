from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase
from unittest.mock import patch

from adapter import Lab
from colour import delta_e, lab
from fixtures import evaluate, fixture


class Colour(TestCase):
    def test_sharma_reference(self):
        for a, b, c in [
            ((50, 2.6772, -79.7751), (50, 0, -82.7485), 2.0425),
            ((50, 0, 0), (50, -1, 2), 2.3669),
            ((50, 2.49, -0.001), (50, -2.49, 0.001), 7.1792),
            ((50, 2.49, -0.001), (50, -2.49, 0.0011), 7.2195),
            ((50, -0.001, 2.49), (50, 0.001, -2.49), 4.8045),
            ((50, 2.5, 0), (73, 25, -18), 27.1492),
        ]:
            with self.subTest(a=a, b=b):
                self.assertAlmostEqual(delta_e(a, b), c, 4)
                self.assertAlmostEqual(delta_e(b, a), c, 4)

    def test_endpoints(self):
        self.assertEqual(lab((0, 0, 0)), (0, 0, 0))
        self.assertAlmostEqual(lab((255, 255, 255))[0], 100, 4)
        self.assertAlmostEqual(lab((255, 0, 0))[0], 53.2408, 3)

    def test_dimensions_and_mode(self):
        x = fixture("teal-v1")
        for y in (x.resize((20, 20)), x.convert("RGBA")):
            self.assertEqual(evaluate("teal-v1", y), ("invalid_frame", None))


class Preview(TestCase):
    def setUp(self):
        td = TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.path = Path(td.name) / "trial.db"
        self.now = 0
        self.lab = self.new()
        self.addCleanup(lambda: self.lab.close())

    def new(self):
        return Lab(self.path, lambda: self.now)

    def begin(self):
        e = self.lab.allow()
        self.lab.display(e, True)
        t = self.lab.request(e, 1)
        self.assertTrue(self.lab.dispatch(t))
        return t

    def test_no_consent(self):
        self.assertIsNone(self.lab.request(0, 1))
        self.assertEqual(
            self.lab.db.execute("SELECT count(*) FROM jobs").fetchone()[0], 0
        )

    def test_extra_only_on_tap(self):
        e = self.lab.allow()
        self.assertIsNone(self.lab.request(e, 2, "tap"))
        self.lab.display(e, True)
        for r in [True, 3, 0, -1]:
            self.assertIsNone(self.lab.request(e, r, "tap"))
        for mode in ("prefetch", "auto", "swipe"):
            self.assertIsNone(self.lab.request(e, 2, mode))
        t = self.lab.request(e, 2, "tap")
        self.assertEqual(t, self.lab.request(e, 2, "tap"))
        self.assertTrue(self.lab.dispatch(t))
        self.lab.reconcile(t)
        self.assertEqual(self.lab.read(t)[1].getpixel((78, 135)), (178, 72, 47))

    def test_processing_is_not_display(self):
        e = self.lab.allow()
        t = self.lab.request(e, 1)
        self.lab.dispatch(t)
        self.assertEqual(self.lab.reconcile(t), ("ready", "accepted", 0))
        self.assertEqual(self.lab.read(t), ("hidden", None))
        self.lab.display(e, True)
        self.assertEqual(self.lab.read(t)[0], "ready")
        self.lab.display(e, False)
        self.assertEqual(self.lab.read(t), ("hidden", None))

    def test_unknown_restart(self):
        t = self.begin()
        self.lab.close()
        self.lab = self.new()
        self.assertFalse(self.lab.dispatch(t))
        self.assertEqual(self.lab.read(t), ("unknown", None))
        self.assertEqual(self.lab.reconcile(t)[0], "ready")
        self.assertIsNone(self.lab.reconcile(t))
        self.assertFalse(self.lab.dispatch(t))

    def test_atomic_dispatch(self):
        t = self.lab.request(self.lab.allow(), 1)
        gate = Barrier(2, timeout=5)

        def claim(_):
            worker = self.new()
            try:
                gate.wait()
                return worker.dispatch(t)
            finally:
                worker.close()

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(claim, [1, 2])), [False, True])

    def test_wrong_asset_or_revision(self):
        t = self.begin()
        for stale in [
            replace(t, epoch=t.epoch + 1),
            replace(t, rank=2),
            replace(t, serial="unknown"),
            replace(t, garment="rust-v1"),
        ]:
            self.assertIsNone(self.lab.reconcile(stale))
            self.assertEqual(self.lab.read(stale), ("hidden", None))

    def test_revoke_in_flight(self):
        t = self.begin()

        def revoked(garment, fault):
            self.lab.revoke()
            return fixture(garment)

        with patch("adapter.fixture", revoked):
            self.assertIsNone(self.lab.reconcile(t))
        self.assertEqual(self.lab.read(t), ("hidden", None))

    def test_revoke_after_completion(self):
        t = self.begin()
        self.lab.reconcile(t)
        self.lab.revoke()
        e = self.lab.allow()
        self.lab.display(e, True)
        self.assertIsNone(self.lab.request(t.epoch, 1))
        self.assertEqual(self.lab.read(t), ("hidden", None))
        self.assertNotEqual(t, self.lab.request(e, 1))

    def test_timeout_no_second_dispatch(self):
        t = self.begin()
        self.now = 30
        self.assertIsNone(self.lab.reconcile(t))
        self.assertFalse(self.lab.dispatch(self.lab.request(t.epoch, 1)))
        self.assertEqual(self.lab.read(t), ("fallback", None))

    def test_expiry_no_extension(self):
        t = self.begin()
        self.lab.reconcile(t)
        self.now = 119
        self.lab.allow()
        self.assertEqual(self.lab.read(t)[0], "ready")
        self.now = 120
        self.assertEqual(self.lab.read(t), ("hidden", None))

    def test_wrong_colour(self):
        t = self.begin()
        state, reason, error = self.lab.reconcile(t, "colour")
        self.assertEqual((state, reason), ("fallback", "swatch_change"))
        self.assertGreater(error, 10)
        self.assertEqual(self.lab.read(t), ("fallback", None))

    def test_missing_print(self):
        t = self.begin()
        self.assertEqual(
            self.lab.reconcile(t, "print"), ("fallback", "structure_change", 0)
        )

    def test_wrong_background(self):
        t = self.begin()
        self.assertEqual(self.lab.reconcile(t, "background")[0], "fallback")

    def test_output_substitution(self):
        t = self.begin()
        self.lab.reconcile(t)
        with patch("adapter.fixture", return_value=fixture("rust-v1")):
            self.assertEqual(self.lab.read(t), ("fallback", None))

    def test_identical_parameters_do_not_grant_another_visit(self):
        t = self.begin()
        other = Lab(":memory:", lambda: self.now)
        self.addCleanup(other.close)
        e = other.allow()
        other.display(e, True)
        current = other.request(e, 1)
        self.assertFalse(other.dispatch(t))
        self.assertTrue(other.dispatch(current))
        self.assertIsNone(other.reconcile(t))
        other.reconcile(current)
        self.assertEqual(other.read(t), ("hidden", None))

    def test_revoke_before_submission(self):
        t = self.lab.request(self.lab.allow(), 1)
        self.lab.revoke()
        self.assertFalse(self.lab.dispatch(t))

    def test_full_visit_does_not_admit_extra_job(self):
        t = self.begin()
        self.assertEqual(self.lab.request(t.epoch, 1), t)
        self.assertIsNone(self.lab.request(t.epoch, 2, "tap"))
        self.assertEqual(
            self.lab.db.execute("SELECT count(*) FROM jobs").fetchone()[0], 1
        )
        self.lab.reconcile(t)
        self.assertTrue(self.lab.dispatch(self.lab.request(t.epoch, 2, "tap")))

    def test_changed_mannequin_with_identical_garment(self):
        t = self.begin()
        changed = fixture(t.garment)
        changed.paste("#010101", (100, 25, 140, 50))
        with patch("adapter.fixture", return_value=changed):
            self.assertEqual(self.lab.reconcile(t), ("fallback", "structure_change", 0))
        self.assertEqual(self.lab.read(t), ("fallback", None))
