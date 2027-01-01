"""Hold out a rigid rectangle from the four calibration corners."""

import unittest

import numpy as np

from measurement import rectified_station as station
from measurement.station import Retry
from measurement.station_audit import compare


def manual():
    # 0.5 pixels/mm, origin at (360,1090). No distortion.
    return {
        30: [110, 1040],
        31: [610, 1040],
        32: [610, 190],
        33: [110, 190],
        10: [160, 940],
        11: [160, 640],
        12: [160, 340],
        20: [310, 240],
        21: [410, 240],
        22: [410, 990],
        23: [310, 990],
    }


K = np.array([[1000, 0, 360], [0, 1000, 640], [0, 0, 1]], dtype=float)
D = np.zeros(5)


class RectificationTest(unittest.TestCase):
    def test_hand_computed_scale(self):
        reading = station.predict(manual(), K, D)
        np.testing.assert_allclose(reading, [200, 1700, 200, 1700], atol=0.001)

    def test_extrapolation_and_bad_resolution(self):
        points = manual()
        points[20][1] = points[21][1] = 150
        with self.assertRaisesRegex(Retry, "outside"):
            station.predict(points, K, D)
        small = {k: (np.array(v) / 4).tolist() for k, v in manual().items()}
        with self.assertRaisesRegex(Retry, "resolution"):
            station.predict(small, K, D)

    def test_independent_scale_failure(self):
        points = manual()
        for i in (10, 11, 12):
            points[i][1] -= 25
        with self.assertRaisesRegex(Retry, "reference"):
            station.predict(points, K, D)

    def test_missing_anchor_and_bad_inputs(self):
        for pixel in (None, [True, 1], [np.nan, 100], [-1, 50], [720, 0], [0, 1280]):
            points = manual()
            if pixel is None:
                del points[30]
            else:
                points[30] = pixel
            with self.assertRaises(Retry):
                station.predict(points, K, D)

    def test_bad_lens_or_anchor_order(self):
        for k, d in ((K * 0, D), (K, D + np.nan), (np.eye(2), D), (K, D[:2])):
            with self.assertRaises(Retry):
                station.predict(manual(), k, d)
        points = manual()
        points[30], points[31] = points[31], points[30]
        with self.assertRaises(Retry):
            station.predict(points, K, D)

    def test_tilt_and_lens_cases(self):
        rows = list(station.experiment())
        self.assertEqual(len(rows), 18)
        for row in rows:
            self.assertEqual(row["corrected"], "within")
            self.assertLess(row["worst_mm"], 5)
            self.assertEqual(row["off_plane"], "unsupported")
            self.assertEqual(row["shared_shift"], "outside")
            self.assertEqual(row["false_placement"]["outcome"], "outside")

    def test_lens_mismatch_leaves_residual_error(self):
        rows = list(station.experiment())
        self.assertGreater(max(r["wrong_lens"]["worst_mm"] for r in rows), 10)

    def test_shift_is_not_used_in_fit(self):
        points = manual()
        for i in (20, 21, 22, 23):
            points[i][1] -= 25
        result = compare(
            station.predict(points, K, D),
            {
                "before_mm": [200, 1700],
                "after_mm": [200, 1700],
                "uncertainty_mm": 2,
                "visible": True,
                "coplanar": True,
            },
        )
        self.assertEqual(result["outcome"], "outside")
        self.assertAlmostEqual(result["worst_mm"], 50, places=3)
