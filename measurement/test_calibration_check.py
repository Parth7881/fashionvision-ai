import unittest

import numpy as np

from measurement.calibration_check import SITES, assess, budget, photo_check
from measurement.station_audit import PLAN, fixture


def wall(count=31, gap=9):
    a = np.full((2200, 1400, 3), 230, np.uint8)
    for i in range(6):
        y = 300 + i * 305
        a[y : y + 9, 200:208] = (35, 35, 175)
    for i in range(count):
        x = 480 + i * gap
        a[850:862, x : x + 2] = 10
    return a


def geometry():
    return {
        "reference": [2040, 2],
        "centres": {k: [1900, 3] for k in SITES},
        "residual_ppm": 1000,
        "max_span_mm": 1200,
    }


class Calibration(unittest.TestCase):
    def test_independent_width(self):
        for gap in (9, 10, 11):
            r = photo_check(wall(gap=gap))
            self.assertAlmostEqual(r["predicted_mm"], 30 * gap * 1524 / 1525)
            self.assertFalse(r["sizing_enabled"])

    def test_ambiguous_missing_broken(self):
        two = wall()
        two[950:962] = two[850:862]
        broken = wall()
        broken[850:862, 570:572] = 230
        for image in (wall(0), wall(30), wall(32), two, broken):
            self.assertNotIn("predicted_mm", photo_check(image))

    def test_interval(self):
        g = geometry()
        g["centres"]["side_waist"] = [1905, 3]
        r = budget(g)
        self.assertEqual((r["centre_mm"], r["centre_bound_mm"]), (1902, 6))
        self.assertTrue(r["within_budget"])
        for d in (1897, 1908):
            for ref in (2038, 2042):
                for m in (0.999, 1.001):
                    self.assertLessEqual(
                        abs(d / ref * m / r["scale_ratio"] - 1) * 1200,
                        r["uncertainty_mm"] + 1e-9,
                    )

    def test_missing_and_gap(self):
        self.assertFalse(assess({})["numeric_checks_only"])
        g = geometry()
        g["centres"]["side_chest"] = [1800, 3]
        self.assertFalse(budget(g)["within_budget"])
        for bad in (None, [50, 1], [1990, 0], [1990, True]):
            g["centres"]["side_chest"] = bad
            with self.assertRaises(ValueError):
                budget(g)

    def test_mm_limit(self):
        g = geometry()
        g["max_span_mm"] = 4000
        r = budget(g)
        self.assertLess(r["uncertainty_percent"], 1)
        self.assertFalse(r["within_budget"])

    def test_complete_then_conflicting(self):
        b = fixture()
        b["survey"] = {
            "independent": True,
            "fixed_optics": True,
            "distances_mm": {k: [1900 + 50 * int(k[-1])] * 2 + [2] for k in PLAN},
        }
        b["widths_mm"] = {k: [200, 200, 2] for k in PLAN}
        r = assess({"batch": b, "geometry": geometry()})
        self.assertTrue(r["numeric_checks_only"], r)
        self.assertFalse(r["verified_station"])
        self.assertFalse(r["sizing_enabled"])
        outside = geometry()
        outside["reference"] = [2100, 2]
        self.assertIn(
            "reference_outside_tested_range",
            assess({"batch": b, "geometry": outside})["issues"],
        )
        b["widths_mm"]["long-3"] = [250, 250, 2]
        self.assertFalse(
            assess({"batch": b, "geometry": geometry()})["numeric_checks_only"]
        )
