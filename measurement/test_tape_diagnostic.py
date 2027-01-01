import unittest

import numpy as np

from measurement.station import Retry
from measurement.tape_diagnostic import wall_pitch


class TapeDiagnostic(unittest.TestCase):
    def scene(self, columns=(140,), count=6):
        image = np.full((2000, 1200, 3), 150, np.uint8)
        for x in columns:
            for i in range(count):
                y = 200 + i * 240
                image[y : y + 10, x : x + 8] = (20, 20, 160)
        return image

    def test_pitch(self):
        pitch, error = wall_pitch(self.scene())
        self.assertAlmostEqual(30.48 * pitch, 240)
        self.assertLess(error, 1e-8)

    def test_refuse(self):
        for image in (self.scene(count=5), self.scene((140, 410)), self.scene(count=0)):
            with self.assertRaises(Retry):
                wall_pitch(image)

    def test_adjacent_print_and_shifted_badge(self):
        a = self.scene()
        a[668:678, 135:140] = (20, 20, 160)
        self.assertAlmostEqual(wall_pitch(a)[0] * 30.48, 240)
        b = self.scene()
        b[680:690, 140:148] = 150
        b[675:685, 140:148] = (20, 20, 160)
        self.assertAlmostEqual(wall_pitch(b)[1], 6.35)

    def test_red_halo_oversized_but_cores_resolved(self):
        a = self.scene()
        for i in range(6):
            y = 200 + i * 240
            a[y - 3 : y + 13, 137:151] = (100, 100, 169)
            a[y : y + 10, 140:148] = (20, 20, 160)
        self.assertAlmostEqual(wall_pitch(a)[0] * 30.48, 240)
