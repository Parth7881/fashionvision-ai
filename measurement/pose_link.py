"""Diagnostic link between the pinned pose detector and pose landmarks models.

G3 experiment scope only: given the verified model blob and an approved fixture,
returns landmark pixels for parity comparison or a single upright silhouette
and normalised landmarks for public/synthetic measurement diagnostics.
No capture, storage, size recommendation or MediaPipe Tasks dependency.
"""

from __future__ import annotations

import hashlib
import io
import math
import zipfile
from typing import NamedTuple

import cv2
import numpy as np


class Point(NamedTuple):
    x: float
    y: float
    visibility: float
    presence: float


class UncertainPose(ValueError):
    """A candidate that cannot be used as either a person or an empty scene."""


def require_standing_evidence(points):
    """Screen upright fitting candidates, never infer emptiness or a size.

    Coordinates are fractions of the upright frame. A profile may hide the far
    leg, but mixing joints across sides can make a spurious standing skeleton.
    Keep this weaker than the downstream framing and orientation checks.
    """
    if len(points) != 33:
        raise UncertainPose("landmark")

    def supported(p):
        return (
            0 < p.x < 1
            and 0 < p.y < 1
            and 0.5 < p.visibility <= 1
            and 0.5 < p.presence <= 1
        )

    nose = points[0]
    if supported(nose):
        for side in (0, 1):
            chain = [points[i + side] for i in (11, 23, 25, 27)]
            if not all(map(supported, chain)):
                continue
            shoulder, hip, knee, ankle = (p.y for p in chain)
            if nose.y < shoulder < hip < knee < ankle and ankle - nose.y >= 0.30:
                return
    raise UncertainPose("stand_upright")


TASK_SHA256 = "59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a"
DETECTOR_SHA256 = "46837eb883e6ec75b52c5f5ff6a9b78bd35e66c13f95e8c3566c582d146cb1d9"
LANDMARK_SHA256 = "ad6cfd3c903eb31a4ee788b809e45ecf9fa69923b69b9f3f2d9ae616ff433e58"
DETECTOR_NAME = "pose_detector.tflite"
LANDMARK_NAME = "pose_landmarks_detector.tflite"

DET_SIZE, LMK_SIZE, NUM_BOXES, NUM_COORDS = 224, 256, 2254, 12
RAW_LANDMARKS, NUM_LANDMARKS, HM_SIZE, HM_KERNEL = 39, 33, 64, 7
MIN_SCORE, MIN_PRESENCE, HM_MIN, NMS_IOU, ROI_SCALE = 0.5, 0.5, 0.5, 0.3, 2.5
ANGLES = (0, 90, 180, 270)
_ROT = {
    90: cv2.ROTATE_90_CLOCKWISE,
    180: cv2.ROTATE_180,
    270: cv2.ROTATE_90_COUNTERCLOCKWISE,
}


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -50.0, 50.0)))


def unpack_models(blob):
    """Verify the task archive and both members, returning raw model bytes."""
    if not isinstance(blob, (bytes, bytearray, memoryview)):
        raise TypeError("blob must be bytes-like")
    data = bytes(blob)
    if hashlib.sha256(data).hexdigest() != TASK_SHA256:
        raise ValueError("task archive sha256 mismatch")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = {n.rsplit("/", 1)[-1]: n for n in archive.namelist()}
            if DETECTOR_NAME not in members or LANDMARK_NAME not in members:
                raise ValueError("task archive is missing a required model member")
            detector = archive.read(members[DETECTOR_NAME])
            landmark = archive.read(members[LANDMARK_NAME])
    except zipfile.BadZipFile as exc:
        raise ValueError("task archive is not a readable zip") from exc
    if hashlib.sha256(detector).hexdigest() != DETECTOR_SHA256:
        raise ValueError("pose_detector member sha256 mismatch")
    if hashlib.sha256(landmark).hexdigest() != LANDMARK_SHA256:
        raise ValueError("pose_landmarks_detector member sha256 mismatch")
    return detector, landmark


def anchors():
    """Fixed SSD anchor centres, (2254, 2) normalised XY on the 224 letterbox."""
    layers = []
    for stride, per_cell in ((8, 2), (16, 2), (32, 6)):
        fm = math.ceil(DET_SIZE / stride)
        centres = (np.arange(fm, dtype=np.float64) + 0.5) / fm
        grid_x, grid_y = np.meshgrid(centres, centres)
        cells = np.stack([grid_x.ravel(), grid_y.ravel()], axis=1)
        layers.append(np.repeat(cells, per_cell, axis=0))
    return np.concatenate(layers, axis=0)


