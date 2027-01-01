import unittest

import numpy as np

from measurement.rod_edges import audit_strip
from measurement.station import Retry


def scene():
    gray = np.full((450, 24), 200, np.uint8)
    gray[50:400, 6:18] = 25
    gray[50:82, 6:18] = 120
    gray[400:] = 140
    return gray


class RodEdgeTest(unittest.TestCase):
    def test_silver_tip_missed_by_dark_threshold(self):
        gray = scene()
        self.assertEqual(np.flatnonzero(gray.min(axis=1) < 75)[0], 82)
        self.assertEqual(audit_strip(gray, 50, 400), (50, 400))
        with self.assertRaisesRegex(Retry, "tip_disagreement"):
            audit_strip(gray, 82, 400)

    def test_one_pixel_noise_and_exposure_change(self):
        gray = scene()
        gray[:, 0] = 0
        gray[:, -1] = 255
        self.assertEqual(audit_strip(gray, 51, 399), (50, 400))
        self.assertEqual(audit_strip(scene() + 20, 50, 400), (50, 400))

    def test_ambiguous_or_incomplete(self):
        for start, end, value in [
            (0, 55, 30),
            (399, 450, 30),
            (150, 155, 200),
            (10, 26, 30),
            (50, 82, 150),
            (400, 418, 95),
        ]:
            with self.subTest(start=start), self.assertRaises(Retry):
                gray = scene()
                gray[start:end, 6:18] = value
                audit_strip(gray, 50, 400)

    def test_invalid_inputs(self):
        for gray in (
            None,
            scene().astype(float),
            scene()[:, :5],
            scene()[:, :, None],
            np.zeros_like(scene()),
        ):
            with self.assertRaises(Retry):
                audit_strip(gray, 50, 400)
        for pair in [(True, 400), (50, 451), (-1, 400), (400, 50), (None, 400)]:
            with self.assertRaises(Retry):
                audit_strip(scene(), *pair)
