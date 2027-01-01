import math
import unittest

import cv2
import numpy as np

from measurement.display_check import (
    compare,
    freeze,
    panel_estimate,
    plan_reference,
    review_run,
    ruler_geometry,
)


class SingleRulerTest(unittest.TestCase):
    def test_non_square_and_common_bias(self):
        tags = ["98-ABC123"] * 3
        # Horizontal 6*5=30, vertical 7.8*(200/39)=40.
        for factor in (1, 1.02):
            result = ruler_geometry(tags, 45 * factor, 600 / 13 * factor, 50 * factor)
            self.assertAlmostEqual(result["gap_residual_mm"], 0)
            self.assertAlmostEqual(result["height_width_ratio"], 40 / 39)
            self.assertEqual(result["outcome"], "relative_only")
        self.assertAlmostEqual(
            ruler_geometry(tags, 45, 600 / 13, 51)["gap_residual_mm"], 1
        )

    def test_reject_mixed_or_missing_readings(self):
        for codes in ([], ["98-ABC123"] * 2 + ["99-ABC123"], [""] * 3):
            self.assertEqual(
                ruler_geometry(codes, 157, 157, 174), {"outcome": "invalid_run"}
            )
        for value in (True, 0, None, math.inf, math.nan, 301):
            with self.assertRaises(ValueError):
                ruler_geometry(["98-ABC123"] * 3, 157, value, 174)


class PlanningTest(unittest.TestCase):
    def plan(self, **changes):
        settings = {
            "width_mm": 157,
            "gap_mm": 172,
            "width_bound_mm": 1,
            "gap_bound_mm": 1,
            "separate_reference": True,
        }
        return plan_reference(**(settings | changes))

    def test_even_perfect_alignment_cannot_overcome_coarse_bounds(self):
        self.assertEqual(self.plan(), "insufficient_precision")
        self.assertEqual(self.plan(width_bound_mm=0.5), "trial_possible")
        self.assertEqual(self.plan(width_mm=314, gap_mm=344), "trial_possible")

    def test_no_credit_for_unknown_or_shared_reference(self):
        for change in (
            {"separate_reference": False},
            {"width_bound_mm": None},
            {"gap_bound_mm": None},
            {"separate_reference": 1},
        ):
            self.assertEqual(self.plan(**change), "unverified")
        for bad in (0, True, -1, float("nan"), float("inf"), 5.1):
            with self.assertRaises(ValueError):
                self.plan(gap_bound_mm=bad)

    def test_matches_independent_search_over_displayed_ratios(self):
        # For W = D = 100 and bounds near 0.5, the only possible ratios
        # are near 1. Check forward endpoints rather than inverting them.
        for wb, gb in [(0.5, 0.5), (0.4997, 0.4997), (0.51, 0.49), (0.52, 0.49)]:
            possible = any(
                (100 - wb) * (k - 0.5) >= 99000 * (100 + gb)
                and (100 + wb) * (k + 0.5) <= 101000 * (100 - gb)
                for k in range(99900, 100101)
            )
            result = self.plan(
                width_mm=100, gap_mm=100, width_bound_mm=wb, gap_bound_mm=gb
            )
            self.assertEqual(
                result, "trial_possible" if possible else "insufficient_precision"
            )


