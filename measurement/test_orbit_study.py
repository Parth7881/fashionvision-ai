"""Numeric regression checks independent of the optional public fixtures."""

import math
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from measurement.orbit_section import mask_rays, visible_core
from measurement.orbit_study import (
    FOCAL,
    PIXEL,
    RADIUS,
    project,
    reference,
    score,
    split,
)
from measurement.section_fixture import loops_at, models


def ring(x, z, radius):
    t = np.linspace(0, math.tau, 721, endpoint=False)
    return np.column_stack((x + radius * np.cos(t), z + radius * np.sin(t)))


class FixtureTests(unittest.TestCase):
    def test_unknown_data_rejected_before_parsing(self):
        with TemporaryDirectory() as folder:
            (Path(folder) / "base.obj.ref").write_bytes(b"junk")
            with self.assertRaisesRegex(ValueError, "geometry fixture"):
                list(models(folder))

    def test_box_cross_section_and_open_seam(self):
        points = np.array([[-2, 0, -1], [2, 0, -1], [2, 0, 1], [-2, 0, 1]], float)
        v = np.vstack((points, points + (0, 5, 0)))
        sides = []
        for a in range(4):
            b = (a + 1) % 4
            sides.extend([(a, b, b + 4), (a, b + 4, a + 4)])
        faces = np.array(sides)
        (loop,) = loops_at(v, faces, 2)
        for length in reference(loop):
            self.assertAlmostEqual(length, 12, delta=1e-5)  # OpenCV float32
        for incomplete, y in [(faces[:-1], 2), (faces, 0), (faces, 10)]:
            with self.assertRaises(ValueError):
                loops_at(v, incomplete, y)

    def test_split_keeps_disjoint_fingers_and_rejects_joined_limb(self):
        torso = ring(0, 0, 100)
        left, right = ring(-210, 0, 20), ring(210, 0, 20)
        fingers = [ring(240, 10, 3), ring(240, 30, 3)]
        self.assertIs(split([left, torso, right, *fingers]), torso)
        self.assertIsNone(split([torso]))
        self.assertIsNone(split([torso, left, *[ring(20, 20, 3)] * 2]))
        self.assertIsNone(split([torso, ring(0, 0, 30), left, right]))

    def test_unsupported_estimate_is_not_a_refusal(self):
        summary = score([(10, 10), (10, 22), (7, None), (None, None), (None, 1)])
        self.assertEqual(
            summary,
            {
                "attempts": 5,
                "within_10": 1,
                "refused": 2,
                "unsupported": 1,
                "mae": 6,
                "max": 12,
            },
        )


class MaskTests(unittest.TestCase):
    def setUp(self):
        self.body = ring(0, 0, 130)
        self.rings = [self.body, ring(-340, 0, 45), ring(340, 0, 45)]
        self.angles = list(range(0, 360, 15))
        self.frames = project(self.rings, self.angles)

    def test_overlap_can_be_removed_without_reference_input(self):
        rays = mask_rays(self.frames, FOCAL)
        self.assertIsNotNone(rays)
        answer = visible_core(rays, RADIUS, PIXEL)
        self.assertAlmostEqual(answer, 260 * math.pi, delta=5)

    def test_narrow_front_or_no_rear_evidence_is_refused(self):
        for index in (0, 12):
            frames = project(self.rings, self.angles)
            frames[index] = (
                self.angles[index],
                project([self.body], [self.angles[index]])[0][1],
            )
            self.assertIsNone(mask_rays(frames, FOCAL))
        self.assertIsNone(mask_rays(self.frames[:12] + self.frames[13:], FOCAL))

    def test_reject_bad_masks_and_camera_parameters(self):
        for bad in (0, True, math.nan, math.inf):
            self.assertIsNone(mask_rays(self.frames, bad))
        for row in (
            np.ones(1440, bool),
            np.zeros(1440, bool),
            np.ones(1440, np.uint8),
            np.zeros((10, 144), bool),
            np.ones(120, bool),
            None,
        ):
            self.assertIsNone(mask_rays([*self.frames[:-1], (345, row)], FOCAL))
        self.assertIsNone(visible_core(None, RADIUS, PIXEL))
        self.assertIsNone(visible_core([(0, -0.1, 0.1)] * 24, RADIUS, PIXEL))

    def test_coherent_outer_layer_is_invisible_to_the_algorithm(self):
        frames = project([ring(0, 0, 140), *self.rings[1:]], self.angles)
        estimate = visible_core(mask_rays(frames, FOCAL), RADIUS, PIXEL)
        self.assertGreater(estimate - 260 * math.pi, 50)
