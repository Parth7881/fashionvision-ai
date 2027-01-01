"""Independent circular controls. No archive, camera, or participant required."""

import math
import unittest

import numpy as np

from measurement import cloud_girth as cg


def circle(radius, height=0):
    a = np.linspace(0, math.tau, 720, endpoint=False)
    return np.column_stack(
        (radius * np.cos(a), np.full_like(a, height), radius * np.sin(a))
    )


def dummy():
    rows = []
    for y in range(0, 1701, 5):
        radius = (
            135
            - 22 * np.exp(-(((y - 1000) / 70) ** 2))
            + 31 * np.exp(-(((y - 1180) / 60) ** 2))
        )
        rows.append(circle(radius, y))
        if 1250 <= y <= 1360:
            for offset in (-340, 340):
                rows.append(circle(45, y) + [offset, 0, 0])
    return np.concatenate(rows)


class CloudGeometry(unittest.TestCase):
    def test_circle_does_not_need_known_girth(self):
        section = circle(140)[:, [0, 2]] + [120, -340]
        result = cg.section(section)
        self.assertAlmostEqual(result.perimeter, 280 * math.pi, delta=2)
        self.assertAlmostEqual(result.ellipse, 280 * math.pi, delta=2)

    def test_spike_does_not_become_a_tape_contact(self):
        points = circle(140)[:, [0, 2]]
        points[0, 0] += 55
        result = cg.section(points)
        self.assertAlmostEqual(result.perimeter, 280 * math.pi, delta=2)
        self.assertGreater(result.raw, result.perimeter + 10)

    def test_incomplete_and_double_wall(self):
        ring = circle(120)[:, [0, 2]]
        for bad in (ring[:520], ring[:20], np.vstack((ring, ring * 1.5)), ring * 0):
            self.assertIsNone(cg.section(bad))

    def test_level_search_and_translation(self):
        cloud = dummy()
        for data in (cloud, cloud[::-1] + [410, 633, -200]):
            results = cg.predict(data)
            for site, radius in (("Waist", 113), ("Bust", 166)):
                self.assertAlmostEqual(
                    results[site].perimeter, math.tau * radius, delta=4
                )
        self.assertEqual(cg.predict(cloud[cloud[:, 1] < 1230]), {})

    def test_wrong_units_and_non_finite(self):
        self.assertEqual(cg.predict(dummy() / 1000), {})
        xyz = dummy()
        xyz[0, 0] = np.nan
        self.assertEqual(cg.predict(xyz), {})


class Scoring(unittest.TestCase):
    def test_ply_uses_metres_and_ignores_colour(self):
        import struct

        from measurement.cloud_review import _points

        header = (
            b"ply\nformat binary_little_endian 1.0\ncomment Created by Open3D\n"
            b"element vertex 1000\nproperty double x\nproperty double y\n"
            b"property double z\nproperty uchar red\nproperty uchar green\n"
            b"property uchar blue\nend_header\n"
        )
        one = struct.pack("<dddBBB", 0.2, 0.25, -0.5, 255, 31, 0)
        data = header + one * 1000
        expected = np.tile([200, 250, -500], (1000, 1))
        np.testing.assert_array_equal(_points(data), expected)
        with self.assertRaises(ValueError):
            _points(data[:-1])

    def test_exact_recording_per_person(self):
        from measurement.cloud_review import references

        rows = []
        for i in range(12):
            for site in ("Waist", "Bust"):
                rows.append(
                    {
                        "Point cloud": f"2026-01-01T10-02-03_p{i:02d}_cactus-narrow",
                        "Measurement location": site,
                        "Location height": "1.2",
                        "Average perimeter": "0.890",
                        "Alpha middle length": "0.885",
                        "Tailor": "0.900",
                    }
                )
        self.assertEqual(
            references(rows)[rows[0]["Point cloud"]]["Waist"]["Tailor"], 900
        )
        for repeated in (rows + [rows[0]], rows[:-1]):
            with self.assertRaises(ValueError):
                references(repeated)
        for row in rows[-2:]:
            row["Point cloud"] = "2026-01-01T10-05-10_p00_cactus-narrow"
        with self.assertRaises(ValueError):
            references(rows)

    def test_refusals_count_and_boundaries(self):
        from measurement.cloud_review import summarize

        out = summarize([(10, -10), (None, 0), (12, None), (1, 11)])
        self.assertEqual(out["both_raw_10"], 1)
        self.assertEqual(out["pairs"], 4)
        self.assertEqual(out["complete"], 2)
        self.assertEqual(out["Waist"]["refused"], 1)
        self.assertEqual(out["Bust"]["raw_10"], 2)
        self.assertEqual(out["Waist"]["p90"], 12)
        self.assertAlmostEqual(out["Waist"]["bias"], 23 / 3, places=2)
        self.assertIsNone(out["within_total_budget"])

    def test_missing_and_duplicate_sites_rejected(self):
        import csv
        import io

        from measurement.cloud_review import references

        header = "Point cloud;Measurement location;Location height;Average perimeter;Alpha middle length;Tailor\n"
        line = "2026-01-01T10-02-03_p00_cactus-narrow;Waist;0.4;0.91;0.93;0.90\n"
        for suffix in ("", line, line.replace("0.90", "nan").replace("Waist", "Bust")):
            with self.assertRaises(ValueError):
                references(
                    csv.DictReader(io.StringIO(header + line + suffix), delimiter=";")
                )

    def test_empty_predictions_never_pass(self):
        from measurement.cloud_review import summarize

        out = summarize([(None, None)] * 12)
        self.assertEqual(out["both_raw_10"], 0)
        self.assertEqual(out["complete"], 0)
        self.assertIsNone(out["Waist"]["mae"])

    def test_unexpected_bytes_rejected(self):
        import tempfile
        from pathlib import Path

        from measurement.cloud_review import ARCHIVE, _pinned, _points

        with tempfile.TemporaryDirectory() as data:
            p = Path(data) / "x"
            p.write_bytes(b"xx")
            with self.assertRaises(ValueError):
                _pinned(p, 2, ARCHIVE)
        with self.assertRaises(ValueError):
            _points(b"ply\nend_header\n")
