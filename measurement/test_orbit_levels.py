"""Analytic inputs without any external body assets."""

import unittest
from itertools import product
from unittest.mock import patch

import cv2
import numpy as np

from measurement import orbit_level_study as study
from measurement.orbit_levels import Bar, axis_radius, locate


def outline():
    # 1000 px tall, toes at row 1050. Symmetric minima and maxima.
    front = np.zeros((1101, 500), bool)
    side = np.zeros_like(front)
    for y in range(50, 1051):
        half = 65 + min(50, abs(y - 455))
        front[y, 250 - half : 250 + half] = True
        front[y, 40:61] = front[y, 440:461] = True
        side[y, 180 : 365 - min(50, abs(y - 330))] = True
    return front, side


class LevelTests(unittest.TestCase):
    def test_apex_and_narrowest(self):
        front, side = outline()
        self.assertEqual(locate(front, side), {"waist": 455, "chest": 330})
        shifted = [np.roll(m, 19, axis=0) for m in (front, side)]
        self.assertEqual(locate(*shifted), {"waist": 474, "chest": 349})

    def test_flat_or_cut(self):
        front, side = outline()
        side[250:400] = side[330]
        self.assertIsNone(locate(front, side)["chest"])
        self.assertIsNone(locate(front[:1051], side[:1051]))
        self.assertIsNone(locate(front, np.roll(side, 11, axis=0)))
        self.assertIsNone(locate(front.astype(float), side))

    def test_missing_arm_gap_and_multiple_peaks(self):
        front, side = outline()
        front[450:460, 40:461] = True
        self.assertIsNone(locate(front, side)["waist"])
        side[285:306] = side[320:341]
        self.assertIsNone(locate(front, side)["chest"])


class ScaleTests(unittest.TestCase):
    def test_independently_projected_bars(self):
        def projected(radius, length, d, err, shift):
            k = np.array([[1400, 0, 719.5], [0, 1400, 900 + shift], [0, 0, 1.0]], float)
            ends = np.array(
                [
                    [0.0, -length / 2, radius + d + err],
                    [0.0, length / 2, radius + d + err],
                ]
            )
            p, _ = cv2.projectPoints(ends, np.zeros(3), np.zeros(3), k, None)
            return Bar(length, int(np.diff(np.rint(p[:, 0, 1]))[0]), d, 1)

        errors = (-1, 0, 1)
        phases = (0.01, 0.5, 0.99)
        for radius, e1, e2, u, v in product(
            range(1750, 2251, 25), errors, errors, phases, phases
        ):
            a = projected(radius, 1480, 95, e1, u)
            b = projected(radius, 1190, -35, e2, v)
            span = axis_radius(1400, a, b)
            self.assertIsNotNone(span)
            self.assertLessEqual(span.low_mm, radius)
            self.assertGreaterEqual(span.high_mm, radius)

    def test_known_offset_and_bounded_rounding(self):
        # 1.5 m bar 10 cm behind axis, independent bar at axis.
        bar = Bar(1500, 1000, 100, 1)
        check = Bar(1200, 840, 0, 1)
        span = axis_radius(1400, bar, check)
        self.assertLessEqual(span.low_mm, 2000)
        self.assertGreaterEqual(span.high_mm, 2000)
        self.assertAlmostEqual(span.midpoint_mm, 2000, delta=0.01)
        for px in (999, 1001):
            span = axis_radius(1400, Bar(1500, px, 100, 1), check)
            self.assertLessEqual(span.low_mm, 2000)
            self.assertGreaterEqual(span.high_mm, 2000)

    def test_unknown_offset_wrong_plane_and_poor_resolution(self):
        check = Bar(1200, 840, 0, 1)
        for bad in (
            Bar(1500, 1000, None, 0),
            Bar(1500, 1000, 0, 1),
            Bar(1500, 1000, 100, 20),
            Bar(150, 100, 100, 1),
            Bar(1500, 1000, 100, float("nan")),
            Bar(1500, 1000, 100, -1),
        ):
            self.assertIsNone(axis_radius(1400, bad, check))
        self.assertIsNone(axis_radius(1400, check, check))
        self.assertIsNone(axis_radius(1400, check, None))

    def test_common_depth_mistake_is_unobservable(self):
        # If BOTH offsets are falsely declared zero the bars agree on the wall.
        radius = axis_radius(1400, Bar(1500, 1000, 0, 1), Bar(1200, 800, 0, 1))
        self.assertAlmostEqual(radius.midpoint_mm, 2100, delta=0.01)
        self.assertGreater(radius.low_mm, 2000)


