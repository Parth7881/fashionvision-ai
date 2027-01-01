"""Independent acceptance and counterexample checks on synthetic torso sections."""

import math
import os
import unittest

from measurement import torso, torso_bench
from measurement.__main__ import pose_engine
from measurement.station import Retry


class BenchTests(unittest.TestCase):
    def test_identical_views_do_not_determine_girth(self):
        cases = torso_bench.compare_shapes(300, 300, 300 * math.pi)
        self.assertEqual(cases["ellipse"]["proxy_error"], 0)
        self.assertGreater(cases["diamond"]["proxy_error"], 90)
        self.assertGreater(cases["rectangle"]["proxy_error"], 250)
        self.assertTrue(all(c["ideal12"] for c in cases.values()))
        self.assertFalse(any(c["perturbed24"] for c in cases.values()))

    def test_misaligned_extrema_do_not_produce_an_invented_level(self):
        def example(base, peak, slope):
            return torso.Profile(
                1400, 900, 110, tuple(base - slope * abs(i - peak) for i in range(11))
            )

        with self.assertRaises(Retry):
            torso.compare(
                example(400, 3, 5), example(275, 7, 2), require_alignment=True
            )

    def test_plateau_has_no_waist(self):
        p = torso.Profile(1400, 900, 90, (200,) * 12)
        with self.assertRaisesRegex(Retry, "torso_level_unclear"):
            torso.compare(p, p, waist=True, require_alignment=True)

    @unittest.skipUnless(
        os.getenv("FV_RUN_LITERT_TESTS") == "1", "requires local LiteRT"
    )
    def test_paired_synthetic_bench(self):
        with pose_engine(True) as engine:
            r = torso_bench.run(engine)
        self.assertEqual(r["pairs"], 7)
        self.assertEqual(
            r["refusals"], {"orientation": 3, "waist_torso_level_unclear": 1}
        )
        spans = [
            (v["row_px"], v["width_px"], v["depth_px"])
            for v in r["rows"]
            if "row_px" in v
        ]
        self.assertEqual(spans[:3], [(280, 152, 104), (284, 144, 96), (356, 116, 68)])
        self.assertEqual(len(spans), 7)
        self.assertEqual(
            r["virtual_only"],
            {
                "contours": 15,
                "ellipse_within_10": 3,
                "ideal12": 15,
                "perturbed12": 0,
                "perturbed24": 0,
            },
        )
        self.assertIsNone(r["usable_chest_mm"])
        self.assertIsNone(r["usable_waist_mm"])
        self.assertFalse(r["sizing_allowed"])
