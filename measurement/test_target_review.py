import unittest

from measurement import test_depth_counters as fixtures
from measurement.target_review import _errors, review_target

RAW = fixtures.CounterTest.empty_raw(0, 50)
CONTROL = "FV_CONTROL auto first=0,0,0,0,0,0,0,0,0 last=5,0,0,0,0,3,2,3,2"
TARGET = "FV_TARGET mm=1500 attempts=5 old=1 exact=2,2,0,40,20 delayed=2,0,-30,72,51"


def trial(target=TARGET, control=CONTROL, **kwargs):
    options = {"before_mm": 1500, "after_mm": 1500, "setup": "fixed"}
    options.update(kwargs)
    return review_target(RAW + control + "\n" + target, **options)


class TargetReviewTest(unittest.TestCase):
    def test_valid_positive_negative_and_zero_error_summaries(self):
        from itertools import combinations_with_replacement

        for ref in (1500, 2000):
            errors = (1 - ref, -21, -20, 0, 20, 21, 65535 - ref)
            for sample in combinations_with_replacement(errors, 4):
                magnitudes = list(map(abs, sample))
                within = sum(v <= 20 for v in magnitudes)
                group = (4, within, sum(sample), sum(magnitudes), max(magnitudes))
                self.assertEqual(_errors(group, ref)["within"], within)
        for impossible in ((1, 0, -1500, 1500, 1500), (1, 0, 64036, 64036, 64036)):
            with self.assertRaises(ValueError):
                _errors(impossible, 1500)

    def test_independent_magnitudes_and_missing_slots(self):
        r = trial()
        self.assertEqual(r["coverage_pct"], 10)
        self.assertEqual(r["within_planned_pct"], 5)
        self.assertEqual(r["within_used_pct"], 50)
        self.assertEqual(r["mean_absolute_error_mm"], 28)
        self.assertEqual(r["mean_signed_error_mm"], -7.5)
        self.assertEqual(r["worst_mm"], 51)
        self.assertEqual(r["delayed"]["used"], 2)
        self.assertEqual(r["unobserved_slots"], 35)
        self.assertFalse(r["sizing_enabled"])

    def test_all_missing_is_not_perfect_accuracy(self):
        r = trial(
            "FV_TARGET mm=2000 attempts=40 old=0 exact=0,0,0,0,0 delayed=0,0,0,0,0",
            CONTROL.replace("5,0,0,0,0,3,2,3,2", "50,50,0,0,0,0,0,0,0"),
            before_mm=2000,
            after_mm=2000,
            setup="assisted",
        )
        self.assertEqual(r["coverage_pct"], 0)
        self.assertEqual(r["within_planned_pct"], 0)
        self.assertIsNone(r["within_used_pct"])
        self.assertIsNone(r["mean_absolute_error_mm"])
        self.assertIsNone(r["worst_mm"])

    def test_invalid_setup_and_geometry_not_scored(self):
        for args in (
            {"before_mm": 1499},
            {"after_mm": 2000},
            {"before_mm": 1500.0},
            {"setup": "unknown"},
            {"after_mm": None},
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                trial(**args)

    def test_impossible_arithmetic_and_mixed_control(self):
        for bad in (
            TARGET + "\nextra",
            TARGET.replace("old=1", "old=2"),
            TARGET.replace("attempts=5", "attempts=4"),
            TARGET.replace("0,40,20", "0,41,20"),
            TARGET.replace("0,40,20", "0,40,19"),
            TARGET.replace("-30,72,51", "-31,72,51"),
            TARGET.replace("-30,72,51", "-30,72,50"),
            TARGET.replace("2,2,0,40,20", "2,1,0,40,20"),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                trial(bad)
        with self.assertRaises(ValueError):
            trial(control=CONTROL.replace("3,2,3,2", "3,2,2,2"))
        with self.assertRaises(ValueError):
            trial(control=CONTROL.replace("5,0,0,0,0,3,2,3,2", "50,45,0,0,0,3,2,3,2"))
