"""Generated tests for synthetic G3 fixtures. No sensor or personal data."""

import unittest

import cv2
import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from measurement.capture import inspect_pose
from measurement.depth import Survey, apparent_height_at_line_cm, project
from measurement.station import Retry, Scale
from measurement.test_capture import SCALE, sample


class GeometryProperties(unittest.TestCase):
    @settings(max_examples=80, derandomize=True, deadline=None)
    @given(
        side=st.booleans(),
        index=st.sampled_from([31, 32]),
        offset_px=st.integers(min_value=3, max_value=17),
        other_heel_visible=st.booleans(),
    )
    def test_one_visible_forefoot_past_tolerance_vetoes_frame(
        self, side, index, offset_px, other_heel_visible
    ):
        pts, mask = sample(side)
        if not other_heel_visible:
            pts[30 if index == 31 else 29].visibility = 0.1
        self.assertEqual(
            inspect_pose([pts], mask, SCALE).view, "side" if side else "front"
        )
        pts[index].y = (380 + offset_px) / mask.shape[0]
        with self.assertRaisesRegex(Retry, "foot_contact"):
            inspect_pose([pts], mask, SCALE)

    @settings(max_examples=100, derandomize=True, deadline=None)
    @given(
        lens_cm=st.integers(55, 130),
        tape_cm=st.integers(180, 340),
        offset_cm=st.integers(-20, 20),
        height_cm=st.integers(140, 210),
    )
    def test_survey_recovers_upright_segment_from_opencv_projection(
        self, lens_cm, tape_cm, offset_cm, height_cm
    ):
        # Camera axes point right, down and forward. Project an independent
        # 120 cm tape interval, the floor and a held-out vertical segment.
        line_cm = tape_cm + offset_cm
        world = np.array(
            [
                [-25, lens_cm - 150, tape_cm],
                [-25, lens_cm - 30, tape_cm],
                [-25, lens_cm, tape_cm],
                [0, lens_cm, line_cm],
                [0, lens_cm - height_cm, line_cm],
            ],
            dtype=float,
        )
        camera = np.array([[900, 0, 600], [0, 900, 1000], [0, 0, 1]], dtype=float)
        pixels, _ = cv2.projectPoints(world, np.zeros(3), np.zeros(3), camera, None)
        top, bottom, floor, feet, crown = pixels[:, 0, 1]
        tape = Scale((bottom - top) / 120, floor, pixels[0, 0, 0])
        line = project(tape, Survey(lens_cm, tape_cm, line_cm))
        self.assertAlmostEqual(line.floor_y, feet, places=7)
        self.assertAlmostEqual(
            apparent_height_at_line_cm(crown, feet, line), height_cm, places=7
        )
