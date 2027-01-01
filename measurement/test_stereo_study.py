"""Independent small controls for the public stereo experiment."""

import unittest

import numpy as np

from measurement import stereo_study as study


class StereoTests(unittest.TestCase):
    def setUp(self):
        # 1000 px focal length, 100 mm baseline and 10 px principal shift.
        # A point 2 m away at +20 cm vertically lands at row 300.
        self.camera = study.Camera(640, 400, 1000, 320, 200, 10, 100, 64)

    def test_depth_offset_and_independent_triangulation(self):
        for depth, disparity in [(2000, 40), (1250, 70)]:
            expected = (depth, depth / 10)
            actual = study.location(self.camera, 300, disparity)
            np.testing.assert_allclose(actual, expected)
            reference = study.reference(self.camera, 360, 300, disparity)
            np.testing.assert_allclose(reference, expected, atol=1e-8)

    def test_bad_baseline_passes_round_trip(self):
        left = np.full((12, 80), 40.0)
        match = study.checked(left, left, 60, 6)
        self.assertEqual(match, 40)
        self.assertAlmostEqual(study.location(self.camera, 300, match, 1.03)[0], 2060)

    def test_ambiguous_or_missing_matches(self):
        left = np.full((12, 80), 40.0)
        right = left.copy()
        right[6, 20] = 38.9
        self.assertIsNone(study.checked(left, right, 60, 6))
        self.assertIsNone(study.checked(left, left, 10, 6))
        self.assertIsNone(study.checked(left, left, 60, 0))
        for value in (-1, np.inf, np.nan, 45):
            changed = left.copy()
            changed[4, 58:63] = value
            self.assertIsNone(study.checked(changed, left, 60, 6))
            changed[6, 60] = value
            self.assertIsNone(study.checked(changed, left, 60, 6))

    def test_pfm_bottom_up_preserves_disparity_units(self):
        raw = b"Pf\n2 2\n-0.003922\n" + np.array([8, 4, 2, np.inf], "<f4").tobytes()
        np.testing.assert_equal(study.read_pfm(raw, 2, 2), [[2, np.inf], [8, 4]])
        for bad in (raw[:-1], raw + b"X", raw.replace(b"2 2", b"1 4")):
            with self.assertRaises(ValueError):
                study.read_pfm(bad, 2, 2)

    def test_unavailable_reference_and_rejected_are_separate(self):
        counts = study.score([2000, 2000, None, 2000], [2020, 2021, 2020, None])
        self.assertEqual(counts["planned"], 4)
        self.assertEqual(counts["no_reference"], 1)
        self.assertEqual(counts["refused"], 1)
        self.assertEqual(counts["within"], 1)
        self.assertEqual(counts["outside"], 1)
        self.assertEqual(counts["mae_mm"], 20.5)
        self.assertIsNone(study.score([None], [None])["mae_mm"])

    def test_missing_endpoints_do_not_become_zero(self):
        self.assertEqual(study.span((2000, -500), (2000, 300)), 800)
        self.assertIsNone(study.span((2000, -500), None))
        for invalid in (-1, None, np.inf, np.nan):
            self.assertIsNone(study.location(self.camera, 300, invalid))
            self.assertIsNone(study.reference(self.camera, 360, 300, invalid))

    def test_grid_has_no_repeated_rays(self):
        pairs = study.rays(self.camera)
        self.assertEqual(len(pairs), 45)
        self.assertEqual(len({point for pair in pairs for point in pair}), 90)

    def test_forward_and_reverse_recover_known_pixel_shift(self):
        rng = np.random.default_rng(302)
        left = rng.integers(0, 256, (400, 640), dtype=np.uint8)
        right = np.zeros_like(left)
        right[:, :-40] = left[:, 40:]
        forward, reverse = study.matches(left, right, self.camera)
        for x, y in ((160, 80), (320, 200), (530, 300)):
            self.assertAlmostEqual(
                study.checked(forward, reverse, x, y), 40, delta=0.15
            )
        self.assertIsNone(study.checked(forward, reverse, 20, 200))
        with self.assertRaises(ValueError):
            study.matches(left, right[:-1], self.camera)

    def test_same_pixels_cannot_establish_baseline(self):
        # Physically different scenes with exactly the same rectified pixels.
        for baseline, distance, span in ((180, 1800, 720), (189, 1890, 756)):
            self.assertEqual(1000 * baseline / distance - 10, 90)
            self.assertEqual(1000 * span / distance, 400)
        self.assertGreater(1890 - 1800, 2 * study.BAND_MM)

    def test_fixture_bytes_are_bound_to_the_scene(self):
        from unittest.mock import patch

        with (
            patch.object(study.Path, "read_bytes", return_value=b"swapped image"),
            self.assertRaisesRegex(ValueError, "fixture mismatch"),
        ):
            study.asset("Recycle-perfect", "im0.png")
