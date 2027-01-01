import unittest
from dataclasses import replace
from types import SimpleNamespace

import cv2
import numpy as np

from measurement import capture as c
from measurement.depth import Survey
from measurement.station import Retry, Scale

SCALE = Scale(2, 380, 25)


def sample(side=False):
    # Synthetic 240 x 400 frame. Shoe bottoms at y=380, crown at y=40.
    pts = [
        SimpleNamespace(x=0.5, y=0.5, visibility=0.98, presence=0.99) for _ in range(33)
    ]
    for idx, x, y in (
        (0, 144 if side else 120, 65),
        (11, 125 if side else 158, 105),
        (12, 115 if side else 82, 105),
        (23, 124 if side else 148, 195),
        (24, 116 if side else 92, 195),
        (25, 130, 280),
        (26, 110, 280),
        (27, 133, 362),
        (28, 107, 362),
        (29, 133, 375),
        (30, 107, 375),
        (31, 139, 379),
        (32, 101, 379),
    ):
        pts[idx].x = x / 240
        pts[idx].y = y / 400
    mask = np.zeros((400, 240), dtype=np.float32)
    mask[40:381, 70:171] = 1
    return pts, mask


def frame(side=False):
    points, mask = sample(side)
    return c.inspect_pose([points], mask, SCALE)


def projected_sample(gap_cm, side=False):
    """Level pinhole fixture. Tape at 204 cm, lens 74 cm, horizon row 232."""
    points, mask = sample(side)
    ratio = 204 / (204 - gap_cm)
    for p in points:
        p.x = 0.5 + ratio * (p.x - 0.5)
        p.y = 0.58 + ratio * (p.y - 0.58)
    transform = np.array([[ratio, 0, 120 * (1 - ratio)], [0, ratio, 232 * (1 - ratio)]])
    return points, cv2.warpAffine(mask, transform, (240, 400), flags=cv2.INTER_NEAREST)


