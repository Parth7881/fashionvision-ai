"""Offline flat-object diagnostic. Two blank light rectangles on a dark plane.

Only the larger sheet supplies scale. No file access or automatic sizing.
"""

import cv2
import numpy as np

from .rectified_station import map_plane
from .station import Retry


def _sides(q):
    return np.linalg.norm(q - np.roll(q, 1, axis=0), axis=1)


def _quad(contour, shape):
    # Preserve contour winding for the existing plane mapper.
    poly = cv2.approxPolyDP(contour, 0.012 * cv2.arcLength(contour, True), True)
    if len(poly) != 4 or not cv2.isContourConvex(poly):
        raise Retry("need_four_corners")
    q = poly[:, 0].astype(float)
    if np.any(q < 8) or np.any(q >= np.array(shape[::-1]) - 8):
        raise Retry("keep_border_visible")
    sides = _sides(q)
    if min(sides) < 100 or max(abs(sides / np.roll(sides, 2) - 1)) > 0.2:
        raise Retry("move_closer_or_level")
    # Reject notches and curved or obscured edges. Area alone can miss these.
    nearest = np.full(len(contour), np.inf)
    lines = []
    for start, end in zip(q, np.roll(q, -1, axis=0)):
        d = end - start
        points = contour[:, 0] - start
        t = points @ d / (d @ d)
        residual = np.linalg.norm(points - np.clip(t, 0, 1)[:, None] * d, axis=1)
        nearest = np.minimum(nearest, residual)
        # Approximation often picks a pixel inside a rounded corner. Fit
        # the straight middle of each edge and intersect its neighbours.
        keep = (t > 0.1) & (t < 0.9) & (residual < max(4, min(sides) * 0.012))
        if keep.sum() < 0.45 * np.linalg.norm(d):
            raise Retry("insufficient_edge")
        vx, vy, x, y = cv2.fitLine(contour[keep], cv2.DIST_L2, 0, 0.01, 0.01).ravel()
        lines.append([-vy, vx, vy * x - vx * y])
    if nearest.max() > max(3, min(sides) * 0.012):
        raise Retry("uneven_edges")
    corners = np.cross(np.roll(lines, 1, axis=0), np.asarray(lines))
    if min(abs(corners[:, 2])) < 0.8:
        raise Retry("check_corner_angles")
    refined = corners[:, :2] / corners[:, 2:]
    if max(np.linalg.norm(q - refined, axis=1)) > max(4, min(sides) * 0.015):
        raise Retry("unstable_corners")
    return refined


def _estimate(mask):
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    objects = sorted(
        (c for c in contours if cv2.contourArea(c) >= mask.size * 0.01),
        key=cv2.contourArea,
        reverse=True,
    )
    if len(objects) != 2:
        raise Retry("need_two_objects")
    sheet, paper = objects
    area = cv2.contourArea(sheet)
    if area < 0.12 * mask.size or not 0.06 <= cv2.contourArea(paper) / area <= 0.75:
        raise Retry("ambiguous_scale")
    ref, obj = (_quad(c, mask.shape) for c in objects)
    # From any starting corner the first edge must follow A4's long side.
    if np.linalg.norm(ref[1] - ref[0]) < np.linalg.norm(ref[3] - ref[0]):
        ref = np.roll(ref, 1, axis=0)
    edges = _sides(ref)
    if not 1.30 <= edges[1::2].sum() / edges[::2].sum() <= 1.54:
        raise Retry("check_a4_and_tilt")
    mapped = map_plane(obj, ref, [(0, 0), (0, 297), (210, 297), (210, 0)])
    lengths = _sides(mapped)
    vectors = (mapped - np.roll(mapped, 1, axis=0)) / lengths[:, None]
    cosine = np.sum(vectors * np.roll(vectors, 1, axis=0), axis=1)
    if max(abs(cosine)) > 0.04 or max(abs(lengths[:2] - lengths[2:])) > 3:
        raise Retry("check_rectangle_and_plane")
    return np.sort((lengths[:2] + lengths[2:]) / 2)


def predict(gray):
    """Return short and long side estimates in mm without any tape inputs."""
    if (
        not isinstance(gray, np.ndarray)
        or gray.ndim != 2
        or gray.dtype != np.uint8
        or min(gray.shape) < 480
    ):
        raise Retry("need_grayscale_frame")
    if max(gray.shape) > min(gray.shape) * 3:
        raise Retry("check_framing")
    if max(gray.shape) > 2000:
        scale = 2000 / max(gray.shape)
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    smooth = cv2.GaussianBlur(gray, (5, 5), 1.2)
    low, high = np.percentile(smooth, [10, 90])
    if high - low < 70:
        raise Retry("low_contrast")
    readings = np.array(
        [
            _estimate(
                cv2.threshold(
                    smooth, low + weight * (high - low), 255, cv2.THRESH_BINARY
                )[1]
            )
            for weight in (0.4, 0.5, 0.6)
        ]
    )
    if not np.isfinite(readings).all() or max(np.ptp(readings, axis=0)) > 2:
        raise Retry("unstable_edges")
    return tuple(float(round(n, 1)) for n in np.median(readings, axis=0))


def review(estimate, first, second):
    """Check the frozen estimate against two separate short/long readings.

    Conditional ±3 mm tape scenario. The ±5 mm diagnostic band compares the
    actual nominal-A4 estimator output, including any scale or lens biases.
    """
    for pair in (estimate, first, second):
        if (
            not isinstance(pair, (tuple, list))
            or len(pair) != 2
            or any(type(v) not in (float, int) for v in pair)
            or not 0 < pair[0] <= pair[1] <= 500
        ):
            raise ValueError("Expected short and long dimensions in mm")
    if max(abs(a - b) for a, b in zip(first, second)) > 1:
        return {"result": "unstable"}
    intervals = [
        (x - max(a, b) - 3, x - min(a, b) + 3)
        for x, a, b in zip(estimate, first, second)
    ]
    result = "uncertain"
    if all(-5 <= lo <= hi <= 5 for lo, hi in intervals):
        result = "consistent"
    elif any(lo > 5 or hi < -5 for lo, hi in intervals):
        result = "outside"
    return {"result": result, "error_intervals_mm": intervals}
