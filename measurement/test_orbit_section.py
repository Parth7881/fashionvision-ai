"""Independent controls for an offline multi-angle section estimator."""

import math
import unittest

import numpy as np

from measurement.angular_girth import Bounds
from measurement.orbit_section import integrate, recover
from measurement.test_angular_girth import rays

ZERO = Bounds(0, 0, 0)


class OrbitTests(unittest.TestCase):
    def test_known_fourier_modes_on_uneven_normals(self):
        angles = [a + 2 * math.cos(a) for a in range(0, 360, 20)]
        for k in range(1, 5):
            samples = [
                (a % 360, 145 + 4 * math.sin(math.radians(a) * k + 0.5)) for a in angles
            ]
            self.assertAlmostEqual(integrate(samples), 290 * math.pi, places=7)

    def test_sparse_or_duplicate_observations_cannot_pass(self):
        circle = [(a, 130) for a in range(0, 360, 15)]
        for inputs in [
            circle[:5],
            circle[:14],
            circle + [circle[0]],
            circle + [(12, math.nan)],
        ]:
            self.assertIsNone(integrate(inputs))

    def test_pinhole_circle_exact_tangent_invariant_to_range(self):
        radius = 145
        for distance in (1200, 2000, 3200):
            x = radius / math.sqrt(distance**2 - radius**2)
            views = [(a, -x, x) for a in range(0, 360, 15)]
            result = recover(views, distance, ZERO)
            self.assertAlmostEqual(result.point_mm, math.tau * radius, places=7)
            self.assertLessEqual(result.interval.low_mm, result.point_mm)
            self.assertGreaterEqual(result.interval.high_mm, result.point_mm)

    def test_incomplete_rotation_and_inconsistent_edges(self):
        views = [(a, -0.08, 0.08) for a in range(0, 360, 15)]
        self.assertIsNone(recover(views[:12], 2000, ZERO))
        self.assertIsNone(recover(views + [views[0]], 2000, ZERO))
        views[4] = (60, -0.08, 0.17)
        self.assertIsNone(recover(views, 2000, ZERO))

    def test_translated_section_opencv_and_scale_trap(self):
        t = np.linspace(0, math.tau, 4096, endpoint=False)
        contour = np.column_stack((22 + 134 * np.cos(t), 30 + 134 * np.sin(t)))
        views = rays(contour, list(range(0, 360, 10)), 1800)
        result = recover(views, 1800, ZERO)
        self.assertAlmostEqual(result.point_mm, 268 * math.pi, delta=0.001)
        wrong = recover(views, 1854, ZERO)
        self.assertGreater(wrong.point_mm - 268 * math.pi, 20)
        honest = recover(views, 1854, Bounds(0, 0.03, 0))
        self.assertFalse(honest.within_budget)
        self.assertLess(honest.interval.low_mm, 268 * math.pi)

    def test_rounded_section_never_assumes_midpoint_budget_for_offcentre_estimate(self):
        views = [(a, -0.07, 0.07) for a in range(0, 360, 15)]
        result = recover(views, 2000, Bounds(1.5, 0.01, 0.2))
        self.assertFalse(result.within_budget)