def _check_angle(clockwise):
    try:
        angle = int(clockwise)
    except (TypeError, ValueError):
        raise ValueError("clockwise must be 0, 90, 180 or 270") from None
    if angle != clockwise or angle not in ANGLES:
        raise ValueError("clockwise must be 0, 90, 180 or 270")
    return angle


def to_source(xy, width, height, clockwise):
    """Map points in the clockwise-rotated frame back to original pixels.

    width and height are the original (unrotated) size; the pixel-centre
    convention is width-1 / height-1.
    """
    angle = _check_angle(clockwise)
    w, h = int(width), int(height)
    if w < 1 or h < 1:
        raise ValueError("width and height must be positive")
    points = np.asarray(xy, dtype=np.float64)
    if points.ndim == 0 or points.shape[-1] != 2:
        raise ValueError("xy must have 2 as its last dimension")
    flat = points.reshape(-1, 2)
    x, y = flat[:, 0], flat[:, 1]
    if angle == 0:
        mapped = np.stack([x, y], axis=1)
    elif angle == 90:
        mapped = np.stack([y, (h - 1) - x], axis=1)
    elif angle == 180:
        mapped = np.stack([(w - 1) - x, (h - 1) - y], axis=1)
    else:
        mapped = np.stack([(w - 1) - y, x], axis=1)
    return mapped.reshape(points.shape)


def _check_image(bgr):
    if not isinstance(bgr, np.ndarray):
        raise TypeError("bgr must be a numpy array")
    if bgr.dtype != np.uint8 or bgr.ndim != 3 or bgr.shape[2] != 3:
        raise ValueError("bgr must be a uint8 HxWx3 array")
    if bgr.shape[0] < 1 or bgr.shape[1] < 1:
        raise ValueError("bgr must be non-empty")
    return np.ascontiguousarray(bgr)


def _roi_affine(cx, cy, width, height, theta, out_w, out_h):
    """Affine taking the rotated ROI corners onto (0,0)..(out_w,out_h)."""
    a, b = math.cos(theta), math.sin(theta)
    hw, hh = width / 2.0, height / 2.0
    src = np.float32(
        [
            [cx - a * hw + b * hh, cy - b * hw - a * hh],
            [cx + a * hw + b * hh, cy + b * hw - a * hh],
            [cx - a * hw - b * hh, cy - b * hw + a * hh],
        ]
    )
    dst = np.float32([[0.0, 0.0], [out_w, 0.0], [0.0, out_h]])
    return cv2.getAffineTransform(src, dst)


def _apply(matrix, points):
    mat = np.asarray(matrix, dtype=np.float64)
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    return pts @ mat[:, :2].T + mat[:, 2]


def _input_index(interpreter, size):
    details = interpreter.get_input_details()
    if len(details) != 1:
        raise RuntimeError("expected exactly one model input")
    entry = details[0]
    if entry["dtype"] != np.float32:
        raise RuntimeError("model input is not float32")
    if int(np.prod(entry["shape"])) != size * size * 3:
        raise RuntimeError(f"model input size does not match {size} RGB")
    return entry["index"]


def _output_map(interpreter, wanted):
    by_size = {}
    for entry in interpreter.get_output_details():
        if entry["dtype"] == np.float32:
            by_size.setdefault(int(np.prod(entry["shape"])), []).append(entry["index"])
    mapping = {}
    for name, size in wanted.items():
        hits = by_size.get(size, [])
        if len(hits) != 1:
            raise RuntimeError(f"cannot identify output '{name}' by size {size}")
        mapping[name] = hits[0]
    return mapping


def _invoke(interpreter, in_index, tensor, out_map):
    """Run one inference; raise RuntimeError if any output tensor is non-finite.

    A non-finite tensor is a model or runtime fault, not a negative detection,
    so it must never be reported as "no pose". Review identified that as a way
    a broken run could silently pass the black reference frame; no such run has
    been observed here. This raises on black like any other input.
    """
    interpreter.set_tensor(in_index, tensor[None].astype(np.float32, copy=False))
    interpreter.invoke()
    outputs = {}
    for name, index in out_map.items():
        value = np.asarray(interpreter.get_tensor(index), dtype=np.float64).reshape(-1)
        if not np.all(np.isfinite(value)):
            raise RuntimeError(f"model returned non-finite values for output '{name}'")
        outputs[name] = value
    return outputs


