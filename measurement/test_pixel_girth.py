"""Offline controls for the centred, rectified synthetic camera only."""

import math
import unittest
from dataclasses import fields, replace
from itertools import product

import cv2
import numpy as np

from measurement.pixel_girth import (
    Budget,
    assess,
    edges,
    experiment,
    linearize,
    strip_edges,
    strip_study,
    threshold,
)

ZERO = Budget(0, 0, 0, 0, 0)


def box_views(count, radius=1500, focal=1400, centre=959.5, angle_error=0):
    # Independent direct pinhole equations for a 380 x 240 mm rectangle.
    output = []
    for i in range(count):
        angle = 360 * i / count
        t = math.radians(angle + (-1) ** i * angle_error)
        c, s = math.cos(t), math.sin(t)
        pixels = [
            centre + focal * (x * c + y * s) / (radius + x * s - y * c)
            for x in (-190, 190)
            for y in (-120, 120)
        ]
        output.append((angle, min(pixels), max(pixels)))
    return output


class PixelTest(unittest.TestCase):
    def test_noise_and_mid_capture_change_have_separate_outcomes(self):
        result = strip_study()
        self.assertEqual(result["noise"]["attempts"], 256)
        self.assertEqual(result["noise"]["row_refused"], 256)
        self.assertGreater(result["noise"]["strip_within"], 230)
        self.assertEqual(result["changed"]["row_refused"], 0)
        self.assertEqual(result["changed"]["row_within"], 0)
        self.assertEqual(result["changed"]["strip_refused"], 256)
        self.assertEqual(result["local"]["strip_refused"], 256)

    def test_strip_must_be_aligned_and_have_its_own_reference(self):
        ramp = np.arange(25, 226, 20, dtype=np.uint8)
        rows = np.full((65, 128), 25, np.uint8)
        rows[:, 32:96] = 225
        refs = np.tile(ramp, (65, 1))
        rows = cv2.GaussianBlur(rows, (9, 1), 1.1)
        self.assertEqual(strip_edges(rows, refs, ramp, ramp), (31.5, 95.5))
        for other in (None, refs[:-1], refs + 1):
            self.assertIsNone(strip_edges(rows, other, ramp, ramp))
        rows[0, 32] = 25
        self.assertIsNone(strip_edges(rows, refs, ramp, ramp))

    def test_independent_error_signs_do_not_escape_bounds(self):
        for budget in (Budget(0.1, 0.1, 0.5, 1, 0.05), Budget(0.35, 0.4, 1.5, 2, 0.15)):
            for n in (16, 24, 36):
                for distance, focal, centre, yaw, left, right in product(
                    (-1, 1), repeat=6
                ):
                    frames = box_views(
                        n,
                        1500 + distance * budget.radius_mm,
                        1400 + focal * budget.focal_px,
                        959.5 + centre * budget.centre_px,
                        yaw * budget.yaw_deg,
                    )
                    shifted = [
                        (a, l + left * budget.edge_px, r + right * budget.edge_px)
                        for a, l, r in frames
                    ]
                    interval = assess(shifted, budget)
                    self.assertIsNotNone(interval)
                    self.assertLessEqual(interval.low_mm, 1240)
                    self.assertGreaterEqual(interval.high_mm, 1240)

    def test_unknown_clipped_and_stale_response_are_rejected(self):
        ramp = np.arange(25, 226, 20, dtype=np.uint8)
        curved = np.array([25, 27, 33, 43, 57, 75, 97, 123, 153, 187, 225], np.uint8)
        np.testing.assert_equal(linearize(curved, curved, curved), ramp)
        for bad in (None, curved[:-1], curved[::-1], ramp, np.zeros_like(curved)):
            self.assertIsNone(linearize(curved, curved, bad))
        self.assertIsNone(linearize(np.array([12], np.uint8), curved, curved))
        folded = curved.copy()
        folded[2] = folded[1]
        self.assertIsNone(linearize(curved, folded, folded))

    def test_pixel_centre_convention_and_fractional_coverage(self):
        # Pixels centred at 25 and 75 have coverage 1/4 and 3/4.
        image = np.full(101, 20, np.uint8)
        image[26:75] = 220
        image[25], image[75] = 70, 170
        for row in (image, 255 - image):
            coarse, fine = edges(row)
            self.assertEqual(coarse, (25.5, 75.5))
            self.assertEqual(fine, (25.25, 75.25))

    def test_independent_supersampling_with_blur(self):
        for step in range(64):
            strip = np.full((1, 128 * 64), 25, np.uint8)
            strip[:, 32 * 64 + step : 96 * 64 + step] = 225
            down = cv2.resize(strip, (128, 1), interpolation=cv2.INTER_AREA)
            blurred = cv2.GaussianBlur(down, (9, 1), 1.1)[0]
            _, fine = edges(blurred)
            for actual, expected in zip(
                fine, (31.5 + step / 64, 95.5 + step / 64), strict=True
            ):
                self.assertLess(abs(actual - expected), 0.025)

    def test_refuse_cropped_flat_split_noisy_or_low_contrast(self):
        good = np.zeros(128, np.uint8)
        good[32:96] = 200
        split = good.copy()
        split[43:48] = 0
        shadow = good.copy()
        shadow[65:81] = 110
        for row in (
            None,
            good.astype(float),
            good[:80],
            good // 10,
            good * 0,
            split,
            shadow,
            good[None, :],
        ):
            self.assertIsNone(edges(row))

    def test_combined_errors_cover_true_perimeter(self):
        for sign in (-1, 1):
            readings = box_views(
                36, 1500 + sign * 2, 1400 - sign * 1.5, 959.5 + sign * 0.4, 0.15
            )
            moved = [(a, l - sign * 0.35, r + sign * 0.35) for a, l, r in readings]
            answer = assess(moved, Budget(0.35, 0.4, 1.5, 2, 0.15))
            self.assertLessEqual(answer.low_mm, 1240)
            self.assertGreaterEqual(answer.high_mm, 1240)
            self.assertFalse(answer.within_target)
        self.assertTrue(assess(box_views(16), ZERO).within_target)

    def test_no_approval_from_missing_evidence_or_invalid_rays(self):
        frames = box_views(16)
        for key in fields(Budget):
            for bad in (None, True, math.inf, math.nan, -0.001):
                self.assertIsNone(assess(frames, replace(ZERO, **{key.name: bad})))
        for bad in (
            None,
            replace(ZERO, focal_px=1400),
            replace(ZERO, radius_mm=1500),
            replace(ZERO, centre_px=200),
        ):
            self.assertIsNone(assess(frames, bad))
        for bad in (
            [],
            None,
            frames + frames[:1],
            [(0, 1, 2)],
            [(0, -3, 1000)],
            [(0, 700, 2000)],
            [(0, False, 1)],
        ):
            self.assertIsNone(assess(bad, ZERO))

    def test_threshold_rechecked_on_both_sides(self):
        for n in (16, 36):
            views = box_views(n)
            for field in fields(Budget):
                limit = threshold(views, field.name)
                self.assertTrue(
                    assess(views, replace(ZERO, **{field.name: limit})).within_target
                )
                self.assertFalse(
                    assess(
                        views, replace(ZERO, **{field.name: limit + 0.001})
                    ).within_target
                )
        self.assertIsNone(threshold(box_views(4), "edge_px"))

    def test_benchmark_keeps_all_attempts(self):
        report = experiment()
        self.assertLess(
            report["edge_max_px"]["fractional"], report["edge_max_px"]["whole"]
        )
        self.assertEqual(report["views"]["16"]["count"], 16)
        for n in (16, 24, 36):
            row = report["views"][str(n)]
            for key, limit in row["single_limits"].items():
                self.assertIsNotNone(limit)
                self.assertAlmostEqual(limit, threshold(box_views(n), key), places=4)
            self.assertGreater(row["nonlinear"]["edge_max_px"], 0.1)
            self.assertFalse(row["nonlinear"]["within"])
            self.assertLessEqual(row["corrected"]["edge_max_px"], 0.1)
            self.assertEqual(row["corrected"]["within"], n >= 24)
        self.assertFalse(report["views"]["16"]["combined"]["within"])
        self.assertTrue(report["views"]["36"]["tight"]["within"])
