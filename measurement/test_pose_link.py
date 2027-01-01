"""Unit tests for the G3 linked pose path.

measurement.pose_link loads LiteRT lazily, so importing it here pulls in no SDK
and these tests must never skip: an import failure is a real failure. Default
discovery needs neither ai_edge_litert nor mediapipe, and the guard tests assert
that no SDK module gets imported. The parity run itself is a separate
integration step: python -m measurement.pose_compare --public-or-synthetic
No run results are recorded in this file.
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import unittest
from typing import ClassVar
from unittest import mock

import numpy as np

from measurement import pose_compare
from measurement.pose_link import anchors, to_source, unpack_models

SDK_ROOTS = {"mediapipe", "ai_edge_litert", "tflite_runtime"}


def _sdk_modules():
    return {n for n in sys.modules if n.split(".")[0] in SDK_ROOTS}


class AnchorTests(unittest.TestCase):
    def test_grid_cells_counts_and_centres(self):
        got = np.asarray(anchors(), dtype=np.float64)
        self.assertEqual(got.shape, (2254, 2))
        self.assertTrue(((got >= 0.0) & (got <= 1.0)).all())
        expected = []
        for cells, per_cell in ((28, 2), (14, 2), (7, 6)):  # strides 8/16/32 on 224
            for row in range(cells):
                for col in range(cells):
                    expected.extend(
                        [((col + 0.5) / cells, (row + 0.5) / cells)] * per_cell
                    )
        self.assertEqual(len(expected), 2254)
        np.testing.assert_allclose(got, np.array(expected), atol=1e-6)


class RotationTests(unittest.TestCase):
    # Original frame 7x3: non-square and asymmetric, so a transpose or a flipped
    # sign cannot pass by accident.
    CASES: ClassVar[dict[int, tuple[list[tuple[int, int]], list[tuple[int, int]]]]] = {
        0: ([(0, 0), (6, 0), (0, 2), (1, 0)], [(0, 0), (6, 0), (0, 2), (1, 0)]),
        90: ([(0, 0), (2, 0), (0, 6), (0, 1)], [(0, 2), (0, 0), (6, 2), (1, 2)]),
        180: ([(0, 0), (6, 0), (0, 2), (1, 0)], [(6, 2), (0, 2), (6, 0), (5, 2)]),
        270: ([(0, 0), (2, 0), (0, 6), (0, 1)], [(6, 0), (6, 2), (0, 0), (5, 0)]),
    }

    def test_to_source_exact_quarter_turn_corners(self):
        for clockwise, (upright, expected) in self.CASES.items():
            with self.subTest(clockwise=clockwise):
                got = to_source(np.array(upright, dtype=np.float64), 7, 3, clockwise)
                np.testing.assert_allclose(
                    np.asarray(got, dtype=np.float64),
                    np.array(expected, dtype=np.float64),
                )

    def test_forward_map_agrees_with_to_source(self):
        pts = np.array([[0.0, 0.0], [2.0, 0.0], [1.5, 0.5]])  # valid in 7x3 and 3x7
        for clockwise in (0, 90, 180, 270):
            upright_w, upright_h = (3, 7) if clockwise in (90, 270) else (7, 3)
            with self.subTest(clockwise=clockwise):
                mine = pose_compare.forward_map(pts, upright_w, upright_h, clockwise)
                theirs = np.asarray(
                    to_source(pts.copy(), 7, 3, clockwise), dtype=np.float64
                )
                np.testing.assert_allclose(mine, theirs, atol=1e-9)

    def test_invalid_angle_rejected(self):
        pts = np.zeros((1, 2), dtype=np.float64)
        for bad in (45, -90, 360, 1, 89.9):
            with self.subTest(angle=bad):
                with self.assertRaises(ValueError):
                    to_source(pts, 7, 3, bad)
                with self.assertRaises(ValueError):
                    pose_compare.forward_map(pts, 7, 3, bad)


class UnpackTests(unittest.TestCase):
    def test_bad_digest_rejected(self):
        for blob in (b"", b"not-a-task-archive", bytes(64)):
            with self.subTest(size=len(blob)), self.assertRaises(ValueError):
                unpack_models(blob)


class MetricGuardTests(unittest.TestCase):
    def test_rejects_wrong_shape_and_non_finite(self):
        good = np.zeros((33, 2))
        short = np.zeros((32, 2))
        nan = good.copy()
        nan[5, 1] = np.nan
        inf = good.copy()
        inf[0, 0] = np.inf
        for a, b in ((good, short), (short, good), (good, nan), (inf, good)):
            with self.subTest(shapes=(a.shape, b.shape)), self.assertRaises(ValueError):
                pose_compare.metrics(a, b)

    def test_tolerance_guards(self):
        base = np.zeros((33, 2))
        outlier = base.copy()
        outlier[0] = [0.0, 4.0]  # max 4.0 > 0.015*200, mean well inside
        m_outlier = pose_compare.metrics(base, outlier)
        self.assertAlmostEqual(m_outlier["max"], 4.0)
        self.assertFalse(pose_compare.passed(m_outlier, 100, 200))
        drift = base + 2.0  # mean 2.828 > 0.005*200, max inside
        m_drift = pose_compare.metrics(base, drift)
        self.assertFalse(pose_compare.passed(m_drift, 100, 200))
        near = base + 0.3
        self.assertTrue(pose_compare.passed(pose_compare.metrics(base, near), 100, 200))


class CliGuardTests(unittest.TestCase):
    def test_exact_opt_in_required_and_no_sdk_import(self):
        before = _sdk_modules()
        bad_argv = (
            [],
            ["--public"],
            ["--public-or-synthetic=yes", "person.jpg"],
            ["--public-or-synthetic", "person.jpg"],
            ["--image", "person.jpg"],
            ["person.jpg"],
            ["-p"],
        )
        for argv in bad_argv:
            with self.subTest(argv=argv):
                err = io.StringIO()
                with (
                    contextlib.redirect_stderr(err),
                    self.assertRaises(SystemExit) as ctx,
                ):
                    pose_compare.main(argv)
                self.assertNotEqual(ctx.exception.code, 0)
        self.assertEqual(before, _sdk_modules())

    def test_mutated_fixture_rejected_before_any_sdk_load(self):
        # Patched FIXTURE: bytes that are not the approved image must fail the
        # digest gate, exit nonzero and load neither LiteRT nor MediaPipe.
        before = _sdk_modules()
        fake = mock.Mock()
        fake.read_bytes.return_value = b"\xff\xd8\xff\xe0 tampered pose fixture"
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(pose_compare, "FIXTURE", fake),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            code = pose_compare.main(["--public-or-synthetic"])
        self.assertEqual(code, 1)
        fake.read_bytes.assert_called_once_with()
        report = json.loads(out.getvalue())
        self.assertFalse(report["pass"])
        self.assertIn("digest", report["error"])
        self.assertNotIn("checks", report)
        self.assertEqual(before, _sdk_modules())


if __name__ == "__main__":
    unittest.main()