def _weighted_nms(coords, scores):
    """Weighted IoU suppression; merges overlaps instead of picking the top box."""
    order = np.argsort(-scores, kind="stable")
    x0 = coords[:, 0] - coords[:, 2] / 2.0
    y0 = coords[:, 1] - coords[:, 3] / 2.0
    x1, y1 = x0 + coords[:, 2], y0 + coords[:, 3]
    area = np.maximum(coords[:, 2], 0.0) * np.maximum(coords[:, 3], 0.0)
    merged = []
    while order.size and len(merged) < 2:
        head = order[0]
        iw = np.maximum(
            0.0, np.minimum(x1[head], x1[order]) - np.maximum(x0[head], x0[order])
        )
        ih = np.maximum(
            0.0, np.minimum(y1[head], y1[order]) - np.maximum(y0[head], y0[order])
        )
        inter = iw * ih
        union = area[head] + area[order] - inter
        iou = np.where(union > 0.0, inter / np.where(union > 0.0, union, 1.0), 0.0)
        iou[0] = 1.0
        group = order[iou > NMS_IOU]
        weight = scores[group]
        total = float(weight.sum())
        if total > 0.0:
            merged.append((coords[group] * weight[:, None]).sum(axis=0) / total)
        else:
            merged.append(coords[head])
        order = order[iou <= NMS_IOU]
    return merged


def _refine(xy, heatmap):
    """Sigmoid-weighted 7x7 centre of mass, integer col/64 and row/64 bins."""
    offset = (HM_KERNEL - 1) // 2
    out = xy.copy()
    for i in range(out.shape[0]):
        col, row = int(out[i, 0] * HM_SIZE), int(out[i, 1] * HM_SIZE)
        if not (0 <= col < HM_SIZE and 0 <= row < HM_SIZE):
            continue
        cols = np.arange(max(0, col - offset), min(HM_SIZE, col + offset + 1))
        rows = np.arange(max(0, row - offset), min(HM_SIZE, row + offset + 1))
        window = _sigmoid(heatmap[rows[0] : rows[-1] + 1, cols[0] : cols[-1] + 1, i])
        total = float(window.sum())
        if total <= 0.0 or float(window.max()) < HM_MIN:
            continue
        out[i, 0] = float((window.sum(axis=0) * cols).sum() / total) / HM_SIZE
        out[i, 1] = float((window.sum(axis=1) * rows).sum() / total) / HM_SIZE
    return out


