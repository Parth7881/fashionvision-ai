"""Synthetic controls for the optional patterned-floor experiment."""

import unittest

import cv2
import numpy as np

from measurement.depth import Survey
from measurement.floor_pixels import FloorReference
from measurement.floor_study import BANDS, TAGS, Trial, background, run_pair, score
from measurement.station import Retry


class FloorStudyTest(unittest.TestCase):
    def test_station_motion_and_exposure_before_any_pose(self):
        empty = background("stripe")
        ref = self.strict(empty, TAGS, 0)
        # Fractional drift can smear narrow stripes even when tag movement
        # is small enough to round to zero. Do not approve on tags alone.
        for dx, light, blocked in [
            (0, -12, False),
            (1, 12, False),
            (0, 24, True),
            (0.25, 0, True),
            (0.5, 0, True),
            (2, 0, True),
        ]:
            with self.subTest(dx=dx, light=light):
                frame = cv2.warpAffine(
                    empty,
                    np.float32([[1, 0, dx], [0, 1, 0]]),
                    (240, 400),
                    borderMode=cv2.BORDER_REPLICATE,
                )
                frame = (frame.astype(np.int16) + light).astype(np.uint8)
                tags = {i: (x + dx, y) for i, (x, y) in TAGS.items()}
                if blocked:
                    with self.assertRaisesRegex(Retry, "floor_reference"):
                        ref.check_station(frame, tags, 100, 70, 171)
                else:
                    ref.check_station(frame, tags, 100, 70, 171)
        self.assertEqual(ref.checks, 0)

    def test_station_obstruction_and_surveyed_floor(self):
        empty = background("stripe")
        ref = self.strict(empty, TAGS, 0)
        now = empty.copy()
        now[381:385, 80:110] = 0
        with self.assertRaisesRegex(Retry, "floor_uncertain"):
            ref.check_station(now, TAGS, 100, 70, 171)
        # A surveyed standing line is lower in the frame. Test that strip.
        survey = Survey(74, 204, 194)
        ref.check_station(now, TAGS, 100, 70, 171, survey=survey)
        now[389:394, 80:110] = 0
        with self.assertRaisesRegex(Retry, "floor_uncertain"):
            ref.check_station(now, TAGS, 100, 70, 171, survey=survey)

    def test_station_invalid_window_stale_and_missing_tags(self):
        empty = background("stripe")
        ref = self.strict(empty, TAGS, 0)
        for left, right in ((20, 60), (-1, 33), (50, 50), (60, 241), (60, 239)):
            with self.assertRaises(Retry):
                ref.check_station(empty, TAGS, 120, left, right)
        with self.assertRaisesRegex(Retry, "floor_reference"):
            ref.check_station(empty, TAGS, 30001, 70, 171)
        with self.assertRaisesRegex(Retry, "tape_missing"):
            ref.check_station(empty, {}, 120, 70, 171)

    def test_separate_retry_and_error_outcomes(self):
        case = Trial("flat", "steady", (0, 0), "aligned")
        self.assertEqual(score(case, None), "aligned_retry")
        self.assertEqual(score(case, 172.5), "wrong_height")
        with self.assertRaises(ValueError):
            score(case, np.nan)

    def test_flat_matching_tip_must_not_pass_strict_mode(self):
        case = Trial("flat", "steady", (0, 0), "matching_tip")
        self.assertEqual(run_pair(case)[0], 172.5)
        self.assertEqual(run_pair(case, self.strict)[0:2], (None, "floor_texture"))

    @staticmethod
    def strict(*args):
        return FloorReference(*args, patterned=True)

    def test_consistent_pixel_shift_preserves_height_and_rejects_occlusion(self):
        for shift in [(0, 0), (1, 0), (0, -1), (-1, 1)]:
            for light in ("steady", "bright", "dim"):
                for case in ("aligned", "dark_tip", "matching_tip"):
                    trial = Trial("stripe", light, shift, case)
                    with self.subTest(trial=trial):
                        height, reason, _ = run_pair(trial, self.strict)
                        if case == "aligned":
                            self.assertEqual(height, 170.0, reason)
                        else:
                            self.assertIsNone(height, reason)

    def test_excess_movement_light_change_and_shadow_do_not_pass(self):
        for light, shift in (
            ("over_limit", (0, 0)),
            ("shadow", (0, 0)),
            ("steady", (2, 0)),
        ):
            trial = Trial("stripe", light, shift, "aligned")
            with self.subTest(trial=trial):
                self.assertIsNone(run_pair(trial, self.strict)[0])

    def test_tag_motion_alone_cannot_authorize_translation(self):
        empty = background("stripe")
        current = empty.copy()
        current[300:381, 85:105] = 20
        ref = self.strict(empty, TAGS, 0)
        for offsets in ((1, 1, 1), (0, 1, 0), (0.5, 0.5, 0.5)):
            moved = {k: (x + dx, y) for (k, (x, y)), dx in zip(TAGS.items(), offsets)}
            with self.assertRaisesRegex(Retry, "floor_reference"):
                ref.check(current, moved, 100, 70, 380, 101, 2)
        for x in (65, 173):
            changed = current.copy()
            changed[381:387, x : x + 3] = 0
            with self.assertRaisesRegex(Retry, "floor_reference"):
                ref.check(changed, TAGS, 200, 70, 380, 101, 2)

    def test_uniform_patch_under_shoes_even_with_patterned_edges(self):
        empty = background("stripe")
        empty[381:387, 90:112] = 160
        current = empty.copy()
        current[300:381, 90:112] = 20
        with self.assertRaisesRegex(Retry, "floor_texture"):
            self.strict(empty, TAGS, 0).check(current, TAGS, 200, 70, 380, 101, 2)

    def test_matching_first_row_does_not_hide_later_occlusion(self):
        # With phase 0 the first row is identical to the tip.
        for floor in BANDS[:3]:
            for case in ("aligned", "matching_tip"):
                trial = Trial(floor, "steady", (1, 0), case)
                with self.subTest(trial=trial):
                    height, reason, _ = run_pair(trial, self.strict)
                    if case == "aligned":
                        self.assertEqual(height, 170, reason)
                    else:
                        self.assertIsNone(height)

    def test_first_centimetre_is_indistinguishable_for_both_placements(self):
        # Phase 3 has two flat rows at intensity 160. A 3 cm step moves the
        # bottom only two pixels in this projection. Refuse the station for
        # both cases rather than accepting an unobservable matching tip.
        for case in ("aligned", "matching_tip"):
            trial = Trial("band3", "steady", (0, 0), case, 3)
            with self.subTest(case=case):
                self.assertEqual(
                    run_pair(trial, self.strict)[:2], (None, "floor_texture")
                )
