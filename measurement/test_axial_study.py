import unittest

import numpy as np

from measurement.axial_study import Sample, solve
from measurement.station import Retry


def sweep(w, d, offset, sway=0):
    angle = np.linspace(0, 2 * np.pi, 60000)
    return [
        Sample(
            1600 / z,
            float(
                np.ptp(
                    800
                    * w
                    * np.cos(angle)
                    / (z - offset + d / 2 * np.sin(angle) - sway * (z - 204) / 100)
                )
            ),
        )
        for z in (204, 224, 244, 264, 284, 304)
    ]


def check(a, b, m=0):
    return solve(
        a, b, focal=1600, span_error_px=0.1, wall_span_error_px=0.1, motion_bound_cm=m
    )


class AxialTest(unittest.TestCase):
    def test_gap_independent(self):
        for w, d, x, y in [
            (38, 26, 18, 24),
            (42, 22, 24, 24),
            (31, 19, 20, 21),
            (37.045, 25.347, 22.674, 28.523),
        ]:
            r = check(sweep(w, d, x), sweep(d, w, y))
            np.testing.assert_allclose(r["axes_cm"], (w, d), atol=1e-5)
            self.assertFalse(r["sizing_enabled"])

    def test_identical_first_view(self):
        a, b = (
            sweep(38, 26, 18),
            sweep(38 * 194 / 199, 26 * 194 / 199, 204 - 186 * 194 / 199),
        )
        self.assertAlmostEqual(a[0].span_px, b[0].span_px)
        self.assertGreater(abs(a[-1].span_px - b[-1].span_px), 1)

    def test_motion_budget(self):
        a, b = sweep(38, 26, 18, 2), sweep(26, 38, 24, -2)
        r = check(a, b, 2)
        self.assertFalse(r["conditional_budget"])
        for (lo, hi), truth in zip(r["bounds_cm"], [38, 26]):
            self.assertLessEqual(lo, truth)
            self.assertGreaterEqual(hi, truth)

    def test_refusals(self):
        a, b = sweep(38, 26, 18), sweep(26, 38, 24)
        for bad in (
            a[:2],
            a[::-1],
            a[:2] + [Sample(1600 / 244, 200)] + a[3:],
            [a[0]] * 6,
        ):
            with self.assertRaises(Retry):
                check(bad, b)
        with self.assertRaises(Retry):
            check(a, b, None)
