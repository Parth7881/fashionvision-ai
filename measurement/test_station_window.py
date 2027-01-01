"""Synthetic checks for the station window bound to later body boxes.

Pixels never verify depth. These tests only pin the column bookkeeping
around the existing floor checks: no camera, no files, no network.
"""

import unittest

import cv2
import numpy as np

from measurement.capture import DEPTH_FAILURES, Session
from measurement.floor_pixels import MAX_AGE_MS, FloorReference
from measurement.station import Retry, read_scale

HEIGHT, WIDTH = 400, 240
TAGS = {10: (25, 320), 11: (25, 200), 12: (25, 80)}


def background():
    """1 px vertical stripes, so every column pair carries full contrast."""
    x = np.indices((HEIGHT, WIDTH))[1]
    tile = 90 + 140 * (x % 2)
    return np.repeat(tile.astype(np.uint8)[:, :, None], 3, axis=2)


def standing(empty, left, right, bottom):
    """Opaque legs ending on the inferred floor row. Nothing below it."""
    image = empty.copy()
    image[bottom - 80 : bottom + 1, left:right] = 20
    return image


def drift(image, dx, dy=0):
    matrix = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(
        image, matrix, (WIDTH, HEIGHT), borderMode=cv2.BORDER_REPLICATE
    )


def brighter(image, step=24):
    """A global gain above WEAK, so the illumination control must veto it."""
    return np.clip(image.astype(np.int16) + step, 0, 255).astype(np.uint8)


class StationWindowTest(unittest.TestCase):
    def setUp(self):
        self.empty = background()
        scale = read_scale(TAGS)
        self.bottom = round(scale.floor_y)
        self.px_cm = scale.px_cm
        # Guard the synthetic geometry. A tape change should fail loudly
        # here instead of making every assertion below vacuous.
        self.assertTrue(2 <= self.px_cm <= 6, self.px_cm)
        self.assertTrue(300 < self.bottom < HEIGHT - 3 * self.px_cm, self.bottom)
        self.reference = FloorReference(self.empty, TAGS, 0, patterned=True)

    def preflight(self, left, right, image=None, ms=100, tags=TAGS):
        self.reference.check_station(
            self.empty if image is None else image, tags, ms, left, right
        )

    def body_check(self, left, right, image=None, ms=4000, tags=TAGS):
        if image is None:
            image = standing(self.empty, left, right, self.bottom)
        self.reference.check(
            image, tags, ms, left, self.bottom, right - left, self.px_cm
        )

    def assertRetry(self, reason, call, *args, **kwargs):
        with self.assertRaises(Retry) as caught:
            call(*args, **kwargs)
        self.assertEqual(str(caught.exception), reason)

    def test_default_without_preflight_is_unchanged(self):
        """With no station call, check stays unbounded wherever the body is."""
        self.body_check(92, 148)
        self.body_check(40, 90, ms=4100)
        self.assertEqual(self.reference.checks, 2)

    def test_exact_fit(self):
        self.preflight(92, 148)
        self.body_check(92, 148)
        self.assertEqual(self.reference.checks, 1)

    def test_both_edges(self):
        self.preflight(92, 148)
        for box in ((91, 148), (92, 149), (91, 149)):
            with self.subTest(box=box):
                self.assertRetry("floor_window", self.body_check, *box)
        # Rejected before any comparison, so no shopper check is counted.
        self.assertEqual(self.reference.checks, 0)
        self.body_check(93, 147)
        self.assertEqual(self.reference.checks, 1)

    def test_failed_preflight_fails_closed(self):
        """An expired station attempt must not degrade to the old default."""
        self.assertRetry(
            "floor_reference", self.preflight, 92, 148, ms=MAX_AGE_MS + 1
        )
        self.assertRetry("floor_window", self.body_check, 92, 148)
        # An explicit new station attempt re-arms the window; check() alone does not.
        self.preflight(92, 148)
        self.body_check(92, 148)
        self.assertEqual(self.reference.checks, 1)

    def test_failed_recheck_discards_the_bound_window(self):
        self.preflight(80, 160)
        self.body_check(92, 148)
        self.assertRetry(
            "floor_reference",
            self.preflight,
            80,
            160,
            image=brighter(self.empty),
            ms=4100,
        )
        self.assertRetry("floor_window", self.body_check, 92, 148, ms=4200)
        self.assertEqual(self.reference.checks, 1)

    def test_translation_inside_the_window(self):
        """The bound columns are sensor columns, not _views crop columns."""
        self.preflight(80, 160)
        frame = drift(standing(self.empty, 92, 148, self.bottom), 1)
        tags = {i: (x + 1, y) for i, (x, y) in TAGS.items()}
        self.body_check(93, 149, image=frame, tags=tags)
        self.assertEqual(self.reference.checks, 1)

    def test_translation_past_the_bound_edge(self):
        """One pixel of drift is rejected, never silently re-centred."""
        self.preflight(92, 148)
        frame = drift(standing(self.empty, 92, 148, self.bottom), 1)
        tags = {i: (x + 1, y) for i, (x, y) in TAGS.items()}
        self.assertRetry(
            "floor_window", self.body_check, 93, 149, image=frame, tags=tags
        )
        self.assertEqual(self.reference.checks, 0)

    def test_lighting_change_after_station(self):
        """The window neither masks nor replaces the illumination veto."""
        self.preflight(80, 160)
        frame = brighter(standing(self.empty, 92, 148, self.bottom))
        self.assertRetry("floor_reference", self.body_check, 92, 148, image=frame)
        self.assertEqual(self.reference.checks, 0)

    def test_no_camera(self):
        self.assertRetry(
            "floor_reference", FloorReference, None, TAGS, 0, patterned=True
        )
        self.assertRetry(
            "floor_reference",
            self.reference.check_station,
            None,
            TAGS,
            100,
            92,
            148,
        )
        # A station attempt with no frame binds nothing and fails closed.
        self.assertRetry("floor_window", self.body_check, 92, 148)
        # Without any station attempt, a dead frame keeps its old reason.
        blind = FloorReference(self.empty, TAGS, 0, patterned=True)
        self.assertRetry(
            "floor_reference",
            blind.check,
            np.zeros((0, 0, 3), np.uint8),
            TAGS,
            100,
            92,
            self.bottom,
            56,
            self.px_cm,
        )

    def test_side_failure_discards_front(self):
        """floor_window is a depth failure, so it invalidates the front view."""
        self.assertIn("floor_window", DEPTH_FAILURES)
        self.assertIn("floor_reference", DEPTH_FAILURES)
        session = Session()
        # Only the timestamps and the truthiness of front are read on this
        # path, so a captured front is stated directly rather than re-derived
        # from a pose. No behaviour is stubbed.
        session.front = object()
        session._front_time = 4000
        session._last_seen = 4000
        self.assertEqual(session.advance(4100, None, "floor_window"), "red_pair_depth")
        self.assertIsNone(session.front)
        self.assertEqual(session.advance(4200, None, "floor_window"), "red_floor_window")


if __name__ == "__main__":
    unittest.main()
