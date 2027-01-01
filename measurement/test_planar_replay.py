import unittest
from dataclasses import replace

import numpy as np

from measurement.planar_replay import Slice, boundary, planar_width
from measurement.station import Retry


class ReplayTest(unittest.TestCase):
    def test_undersegmentation(self):
        a = np.full((50, 240), 215, np.uint8)
        a[:, 40:200] = 55
        m = np.zeros_like(a, dtype=float)
        m[:, 42:185] = 1
        self.assertEqual(boundary(a, m, 120, 24, 4), (39.5, 199.5))
        a[:, 45:47] = 215
        with self.assertRaises(Retry):
            boundary(a, m, 120, 24, 4)
        with self.assertRaises(Retry):
            boundary(0 * a, m, 120, 24, 4)

    def test_geometry(self):
        a = Slice(310, 490, 100, ((140, 30), (140, 90), (140, 150)), 4)
        b = Slice(210, 390, 100, ((60, 30), (60, 90), (60, 150)), 4)
        self.assertEqual(planar_width(a, b), (0.8, 36))
        for bad in (
            None,
            a,
            replace(b, right=395),
            replace(b, row=110),
            replace(b, pitch=4.2),
        ):
            with self.assertRaises(Retry):
                planar_width(a, bad)
