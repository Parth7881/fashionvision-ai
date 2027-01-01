import math
import unittest
from dataclasses import replace

from measurement.girth_study import (
    Attempt,
    Section,
    compare,
    estimate,
    provider_mm,
    study,
)


def view(side, pixels, pitch=1):
    return Section(
        pair=1,
        side=side,
        site="waistGirth",
        mask=bytes([0] + [1] * pixels + [0]),
        pitch_mm=pitch,
        verified=True,
        clear=True,
    )


class GeometryTest(unittest.TestCase):
    def test_circle_uses_each_views_scale_and_inclusive_pixel_count(self):
        result = estimate(view("front", 150, 2), view("right", 300))
        self.assertAlmostEqual(result, 300 * math.pi, places=7)

    def test_different_contours_are_indistinguishable_from_the_same_spans(self):
        result = study()
        self.assertLess(result["ellipse"]["mae_mm"], 0.001)
        self.assertGreater(result["stadium"]["mae_mm"], 10)
        self.assertGreater(result["rounded_rectangle"]["mae_mm"], 50)
        self.assertEqual(result["ambiguous_groups"], result["groups"])
        self.assertGreater(result["groups"], 0)
        self.assertEqual(result["blocked_predictions"], 0)
        self.assertEqual(result["blocked_attempts"], 8)
        self.assertEqual(result["tolerance"]["accepted"], 12)
        self.assertEqual(result["tolerance"]["within_10mm"], 4)
        self.assertEqual(result["tolerance"]["within_per_attempt"], 1 / 3)
        # In every group the extreme perimeters differ by over 2 * 10 mm.
        self.assertGreater(result["min_required_margin_mm"], 10)

    def test_same_spans_cross_the_synthetic_trouser_chart_limit(self):
        # Independent control for the v2 rejection test in mobile/tool/test_loopback.py.
        ellipse = estimate(view("front", 300), view("right", 210))
        stadium = 180 + 210 * math.pi
        self.assertEqual(round(ellipse / 10, 3), 80.736)
        self.assertEqual(round(stadium / 10, 3), 83.973)
        self.assertTrue(800 <= ellipse <= 830 < stadium)

    def test_missing_independence_or_compromised_section_refuses(self):
        front, right = view("front", 300), view("right", 200)
        for field, invalid in (
            ("verified", False),
            ("verified", 1),
            ("clear", False),
            ("pair", 2),
            ("pair", True),
            ("side", "front"),
            ("site", "hipGirth"),
            ("pitch_mm", 0),
            ("pitch_mm", True),
            ("pitch_mm", float("nan")),
            ("pitch_mm", float("inf")),
            ("mask", b""),
            ("mask", bytes(90)),
            ("mask", bytes([0, 1, 1])),
            ("mask", bytes([1, 1, 0])),
            ("mask", bytes([0, 1, 0, 1, 0])),
            ("mask", bytes([0, 255, 0])),
        ):
            with self.subTest(field=field, value=invalid):
                self.assertIsNone(estimate(front, replace(right, **{field: invalid})))
        self.assertIsNone(estimate(replace(front, verified=False), right))
        self.assertIsNone(estimate(right, front))
        self.assertIsNone(estimate(front, None))


