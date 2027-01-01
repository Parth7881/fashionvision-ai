"""Checks for the synthetic target experiment. No tracker or hardware."""

import unittest

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from measurement import plane_study as study
from measurement.capture import inspect_pose
from measurement.station import Retry, detect
from measurement.test_capture import SCALE, projected_sample


class PlaneStudyTest(unittest.TestCase):
    @settings(max_examples=150, derandomize=True, deadline=None)
    @given(
        tape=st.integers(30, 260),
        delta=st.integers(-15, 15),
        tape_noise=st.integers(-100, 100),
        target_noise=st.integers(-100, 100),
    )
    def test_interval_contains_truth_even_with_opposite_errors(
        self, tape, delta, tape_noise, target_noise
    ):
        target = tape + delta
        low, high = study.ratio_bounds(
            target + target_noise / 100, tape + tape_noise / 100
        )
        self.assertLessEqual(low, target / tape + 1e-12)
        self.assertGreaterEqual(high, target / tape - 1e-12)

    def test_ambiguous_is_never_treated_as_aligned(self):
        self.assertEqual(study.classify(study.ratio_bounds(60.9, 60)), "uncertain")
        self.assertEqual(study.classify(study.ratio_bounds(60, 60)), "uncertain")
        self.assertEqual(study.classify(study.ratio_bounds(240, 240)), "consistent")
        self.assertEqual(study.classify(study.ratio_bounds(246, 240)), "conflict")
        self.assertEqual(study.classify(study.ratio_bounds(234, 240)), "conflict")

    def test_bad_inputs_and_no_common_disparity_fail_closed(self):
        for bad in (0, -4, 1, True, np.nan, np.inf):
            with self.subTest(bad=bad), self.assertRaises(Retry):
                study.ratio_bounds(50, bad)
            with self.subTest(bad=bad), self.assertRaises(Retry):
                study.ratio_bounds(bad, 50)
        left = detect(study.render(816, 0, 199, 0))
        right = detect(study.render(816, 60, 199, 0))
        for dx, dy in [(0, 3), (4, 0)]:
            with self.subTest(dx=dx, dy=dy), self.assertRaises(Retry):
                study.stereo(left, {**right, 20: right[20] + [dx, dy]})
        with self.assertRaises(Retry):
            study.stereo(right, left)
        with self.assertRaises(Retry):
            study.stereo(left, left)
        for tag in (10, 22):
            with self.assertRaises(Retry):
                study.stereo(left, {k: v for k, v in right.items() if k != tag})

    def test_affixed_and_detached_target_on_same_biased_replay(self):
        for side in (False, True):
            pts, mask = projected_sample(5, side)
            mask[381:] = 0
            for i in (31, 32):
                pts[i].y -= 3 / 400
            obs = inspect_pose([pts], mask, SCALE)
            self.assertEqual(obs.height_cm, 172.5)
            # The same image cues can accompany either target. No occupancy inference.
            for depth, expected in [(199, "conflict"), (204, "consistent")]:
                left = detect(study.render(816, 0, depth, 0))
                right = detect(study.render(816, 60, depth, 0))
                self.assertEqual(study.classify(study.stereo(left, right)), expected)

    def test_matrix_checks_every_condition_including_abstentions(self):
        report = study.run()
        self.assertFalse(report["depth_verified"])
        self.assertFalse(report["sizing_enabled"])
        self.assertIsNone(report["usable_height_cm"])
        self.assertTrue(report["manual_height_required"])
        self.assertEqual(len(report["groups"]), 10)
        self.assertEqual(len(report["length_stress"]), 6)
        for group in report["groups"] + report["length_stress"]:
            self.assertEqual(group["read_failures"], 0)
            self.assertEqual(group["outside_bound"], 0)
            self.assertEqual(group["wrong_decisions"], 0)
            self.assertEqual(sum(group["counts"].values()), 36)
            for gap, results in group["by_gap_cm"].items():
                self.assertEqual(sum(results.values()), 4)
                # Independent integer comparison for these fixed survey distances.
                delta = int(gap)
                if abs(74 * delta) <= 204 - delta:
                    self.assertNotIn("conflict", results)
                else:
                    self.assertNotIn("consistent", results)
        sharp = next(
            g
            for g in report["groups"]
            if g["focal_px"] == 816 and g["baseline_cm"] == 60
        )
        self.assertEqual(sharp["by_gap_cm"]["0"], {"consistent": 4})
        for gap in (-10, -5, 5, 10):
            self.assertEqual(sharp["by_gap_cm"][str(gap)], {"conflict": 4})
        for gap in (-1, 1):
            self.assertNotIn("conflict", sharp["by_gap_cm"][str(gap)])

    def test_target_size_error_can_look_like_a_valid_plane(self):
        # 5 cm nearer with a proportionally shorter vertical span. The top/bottom
        # spacing looks right even though the actual plane contradicts the survey.
        span = 120 * 199 / 204
        tags = detect(study.render(816, 0, 199, 0, span))
        self.assertEqual(study.classify(study.single(tags, 120)), "consistent")
        self.assertEqual(study.classify(study.single(tags, 120, 3)), "uncertain")
        for error in (-1, 120, np.inf, np.nan):
            with self.subTest(error=error), self.assertRaises(Retry):
                study.single(tags, 120, error)

    def test_unsupported_or_reversed_intervals_never_pass(self):
        for interval in [(np.nan, 1), (1, np.inf), (0, 1), (1.1, 0.9)]:
            with self.subTest(interval=interval), self.assertRaises(Retry):
                study.classify(interval)
