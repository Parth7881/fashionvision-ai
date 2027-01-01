"""Independent checks for the table comparison and station planning."""

import unittest

from measurement.reference_screen import (
    screen_ruler,
    span_sensitivity,
    steel_ii_scenario,
)


class ReferenceScreenTest(unittest.TestCase):
    def test_short_baseline_magnifies_pixel_error(self):
        # At half a pixel/mm, two 1 px errors cost 4 mm of span.
        # A physical 278 mm interval read as 274 and a 1500 read as 1504.
        worst = span_sensitivity(1500, 280, 2, 0.5, 1)
        self.assertAlmostEqual(worst, 280 * 1504 / 274 - 1500)
        self.assertGreater(worst, 20)
        self.assertLess(span_sensitivity(1500, 1200, 2, 0.5, 1), 20)

    def test_no_reduction_of_shared_scale_error_by_repetition(self):
        one = span_sensitivity(1500, 280, 2, 1, 0)
        self.assertAlmostEqual(one, span_sensitivity(1500, 1400, 10, 1, 0))
        self.assertAlmostEqual(span_sensitivity(800, 280, 0, 1, 0), 0)

    def test_degenerate_baseline_is_not_a_pass(self):
        for value in (False, 0, -1, float("nan"), float("inf"), 0.01):
            with self.assertRaises(ValueError):
                span_sensitivity(1500, 280, 2, value, 2)

    def test_repeated_agreement_keeps_uncertainty(self):
        result = screen_ruler(380, 380, steel_ii=True)
        self.assertEqual(result["offsets_mm"], [0, 0])
        self.assertEqual(result["half_division"], "consistent")
        self.assertEqual(result["full_division"], "inconclusive")
        self.assertFalse(result["calibrated"])

    def test_drift_and_bias_are_different(self):
        self.assertEqual(screen_ruler(379, 381, steel_ii=True)["status"], "unstable")
        for pair in [(380, 381), (379, 380)]:
            self.assertEqual(
                screen_ruler(*pair, steel_ii=True)["half_division"], "inconclusive"
            )
        for mark in (375, 385):
            self.assertEqual(
                screen_ruler(mark, mark, steel_ii=True)["half_division"], "outside"
            )

    def test_unsupported_tools_and_wrong_units(self):
        for flag in (None, False, 1, "II"):
            result = screen_ruler(380, 380, steel_ii=flag)
            self.assertEqual(result["status"], "unverified")
            self.assertNotIn("half_division", result)
        for mark in (38, 280, True, 380.1, None, float("nan")):
            with self.assertRaises(ValueError):
                screen_ruler(mark, 380, steel_ii=True)

    def test_station_allowances_round_up_per_endpoint(self):
        for length, bound in [(280, 1), (1000, 1), (1001, 1.4), (1700, 1.4)]:
            scenario = steel_ii_scenario(length)
            self.assertEqual(scenario["tape_mm"], bound)
            self.assertEqual(scenario["endpoint_mm"], 2 if length <= 1000 else 3)
        for bad in (0, -1, 1.5, True, 3001):
            with self.assertRaises(ValueError):
                steel_ii_scenario(bad)
