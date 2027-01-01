import unittest

import numpy as np

from measurement.clearance_study import conditional_axes
from measurement.station import Retry


def visible(w, d, centre):
    # Independent sampled projection of the outline, not the inverse formula.
    angle = np.linspace(0, 2 * np.pi, 50000)
    return float(np.ptp(204 * w / 2 * np.cos(angle) / (centre + d / 2 * np.sin(angle))))


class Clearance(unittest.TestCase):
    def test_projection(self):
        for w, d in [(38, 26), (42, 29), (34, 22)]:
            for f, s in [(5, 5), (11, 5), (5, 15)]:
                a = visible(w, d, 204 - f - d / 2)
                b = visible(d, w, 204 - s - w / 2)
                np.testing.assert_allclose(
                    conditional_axes(a, b, 204, f, s), (w, d), atol=1e-5
                )

    def test_same_pixels_different_truth(self):
        a, b = visible(38, 26, 186), visible(26, 38, 180)
        w, d = conditional_axes(a, b, 204, 10, 10)
        self.assertGreater(38 - w, 0.8)
        self.assertAlmostEqual(visible(w, d, 194 - d / 2), a, places=5)
        self.assertAlmostEqual(visible(d, w, 194 - w / 2), b, places=5)

    def test_missing(self):
        for gap in (None, True, -1, float("nan"), 40):
            with self.assertRaises(Retry):
                conditional_axes(40, 30, 204, gap, 5)
