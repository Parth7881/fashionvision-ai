import unittest

from measurement.raw_depth_review import Sample, review


class RawDepthReviewTest(unittest.TestCase):
    def test_reprojected_frames_cannot_hide_error(self):
        frames = [Sample(i, 1, 2000, 255) for i in range(1, 31)]
        frames.append(Sample(31, 31, 2050, 255))
        result = review(frames, reference_mm=2000)
        self.assertEqual(result["observations"], 2)
        self.assertEqual(result["excluded"], {"repeated_depth": 29})
        self.assertEqual(result["mean_absolute_error_mm"], 25)
        self.assertEqual(result["max_absolute_error_mm"], 50)
        self.assertFalse(result["sizing_enabled"])

    def test_invalid_pixel_cannot_be_recovered_by_reprojection(self):
        result = review(
            [
                Sample(10, 10, 0, 0),
                Sample(11, 10, 2000, 255),
                Sample(12, 12, 2000, 0),
                Sample(13, None, None, None),
            ],
            reference_mm=2000,
        )
        self.assertEqual(result["observations"], 0)
        self.assertEqual(
            result["excluded"],
            {"invalid_pixel": 2, "repeated_depth": 1, "unavailable": 1},
        )
        self.assertIsNone(result["mean_absolute_error_mm"])
        self.assertIsNone(result["mean_signed_error_mm"])
        self.assertIsNone(result["max_absolute_error_mm"])

    def test_stale_first_sample_and_out_of_order_input(self):
        result = review(
            [
                Sample(20, 18, 900, 255),
                Sample(21, 21, 2010, 255),
                Sample(21, 21, 2010, 255),
                Sample(19, 19, 900, 255),
                Sample(22, 20, 900, 255),
                Sample(23, 23, 1990, 1),
            ],
            reference_mm=2000,
        )
        self.assertEqual(result["observations"], 2)
        self.assertEqual(result["excluded"], {"unmatched_depth": 2, "old_frame": 2})
        self.assertEqual(result["mean_signed_error_mm"], 0)
        self.assertEqual(result["mean_absolute_error_mm"], 10)

    def test_empty_input_cannot_look_like_zero_error(self):
        report = review([], reference_mm=1000)
        self.assertIsNone(report["mean_absolute_error_mm"])
        self.assertEqual(report["frames"], 0)

    def test_reject_corrupt_or_partial_input(self):
        for bad in (
            Sample(0, 0, 2000, 255),
            Sample(2, 3, 2000, 255),
            Sample(1, None, 2000, 255),
            Sample(1, 1, None, 255),
            Sample(1, 1, 65536, 255),
            Sample(1, 1, -1, 255),
            Sample(1, 1, 2000, 256),
            Sample(1, 1, 2000, True),
            Sample(1, 1, 2000, -1),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                review([bad], reference_mm=2000)

    def test_reference_is_independent_and_required(self):
        for ref in (0, -1, True, float("nan"), float("inf"), None):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                review([], reference_mm=ref)
