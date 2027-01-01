"""Independent controls for the synthetic projection experiment."""

import math
import unittest
from dataclasses import replace

import cv2
import numpy as np

from measurement.angular_girth import Bounds, perimeter, perspective, study

EXACT = Bounds(width_mm=0, scale_fraction=0, angle_deg=0)


def views(vertices, angles):
    # Measure the support of the actual hull vertices, without analytic widths.
    directions = np.deg2rad(angles)
    axes = np.stack([np.cos(directions), np.sin(directions)])
    spans = np.ptp(vertices.astype(float) @ axes, axis=0)
    return list(zip(angles, spans.tolist(), strict=True))


def rays(vertices, angles, distance):
    points = np.zeros((len(vertices), 3), dtype=float)
    points[:, (0, 2)] = vertices
    camera = np.array([[1400.0, 0, 960], [0, 1400, 540], [0, 0, 1]])
    output = []
    for a in angles:
        # Right = (cos a, sin a), forward = (sin a, -cos a) in the XZ plane.
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        rotation = np.array([[c, 0, s], [0, -1, 0], [s, 0, -c]])
        px, _ = cv2.projectPoints(
            points, rotation, np.array([0.0, 0.0, float(distance)]), camera, None
        )
        x = (px[:, 0, 0] - 960) / 1400
        output.append((a, float(x.min()), float(x.max())))
    return output


