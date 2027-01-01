"""Analytic surfaces independent of the optional mesh assets."""

import unittest

import numpy as np

from measurement.surface_cues import levels, rasterize
from measurement.surface_study import observations, summarize, switching_ceiling


def synthetic():
    y, x = np.ogrid[:500, -150:151]
    surface = 100.0 + 0.01 * y + 0.02 * x
    surface -= 6 * np.exp(-((y - 346) ** 2 + x**2) / 140)
    for col in (-89, 89):
        surface += 8 * np.exp(-((y - 108) ** 2 + (x - col) ** 2) / 140)
    return surface


class Tests(unittest.TestCase):
    def test_no_cross_template_or_cross_row_oracle(self):
        a = (0, 100, 0, 100)
        b = (0, 120, 0, 100)
        c = (15, 100, 0, 100)
        one = [{"waist": a, "chest": b}, {"waist": b, "chest": a}]
        two = [{"waist": a, "chest": a}, {"waist": c, "chest": b}]
        self.assertEqual(
            switching_ceiling({"one": one, "two": two}),
            {"waist": 1, "chest": 2, "both": 1, "templates": 2},
        )
        with self.assertRaises(ValueError):
            switching_ceiling({"one": one, "two": two[:1]})
        two[0]["waist"] = (0, 100, 0, 101)
        with self.assertRaises(ValueError):
            switching_ceiling({"one": one, "two": two})

    def test_unsupported_raster(self):
        self.assertIsNone(levels(synthetic().astype(np.float16), -330, 1370))
        self.assertIsNone(levels(synthetic()[:, :-1], -330, 1370))

    def test_unsupported_and_wrong_level_count_against_pair(self):
        hit = (10, 110, 0, 100)
        records = [
            {"waist": hit, "chest": chest}
            for chest in (
                hit,
                (11, 100, 0, 100),
                (0, 100, 0, None),
                (None, None, 0, 100),
                (0, 111, 0, 100),
            )
        ]
        result = summarize(records)
        self.assertEqual(result["templates"], 5)
        self.assertEqual(result["both"], 1)
        self.assertEqual(result["chest"]["girth"]["within_10"], 2)
        self.assertEqual(result["chest"]["girth"]["unsupported"], 1)
        self.assertEqual(result["chest"]["girth"]["refused"], 1)

    def test_apex_rejects_disagreement_and_lost_samples(self):
        surface = synthetic()
        self.assertAlmostEqual(
            levels(surface, -330, 1370, apex=True)["chest"], 108, delta=1
        )
        surface[:, :130] = np.roll(surface[:, :130], 20, axis=0)
        self.assertIsNone(levels(surface, -330, 1370, apex=True)["chest"])
        for variant, d, apex in observations(synthetic()):
            self.assertEqual(d.shape, surface.shape)
            if variant == "gaps":
                self.assertEqual(
                    levels(d, -330, 1370, apex=apex), {"waist": None, "chest": None}
                )

    def test_raster_is_independent_of_face_order_and_winding(self):
        v = np.array([[-4, 4, 6], [4, 4, 14], [4, -4, 14], [-4, -4, 6]], float)
        f = np.array([[0, 1, 2], [0, 2, 3], [3, 3, 3]])
        expected = np.tile(np.arange(6, 15), (9, 1))
        for order in (f, f[::-1, ::-1]):
            np.testing.assert_allclose(rasterize(v, order, 4, 9, 4), expected)

    def test_unknown_levels_from_front_depth_only(self):
        # Top at -330, foot at 1370 relative to this raster.
        cues = levels(synthetic(), -330, 1370)
        self.assertAlmostEqual(cues["chest"], 108, delta=1)
        self.assertAlmostEqual(cues["waist"], 346, delta=1)

    def test_missing_support_and_asymmetry(self):
        surface = synthetic()
        surface[:, :140] = 100
        self.assertIsNone(levels(surface, -330, 1370)["chest"])
        surface = synthetic()
        surface[343:350, 140:160] = np.nan
        self.assertIsNone(levels(surface, -330, 1370)["waist"])

    def test_ambiguous_and_featureless(self):
        surface = synthetic()
        surface[390:431] = surface[326:367]
        self.assertIsNone(levels(surface, -330, 1370)["waist"])
        self.assertEqual(
            levels(np.ones_like(surface), -330, 1370), {"waist": None, "chest": None}
        )
        self.assertIsNone(levels(surface, 100, 99))

    def test_visible_layer_and_axis(self):
        v = np.array([[-3, 3, 3], [3, 3, 9], [0, -3, 6], [0, 0, 99]], float)
        f = np.array([[0, 1, 2]])
        # The rear surface and isolated helper must be invisible.
        both = np.concatenate([v, v - [0, 0, 10]])
        a = rasterize(both, np.vstack([f, f + 4]), 3, 7, 3)
        self.assertEqual(a.shape, (7, 7))
        self.assertAlmostEqual(a[3, 3], 6)
        self.assertAlmostEqual(a[0, 1], 4)
        self.assertTrue(np.isnan(a[6, 0]))
