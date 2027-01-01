"""Only synthetic pixels. The body model supplies no independent floor truth."""

import unittest
from functools import partial

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from measurement.capture import Session
from measurement.floor_pixels import FloorReference, check_strip
from measurement.station import Retry
from measurement.test_capture import SCALE, frame, projected_sample


def scene(extension=0):
    empty = np.full((400, 240, 3), 160, dtype=np.uint8)
    image = empty.copy()
    image[300:381, 80:102] = 10
    image[300 : 381 + extension, 144:156] = 30
    return empty, image


class PixelCheck(unittest.TestCase):
    def test_clean_contact_and_detached_noise(self):
        empty, image = scene()
        image[383:390, 144:156] = 0
        check_strip(empty, image, 70, 380, 101, 2)

    @settings(derandomize=True, deadline=None, max_examples=36)
    @given(extra=st.integers(3, 8), mirror=st.booleans(), width=st.integers(3, 11))
    def test_smaller_foot_is_not_ignored(self, extra, mirror, width):
        empty, image = scene()
        image[381 : 381 + extra, 144 : 144 + width] = 30
        if mirror:
            image = image[:, ::-1].copy()
        with self.assertRaisesRegex(Retry, "floor_extension"):
            check_strip(empty, image, 70, 380, 101, 2)

    def test_weak_shadow_missing_contrast_and_partial_strip(self):
        empty, image = scene()
        image[381:390, 75:105] = 140
        for bg, current in [(empty, image), (empty, empty), (empty[:384], image[:384])]:
            with self.assertRaisesRegex(Retry, "floor_uncertain"):
                check_strip(bg, current, 70, 380, 101, 2)

    @settings(derandomize=True, deadline=None, max_examples=30)
    @given(gain=st.integers(35, 65), noise=st.integers(-3, 3))
    def test_preserved_pattern_is_a_possible_shadow_never_an_accept(self, gain, noise):
        empty, current = scene()
        patch = np.s_[381:387, 80:102]
        empty[patch] = np.tile([130, 230], 11)[None, :, None]
        current[patch] = np.rint(empty[patch].astype(float) * gain / 100 + noise)
        with self.assertRaisesRegex(Retry, "^floor_shadow_possible$"):
            check_strip(empty, current, 70, 380, 101, 2)

    def test_featureless_darkening_is_ambiguous(self):
        empty, current = scene()
        current[381:390, 75:105] = 60
        with self.assertRaisesRegex(Retry, "^floor_uncertain$"):
            check_strip(empty, current, 70, 380, 101, 2)

    def test_pattern_occlusion_reveals_a_floor_coloured_tip(self):
        empty, current = scene()
        # The uncovered floor and the shoe have the same average intensity.
        patch = np.s_[381:385, 144:156]
        current[patch] = 160
        check_strip(empty, current, 70, 380, 101, 2)
        empty[patch] = np.tile([90, 230], 6)[None, :, None]
        with self.assertRaisesRegex(Retry, "^floor_extension$"):
            check_strip(empty, current, 70, 380, 101, 2)

    def test_shadow_cannot_hide_another_foot_or_a_shifted_pattern(self):
        for shifted in (False, True):
            empty, current = scene(0 if shifted else 4)
            patch = np.s_[381:387, 80:102]
            empty[patch] = np.tile([130, 230], 11)[None, :, None]
            current[patch] = np.roll(empty[patch], int(shifted), axis=1) // 2
            with self.assertRaisesRegex(Retry, "^floor_extension$"):
                check_strip(empty, current, 70, 380, 101, 2)

    def test_marker_shift_expiry_lighting_and_malformed_reference(self):
        empty, current = scene()
        tags = {10: (25, 320), 11: (25, 200), 12: (25, 80)}
        ref = FloorReference(empty, tags, 100)
        for image, points, ms in [
            (current, {**tags, 11: (29, 200)}, 200),
            (current, tags, 30101),
            (current, tags, 100),
            (current + 30, tags, 200),
            (current[:-1], tags, 200),
            (current, {}, 200),
        ]:
            with self.assertRaisesRegex(Retry, "floor_reference"):
                ref.check(image, points, ms, 70, 380, 101, 2)
        ref.check(current, tags, 200, 70, 380, 101, 2)

    def test_signal_is_independent_of_biased_landmarks(self):
        from measurement.capture import inspect_pose

        for side in (False, True):
            pts, mask = projected_sample(5, side)
            mask[381:] = 0
            for i in (31, 32):
                pts[i].y -= 3 / 400
            plain = inspect_pose([pts], mask, SCALE)
            self.assertEqual(plain.height_cm, 172.5)
            empty, image = scene(4)
            with self.assertRaisesRegex(Retry, "floor_extension"):
                inspect_pose(
                    [pts],
                    mask,
                    SCALE,
                    floor_check=partial(check_strip, empty, image),
                )

    def test_reference_or_pixel_failure_discards_bank(self):
        for reason in (
            "floor_reference",
            "floor_texture",
            "floor_extension",
            "floor_uncertain",
            "floor_shadow_possible",
        ):
            session = Session()
            front = frame()
            for t in range(0, 3700, 100):
                session.advance(t, front)
            self.assertIsNotNone(session.front)
            self.assertEqual(session.advance(3700, None, reason), "red_pair_depth")
            self.assertIsNone(session.front)
            self.assertIsNone(session.height_cm)
