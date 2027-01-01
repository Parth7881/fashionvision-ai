"""Negative-path unit tests for measurement.pose_link (G3 diagnostic scope).

Fake interpreters replace the pinned networks: no task archive, no fixture, no
LiteRT install and no device are needed. These pin control flow only; they say
nothing about landmark accuracy, body measurement or sizing.
"""

import unittest

import numpy as np

try:
    from measurement import pose_link
except ImportError:  # when run from inside measurement/
    import pose_link

BLACK = np.zeros((400, 400, 3), np.uint8)
NEG, POS = -10.0, 10.0
N, C = pose_link.NUM_BOXES, pose_link.NUM_COORDS


class FakeDet:
    """Interpreter stub: get_tensor(i) returns the i-th supplied output."""

    def __init__(self, *tensors):
        self._out = dict(enumerate(tensors))

    def set_tensor(self, index, value):
        self.last = value

    def invoke(self):
        return None

    def get_tensor(self, index):
        return self._out[index]


def fake_lmk(xy, presence):
    """Landmark stub: 39x5 ROI pixels, presence scalar, flat low heatmap."""
    landmarks = np.zeros((pose_link.RAW_LANDMARKS, 5), np.float32)
    landmarks[:, 0:2] = xy
    heat = np.full(
        (pose_link.HM_SIZE, pose_link.HM_SIZE, pose_link.RAW_LANDMARKS),
        -20.0,
        np.float32,
    )
    return FakeDet(landmarks, np.float32([presence]), heat)


def build(logits, boxes=None, lmk=None):
    """PoseLink with stub interpreters; __init__ and its hash checks bypassed."""
    link = pose_link.PoseLink.__new__(pose_link.PoseLink)
    link._anchors = pose_link.anchors()
    link._det = FakeDet(
        np.zeros((N, C), np.float32) if boxes is None else boxes, logits
    )
    link._lmk = lmk
    link._det_in = link._lmk_in = 0
    link._det_out = {"boxes": 0, "scores": 1}
    link._lmk_out = {"landmarks": 0, "presence": 1, "heatmap": 2}
    return link


def place(anchors_xy, idx, centre, size, kp0, kp1):
    """Raw box row that decodes to these normalised 224-letterbox values."""
    row = np.zeros(C, np.float32)
    anchor = anchors_xy[idx]
    row[0:2] = (np.asarray(centre, float) - anchor) * pose_link.DET_SIZE
    row[2:4] = size * pose_link.DET_SIZE
    row[4:6] = (np.asarray(kp0, float) - anchor) * pose_link.DET_SIZE
    row[6:8] = (np.asarray(kp1, float) - anchor) * pose_link.DET_SIZE
    return row


def single_pose(presence):
    """One box: kp0 at frame centre, kp1 60 px below -> theta = pi, ROI 150 px."""
    anchors_xy = pose_link.anchors()
    boxes = np.zeros((N, C), np.float32)
    boxes[7] = place(anchors_xy, 7, (0.5, 0.5), 0.5, (0.5, 0.5), (0.5, 0.65))
    logits = np.full(N, NEG, np.float32)
    logits[7] = POS
    return build(logits, boxes, fake_lmk((128.0, 0.0), presence))


