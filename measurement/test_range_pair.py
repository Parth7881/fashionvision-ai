"""Independent pinhole controls for the two-position feasibility study."""

import itertools
import unittest

import cv2
import numpy as np

from measurement.range_pair import envelope


def render(distance, offset, yaw, f=1600):
    # Upper and lower edges are at different heights for the two objects.
    points = np.float64(
        [(0, -840, 0), (0, 760, 0), (110, -320, -offset), (110, 720, -offset)]
    )
    camera = np.float64([[f, 0, 960], [0, f, 1280], [0, 0, 1]])
    px, _ = cv2.projectPoints(
        points,
        np.float64([0, np.deg2rad(yaw), 0]),
        np.float64([0, 0, distance]),
        camera,
        None,
    )
    y = px[:, 0, 1]
    return float(y[1] - y[0]), float(y[3] - y[2])


class TwoPositions(unittest.TestCase):
    def test_fixed_pose_cancels_unknown_depth_in_ideal_camera(self):
        for offset, yaw in itertools.product((0, 12.5, 25, 80), (-12, 0, 12)):
            spans = (*render(1500, offset, yaw), *render(2200, offset, yaw))
            lo, hi = envelope(*spans, edge_px=0)
            self.assertAlmostEqual(lo, 1040)
            self.assertEqual(lo, hi)

    def test_interval_matches_exhaustive_endpoint_errors(self):
        spans = (*render(1500, 25, 10), *render(2200, 25, 10))
        values = []
        for delta in itertools.product((-2, 2), repeat=8):
            a, b, c, d = [
                v + delta[2 * i] - delta[2 * i + 1] for i, v in enumerate(spans)
            ]
            values.append(1600 * b * d * (a - c) / (a * c * (b - d)))
        lo, hi = envelope(*spans, edge_px=2)
        self.assertAlmostEqual(lo, min(values))
        self.assertAlmostEqual(hi, max(values))
        self.assertGreater(hi - lo, 40)

    def test_yaw_change_breaks_even_perfect_readings(self):
        lo, hi = envelope(*render(1500, 25, -12), *render(2200, 25, 12), edge_px=0)
        self.assertEqual(lo, hi)
        self.assertGreater(abs(lo - 1040), 20)

    def test_close_ranges_and_nonphysical_inputs_refuse(self):
        for spans in [
            (800, 550, 799, 549),
            (800, 550, 600, 549),
            (800, 550, 600, 0),
            (True, 550, 600, 450),
            (800, 550, 600, float("nan")),
        ]:
            with self.assertRaises(ValueError):
                envelope(*spans, edge_px=1)
        with self.assertRaises(ValueError):
            envelope(800, 550, 600, 450, edge_px=-1)
