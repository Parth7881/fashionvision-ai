"""Offline unknown correction state. Keep final evaluation blind."""

import unittest
from unittest.mock import patch

import numpy as np

from measurement import grid_study as grid
from measurement import stream_study as stream


def flat():
    # Undistorted pinhole with distinct poses. No intrinsic values provided to solver.
    x, y = grid.GRID.T.astype(float)
    return np.stack(
        [
            np.column_stack(
                (
                    320 + (x - 3.5) * 45 * c / (1 + (x - 3.5) * s / 16),
                    240 - (y - 3.5) * 45 / (1 + (x - 3.5) * s / 16),
                )
            )
            for c, s in [(1, 0), (0.96, 0.28), (0.96, -0.28), (0.8, 0.6), (0.8, -0.6)]
        ]
    )


class StreamTest(unittest.TestCase):
    @unittest.skipUnless(
        (grid.ROOT / "models" / "msr-zhang").is_dir(), "optional public point files"
    )
    def test_pinned_baseline_and_revised_selection(self):
        p = grid.load_views()
        first = stream.study(p, baseline=True)
        self.assertEqual(first[0]["choice"], "as_delivered")
        self.assertEqual(first[0]["outcome"], "outside")
        self.assertEqual(sum(r["outcome"] == "within" for r in first), 4)
        revised = stream.study(p)
        self.assertEqual([r["outcome"] for r in revised], ["within"] * 5)
        self.assertTrue(all(r["choice"] == "estimated_lens" for r in revised))

    def test_undistorted_grid_needs_no_second_correction(self):
        rows = stream.study(flat())
        self.assertEqual(len(rows), 5)
        for row in rows:
            self.assertEqual(row["choice"], "as_delivered")
            self.assertEqual(row["outcome"], "within")

    def test_eval_failure_never_switches_method(self):
        p = flat()
        p[4, 9:15, 1] += 16
        result = stream.study(p)[4]
        self.assertEqual(result["choice"], "as_delivered")
        self.assertEqual(result["outcome"], "outside")

    def test_distinct_validation_and_test(self):
        p = flat()
        p[3, 9:15, 1] += 16
        with patch.object(grid, "fit", side_effect=ValueError):
            result = stream.study(p)[4]
        self.assertEqual(result["outcome"], "refused")
        self.assertIsNone(result["choice"])

    def test_failed_views_stay_in_report(self):
        # Five distinct but collapsed grids exercise refusal, not duplicate input.
        rows = stream.study(np.stack([np.full((64, 2), i) for i in range(5)]))
        self.assertEqual(len(rows), 5)
        self.assertEqual([r["outcome"] for r in rows], ["refused"] * 5)

    def test_duplicate_views_and_missing_data(self):
        p = flat()
        p[3] = p[1]
        for bad in (p, flat()[:-1], flat() * np.nan):
            with self.assertRaises(ValueError):
                stream.study(bad)

    def test_one_easy_angle_cannot_override_bad_angles(self):
        p = flat()
        p[0, 9:15, 1] += 16
        with patch.object(grid, "fit", side_effect=ValueError):
            self.assertEqual(stream.study(p)[4]["outcome"], "refused")

    def test_validation_and_evaluation_excluded_from_lens_fit(self):
        p = flat()
        with (
            patch.object(grid, "fit", return_value="fit") as fit,
            patch.object(
                stream,
                "_evaluate",
                side_effect=lambda view, lens: (lens is not None, {}),
            ),
        ):
            rows = stream.study(p)
        self.assertEqual(len(fit.call_args_list), 25)
        for i, row in enumerate(rows):
            training = np.delete(p, i, axis=0)
            self.assertEqual(row["choice"], "estimated_lens")
            calls = fit.call_args_list[5 * i : 5 * i + 5]
            for index in range(4):
                np.testing.assert_array_equal(
                    calls[index].args[0], np.delete(training, index, axis=0)
                )
            np.testing.assert_array_equal(calls[-1].args[0], training)
