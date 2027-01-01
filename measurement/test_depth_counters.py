import unittest

from measurement.depth_counters import review, review_comparison

EARLY = (
    "frames=3 waiting=1 missing=1 late=1 repeated=0 invalid=0 fresh=0 prior=1 "
    "lag=1,0,0,0,0,0 exact=0,0,0,0,0,0,0 delayed=1,1,0,1,1,0,0"
)
ALL = (
    "frames=6 waiting=1 missing=1 late=1 repeated=1 invalid=1 fresh=1 prior=1 "
    "lag=1,0,0,0,0,0 exact=2,1,1,35,26,0,0 delayed=1,1,0,1,1,0,0"
)


def line(total=ALL, early=EARLY):
    return f"    FV_DEPTH v3 total {total} first5 {early} lastPause=NONE\n"


class CounterTest(unittest.TestCase):
    def test_processed_hits_cannot_change_raw_results(self):
        raw = self.empty_raw(25, 50)
        control = "FV_CONTROL auto first=25,0,0,0,24,0,1,0,1 last=50,0,0,0,50,0,0,0,0"
        report = review_comparison(raw + control)
        self.assertEqual(report["first_5s"]["processed"]["exact_hits"], 1)
        self.assertEqual(report["after_5s"]["processed"]["replay"], 50)
        self.assertEqual(report["total"]["fresh"], 0)
        self.assertFalse(report["sizing_enabled"])

    @staticmethod
    def empty_raw(first, rest):
        def missing(n):
            return (
                f"frames={n} waiting=0 missing={n} late=0 repeated=0 invalid=0 fresh=0 "
                "prior=0 lag=0,0,0,0,0,0 exact=0,0,0,0,0,0,0 delayed=0,0,0,0,0,0,0 "
                "exactReasons=0,0,0,0,0,0,0,0 delayedReasons=0,0,0,0,0,0,0,0 ahead=0 "
                "exactGrid=0,0,0,0,0,0,0,0,0,0 delayedGrid=0,0,0,0,0,0,0,0,0,0"
            )

        return line(missing(first + rest), missing(first)).replace("v3", "v7")

    def test_control_rejects_impossible_or_mixed_reports(self):
        raw = self.empty_raw(100, 100)
        for bad in (
            "26,26,0,0,0,0,0,0,0",
            "1,1,0,0,0,0,0,0,1",
            "1,0,0,0,1,0,0,0,0",
            "1,0,0,0,0,0,0,0,0",
            "0,0,0,0,0,0,0,0,0",
            "1,0,0,0,0,0,1,1,0",
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                review_comparison(
                    raw + f"FV_CONTROL auto first={bad} last=1,1,0,0,0,0,0,0,0"
                )
        suffix = "FV_CONTROL auto first=2,2,0,0,0,0,0,0,0 last=1,1,0,0,0,0,0,0,0"
        for data in (
            self.empty_raw(1, 1) + suffix,
            line() + suffix,
            raw + suffix + "\nextra",
        ):
            with self.assertRaises(ValueError):
                review_comparison(data)

    def test_grid_search_limit_spans_both_timing_groups(self):
        def window(n):
            return (
                f"frames={2 * n} waiting=0 missing=0 late={n} repeated=0 invalid={n} fresh=0 "
                f"prior=0 lag={n},0,0,0,0,0 exact={n},0,0,0,0,0,0 delayed={n},0,0,0,0,0,0 "
                f"exactReasons=0,0,0,0,0,{n},0,0 delayedReasons=0,0,0,0,0,{n},0,0 ahead=0 "
                f"exactGrid={n},0,0,0,0,0,0,0,{n},0 delayedGrid={n},0,0,0,0,0,0,0,{n},0"
            )

        data = line(window(7), window(2)).replace("v3", "v7")
        result = review(data)
        self.assertEqual(result["after_5s"]["exact"]["grid"]["confirmed_empty"], 5)
        for total, first in ((7, 3), (7, 1), (8, 2)):
            with self.subTest(total=total, first=first), self.assertRaises(ValueError):
                review(line(window(total), window(first)).replace("v3", "v7"))

    def test_v7_grid_is_local_to_window_and_never_scores(self):
        base = (
            "frames=1 waiting=0 missing=0 late=0 repeated=0 invalid=1 fresh=0 prior=0 "
            "lag=0,0,0,0,0,0 exact=1,0,0,0,0,0,0 delayed=0,0,0,0,0,0,0 "
            "exactReasons=0,0,0,0,0,1,0,0 delayedReasons=0,0,0,0,0,0,0,0 ahead=0 "
            "exactGrid=1,0,1,0,2,2,1,1,0,0 delayedGrid=0,0,0,0,0,0,0,0,0,0"
        )
        total = (
            base.replace("frames=1", "frames=2")
            .replace("late=0", "late=1")
            .replace("lag=0", "lag=1")
            .replace("delayed=0", "delayed=1")
            .replace("delayedReasons=0,0,0,0,0,0", "delayedReasons=0,0,0,0,0,1")
            .replace(
                "delayedGrid=0,0,0,0,0,0,0,0,0,0", "delayedGrid=1,0,0,0,0,0,0,0,1,1"
            )
        )
        data = line(total, base).replace("v3", "v7")
        result = review(data)
        first, later = result["first_5s"], result["after_5s"]
        self.assertEqual(first["observation"], "outside_centre_patch")
        self.assertEqual(later["observation"], "outside_grid")
        self.assertEqual(first["exact"]["grid"]["valid_fraction"], 0.01)
        self.assertIsNone(later["exact"]["grid"]["valid_fraction"])
        self.assertEqual(later["delayed"]["grid"]["outside"], 1)
        self.assertFalse(result["sizing_enabled"])
        self.assertEqual(result["total"]["fresh"], 0)
        for invalid in (
            "2,0,1,0,2,2,1,1,0,0",
            "1,1,1,0,2,2,1,1,0,0",
            "1,0,1,1,2,2,1,1,0,0",
            "1,0,1,0,9,9,0,0,0,0",
            "1,0,1,0,2,1,0,0,0,0",
            "1,0,1,0,2,51,0,0,0,0",
            "1,0,1,0,2,2,199,0,0,0",
            "1,0,1,0,2,2,1,1,1,0",
            "1,0,0,0,0,0,0,0,0,1",
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                review(data.replace("1,0,1,0,2,2,1,1,0,0", invalid))
        with self.assertRaises(ValueError):
            review(data.replace("v7", "v6"))
        with self.assertRaises(ValueError):
            review(data.replace("2,2,1,1,0,0", "2,2,0,1,0,0", 1))

    def test_future_depth_is_excluded_and_seeds_only_repeats(self):
        early = (
            "frames=1 waiting=0 missing=0 late=0 repeated=0 invalid=0 fresh=0 prior=0 "
            "lag=0,0,0,0,0,0 exact=0,0,0,0,0,0,0 delayed=0,0,0,0,0,0,0 "
            "exactReasons=0,0,0,0,0,0,0,0 delayedReasons=0,0,0,0,0,0,0,0 ahead=1"
        )
        full = early.replace("frames=1", "frames=2").replace("repeated=0", "repeated=1")
        data = line(full, early).replace("v3", "v6")
        result = review(data)
        self.assertEqual(result["total"]["ahead"], 1)
        self.assertEqual(result["total"]["observation"], "ahead_only")
        self.assertEqual(result["after_5s"]["ahead"], 0)
        self.assertEqual(result["after_5s"]["observation"], "no_new_depth")
        self.assertFalse(result["sizing_enabled"])
        self.assertNotIn("ahead", review(line())["total"])
        for bad in (
            data.replace("ahead=1", "ahead=0", 1),
            data.replace("ahead=1", "ahead=2"),
            data.replace("v6", "v4"),
            data.replace(" ahead=1", ""),
            data.replace("v6", "v5"),
        ):
            with self.assertRaises(ValueError):
                review(bad)

    def test_tracking_never_started_is_not_a_depth_rejection(self):
        waiting = (
            "frames=434 waiting=434 missing=0 late=0 repeated=0 invalid=0 fresh=0 prior=0 "
            "lag=0,0,0,0,0,0 exact=0,0,0,0,0,0,0 delayed=0,0,0,0,0,0,0"
        )
        value = line(waiting, waiting.replace("434", "134")).replace(
            "lastPause=NONE", "lastPause=INSUFFICIENT_FEATURES"
        )
        report = review(value)
        for key in ("total", "first_5s", "after_5s"):
            self.assertEqual(report[key]["observation"], "waiting_for_tracking")
            self.assertEqual(report[key]["tracked_frames"], 0)
        self.assertEqual(report["after_5s"]["frames"], 300)
        self.assertEqual(report["last_pause"], "INSUFFICIENT_FEATURES")
        self.assertFalse(report["sizing_enabled"])

    def test_distinguish_no_pair_empty_patch_and_off_centre(self):
        empty = (
            "frames=1 waiting=0 missing=0 late=0 repeated=0 invalid=1 fresh=0 prior=0 "
            "lag=0,0,0,0,0,0 exact=1,0,0,0,0,0,0 delayed=0,0,0,0,0,0,0"
        )
        for group, expected in (
            ("0,0,0,0,0,0,1", "no_paired_update"),
            ("0,0,0,0,0,1,0", "no_paired_update"),
            ("1,0,0,0,0,0,0", "no_valid_patch_pixels"),
            ("1,0,1,1,0,0,0", "neighbours_only"),
        ):
            data = empty.replace("exact=1,0,0,0,0,0,0", "exact=" + group)
            with self.subTest(group=group):
                report = review(line(data, data))
                self.assertEqual(report["total"]["observation"], expected)
                self.assertEqual(report["after_5s"]["observation"], "no_frames")

    def test_summary_uses_only_observations_in_its_own_window(self):
        report = review(line())
        self.assertEqual(report["total"]["tracked_frames"], 5)
        self.assertEqual(report["total"]["observation"], "aligned_centre")
        self.assertEqual(report["first_5s"]["observation"], "delayed_centre_only")
        self.assertEqual(report["after_5s"]["observation"], "aligned_centre")
        self.assertFalse(report["sizing_enabled"])

    def test_v4_rejections_must_reconcile_in_each_window(self):
        start = (
            "frames=3 waiting=0 missing=0 late=2 repeated=0 invalid=1 fresh=0 prior=0 "
            "lag=2,0,0,0,0,0 exact=1,0,0,0,0,0,0 delayed=0,0,0,0,0,0,2 "
            "exactReasons=0,0,0,0,0,1,0,0 delayedReasons=0,1,0,0,1,0,0,0"
        )
        value = line(start, start).replace("v3", "v4")
        report = review(value)
        self.assertEqual(report["total"]["delayed"]["reasons"]["confidence_newer"], 1)
        self.assertEqual(report["total"]["exact"]["reasons"]["both_zero"], 1)
        self.assertEqual(report["after_5s"]["delayed"]["reasons"]["shape"], 0)
        self.assertNotIn("reasons", review(line())["total"]["exact"])
        for bad in (
            value.replace("0,1,0,0,1", "0,0,0,0,1"),
            value.replace("0,1,0,0,1", "0,0,0,0,2", 1),
            value.replace("0,0,1,0,0 delayedReasons", "0,0,0,0,0 delayedReasons"),
            value.replace("v4", "v3"),
            line().replace("v3", "v4"),
        ):
            with self.assertRaises(ValueError):
                review(bad)

    def test_overlapping_counts_are_bounds_not_correspondences(self):
        # Five delayed observations. Three could match prior camera times,
        # four have centre data. Only two to three can satisfy both.
        total = (
            "frames=6 waiting=0 missing=1 late=5 repeated=0 invalid=0 fresh=0 prior=3 "
            "lag=0,1,2,0,0,2 exact=0,0,0,0,0,0,0 delayed=5,4,1,5,2,0,0"
        )
        summary = review(line(total, total))
        self.assertEqual(summary["total"]["prior_with_centre_bounds"], [2, 3])
        self.assertEqual(summary["total"]["median_rank_lag_ms"], [16, 33])
        self.assertEqual(summary["total"]["fresh"], 0)
        self.assertIsNone(summary["after_5s"]["median_rank_lag_ms"])
        self.assertIsNone(summary["after_5s"]["prior_with_centre_bounds"])
        self.assertFalse(summary["sizing_enabled"])

    def test_lag_summary_uses_lower_middle_rank_and_unbounded_last_bucket(self):
        self.assertEqual(review(line())["total"]["median_rank_lag_ms"], [0, 1])
        self.assertEqual(
            review(line().replace("lag=1,0,0,0,0,0", "lag=0,0,0,0,0,1"))["total"][
                "median_rank_lag_ms"
            ],
            [100, None],
        )
        total = (
            "frames=2 waiting=0 missing=0 late=2 repeated=0 invalid=0 fresh=0 prior=0 "
            "lag=0,1,0,0,0,1 exact=0,0,0,0,0,0,0 delayed=2,0,2,3,1,0,0"
        )
        self.assertEqual(
            review(line(total, total))["total"]["median_rank_lag_ms"], [1, 16]
        )

    def test_invalid_timeline_cannot_pass_by_balancing_totals(self):
        for value in (
            line().replace("frames=6 waiting=1", "frames=7 waiting=2"),
            line().replace("missing=1", "missing=0").replace("waiting=1", "waiting=2"),
            line().replace("frames=6", "frames=6\n"),
            line().replace("lastPause=NONE", "lastPause=STOPPED"),
            line(
                early=(
                    "frames=1 waiting=0 missing=0 late=0 repeated=1 invalid=0 fresh=0 prior=0 "
                    "lag=0,0,0,0,0,0 exact=0,0,0,0,0,0,0 delayed=0,0,0,0,0,0,0"
                )
            ),
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                review(value)

    def test_first_early_update_can_seed_replays_in_the_later_window(self):
        later_repeat = EARLY.replace("frames=3", "frames=4").replace(
            "repeated=0", "repeated=1"
        )
        self.assertEqual(review(line(later_repeat))["after_5s"]["repeated"], 1)
        self.assertEqual(
            review(line(later_repeat))["after_5s"]["observation"], "no_new_depth"
        )

    def test_android_example(self):
        report = review(line())
        later = report["after_5s"]
        self.assertEqual(later["frames"], 3)
        self.assertEqual(later["late"], 0)
        self.assertEqual(later["exact"]["valid_pixels"], 35)
        self.assertEqual(later["exact"]["valid_fraction"], 0.7)
        self.assertEqual(later["exact"]["neighbour_only"], 1)
        self.assertIsNone(later["delayed"]["valid_fraction"])
        self.assertEqual(report["total"]["delayed"]["valid_fraction"], 0.04)
        self.assertFalse(report["sizing_enabled"])

    def test_late_only_replay_is_diagnostic(self):
        # Invented lag and coverage, with the same counts as the Vivo trial.
        total = (
            "frames=433 waiting=29 missing=0 late=402 repeated=0 invalid=2 fresh=0 prior=0 "
            "lag=0,0,402,0,0,0 exact=2,0,2,48,6,0,0 delayed=402,402,0,10050,8040,0,0"
        )
        early = (
            "frames=134 waiting=29 missing=0 late=103 repeated=0 invalid=2 fresh=0 prior=0 "
            "lag=0,0,103,0,0,0 exact=2,0,2,48,6,0,0 delayed=103,103,0,2575,2060,0,0"
        )
        later = review(line(total, early))["after_5s"]
        self.assertEqual(later["delayed"]["centre"], 299)
        self.assertEqual(later["lag_bins"], [0, 0, 299, 0, 0, 0])
        self.assertEqual(later["fresh"], 0)

    def test_malformed_and_impossible_reports_fail_closed(self):
        for value in (
            line() * 2,
            "FV_DEPTH idle",
            line().replace("v3", "v2"),
            line() + "extra",
            line().replace("frames=6", "frames=5"),
            line().replace("prior=1", "prior=2"),
            line().replace("lag=1", "lag=0"),
            line().replace("35,26", "51,26"),
            line().replace("35,26", "35,36"),
            line().replace("2,1,1,35", "2,1,2,35"),
            line().replace("2,1,1,35", "2,1,0,35"),
            line().replace("2,1,1,35", "2,0,1,20"),
            line().replace("delayed=1,1", "delayed=0,0"),
            line(early=EARLY.replace("prior=1", "prior=0")),
            line(early=EARLY.replace("lag=1,0", "lag=0,1")),
            line(early=EARLY.replace("1,1,0,1,1", "1,1,0,2,1")),
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                review(value)