class PoseLink:
    """Links the two verified networks on a fixture."""

    anchors = staticmethod(anchors)
    to_source = staticmethod(to_source)

    def __init__(self, blob):
        detector, landmark = unpack_models(blob)
        from ai_edge_litert.interpreter import Interpreter

        self._det = Interpreter(model_content=detector, num_threads=1)
        self._lmk = Interpreter(model_content=landmark, num_threads=1)
        self._det.allocate_tensors()
        self._lmk.allocate_tensors()
        self._det_in = _input_index(self._det, DET_SIZE)
        self._lmk_in = _input_index(self._lmk, LMK_SIZE)
        self._det_out = _output_map(
            self._det, {"boxes": NUM_BOXES * NUM_COORDS, "scores": NUM_BOXES}
        )
        self._lmk_out = _output_map(
            self._lmk,
            {
                "landmarks": RAW_LANDMARKS * 5,
                "presence": 1,
                "heatmap": HM_SIZE * HM_SIZE * RAW_LANDMARKS,
            },
        )
        self._mask_index = _output_map(self._lmk, {"mask": LMK_SIZE**2})["mask"]
        self._anchors = anchors()
        for interp, index, size, out_map in (
            (self._det, self._det_in, DET_SIZE, self._det_out),
            (self._lmk, self._lmk_in, LMK_SIZE, self._lmk_out),
        ):
            _invoke(interp, index, np.zeros((size, size, 3), np.float32), out_map)

    def _upright(self, bgr, clockwise):
        """Validated RGB frame in the upright orientation, plus original size."""
        angle = _check_angle(clockwise)
        image = _check_image(bgr)
        src_h, src_w = image.shape[:2]
        upright = image if angle == 0 else cv2.rotate(image, _ROT[angle])
        return cv2.cvtColor(upright, cv2.COLOR_BGR2RGB), src_w, src_h

    def _detector(self, rgb):
        """Shared detector pass: letterbox, invoke, decode anchors, sigmoid scores."""
        h, w = rgb.shape[:2]
        side = float(max(w, h))
        det_mat = _roi_affine(w / 2.0, h / 2.0, side, side, 0.0, DET_SIZE, DET_SIZE)
        patch = cv2.warpAffine(
            rgb,
            det_mat,
            (DET_SIZE, DET_SIZE),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(0, 0, 0),
        )
        out = _invoke(
            self._det,
            self._det_in,
            patch.astype(np.float32) / 127.5 - 1.0,
            self._det_out,
        )
        coords = out["boxes"].reshape(NUM_BOXES, NUM_COORDS) / float(DET_SIZE)
        coords[:, 0:2] += self._anchors
        coords[:, 4:NUM_COORDS] += np.tile(self._anchors, (1, 4))
        scores = _sigmoid(out["scores"].reshape(NUM_BOXES))
        return det_mat, coords, scores

    def has_detection(self, bgr, clockwise=0):
        """Opt-in diagnostic: True if any detector score reaches MIN_SCORE.

        First-stage detector only, before NMS, ROI alignment and landmark
        presence, so a None from detect() can be separated from "the detector
        found nothing". Raises RuntimeError on non-finite tensors. Never called
        by detect(); not a readiness, sizing or capture signal.
        """
        rgb = self._upright(bgr, clockwise)[0]
        return bool(np.any(self._detector(rgb)[2] >= MIN_SCORE))

    def detect(self, bgr, clockwise=0):
        """Return (33, 2) finite source pixels, or None when not usable."""
        try:
            return self._solve(bgr, clockwise, silhouette=False)
        except UncertainPose:
            return None

    def raw_observation(self, bgr):
        """Unfiltered network output for diagnostics only, never a capture signal."""
        result = self._solve(bgr, 0, silhouette=True)
        return ([], None) if result is None else result

    def observe(self, bgr):
        """Require coherent full-body evidence before exposing a fitting candidate."""
        people, mask = self.raw_observation(bgr)
        if people:
            require_standing_evidence(people[0])
        return people, mask

    def _solve(self, bgr, clockwise, *, silhouette):
        angle = _check_angle(clockwise)
        rgb, src_w, src_h = self._upright(bgr, angle)
        det_mat, coords, scores = self._detector(rgb)
        keep = scores >= MIN_SCORE
        if not np.any(keep):
            return None
        merged = _weighted_nms(coords[keep], scores[keep])
        if len(merged) != 1:
            raise UncertainPose("one_person")
        align = _apply(
            cv2.invertAffineTransform(det_mat), merged[0][4:8].reshape(2, 2) * DET_SIZE
        )
        delta = align[1] - align[0]
        roi = ROI_SCALE * float(math.hypot(delta[0], delta[1]))
        if not np.all(np.isfinite(align)) or not math.isfinite(roi) or roi < 1.0:
            raise UncertainPose("landmark")
        theta = math.atan2(delta[1], delta[0]) + math.pi / 2.0
        lmk_mat = _roi_affine(
            align[0, 0], align[0, 1], roi, roi, theta, LMK_SIZE, LMK_SIZE
        )
        crop = cv2.warpAffine(
            rgb,
            lmk_mat,
            (LMK_SIZE, LMK_SIZE),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REPLICATE,
        )
        out = _invoke(
            self._lmk, self._lmk_in, crop.astype(np.float32) / 255.0, self._lmk_out
        )
        if float(out["presence"][0]) < MIN_PRESENCE:
            raise UncertainPose("landmark")
        xy = out["landmarks"].reshape(RAW_LANDMARKS, 5)[:NUM_LANDMARKS, 0:2] / float(
            LMK_SIZE
        )
        xy = _refine(xy, out["heatmap"].reshape(HM_SIZE, HM_SIZE, RAW_LANDMARKS))
        points = _apply(cv2.invertAffineTransform(lmk_mat), xy * LMK_SIZE)
        points = to_source(points, src_w, src_h, angle)
        if points.shape != (NUM_LANDMARKS, 2) or not np.all(np.isfinite(points)):
            raise UncertainPose("landmark")
        if not silhouette:
            return points

        # Read the mask from this same invocation. Never infer it from XY
        # or use the model's world coordinates as a physical scale.
        logits = self._lmk.get_tensor(self._mask_index)
        if (
            logits.shape != (1, LMK_SIZE, LMK_SIZE, 1)
            or logits.dtype != np.float32
            or not np.isfinite(logits).all()
        ):
            raise RuntimeError("Invalid segmentation tensor")
        probability = _sigmoid(logits[0, :, :, 0])
        # lmk_mat maps frame to crop. Sample the probability plane using
        # that direction, with zero background outside the model crop.
        mask = cv2.warpAffine(
            probability,
            lmk_mat,
            (src_w, src_h),
            flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=0,
        )
        confidence = _sigmoid(
            out["landmarks"].reshape(RAW_LANDMARKS, 5)[:NUM_LANDMARKS, 3:5]
        )
        pose = [
            Point(float(x / src_w), float(y / src_h), float(v), float(p))
            for (x, y), (v, p) in zip(points, confidence, strict=True)
        ]
        return [pose], mask
