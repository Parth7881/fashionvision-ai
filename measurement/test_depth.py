import unittest

from measurement.depth import Survey, apparent_height_at_line_cm, check_floor, project
from measurement.station import Retry, Scale


def _row(z, d, cy=232.0, f=408.0):  # 74 cm lens, 204 cm tape, px_cm 2
    return cy + f * (74.0 - z) / d


class DepthTest(unittest.TestCase):
    def test_identity_at_tape_plane(self):
        s = Scale(2.0, 380.0, 25.0)
        out = project(s, Survey(74.0, 204.0, 204.0))
        self.assertAlmostEqual(out.px_cm, 2.0, places=9)
        self.assertAlmostEqual(out.floor_y, 380.0, places=6)
        self.assertEqual(out.tape_x, 25.0)

    def test_forward_5cm_recovers_170(self):
        s = Scale(2.0, 380.0, 25.0)
        top, bot = _row(170.0, 199.0), _row(0.0, 199.0)
        self.assertAlmostEqual(
            (380.0 - top) / 2.0, 172.5, delta=0.2
        )  # uncorrected bias
        out = project(s, Survey(74.0, 204.0, 199.0))
        self.assertAlmostEqual(check_floor(bot, out), 0.0, places=6)
        self.assertAlmostEqual(
            apparent_height_at_line_cm(top, bot, out), 170.0, delta=0.05
        )

    def test_rejects_bad_geometry_and_tight_floor(self):
        s = Scale(2.0, 380.0, 25.0)
        for bad in (
            (0.0, 204.0, 199.0),
            (74.0, float("nan"), 199.0),
            (74.0, 204.0, -1.0),
            (True, 204.0, 199.0),
        ):
            with self.assertRaises(Retry):
                project(s, Survey(*bad))
        with self.assertRaises(Retry) as c:  # 2 cm from the floor
            check_floor(384.0, s)
        self.assertEqual(str(c.exception), "floor_tight")
        with self.assertRaises(Retry) as g:
            check_floor(400.0, s)
        self.assertEqual(str(g.exception), "floor")

    def test_invalid_scale_and_partial_geometry_are_not_tape_fallbacks(self):
        s = Scale(2, 380, 25)
        for bad in (None, Survey(210, 204, 194), Survey(74, 204, 1e-310)):
            with (
                self.subTest(survey=bad),
                self.assertRaisesRegex(Retry, "depth_geometry"),
            ):
                project(s, bad)
        for value in (0, -1, float("inf"), float("nan"), False, "2", None):
            with self.subTest(value=value), self.assertRaises(Retry):
                check_floor(380, Scale(value, 380, 25))
        for value in (float("nan"), float("inf"), True, None):
            with self.subTest(value=value), self.assertRaises(Retry):
                check_floor(value, s)
        for value in (float("nan"), float("inf"), -1, 380):
            with self.subTest(value=value), self.assertRaises(Retry):
                apparent_height_at_line_cm(value, 380, s)

    def test_low_resolution_abstains_instead_of_increasing_tolerance(self):
        with self.assertRaisesRegex(Retry, "depth_resolution"):
            check_floor(380, Scale(1.9, 380, 25))
        with self.assertRaisesRegex(Retry, "depth_resolution"):
            project(Scale(2, 380, 25), Survey(74, 204, 220))

    def test_signed_residual_and_boundaries(self):
        for delta in (-1, 0, 1):
            self.assertEqual(check_floor(380 + delta * 2, Scale(2, 380, 25)), delta)
        for delta in (-1.01, 1.01, -4, 4):
            with self.assertRaisesRegex(Retry, "^floor_tight$"):
                check_floor(380 + delta * 2, Scale(2, 380, 25))

    def test_independent_planes_and_varying_heights(self):
        for lens, zt, zs, height in [
            (95, 270, 280, 158),
            (105, 210, 183, 192),
            (74, 204, 194, 170),
        ]:
            with self.subTest(lens=lens, zt=zt, zs=zs):
                # Independently project a vertical segment using a focal length of 800 px.
                def row(h, z, lens=lens):
                    return 520 + 800 * (lens - h) / z

                tape = Scale(800 / zt, row(0, zt), 34)
                line = project(tape, Survey(lens, zt, zs))
                self.assertAlmostEqual(line.floor_y, row(0, zs))
                self.assertAlmostEqual(
                    apparent_height_at_line_cm(row(height, zs), row(0, zs), line),
                    height,
                )
