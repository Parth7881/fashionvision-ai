"""Vertical tape reference and independent target for the G3 experiment."""

import math
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

TAPE = {10: 30, 11: 90, 12: 150}
TARGET = (20, 21, 22, 23)  # clockwise from top left
VOCAB = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
_PARAMS = cv2.aruco.DetectorParameters()
_PARAMS.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
_DETECTOR = cv2.aruco.ArucoDetector(VOCAB, _PARAMS)


class Retry(ValueError):
    """A failed quality check, never a zero measurement."""


@dataclass(frozen=True)
class Scale:
    px_cm: float
    floor_y: float
    tape_x: float


def detect(image):
    """Find unambiguous tag centres in upright, unmirrored image coordinates."""
    corners, ids, _ = _DETECTOR.detectMarkers(image)
    result = {}
    if ids is None:
        return result
    for code, square in zip(ids.ravel(), corners):
        if code not in TAPE and code not in TARGET:
            continue
        if code in result:
            raise Retry("duplicate_marker")
        points = square.reshape(4, 2)
        lengths = np.linalg.norm(points - np.roll(points, 1, axis=0), axis=1)
        if lengths.min() < 16 or lengths.max() > 1.2 * lengths.min():
            raise Retry("marker_distorted_or_small")
        result[int(code)] = points.mean(axis=0)
    return result


def read_scale(tags):
    """Only the tape sets scale. Accept near-frontal views with mild perspective."""
    if not TAPE.keys() <= tags.keys():
        raise Retry("tape_missing")
    x, y = np.array([tags[i] for i in TAPE], dtype=float).T
    steps = -np.diff(y) / np.diff(list(TAPE.values()))
    ratio = steps.mean()
    if (
        not np.isfinite([x, y]).all()
        or ratio <= 0
        or np.ptp(steps) > ratio * 0.04
        or np.ptp(x) > 2 * ratio
    ):
        raise Retry("tape_geometry")
    return Scale(float(ratio), float(y[0] + TAPE[10] * ratio), float(x.mean()))


def measure_target(tags, scale):
    if not set(TARGET) <= tags.keys():
        raise Retry("target_missing")
    a, b, c, d = (tags[key] for key in TARGET)
    widths = np.array([b[0] - a[0], c[0] - d[0]])
    heights = np.array([d[1] - a[1], c[1] - b[1]])
    for spans, tilt in (
        (widths, (a[1] - b[1], d[1] - c[1])),
        (heights, (a[0] - d[0], b[0] - c[0])),
    ):
        if (
            not np.isfinite([spans, tilt]).all()
            or spans.min() <= 0
            or np.ptp(spans) > 0.05 * spans.mean()
            or np.max(np.abs(tilt)) > 0.05 * spans.mean()
        ):
            raise Retry("target_geometry")
    return float(widths.mean() / scale.px_cm), float(heights.mean() / scale.px_cm)


def trial(path: Path, width_cm: float, height_cm: float):
    """Reference dimensions are used only for scoring, after both predictions."""
    if not all(math.isfinite(v) and v > 0 for v in (width_cm, height_cm)):
        raise ValueError("Reference dimensions must be positive and finite")
    try:
        image = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        if image is None:
            raise Retry("image_unreadable")
        tags = detect(image)
        scale = read_scale(tags)
        width, height = measure_target(tags, scale)
    except Retry as exc:
        return {"status": str(exc)}
    except (cv2.error, OSError):
        return {"status": "image_unreadable"}
    row = {"status": "measured", "px_cm": round(scale.px_cm, 4)}
    for axis, value, actual in [
        ("width", width, width_cm),
        ("height", height, height_cm),
    ]:
        row[axis + "_cm"] = round(value, 3)
        row[axis + "_error_cm"] = round(value - actual, 3)
        row[axis + "_abs_cm"] = round(abs(value - actual), 3)
    return row