class ReferenceTest(unittest.TestCase):
    def test_inclusive_one_percent_endpoint(self):
        # 101 * 1.000005 / 100.0005 equals 1.01 exactly.
        args = {
            "width_mm": 100.9,
            "width_after": 100.9,
            "width_bound_mm": 0.1,
            "gap_before": 100.1005,
            "gap_after": 100.1005,
            "gap_bound_mm": 0.1,
            "ratios": [1.0] * 5,
        }
        self.assertEqual(self.run_pair(**args)["outcome"], "within")
        args["gap_before"] = math.nextafter(100.1005, 0)
        self.assertEqual(self.run_pair(**args)["outcome"], "uncertain")

    def test_exact_drift_boundary_and_sub_display_precision(self):
        self.assertEqual(
            self.run_pair(width_bound_mm=0.2, width_after=157.4)["outcome"], "within"
        )
        self.assertEqual(
            self.run_pair(width_bound_mm=0.2, width_after=157.400001)["outcome"],
            "unstable",
        )
        self.assertEqual(self.run_pair(ratios=[1.093401] * 5)["outcome"], "invalid_run")

    def test_grid_rectification_can_hide_non_square_physical_pitch(self):
        # Reproduce the four-anchor warp with exact synthetic corner positions.
        # Coordinates are in grid pitches, after removal of the white border.
        cells = np.float32([[1, 1], [8, 1], [8, 8], [1, 8]])
        dots = np.float32([[1.5, 0.6], [7.5, 8.4]])
        for stretch in (1, 1.03):
            angles = []
            for tilt in (0, 0.15, -0.15, 0.3, -0.3):

                def project(points, t=tilt, aspect=stretch):
                    xyz = np.column_stack(
                        (points[:, 0], points[:, 1] * aspect, np.zeros(len(points)))
                    )
                    xy, _ = cv2.projectPoints(
                        xyz,
                        np.array([0.0, float(t), 0.0]),
                        np.array([-4.0, -4.0, 20.0]),
                        np.diag([1200.0, 1200.0, 1.0]),
                        None,
                    )
                    return xy.astype(np.float32)

                transform = cv2.getPerspectiveTransform(project(cells), cells * 48)
                corrected = cv2.perspectiveTransform(project(dots), transform)
                angles.append(
                    round(float(np.linalg.norm(corrected[0] - corrected[1])) / 432, 5)
                )
            self.assertTrue(
                all(abs(x - math.hypot(6, 7.8) / 9) < 0.00001 for x in angles)
            )
            gap = 157 * math.hypot(6, 7.8 * stretch) / 9
            result = self.run_pair(ratios=angles, gap_before=gap, gap_after=gap)
            self.assertEqual(result["outcome"], "within" if stretch == 1 else "outside")
            self.assertEqual(
                self.run_pair(ratios=angles, separate_reference=False)["outcome"],
                "unverified",
            )

    def run_pair(self, **overrides):
        fields = {
            "codes": ["98-ABC123"] * 4,
            "width_mm": 157,
            "width_after": 157,
            "gap_before": 172,
            "gap_after": 172,
            "ratios": [1.0934] * 5,
            "width_bound_mm": 0.5,
            "gap_bound_mm": 0.5,
            "separate_reference": True,
        }
        return review_run(**(fields | overrides))

    def test_mixed_runs_and_missing_codes_are_rejected(self):
        for changed in ["86-ABC123", "98-ABC124", None, "", "98-abc123", "98-ABC123\n"]:
            for i in range(4):
                tags = ["98-ABC123"] * 4
                tags[i] = changed
                self.assertEqual(self.run_pair(codes=tags)["outcome"], "invalid_run")
        self.assertEqual(self.run_pair(codes=[])["outcome"], "invalid_run")

    def test_same_ruler_or_unknown_accuracy_cannot_pass(self):
        for change in (
            {"separate_reference": False},
            {"separate_reference": 1},
            {"width_bound_mm": None},
            {"gap_bound_mm": None},
        ):
            self.assertEqual(self.run_pair(**change)["outcome"], "unverified")

    def test_each_instrument_has_its_own_bound(self):
        self.assertEqual(self.run_pair()["outcome"], "within")
        self.assertEqual(self.run_pair(gap_bound_mm=2)["outcome"], "uncertain")
        self.assertEqual(
            self.run_pair(gap_bound_mm=2, width_after=159)["outcome"], "unstable"
        )
        self.assertEqual(
            self.run_pair(gap_after=168, gap_before=168)["outcome"], "outside"
        )

    def test_non_square_pixel_pitch(self):
        # 50 pixel cells, 0.3 mm horizontally and 0.4 mm vertically.
        panel = panel_estimate((1000, 550), (300, 220), 50)
        self.assertEqual(panel["nominal_width_mm"], 135)
        self.assertAlmostEqual(panel["nominal_gap_mm"], (90**2 + 156**2) ** 0.5)
        self.assertNotIn("outcome", panel)
        for pitch in [0, 51, True, 2.5]:
            with self.assertRaises(ValueError):
                panel_estimate((1000, 550), (300, 220), pitch)
        with self.assertRaises(ValueError):
            panel_estimate((1000, 550), (0, 220), 50)


class DisplayTest(unittest.TestCase):
    def check_gap(self, gap, bound=1, last=1.1, after=200):
        return compare(
            200,
            [1.1] * 4 + [last],
            width_after=after,
            gap_before=gap,
            gap_after=gap,
            bound_mm=bound,
        )

    def test_no_reference_leakage(self):
        self.assertAlmostEqual(freeze(200, [1.1] * 5)[0], 220)
        self.assertEqual(self.check_gap(220)["outcome"], "within")
        self.assertEqual(self.check_gap(230)["outcome"], "outside")

    def test_single_miss_counts(self):
        self.assertEqual(self.check_gap(220, last=1.16)["outcome"], "outside")

    def test_overlap_and_drift(self):
        self.assertEqual(self.check_gap(220, bound=2)["outcome"], "uncertain")
        self.assertEqual(self.check_gap(220, after=203)["outcome"], "unstable")

    def test_bad_input(self):
        for bad in (None, False, float("nan"), -1, 1.6):
            with self.assertRaises(ValueError):
                self.check_gap(220, last=bad)
        with self.assertRaises(ValueError):
            freeze(200, [1.1] * 4)
