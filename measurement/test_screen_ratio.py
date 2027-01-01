"""Compare a relative camera reading against the actual vector board geometry."""

import re
import unittest
from pathlib import Path
from xml.etree import ElementTree

import cv2
import numpy as np

from measurement.screen_ratio import compare
from measurement.station import Retry, detect


class ScreenRatioTest(unittest.TestCase):
    def setUp(self):
        self.tags = {
            "10": [100, 1200], "11": [100, 900], "12": [100, 600],
            "20": [400, 700], "21": [600, 700],
            "22": [600, 1100], "23": [400, 1100],
        }

    def test_vector_file_with_actual_dictionary(self):
        path = (Path(__file__).resolve().parents[1] /
                "mobile/android/stationprobe/gridprobe/markers.svg")
        root = ElementTree.parse(path).getroot()
        self.assertEqual(root.attrib["viewBox"], "0 0 1000 1600")
        board = np.full((1600, 1000), 255, dtype=np.uint8)
        for tag in root.findall("{http://www.w3.org/2000/svg}path"):
            x, y = map(int, re.findall(r"\d+", tag.attrib["transform"]))
            for a, b in re.findall(r"M(\d+) (\d+)h20v20h-20z", tag.attrib["d"]):
                l, t = x + int(a), y + int(b)
                board[t:t+20, l:l+20] = 0
        for height in (400, 600, 800, 960, 1080, 1440):
            frame = cv2.resize(board, (height*5//8, height), interpolation=cv2.INTER_AREA)
            result = compare({str(k): v.tolist() for k, v in detect(frame).items()})
            self.assertAlmostEqual(result["worst_percent"], 0, places=3)

    def test_opposing_errors_do_not_cancel(self):
        self.tags["23"][1] += 3
        self.tags["20"][1] -= 3
        self.tags["22"][1] -= 3
        self.tags["21"][1] += 3
        result = compare(self.tags)
        self.assertAlmostEqual(result["worst_percent"], 1.5)
        self.assertFalse(result["within"])

    def test_exact_one_percent_and_just_outside(self):
        self.tags["23"][1] += 4
        self.assertTrue(compare(self.tags)["within"])
        self.tags["23"][1] += .001
        self.assertFalse(compare(self.tags)["within"])

    def test_missing_and_invalid_frames(self):
        for value in (None, {}, self.tags | {"20": [1440, 700]},
                      self.tags | {"20": [400, float("nan")]},
                      self.tags | {"21": self.tags["20"]}):
            with self.assertRaises(Retry):
                compare(value)