class NegativePaths(unittest.TestCase):
    def test_no_detector_positive(self):
        link = build(np.full(N, NEG, np.float32))
        self.assertEqual(link.observe(BLACK), ([], None))
        self.assertFalse(link.has_detection(BLACK))
        self.assertIsNone(link.detect(BLACK, clockwise=0))

    def test_two_boxes_none_but_detection_true(self):
        anchors_xy = pose_link.anchors()
        boxes = np.zeros((N, C), np.float32)
        boxes[0] = place(anchors_xy, 0, (0.2, 0.2), 0.08, (0.2, 0.2), (0.2, 0.26))
        boxes[1000] = place(anchors_xy, 1000, (0.8, 0.8), 0.08, (0.8, 0.8), (0.8, 0.86))
        logits = np.full(N, NEG, np.float32)
        logits[0] = logits[1000] = POS
        link = build(logits, boxes)
        with self.assertRaisesRegex(pose_link.UncertainPose, "one_person"):
            link.observe(BLACK)
        self.assertTrue(link.has_detection(BLACK))
        self.assertIsNone(link.detect(BLACK, clockwise=0))

    def test_nonfinite_raises_even_on_black(self):
        boxes = np.zeros((N, C), np.float32)
        boxes[0, 0] = np.nan
        link = build(np.full(N, NEG, np.float32), boxes)
        self.assertRaises(RuntimeError, link.has_detection, BLACK)
        self.assertRaises(RuntimeError, link.detect, BLACK)

    def test_low_presence_is_none_with_detection(self):
        link = single_pose(0.1)
        with self.assertRaisesRegex(pose_link.UncertainPose, "landmark"):
            link.observe(BLACK)
        self.assertTrue(link.has_detection(BLACK))
        self.assertIsNone(link.detect(BLACK, clockwise=0))

    def test_roi_rotation_maps_back(self):
        points = single_pose(0.9).detect(BLACK, clockwise=0)
        self.assertEqual(points.shape, (pose_link.NUM_LANDMARKS, 2))
        self.assertTrue(np.allclose(points, [[200.0, 275.0]], atol=1e-3))

    def test_mask_coordinates_confidence_and_zero_padding(self):
        link = single_pose(0.9)
        link._mask_index = 3
        raw = np.full((1, 256, 256, 1), NEG, np.float32)
        raw[:, :128, :, :] = POS
        link._lmk._out[3] = raw
        link._lmk._out[0][:, 3:5] = (np.log(3), -np.log(3))
        # A deliberately collapsed skeleton remains useful for testing mask
        # projection. It must never be returned as a fitting candidate.
        poses, mask = link.raw_observation(BLACK)
        with self.assertRaisesRegex(pose_link.UncertainPose, "stand_upright"):
            link.observe(BLACK)
        self.assertEqual(len(poses), 1)
        self.assertEqual(len(poses[0]), 33)
        p = poses[0][0]
        np.testing.assert_allclose(p, (0.5, 275 / 400, 0.75, 0.25), atol=1e-5)
        self.assertEqual(mask.dtype, np.float32)
        self.assertEqual(mask.shape, BLACK.shape[:2])
        self.assertEqual(mask[20, 20], 0)
        # The test crop rotates 180 degrees, so its top half maps below centre.
        self.assertGreater(mask[245, 200], 0.99)
        self.assertLess(mask[155, 200], 0.01)

    def test_missing_or_bad_mask_never_counts_as_an_empty_frame(self):
        link = single_pose(0.9)
        link._mask_index = 3
        for raw in (
            np.zeros((1, 128, 512, 1), np.float32),
            np.zeros((1, 256, 256, 1), np.int32),
            np.full((1, 256, 256, 1), np.nan, np.float32),
        ):
            link._lmk._out[3] = raw
            with self.assertRaisesRegex(RuntimeError, "segmentation"):
                link.observe(BLACK)

    def test_weighted_nms_merges_overlap(self):
        coords = np.zeros((2, C))
        coords[0, 0:4] = (0.50, 0.50, 0.20, 0.20)
        coords[1, 0:4] = (0.52, 0.50, 0.20, 0.20)
        merged = pose_link._weighted_nms(coords, np.array([0.9, 0.3]))
        self.assertEqual(len(merged), 1)
        self.assertAlmostEqual(merged[0][0], 0.505, places=9)


class StandingEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.points = [pose_link.Point(0.5, 0.08, 0.9, 0.9)] * 33
        for side in (0, 1):
            for index, y in ((11, 0.23), (23, 0.45), (25, 0.64), (27, 0.88)):
                self.points[index + side] = self.points[0]._replace(y=y)

    def test_valid_frontal_and_one_visible_side(self):
        pose_link.require_standing_evidence(self.points)
        for i in (11, 23, 25, 27):
            self.points[i] = self.points[i]._replace(visibility=0.01)
        pose_link.require_standing_evidence(self.points)

    def test_do_not_assemble_opposite_legs(self):
        self.points[25] = self.points[25]._replace(presence=0.5)
        self.points[28] = self.points[28]._replace(visibility=0.5)
        with self.assertRaises(pose_link.UncertainPose):
            pose_link.require_standing_evidence(self.points)

    def test_impossible_joint_order_and_bad_confidence(self):
        for change in (
            {"y": 0.95},
            {"y": 0.45},
            {"x": 1},
            {"x": float("nan")},
            {"presence": 1.01},
            {"visibility": float("nan")},
        ):
            with self.subTest(change=change):
                p = self.points.copy()
                for i in (25, 26):
                    p[i] = p[i]._replace(**change)
                with self.assertRaises(pose_link.UncertainPose):
                    pose_link.require_standing_evidence(p)

    def test_tiny_or_cropped_person_cannot_pass(self):
        for p in (
            [pt._replace(y=pt.y / 4) for pt in self.points],
            [self.points[0]._replace(y=-0.1), *self.points[1:]],
            self.points[:-1],
        ):
            with self.assertRaises(pose_link.UncertainPose):
                pose_link.require_standing_evidence(p)


if __name__ == "__main__":
    unittest.main()
