import unittest
from itertools import product
from math import cos, radians, sin

from measurement.rod_projection import simulate
from measurement.station import Retry


def run_case(**changes):
    args = {
        "length_mm": 1000,
        "bottom_mm": 200,
        "lens_mm": 900,
        "tape_distance_mm": 2000,
        "side_mm": 100,
        "near_mm": 0,
        "yaw_deg": 0,
    }
    return simulate(**(args | changes))


class RodProjectionTest(unittest.TestCase):
    def test_projection_sweep(self):
        over_one_percent = 0
        for side, distance, offset, angle in product(
            (-100, -80, 80, 100), (1800, 2000, 2200), range(0, 36, 5), range(-15, 16, 5)
        ):
            with self.subTest(side=side, distance=distance, offset=offset, angle=angle):
                reading = run_case(
                    length_mm=1040,
                    bottom_mm=180,
                    side_mm=side,
                    tape_distance_mm=distance,
                    near_mm=offset,
                    yaw_deg=angle,
                )
                gap = side * sin(radians(angle)) + offset * cos(radians(angle))
                expected = 1040 * distance / (distance - gap)
                self.assertAlmostEqual(reading["length_mm"], expected, delta=0.05001)
                self.assertEqual(reading["check_mm"], 0)
                over_one_percent += abs(round(reading["length_mm"] * 10) - 10400) > 104
        self.assertGreater(over_one_percent, 0)
        self.assertLess(over_one_percent, 672)

    def test_clean_tape_cannot_detect_bias(self):
        depth = run_case(near_mm=40)
        self.assertEqual(depth["check_mm"], 0)
        self.assertAlmostEqual(depth["length_mm"], 1000 * 2000 / 1960, delta=0.05)
        self.assertGreater(depth["length_mm"], 1020)

    def test_sides_and_yaw_reversal(self):
        # At 45 degrees the 100 mm lateral displacement contributes
        # 100/sqrt(2) mm to optical depth even for wall contact.
        for side in (-100, 100):
            a = run_case(side_mm=side, yaw_deg=45)
            b = run_case(side_mm=-side, yaw_deg=-45)
            expected = 1000 * 2000 / (2000 - side / 2**0.5)
            self.assertAlmostEqual(a["length_mm"], expected, delta=0.05)
            self.assertEqual(a, b)
            self.assertEqual(a["check_mm"], 0)

    def test_thickness_and_side_can_cancel(self):
        tilted = run_case(side_mm=-50, near_mm=50, yaw_deg=45)
        self.assertEqual(tilted["length_mm"], 1000)
        # On the other side the two offsets cancel in image x instead.
        with self.assertRaisesRegex(Retry, "rod_alignment"):
            run_case(side_mm=50, near_mm=50, yaw_deg=45)
        self.assertGreater(
            run_case(side_mm=100, near_mm=50, yaw_deg=45)["length_mm"], 1050
        )

    def test_distance_dependence(self):
        self.assertEqual(run_case(side_mm=-100)["length_mm"], 1000)
        self.assertLess(
            run_case(near_mm=25, tape_distance_mm=2500)["length_mm"],
            run_case(near_mm=25, tape_distance_mm=1500)["length_mm"],
        )

    def test_geometry_refusals(self):
        for change in [
            {"length_mm": True},
            {"near_mm": float("nan")},
            {"side_mm": 0},
            {"yaw_deg": 90},
            {"tape_distance_mm": 0},
            {"near_mm": 2001},
            {"bottom_mm": -50},
            {"lens_mm": -1},
            {"length_mm": 1900},
        ]:
            with self.subTest(change=change), self.assertRaises(Retry):
                run_case(**change)
