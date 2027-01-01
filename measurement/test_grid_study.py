"""Tests for the independent planar geometry comparison."""

import unittest
from unittest.mock import patch

import numpy as np

from measurement import grid_study as study


def board():
    # Independent pinhole perspective, seven horizontal and vertical intervals.
    return np.array(
        [
            [(100 + 54 * x) / (1 + x / 25), (420 - 43 * y) / (1 + x / 25)]
            for y in range(8)
            for x in range(8)
        ],
        dtype=float,
    )


class GridTest(unittest.TestCase):
    def test_failed_views_are_retained(self):
        rows = study.study(np.zeros((5, 64, 2)))
        self.assertEqual(len(rows), 15)
        self.assertTrue(all(r.get("refused") for r in rows))

    @unittest.skipUnless(
        (study.ROOT / "models" / "msr-zhang").is_dir(), "optional public point files"
    )
    def test_pinned_views(self):
        rows = study.study(study.load_views())
        self.assertEqual(len(rows), 15)
        self.assertFalse(any(r.get("refused") for r in rows))
        for method, count in (("vertical", 0), ("plane", 1), ("lens_plane", 5)):
            subset = [r for r in rows if r["method"] == method]
            self.assertEqual(sum(r["endpoints"] for r in subset), 180)
            self.assertEqual(
                sum(r["boundary_ok"] and r["interior_ok"] for r in subset), count
            )

    def test_perspective_error_in_single_scale(self):
        raw = board()
        self.assertGreater(study.score(study.vertical(raw))["worst_span_pct"], 5)
        stats = study.score(study.rectify(raw))
        self.assertLess(stats["worst_endpoint_pct"], 0.001)
        self.assertLess(stats["worst_span_pct"], 0.001)
        self.assertEqual(stats["endpoints"], 36)
        self.assertEqual(stats["spans"], 6)
        self.assertTrue(stats["boundary_ok"])

    def test_hidden_common_shift_survives_clean_perimeter(self):
        raw = board()
        # Slide only the six inner rows and columns by 0.35 grid pitches.
        for y in range(1, 7):
            for x in range(1, 7):
                raw[8 * y + x, 1] -= 43 * 0.35 / (1 + x / 25)
        stats = study.score(study.rectify(raw))
        self.assertTrue(stats["boundary_ok"])
        self.assertAlmostEqual(stats["worst_endpoint_pct"], 5, places=4)
        self.assertLess(stats["worst_span_pct"], 0.001)
        self.assertFalse(stats["interior_ok"])

    def test_perimeter_check_never_fits_its_own_error(self):
        raw = board()
        raw[4, 1] -= 20
        stats = study.score(study.rectify(raw))
        self.assertFalse(stats["boundary_ok"])
        self.assertTrue(stats["interior_ok"])

    def test_no_recovery_from_bad_anchors(self):
        for value in (board()[0], [np.nan, 0], board()[56]):
            raw = board()
            raw[7] = value
            with self.assertRaises(ValueError):
                study.rectify(raw)

    def test_invalid_geometry(self):
        for points in (board()[:-1], np.zeros((64, 2)), board() * np.nan):
            with self.assertRaises(ValueError):
                study.vertical(points)
            with self.assertRaises(ValueError):
                study.rectify(points)

    def test_calibration_uses_only_other_borders(self):
        data = np.stack([board() + i for i in range(5)])
        with patch.object(
            study.cv2,
            "calibrateCamera",
            return_value=(0.25, np.eye(3), np.zeros(5), None, None),
        ) as solver:
            study.correct(data, 2)
        objects, images = solver.call_args.args[:2]
        self.assertEqual(len(objects), 4)
        self.assertEqual(len(images), 4)
        expected = [
            8 * y + x for y in range(8) for x in range(8) if y in (0, 7) or x in (0, 7)
        ]
        for i, seen in zip((0, 1, 3, 4), images, strict=True):
            np.testing.assert_allclose(seen, data[i, expected], atol=1e-4)

    def test_bad_calibration_stops(self):
        with (
            patch.object(
                study.cv2,
                "calibrateCamera",
                return_value=(np.nan, np.eye(3), np.zeros(5), None, None),
            ),
            self.assertRaises(ValueError),
        ):
            study.correct(np.stack([board()] * 5), 0)

    def test_bad_digest_stops_before_parsing(self):
        with (
            patch.object(study.Path, "read_bytes", return_value=b"bad"),
            self.assertRaisesRegex(ValueError, "digest"),
        ):
            study.load_views()

    def test_horizontal_displacement_on_check_edge(self):
        raw = board()
        raw[24, 0] += 15
        self.assertFalse(study.score(study.rectify(raw))["boundary_ok"])
