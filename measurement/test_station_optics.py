"""Distance evidence must add information beyond the order of pixel sizes."""

import unittest

from measurement.station_audit import PLAN, fixture, review


class OpticsTest(unittest.TestCase):
    def test_width_bound_cannot_hide_behind_projection_overlap(self):
        # A wide reference interval can intersect the optical model even though
        # a perfect 200 mm prediction cannot meet the 20 mm diagnostic band.
        self.batch["widths_mm"] = {k: [200, 200, 21] for k in PLAN}
        result = review(self.batch)
        self.assertEqual(result["within"], 6)
        self.assertEqual(result["width_issue"], "width_uncertain")
        self.assertFalse(result["two_axis_within"])
        self.assertIsNone(result["horizontal_focal_px"])

    def test_both_width_edges_and_repeat_envelope(self):
        self.batch["widths_mm"] = {k: [200, 200, 1] for k in PLAN}
        self.assertTrue(review(self.batch)["two_axis_within"])
        self.assertFalse(review(fixture())["two_axis_within"])
        # At 2000 mm the fixture has exactly 0.5 px/mm. Only the lower
        # edge is two mm wider. Worst case is 202 - (191 - 10) = 21 mm.
        tags = self.batch["observations"]["short-2"]
        tags["22"][0] += 1
        self.batch["widths_mm"]["short-2"] = [200, 191, 10]
        report = review(self.batch)
        self.assertEqual(report["width_issue"], "width_uncertain")
        self.assertFalse(report["two_axis_within"])

    def test_width_evidence_separate_from_height(self):
        self.assertEqual(review(self.batch)["width_issue"], "no_width_survey")
        self.batch["widths_mm"] = {k: [200, 200, 1] for k in PLAN}
        result = review(self.batch)
        self.assertIsNone(result["width_issue"])
        self.assertEqual(result["width_checked"], 6)
        lo, hi = result["horizontal_focal_px"]
        self.assertLessEqual(lo, 1000)
        self.assertGreaterEqual(hi, 1000)
        self.assertFalse(result["sizing_enabled"])
        # Horizontal-only resampling can leave all vertical evidence intact.
        for tags in self.batch["observations"].values():
            for i in ("21", "22"):
                tags[i][0] += 9
        result = review(self.batch)
        self.assertEqual(result["within"], 6)
        self.assertEqual(result["width_issue"], "axis_mismatch")
        self.assertIsNone(result["horizontal_focal_px"])

    def test_width_requires_all_references_and_frozen_optics(self):
        rows = self.batch["widths_mm"] = {k: [200, 200, 1] for k in PLAN}
        for row, issue in [(None, "missing_width"), ([200, 203, 1], "width_changed")]:
            rows["short-1"] = row
            self.assertEqual(review(self.batch)["width_issue"], issue)
        for row in [[200, True, 1], [200, 200, 0], [200, 200, 202]]:
            rows["short-1"] = row
            with self.assertRaises(ValueError):
                review(self.batch)
        rows["short-1"] = [200, 200, 1]
        self.survey["fixed_optics"] = False
        self.assertEqual(review(self.batch)["width_issue"], "vertical_unverified")

    def setUp(self):
        self.batch = fixture()
        self.survey = {
            "independent": True,
            "fixed_optics": True,
            "distances_mm": {
                k: [z, z, 2] for k, z in zip(PLAN, [1950, 2000, 2050] * 2, strict=True)
            },
        }
        self.batch["survey"] = self.survey

    def test_constant_projection(self):
        report = review(self.batch)
        self.assertEqual(report["within"], 6)
        self.assertIsNone(report["survey_issue"])
        lo, hi = report["focal_interval_px"]
        self.assertLessEqual(lo, 1000)
        self.assertGreaterEqual(hi, 1000)
        self.assertFalse(report["sizing_enabled"])

    def test_shrinking_by_three_pixels_can_fake_a_move(self):
        rows = self.batch["observations"]
        for target in ("short", "long"):
            centre = rows[target + "-2"]
            pitch = centre["10"][1] - centre["12"][1]
            for i, change in ((1, 3), (3, -3)):
                rows[f"{target}-{i}"] = {
                    k: [x, y * (1 + change / pitch)] for k, (x, y) in centre.items()
                }
        legacy = review({k: v for k, v in self.batch.items() if k != "survey"})
        self.assertEqual(legacy["within"], 6)
        self.assertEqual(legacy["survey_issue"], "no_survey")
        self.assertBlocked("inconsistent_projection")

    def assertBlocked(self, issue):
        report = review(self.batch)
        self.assertEqual(report["survey_issue"], issue)
        self.assertIsNone(report["focal_interval_px"])
        self.assertEqual(report["within"], 0)
        self.assertFalse(report["sizing_enabled"])

    def test_target_depth_disagrees_despite_small_span_error(self):
        tags = self.batch["observations"]["long-2"]
        for i in ("20", "21", "22", "23"):
            # 15 mm nominal span error plus 4 mm endpoint uncertainty fits 20 mm.
            tags[i][1] = 640 + (tags[i][1] - 640) * 1.010
        self.assertEqual(
            review({k: v for k, v in self.batch.items() if k != "survey"})["within"], 6
        )
        self.assertBlocked("inconsistent_projection")

    def test_control_and_distance_bounds(self):
        for name in ("fixed_optics", "independent"):
            self.survey[name] = False
            self.assertBlocked("unverified_setup")
            self.survey[name] = True
        for row, issue in (
            (None, "missing_distance"),
            ([2000, 2005, 2], "distance_changed"),
            ([1950, 1950, 1], "distance_slot"),
            ([2000, 2000, 25], "distance_slot"),
        ):
            self.survey["distances_mm"]["long-2"] = row
            self.assertBlocked(issue)

    def test_bad_inputs(self):
        for row in (
            [2000, True, 1],
            [2000, 2000, 0],
            [2000, 2000, 1.0],
            [2000, 2000],
            [-100, -100, 1],
        ):
            self.survey["distances_mm"]["short-1"] = row
            with self.assertRaises(ValueError):
                review(self.batch)

    def test_refusals_survive_incomplete_survey(self):
        self.batch["observations"]["short-2"] = None
        self.batch["references"]["long-3"] = None
        self.assertBlocked("incomplete_comparison")
        attempts = review(self.batch)["attempts"]
        self.assertEqual(attempts["short-2"]["outcome"], "refused")
        self.assertEqual(attempts["long-3"]["reason"], "no_reference")