class ProjectionTest(unittest.TestCase):
    def test_pinhole_correction_and_finite_precision(self):
        box = np.array([[-190, -120], [190, -120], [190, 120], [-190, 120]])
        measured = rays(box, [i * 360 / 16 for i in range(16)], 1500)
        flat = perimeter([(a, 1500 * (r - l)) for a, l, r in measured[:8]], EXACT)
        model = perspective(measured, 1500, EXACT)
        self.assertGreater(flat.midpoint_mm - 1240, 17)
        self.assertLess(abs(model.midpoint_mm - 1240), 1.1)
        self.assertTrue(model.within_target)
        self.assertFalse(
            perspective(measured, 1500, Bounds(0.5, 0.002, 0.1)).within_target
        )

    def test_inward_notch_is_invisible_to_all_external_supports(self):
        contour = np.array(
            [
                [-150, -100],
                [150, -100],
                [150, 100],
                [40, 100],
                [0, 40],
                [-40, 100],
                [-150, 100],
            ],
            np.int32,
        )
        hull = cv2.convexHull(contour).reshape(-1, 2)
        self.assertEqual(views(contour, range(180)), views(hull, range(180)))
        self.assertGreater(cv2.arcLength(contour, True) - cv2.arcLength(hull, True), 20)

    def test_perspective_on_asymmetric_hulls(self):
        rng = np.random.default_rng(352)
        for _ in range(30):
            points = np.vstack(
                [
                    rng.integers(-190, 191, (12, 2)),
                    [[-60, -60], [60, 60], [-60, 60], [60, -60]],
                ]
            )
            hull = cv2.convexHull(points.astype(np.int32)).reshape(-1, 2)
            true_length = cv2.arcLength(hull, True)
            projected = rays(hull, range(0, 360, 10), 1500)
            for reading, distance, errors in (
                (projected, 1500, EXACT),
                (
                    [(a, l - 0.0002, r + 0.0002) for a, l, r in projected],
                    1497,
                    Bounds(0.31, 0.003, 0.05),
                ),
            ):
                result = perspective(reading, distance, errors)
                self.assertLessEqual(result.low_mm, true_length + 0.001)
                self.assertGreaterEqual(result.high_mm, true_length - 0.001)

    def test_normalized_ray_extremes_need_verified_scale_and_all_sides(self):
        box = np.array([[-190, -120], [190, -120], [190, 120], [-190, 120]])
        readings = rays(box, range(0, 360, 10), 1500)
        for bad in ([], readings[:1], readings + [readings[0]], [(0, 0.1, 0.3)] * 3):
            self.assertIsNone(perspective(bad, 1500, EXACT))
        self.assertIsNone(perspective(readings, None, EXACT))
        self.assertIsNone(perspective(readings, 1500, None))
        result = perspective(readings, 1500, EXACT)
        self.assertTrue(result.within_target)
        self.assertLess(abs(result.midpoint_mm - 1240), 10)
        # Same angular rays with the wrong externally supplied radius.
        wrong = perspective(readings, 1530, Bounds(0, 0.021, 0))
        self.assertFalse(wrong.within_target)
        self.assertLessEqual(wrong.low_mm, 1240)
        self.assertGreaterEqual(wrong.high_mm, 1240)

    def test_rectangle_extreme_and_circle(self):
        box = np.array([[0, 0], [300, 0], [300, 200], [0, 200]], np.float32)
        interval = perimeter(views(box, [0, 90]), EXACT)
        self.assertAlmostEqual(interval.high_mm, 1000, places=5)
        self.assertFalse(interval.within_target)
        for count in [2, 3, 6, 8, 12, 24, 36]:
            circle = perimeter([(i * 180 / count, 300) for i in range(count)], EXACT)
            self.assertLess(circle.low_mm, 300 * math.pi)
            self.assertGreater(circle.high_mm, 300 * math.pi)
        self.assertTrue(circle.within_target)

    def test_third_view_can_still_hide_a_large_error(self):
        # Two identical rectangles except for a cut at a corner unseen at 45 deg.
        a = np.array([[0, 0], [300, 0], [300, 200], [0, 200]], np.float32)
        b = np.array([[0, 0], [250, 0], [300, 50], [300, 200], [0, 200]], np.float32)
        projected = views(a, [0, 45, 90])
        self.assertEqual(projected, views(b, [0, 45, 90]))
        self.assertGreater(cv2.arcLength(a, True) - cv2.arcLength(b, True), 20)
        self.assertFalse(perimeter(projected, EXACT).within_target)
        self.assertNotEqual(views(a, [135]), views(b, [135]))

    def test_irregular_spacing_rotation_noise_and_common_scale(self):
        rng = np.random.default_rng(351)
        for count in [3, 4, 8, 16, 24]:
            for _ in range(40):
                hull = cv2.convexHull(
                    rng.integers(-150, 151, (22, 2), dtype=np.int32)
                ).reshape(-1, 2)
                truth = cv2.arcLength(hull, True)
                angles = sorted(rng.choice(180, count, replace=False).tolist())
                observed = views(hull, angles)
                exact = perimeter(observed[::-1], EXACT)
                self.assertLessEqual(exact.low_mm, truth + 0.001)
                self.assertGreaterEqual(exact.high_mm, truth - 0.001)
                shifted = views(hull, np.add(angles, rng.uniform(-0.4, 0.4, count)))
                scale = rng.choice([-0.005, 0.005])
                noisy = [
                    (a, float((s + rng.uniform(-1, 1)) / (1 + scale)))
                    for a, (_, s) in zip(angles, shifted, strict=True)
                ]
                result = perimeter(noisy, Bounds(1, 0.005, 0.4))
                self.assertLessEqual(result.low_mm, truth)
                self.assertGreaterEqual(result.high_mm, truth)

    def test_missing_angle_and_measurement_uncertainty(self):
        full = [(i * 10, 300) for i in range(18)]
        self.assertTrue(perimeter(full, EXACT).within_target)
        self.assertFalse(perimeter(full[:10], EXACT).within_target)
        for limits in (Bounds(0, 0.015, 0), Bounds(4, 0, 0), Bounds(0, 0, 1)):
            self.assertFalse(perimeter(full, limits).within_target)
        for key in ("angle_deg", "width_mm", "scale_fraction"):
            for bad in (None, -1, True, math.nan, math.inf):
                self.assertIsNone(perimeter(full, replace(EXACT, **{key: bad})))

    def test_invalid_or_contradictory_evidence(self):
        for invalid in (
            [],
            [(0, 300)],
            [(0, 300), (0, 300)],
            [(0, 300), (180, 300)],
            [(0, 300), (0.001, 300)],
            [(0, 300), (90, False)],
            [(math.nan, 300), (90, 300)],
            [(0, 300), (90, math.inf)],
            [(0, 300), (90, -20)],
            [(0, 200), (45, 800), (90, 200)],
        ):
            self.assertIsNone(perimeter(invalid, EXACT))
        self.assertIsNone(perimeter([(0, 300), (90, 300)], None))

    def test_original_contours_report_coverage_separately(self):
        experiment = study()
        self.assertEqual(experiment["front_diagonal_side"]["bounded"], 0)
        self.assertEqual(experiment["ideal_16"]["bounded"], 12)
        self.assertEqual(experiment["ideal_16"]["observed"], 12)
        self.assertEqual(experiment["scale_only_16"]["bounded"], 0)
        self.assertEqual(experiment["tight_16"]["bounded"], 12)
        self.assertLess(experiment["scale_only_16"]["observed"], 12)
        self.assertTrue(all(row["attempts"] == 12 for row in experiment.values()))
        self.assertTrue(
            all(row["outside_interval"] == 0 for row in experiment.values())
        )
