import json
import unittest
from dataclasses import replace

from measurement.girth_study import Attempt
from measurement.height_review import PREDICTION_SOURCE, SOURCE
from measurement.paired_review import Plan, evaluate


class PairedReviewTest(unittest.TestCase):
    def setUp(self):
        self.plan = Plan((7934, 9853), ("waistGirth", "bustGirth"), repeats=1)
        self.heights = [
            {
                "subject": s,
                "attempt": a,
                "split": "heldout",
                "lighting": light,
                "reference_cm": 165,
                "height_cm": 165,
                "reference_source": SOURCE,
                "prediction_source": PREDICTION_SOURCE,
            }
            for s in self.plan.subjects
            for a, light in enumerate(("normal", "dim"), 1)
        ]
        self.girths = [
            Attempt(s, a, "heldout", site, 900, 908, 900, None)
            for s in self.plan.subjects
            for a in (1, 2)
            for site in self.plan.sites
        ]

    def score(self, bound=2):
        return evaluate(self.plan, self.heights, self.girths, reference_bound_mm=bound)

    def test_lost_person_and_missing_site_are_not_successes(self):
        self.heights = self.heights[:2]
        self.girths = self.girths[:3]
        report = self.score()
        self.assertEqual(report["planned_visits"], 4)
        self.assertEqual(report["height"]["missing"], 2)
        self.assertEqual(report["height"]["coverage"], 0.5)
        self.assertEqual(report["sites"]["bustGirth"]["missing"], 3)
        self.assertEqual(
            report["sites"]["bustGirth"]["local"]["within_per_attempt"], 0.25
        )
        self.assertEqual(report["joint"]["local"]["within_all_sites_with_height"], 1)
        self.assertEqual(report["joint"]["local"]["subjects_all_visits"], 0)

    def test_refusal_distinct_from_lost_record(self):
        self.heights[0]["height_cm"] = None
        self.girths[2] = replace(self.girths[2], local_mm=None)
        out = self.score()
        self.assertEqual(out["height"]["refused"], 1)
        self.assertEqual(out["height"]["missing"], 0)
        self.assertEqual(out["sites"]["waistGirth"]["local"]["refused"], 1)
        self.assertEqual(out["joint"]["local"]["subjects_all_visits"], 1)
        self.assertEqual(out["joint"]["local"]["within_all_sites_with_height"], 2)
        self.assertEqual(out["joint"]["photoScan"]["complete_visits"], 0)
        self.assertEqual(out["by_lighting"]["dim"]["local"]["complete_visits"], 1)

    def test_no_rows_and_unknown_reference(self):
        self.heights.clear()
        self.girths.clear()
        report = self.score(None)
        self.assertEqual(report["height"]["coverage"], 0)
        self.assertEqual(report["sites"]["waistGirth"]["missing"], 4)
        self.assertIsNone(report["joint"]["local"]["subjects_all_visits"])
        self.assertIsNone(report["sites"]["waistGirth"]["local"]["within_per_attempt"])

    def test_boundary_both_sites_and_no_identifiers(self):
        self.girths[-1] = replace(self.girths[-1], local_mm=908.001)
        out = self.score()
        self.assertEqual(out["joint"]["local"]["within_all_sites_with_height"], 3)
        self.assertEqual(out["joint"]["statsEstimations"]["subjects_all_visits"], 2)
        self.assertNotIn("7934", json.dumps(out, allow_nan=False))
        self.assertFalse(out["sizing_enabled"])
        self.assertIsNone(
            self.score(None)["joint"]["local"]["within_all_sites_with_height"]
        )

    def test_duplicate_unplanned_split_and_lighting_rejected(self):
        for extra in (
            self.girths[0],
            replace(self.girths[0], subject=42),
            replace(self.girths[0], attempt=3),
            replace(self.girths[0], site="hipGirth"),
            replace(self.girths[0], split="calibration"),
        ):
            with self.assertRaises(ValueError):
                evaluate(self.plan, self.heights, self.girths + [extra])
        self.heights[0]["lighting"] = "dim"
        with self.assertRaises(ValueError):
            self.score()

    def test_invalid_plan_and_bound(self):
        for subjects, sites, n in [
            ((True,), ("waistGirth",), 1),
            ((1, 1), ("waistGirth",), 1),
            ((1,), ("chest",), 1),
            ((1,), ("bustGirth",) * 2, 1),
            ((1,), (), 1),
            ((1,), ("hipGirth",), False),
        ]:
            with self.assertRaises(ValueError):
                Plan(subjects, sites, n)
        with self.assertRaises(ValueError):
            self.score(-1)

    def test_repeated_visits_and_lighting_denominators(self):
        self.plan = replace(self.plan, repeats=2)
        self.heights += [dict(r, attempt=r["attempt"] + 2) for r in self.heights]
        self.girths += [replace(r, attempt=r.attempt + 2) for r in self.girths]
        self.heights.pop()
        out = self.score()
        self.assertEqual(out["planned_visits"], 8)
        self.assertEqual(out["planned_per_lighting"], 4)
        self.assertEqual(
            out["by_lighting"]["normal"]["local"]["subjects_all_visits"], 2
        )
        self.assertEqual(out["by_lighting"]["dim"]["local"]["subjects_all_visits"], 1)
        self.assertEqual(out["joint"]["local"]["complete_visits"], 7)
        self.assertEqual(out["joint"]["local"]["subjects_all_visits"], 1)

    def test_bad_source_and_bad_height_do_not_become_good_girth_evidence(self):
        self.heights[0]["prediction_source"] = "independent_stadiometer"
        with self.assertRaises(ValueError):
            self.score()
        self.heights[0].update(prediction_source=PREDICTION_SOURCE, height_cm=185)
        out = self.score()
        self.assertEqual(out["height"]["mae_cm"], 5)
        self.assertEqual(out["joint"]["local"]["within_all_sites_with_height"], 4)
        self.assertFalse(out["sizing_enabled"])