class StudyTests(unittest.TestCase):
    def test_oracle_sweep_keeps_earlier_misses(self):
        # One bad reading at +2 mm on the waist must disqualify all wider sweeps.
        with (
            patch.object(study, "models", return_value=[("", np.zeros((2, 3)), None)]),
            patch.object(study, "PLANES", {"waist": 0, "chest": 1}),
            patch.object(study, "loops_at"),
            patch.object(study, "split"),
            patch.object(study, "reference", return_value=(1000, 1000)),
            patch.object(study, "_observe"),
            patch.object(
                study, "_estimate", side_effect=[1000] * 14 + [None] + [1000] * 51
            ),
        ):
            results = study.sensitivity(None)
        self.assertEqual(results["1mm_pair"]["within"], 1)
        self.assertEqual(results["2mm_pair"]["within"], 0)
        self.assertEqual(results["5mm_pair"]["within"], 0)
        self.assertEqual(results["5mm_chest"]["within"], 1)

    def test_joint_score_retains_false_level_matches_and_refusals(self):
        # A correct circumference can come from the wrong level. Insist on
        # separate counters for that case, both-site hits and missing outputs.
        v = np.zeros((2, 3))
        predictions = {
            (method, site): (20, None, 1000 if method != "stable" else None)
            for method in ("shape", "proportion", "hidden_feet", "stable")
            for site in ("waist", "chest")
        }
        with (
            patch.object(study, "models", return_value=[("", v, None)]),
            patch.object(study, "predict", return_value=predictions),
            patch.object(study, "PLANES", {"waist": 0, "chest": 1}),
            patch.object(study, "loops_at"),
            patch.object(study, "split"),
            patch.object(study, "reference", return_value=(1000, 1000)),
        ):
            results = study.study(None)
        self.assertEqual(results["stable_corrected"]["refused"], 2)
        self.assertEqual(results["proportion_paired"]["both_within"], 1)
        self.assertEqual(results["proportion_paired"]["level_and_girth_within"], 0)

    def test_projection_and_missing_scale(self):
        # Analytic rectangle with shared diagonal and a non-body helper point.
        v = np.array(
            [[-60, 800, 0], [60, 800, 0], [60, -800, 0], [-60, -800, 0], [0, 1100, 0]]
        )
        f = np.array([[0, 1, 2], [2, 3, 0]])
        image = study.render(v, f, 0)
        self.assertEqual(image.sum(), 121 * 1601)
        with patch.object(study, "PLANES", {"waist": 9999, "chest": 9999}):
            estimates = study.predict(v, f, None)
        self.assertEqual(estimates["proportion", "waist"][0], 168.000123)
        self.assertTrue(all(point is None for _, _, point in estimates.values()))

    def test_radius_includes_renderer(self):
        radius = study.synthetic_radius()
        self.assertLess(radius.low_mm, study.RADIUS)
        self.assertGreater(radius.high_mm, study.RADIUS)
        self.assertLess(abs(radius.midpoint_mm - study.RADIUS), 1)

    def test_stress_requires_every_reading(self):
        scale = study.synthetic_radius()
        for last, expected in (
            (990, 1000),
            (1010, 1000),
            (1010.01, None),
            (None, None),
        ):
            with patch.object(study, "_estimate", side_effect=[1000] * 5 + [last]):
                self.assertEqual(
                    study.stable_prediction(1000, [1, 2, 3], scale), expected
                )
