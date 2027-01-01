"""Cross-sheet scale transfer, conditional on a shared image scale."""

import unittest

import cv2
import numpy as np

from measurement.station import Retry
from measurement.width_trial import estimate, ratio, review_width


def scene(target=320):
    frame = np.full((1100, 900), 29, np.uint8)
    frame[60:500, 150:750] = 222
    frame[620:1020, 260 : 260 + target] = 215
    return frame


class WidthTest(unittest.TestCase):
    def test_missing_clipped_ambiguous_and_damaged_edges_refuse(self):
        for mode in ("one", "extra", "cut", "damaged", "dim"):
            im = scene()
            if mode == "one":
                im[:550] = 29
            if mode == "extra":
                im[650:970, 30:200] = 220
            if mode == "cut":
                im = im[:, :740]
            if mode == "damaged":
                im[800:830, 260:284] = 29
            if mode == "dim":
                im //= 4
            with self.subTest(mode=mode), self.assertRaises(Retry):
                ratio(im)

    def test_torn_ends_and_print_without_a4_assumption(self):
        im = scene()
        im[620:630, 280:495] = 29
        im[60:69, 200:330] = 29
        im[70:480, 165:735:12] = 80
        snapshot = cv2.imdecode(cv2.imencode(".jpg", im)[1], 0)
        r = ratio(snapshot)
        self.assertAlmostEqual(r, 320 / 600, delta=0.002)
        self.assertAlmostEqual(estimate(r, 270), 144, delta=0.6)

    def test_hidden_depth_can_fool_edges(self):
        # 160 mm at 2 px/mm becomes 176 apparent mm at 2.2 px/mm.
        x = estimate(ratio(scene(352)), 300)
        self.assertAlmostEqual(x, 176, delta=0.6)
        self.assertEqual(review_width(x, 160, 160), "outside")

    def test_exact_limits(self):
        for bad in (False, 0, 301, None, float("nan")):
            with self.assertRaises(ValueError):
                estimate(0.5, bad)
        self.assertEqual(review_width(158, 160, 159), "consistent")
        self.assertEqual(review_width(157.9, 160, 159), "uncertain")
        self.assertEqual(review_width(168, 160, 160), "uncertain")
        self.assertEqual(review_width(168.1, 160, 160), "outside")
        self.assertEqual(review_width(160, 160, 162), "unstable")
