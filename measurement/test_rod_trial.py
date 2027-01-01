import unittest

from measurement.rod_trial import compare, predict
from measurement.station import Retry


def fixture(tilt=0, direction=1):
    # Forward pinhole camera. Marker depth changes linearly with world height.
    def point(mm, x):
        y = (mm - 900) / (1 + tilt * (mm - 900) / 800)
        return (x, 1120 + direction * y)

    marks = [point(mm, 450) for mm in (100, 500, 900, 1300, 1700)]
    return marks, [point(210, 530), point(1560, 530)]


class RodTest(unittest.TestCase):
    def test_bad_checks_do_not_refit(self):
        for i in (1, 3):
            m, e = fixture()
            m[i] = (450, m[i][1] + 11)
            with self.assertRaisesRegex(Retry, "check_mark"):
                predict(m, e)

    def test_perspective_both_directions(self):
        for tilt in (0, 0.035, -0.035):
            for direction in (-1, 1):
                m, e = fixture(tilt, direction)
                for ends in (e, e[::-1]):
                    r = predict(m, ends)
                    self.assertAlmostEqual(r["length_mm"], 1350)
                    self.assertLess(r["check_mm"], 0.001)
                    self.assertGreater(r["sensitivity_mm"], 3)

    def test_refuse_unreliable_geometry(self):
        for point in [
            (530, 300),
            (900, 400),
            (450, 400),
            (530, float("nan")),
            (True, 410),
        ]:
            m, e = fixture()
            with self.assertRaises(Retry):
                predict(m, [point, e[1]])
        m, e = fixture()
        for bad in (m[:-1], m[:2] + m[1:4], [m[0], (475, 720), *m[2:]]):
            with self.assertRaises(Retry):
                predict(bad, e)

    def test_different_depth_clean_tape_is_insufficient(self):
        m, e = fixture()
        moved = [(x, 1120 + (y - 1120) * 2000 / 1950) for x, y in e]
        r = predict(m, moved)
        self.assertAlmostEqual(r["check_mm"], 0)
        self.assertEqual(r["length_mm"], 1384.6)
        self.assertEqual(compare(r["length_mm"], 1350, 1350, 4), "outside")

    def test_rotated_and_low_resolution(self):
        m, e = fixture()

        def transform(p):
            x, y = p
            return (
                80 + 0.25 * (x * 0.9992 - y * 0.04),
                50 + 0.25 * (x * 0.04 + y * 0.9992),
            )

        result = predict(list(map(transform, m)), list(map(transform, e)))
        self.assertEqual(result["length_mm"], 1350)
        self.assertGreater(result["sensitivity_mm"], predict(m, e)["sensitivity_mm"])
        with self.assertRaises(Retry):
            predict([(x / 6, y / 6) for x, y in m], [(x / 6, y / 6) for x, y in e])

    def test_limits_and_refusals(self):
        m, e = fixture()
        m[1] = (450, 730)
        self.assertEqual(predict(m, e)["check_mm"], 10)
        with self.assertRaises(Retry):
            predict(*fixture(0.06))
        for end in [(370, 430), (560, 430), e[1]]:
            with self.assertRaises(Retry):
                predict(m, [end, e[1]])
        for bad in [True, -1, float("inf"), "4"]:
            with self.assertRaises(Retry):
                compare(1350, 1350, 1350, bad)
            with self.assertRaises(Retry):
                compare(1350, bad, 1350, 4)

    def test_reference_envelopes(self):
        self.assertEqual(compare(1350, 1350, 1350, None), "unverified")
        self.assertEqual(compare(1350, 1350, 1360, 4), "unstable")
        self.assertEqual(compare(1366, 1350, 1350, 4), "consistent")
        self.assertEqual(compare(1367, 1350, 1350, 4), "uncertain")
        self.assertEqual(compare(1374, 1350, 1350, 4), "uncertain")
        self.assertEqual(compare(1375, 1350, 1350, 4), "outside")