class CaptureTest(unittest.TestCase):
    def test_surveyed_line_both_views_and_incorrect_depth(self):
        for gap in (5, 10, 15):
            for side in (False, True):
                with self.subTest(gap=gap, side=side):
                    pts, mask = projected_sample(gap, side)
                    obs = c.inspect_pose(
                        [pts], mask, SCALE, survey=Survey(74, 204, 204 - gap)
                    )
                    self.assertEqual(obs.view, "side" if side else "front")
                    self.assertAlmostEqual(obs.height_cm, 170, delta=0.5)
                    with self.assertRaisesRegex(Retry, "floor"):
                        c.inspect_pose([pts], mask, SCALE, survey=Survey(74, 204, 204))

    def test_invisible_projected_floor_is_not_a_valid_survey(self):
        pts, mask = sample()
        with self.assertRaisesRegex(Retry, "depth_geometry"):
            c.inspect_pose([pts], mask, SCALE, survey=Survey(74, 204, 100))

    def test_unsurveyed_depth_failure_before_countdown(self):
        for gap in (-10, -5, 5, 10, 15):
            for side in (False, True):
                with self.subTest(gap=gap, side=side):
                    pts, mask = projected_sample(gap, side)
                    with self.assertRaisesRegex(Retry, "floor"):
                        c.inspect_pose([pts], mask, SCALE)

    def test_floor_failure_invalidates_a_captured_front(self):
        for reason in (
            "floor_tight",
            "floor",
            "foot_contact",
            "depth_geometry",
            "depth_resolution",
            "tape_missing",
            "tape_geometry",
        ):
            with self.subTest(reason=reason):
                s = c.Session()
                front = frame()
                for t in range(0, 3700, 100):
                    s.advance(t, front)
                self.assertEqual(s.advance(3700, None, reason), "red_pair_depth")
                self.assertIsNone(s.front)
                side = frame(True)
                for t in range(3800, 5200, 100):
                    self.assertEqual(s.advance(t, side), "red_face_front")
                self.assertIsNone(s.height_cm)
                for t in range(5200, 8900, 100):
                    s.advance(t, front)
                self.assertIsNotNone(s.front)
                for t in range(8900, 10000, 100):
                    s.advance(t, side)
                self.assertEqual(s.height_cm, 170)

    def test_changed_survey_invalidates_pair_even_for_identical_projection(self):
        s = c.Session()
        front = frame()
        for t in range(0, 3700, 100):
            s.advance(t, front)
        pts, mask = sample(side=True)
        side = c.inspect_pose([pts], mask, SCALE, survey=Survey(74, 204, 204))
        self.assertEqual(s.advance(3700, side), "red_pair_changed")
        self.assertIsNone(s.front)
        self.assertIsNone(s.height_cm)

    def test_heel_below_truncated_mask_cannot_authorize_capture(self):
        pts, mask = projected_sample(10)
        mask[381:, :] = 0
        with self.assertRaisesRegex(Retry, "foot_contact"):
            c.inspect_pose([pts], mask, SCALE)

    def test_missing_heel_evidence_abstains(self):
        pts, mask = sample(side=True)
        pts[29].visibility = 0.1
        self.assertEqual(c.inspect_pose([pts], mask, SCALE).view, "side")
        pts[30].visibility = 0.1
        with self.assertRaisesRegex(Retry, "foot_contact"):
            c.inspect_pose([pts], mask, SCALE)

    def test_foot_index_below_cropped_mask_with_plausible_heels(self):
        for side in (False, True):
            pts, mask = projected_sample(5, side)
            mask[381:] = 0
            self.assertLess(pts[29].y * 400, 380)
            self.assertGreater(pts[31].y * 400, 382)
            with self.assertRaisesRegex(Retry, "foot_contact"):
                c.inspect_pose([pts], mask, SCALE)

    def test_one_visible_heel_and_foot_index_must_belong_to_same_foot(self):
        pts, mask = sample(side=True)
        pts[29].visibility = 0.1
        pts[31].visibility = 0.1
        self.assertEqual(c.inspect_pose([pts], mask, SCALE).view, "side")
        pts[31].visibility = 0.98
        pts[32].visibility = 0.1
        with self.assertRaisesRegex(Retry, "foot_contact"):
            c.inspect_pose([pts], mask, SCALE)

    def test_legacy_placeholder_forefeet_cannot_confirm_the_mask(self):
        # The original synthetic fixture left points 31 and 32 at mid-frame.
        for side in (False, True):
            pts, mask = projected_sample(5, side)
            mask[381:] = 0
            for idx in (31, 32):
                pts[idx].x = 0.5
                pts[idx].y = 0.58 + (0.5 - 0.58) * 204 / 199
            with self.assertRaisesRegex(Retry, "foot_contact"):
                c.inspect_pose([pts], mask, SCALE)

    def test_single_start(self):
        self.assertTrue(hasattr(c, "Session"))
        session = c.Session()
        front = frame()
        side = frame(True)
        steps = [session.advance(i * 100, front) for i in range(47)]
        self.assertEqual(
            [s for s in steps if s.startswith("capture")], ["capture_front"]
        )
        self.assertEqual(
            {s for s in steps if s.startswith("green")},
            {"green_3", "green_2", "green_1"},
        )
        self.assertEqual(steps[-1], "turn_side")
        self.assertIsNone(session.height_cm)
        out = [session.advance(i * 100, side) for i in range(47, 66)]
        self.assertEqual(out.count("capture_side"), 1)
        self.assertEqual(out[-1], "complete")
        self.assertAlmostEqual(session.height_cm, 170, delta=0.5)

    def test_missing_reference_and_dropped_frames_reset_countdown(self):
        s = c.Session()
        front = frame()
        for i in range(34):
            s.advance(i * 100, front)
        self.assertEqual(s.advance(3400, None, "tape_missing"), "red_tape_missing")
        self.assertEqual(s.advance(3500, front), "red_hold")
        self.assertEqual(s.advance(8000, front), "red_hold")
        self.assertIsNone(s.front)
        with self.assertRaises(ValueError):
            s.advance(8000, front)

    def test_side_cannot_be_first_or_unstable(self):
        s = c.Session()
        side = frame(True)
        for t in range(0, 6000, 100):
            self.assertEqual(s.advance(t, side), "red_face_front")
        front = frame()
        for t in range(6000, 10200, 100):
            s.advance(t, front)
        for t in range(10200, 12500, 100):
            x = side.center_cm + 12 * (t % 200 == 0)
            self.assertNotEqual(
                s.advance(t, replace(side, center_cm=x)), "capture_side"
            )
        self.assertIsNone(s.height_cm)

    def test_changed_scale_or_height_rejects_pair(self):
        for bad in [
            replace(frame(True), height_cm=157),
            replace(frame(True), scale=Scale(2.5, 380, 25)),
            replace(frame(True), scale=Scale(2, 380, 48)),
        ]:
            s = c.Session()
            front = frame()
            for t in range(0, 4100, 100):
                s.advance(t, front)
            self.assertEqual(s.advance(4100, bad), "red_pair_changed")
            self.assertIsNone(s.height_cm)
            self.assertIsNone(s.front)

    def test_person_count_and_bad_landmarks(self):
        pts, mask = sample()
        for people in ([], [pts, pts]):
            with self.assertRaisesRegex(Retry, "one_person"):
                c.inspect_pose(people, mask, SCALE)
        for attr, value in [("visibility", 0.04), ("x", np.nan), ("y", -0.2)]:
            pts, mask = sample()
            setattr(pts[0], attr, value)
            with self.assertRaises(Retry):
                c.inspect_pose([pts], mask, SCALE)

    def test_reset_pair_on_missing_person_or_large_gap(self):
        front = frame()
        for when, observation, reason, expected in [
            (3700, None, "one_person", "red_pair_lost"),
            (4800, frame(True), "", "red_pair_lost"),
            (18700, frame(True), "", "red_pair_timeout"),
        ]:
            session = c.Session()
            for t in range(0, 3700, 100):
                session.advance(t, front)
            self.assertIsNotNone(session.front)
            self.assertEqual(session.advance(when, observation, reason), expected)
            self.assertIsNone(session.front)
            self.assertEqual(session.advance(when + 100, frame(True)), "red_face_front")

    def test_back_is_not_a_front_view(self):
        pts, mask = sample()
        for i, j in ((11, 12), (23, 24)):
            pts[i], pts[j] = pts[j], pts[i]
        with self.assertRaisesRegex(Retry, "orientation"):
            c.inspect_pose([pts], mask, SCALE)

    def test_unstable_stance(self):
        for side in (False, True):
            for i, axis, value in [(25, "y", 0.46), (27, "x", 0.98), (28, "y", 0.7)]:
                pts, mask = sample(side)
                setattr(pts[i], axis, value)
                with self.assertRaisesRegex(Retry, "stand_upright"):
                    c.inspect_pose([pts], mask, SCALE)

    def test_clipped_silhouette_or_off_line(self):
        pts, mask = sample()
        for broken in (np.zeros_like(mask), np.ones_like(mask), mask * np.nan):
            with self.assertRaises(Retry):
                c.inspect_pose([pts], broken, SCALE)
        with self.assertRaisesRegex(Retry, "floor"):
            c.inspect_pose([pts], mask, Scale(2, 350, 25))

    def test_tilt_or_ambiguous_pose(self):
        pts, mask = sample()
        pts[11].y = 0.4
        with self.assertRaises(Retry):
            c.inspect_pose([pts], mask, SCALE)
        pts, mask = sample()
        pts[11].x = 0.54
        pts[12].x = 0.46
        with self.assertRaises(Retry):
            c.inspect_pose([pts], mask, SCALE)
