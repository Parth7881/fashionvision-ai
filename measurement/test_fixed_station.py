import unittest

import numpy as np

from measurement import fixed_study as study
from measurement.fixed_station import calibrate, measure, span_interval
from measurement.station import Retry


class FixedStationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.controls = study.image_controls(study.POSES[0])
        cls.pose = calibrate(cls.controls)

    def test_detected_reference_and_manually_derived_pixels(self):
        # 960 px focal length, 90 cm lens, reference line 204 cm away.
        # At 192 cm depth a 160 cm column spans 800 px.
        r = measure(self.pose, self.controls, (360, 1090), (360, 290))
        self.assertAlmostEqual(r.z_cm, -12, delta=0.7)
        self.assertAlmostEqual(r.span_cm, 160, delta=0.7)
        self.assertAlmostEqual(r.line_span_cm, 164.375, delta=0.7)

    def test_invalid_control_never_fits(self):
        for key in (0, 10):
            for bad in (None, [float("nan"), 8], [1000, 10], [50, 40], [90]):
                controls = self.controls.copy()
                if bad is None:
                    del controls[key]
                else:
                    controls[key] = bad
                with self.subTest(key=key, bad=bad), self.assertRaises(Retry):
                    calibrate(controls)

    def test_stale_camera_controls_and_endpoints(self):
        moved = study.image_controls((0, 0, 2))
        for points, base, top in [
            (moved, (360, 1090), (360, 290)),
            (self.controls, (360, 1090), (390, 290)),
            (self.controls, (360, 640), (360, 290)),
            (self.controls, (360, 680), (360, 290)),
            (self.controls, (360, 1090), (360, -1)),
            (self.controls, (360, 1090), (360, 1100)),
            (self.controls, (np.nan, 1090), (360, 290)),
        ]:
            with self.assertRaises(Retry):
                measure(self.pose, points, base, top)

    def test_cropped_contact_can_mimic_a_different_object(self):
        # A 170 cm pole 199 cm away, base hidden to the marked floor row.
        y = 640 - 960 * 80 / 199
        r = measure(self.pose, self.controls, (360, 640 + 960 * 90 / 204), (360, y))
        self.assertAlmostEqual(r.z_cm, 0, delta=0.7)
        self.assertAlmostEqual(r.span_cm, 90 + 80 * 204 / 199, delta=0.4)
        self.assertGreater(r.span_cm, 171.5)

    def test_indistinguishable_pixels_can_exceed_two_sided_band(self):
        # At 194 cm the first visible point is 90*10/204 cm above the floor.
        # Both observations are identical, yet no answer fits both +/-2 cm bands.
        near = [(0, -90 * 10 / 204, -10), (0, -190, -10)]
        taller = 90 + 100 * 204 / 194
        far = [(0, 0, 0), (0, -taller, 0)]
        np.testing.assert_allclose(
            study.project(near, (0, 0, 0)),
            study.project(far, (0, 0, 0)),
            atol=1e-8,
            rtol=0,
        )
        self.assertGreater(taller - 190, 2 * study.BAND_CM)

    def test_depth_must_be_independently_bounded(self):
        for radius in (None, False, True, "2", 0, -1, 19, np.inf, np.nan):
            with (
                self.subTest(radius=radius),
                self.assertRaisesRegex(Retry, "unverified_depth"),
            ):
                span_interval(self.pose, (360, 290), depth_radius_cm=radius)
        with self.assertRaises(Retry):
            span_interval(self.pose, (360, 0), depth_radius_cm=2)

    def test_front_on_interval_extrema(self):
        # 350 px above horizon, +/-1 px. Depth 204 +/-10 cm, 0.5 cm reserve.
        lo, hi = span_interval(self.pose, (360, 290), depth_radius_cm=10)
        self.assertAlmostEqual(lo, 90 + 349 * 194 / 960 - 0.5, delta=0.25)
        self.assertAlmostEqual(hi, 90 + 351 * 214 / 960 + 0.5, delta=0.25)

    def test_bound_tradeoff_and_false_assumption(self):
        rows = study.run()["sensitivity"]
        for key, n in (
            ("wide_clean", 180),
            ("wide_hidden", 24),
            ("fixture_clean", 108),
        ):
            row = rows[key]
            self.assertEqual(row["planned"], n)
            self.assertEqual(row["kept"] + row["blocked"], n)
            self.assertEqual(row["wrong_kept"], 0)
            self.assertEqual(row["interval_misses"], 0)
        self.assertEqual(rows["wide_hidden"]["kept"], 0)
        self.assertEqual(rows["wide_clean"]["kept"], 0)
        self.assertGreater(rows["fixture_clean"]["kept"], 0)
        self.assertGreater(rows["false_fixture_hidden"]["wrong_kept"], 0)

    def test_pair_requires_independent_consistent_rays(self):
        left, right = [study.image_controls((0, 0, x)) for x in (-12, 12)]
        a, b = calibrate(left), calibrate(right)
        # 200 cm range, 160 cm span. 24 * 960 / 200 = 115.2 px disparity.
        l = (a, left, (417.6, 304))
        r = (b, right, (302.4, 304))
        low, high = study.pair_interval(l, r)
        self.assertLess(low, 160)
        self.assertGreater(high, 160)
        self.assertLess(high - low, 4)
        for bad in (
            l,
            (b, right, (417.6, 304)),
            (b, right, (302.4, 340)),
            (b, left, r[2]),
        ):
            with self.assertRaises(Retry):
                study.pair_interval(l, bad)

    def test_same_wrong_tip_can_fool_two_views(self):
        pairs = study.pair_study()
        for rows in pairs.values():
            for row in rows.values():
                self.assertEqual(row["planned"], 180)
                self.assertEqual(row["kept"] + row["too_wide"] + row["refused"], 180)
            self.assertEqual(rows["clean"]["interval_misses"], 0)
        wide = pairs["24"]["clean"]
        self.assertEqual(wide["planned"], 180)
        self.assertGreater(wide["kept"], pairs["12"]["clean"]["kept"])
        self.assertEqual(wide["wrong_kept"], 0)
        self.assertGreater(pairs["24"]["wrong_tip"]["wrong_kept"], 0)

    def test_camera_changes_and_off_line_grid(self):
        result = study.run()
        self.assertGreaterEqual(
            result["clean"]["within"], 0.95 * result["clean"]["planned"]
        )
        self.assertGreater(result["clean"]["within"], result["clean"]["line_within"])
        self.assertEqual(result["drift"]["blocked"], result["drift"]["planned"])
        self.assertGreater(result["hidden_base"]["outside"], 0)
        self.assertIsNone(result["usable_height_cm"])
        self.assertFalse(result["sizing_enabled"])