class ComparisonTest(unittest.TestCase):
    def setUp(self):
        self.first = Attempt(1, 1, "heldout", "waistGirth", 800, 805, 810, 790)

    def test_provider_is_explicit_mm_and_does_not_use_input_height(self):
        waist = {"name": "waistGirth", "value": 812.5, "unit": "mm"}
        self.assertEqual(provider_mm([waist], "waistGirth"), 812.5)
        self.assertIsNone(provider_mm([waist], "hipGirth"))
        for data in (
            [waist, waist],
            [dict(waist, unit="cm")],
            [dict(waist, value=True)],
            [dict(waist, value=float("nan"))],
            [dict(waist, value=0)],
            [dict(waist, id="extra")],
        ):
            with self.assertRaises(ValueError):
                provider_mm(data, "waistGirth")
        with self.assertRaises(ValueError):
            provider_mm([dict(waist, name="height")], "height")

    def test_matched_errors_and_missing_attempts(self):
        report = compare(
            [
                self.first,
                replace(
                    self.first, attempt=2, local_mm=900, photo_mm=None, stats_mm=800
                ),
                replace(
                    self.first, subject=2, local_mm=None, photo_mm=830, stats_mm=None
                ),
                replace(self.first, subject=3, split="calibration", local_mm=1400),
            ]
        )["waistGirth"]
        self.assertEqual(report["local"]["mae_mm"], 52.5)
        self.assertEqual(report["local"]["subjects_without_result"], 1)
        self.assertEqual(report["photoScan"]["refused"], 1)
        self.assertEqual(report["photoScan"]["bias_mm"], 10)
        self.assertEqual(report["photoScan"]["subject_mae_mm"], 20)
        self.assertEqual(report["matched"]["attempts"], 1)
        self.assertEqual(report["matched"]["local"]["mae_mm"], 5)
        self.assertEqual(report["matched"]["photoScan"]["mae_mm"], 10)
        self.assertEqual(report["matched"]["statsEstimations"]["mae_mm"], 10)

    def test_missing_provider_is_not_counted_as_zero_error(self):
        row = replace(self.first, photo_mm=None, stats_mm=None)
        report = compare([row])["waistGirth"]
        self.assertEqual(report["matched"]["attempts"], 0)
        self.assertIsNone(report["matched"]["local"]["mae_mm"])
        self.assertIsNone(report["photoScan"]["mae_mm"])
        self.assertEqual(report["photoScan"]["coverage"], 0)

    def test_tolerance_includes_reference_error_refusals_and_repeat_failures(self):
        cases = [
            replace(self.first, local_mm=808.9),
            replace(self.first, attempt=2, local_mm=791.09),
            replace(self.first, subject=2, local_mm=None),
            replace(self.first, subject=3, local_mm=791.1),
            replace(self.first, subject=4, split="calibration"),
        ]
        report = compare(cases, reference_bound_mm=1.1)["waistGirth"]
        self.assertEqual(report["local"]["within_10mm"], 2)
        self.assertEqual(report["local"]["within_per_attempt"], 0.5)
        self.assertEqual(report["local"]["subjects_all_within"], 1)
        self.assertEqual(report["subjects"], 3)
        self.assertEqual(report["matched"]["local"]["within_per_attempt"], 2 / 3)
        self.assertEqual(report["photoScan"]["within_10mm"], 0)

    def test_unknown_reference_cannot_certify_a_measurement(self):
        row = replace(self.first, local_mm=None)
        report = compare([row])["waistGirth"]
        self.assertIsNone(report["photoScan"]["within_10mm"])
        self.assertIsNone(report["photoScan"]["within_per_attempt"])
        bounded = compare([row], reference_bound_mm=0)["waistGirth"]
        self.assertEqual(bounded["photoScan"]["within_10mm"], 1)
        self.assertEqual(bounded["local"]["within_per_attempt"], 0)
        self.assertIsNone(bounded["matched"]["photoScan"]["within_per_attempt"])
        for bound in (-1, True, "0", float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                compare([row], reference_bound_mm=bound)

    def test_public_response_shape_and_sites_stay_separate(self):
        entries = [
            {"name": site, "unit": "mm", "value": value}
            for site, value in (
                ("bustGirth", 895),
                ("waistGirth", 762),
                ("hipGirth", 905),
            )
        ]
        waist = replace(self.first, stats_mm=provider_mm(entries, "waistGirth"))
        hip = replace(
            self.first,
            site="hipGirth",
            reference_mm=900,
            stats_mm=provider_mm(entries, "hipGirth"),
        )
        report = compare([waist, hip])
        self.assertEqual(report["waistGirth"]["statsEstimations"]["bias_mm"], -38)
        self.assertEqual(report["hipGirth"]["statsEstimations"]["bias_mm"], 5)
        self.assertNotIn("chest", report)

    def test_repeated_attempts_do_not_overweight_one_subject(self):
        report = compare(
            [
                self.first,
                replace(self.first, attempt=2),
                replace(self.first, subject=2, local_mm=780),
            ]
        )["waistGirth"]["local"]
        self.assertEqual(report["mae_mm"], 10)
        self.assertEqual(report["subject_mae_mm"], 12.5)

    def test_inconsistent_batches_rejected(self):
        for other in (
            self.first,
            replace(self.first, attempt=2, split="calibration"),
            replace(self.first, attempt=2, reference_mm=999),
            replace(self.first, attempt=2, site="height"),
            replace(self.first, attempt=2, stats_mm=-1),
            replace(self.first, attempt=2, photo_mm=float("inf")),
            replace(self.first, attempt=2, local_mm=True),
        ):
            with self.assertRaises(ValueError):
                compare([self.first, other])
        with self.assertRaises(ValueError):
            compare([replace(self.first, split="calibration")])
