"""Exploratory horizontal span only, assuming common magnification.

No camera authority. The operator must confirm two flat, level rectangular
pages on one plane, viewed nearly straight down. Do not infer paper format.
"""

import cv2
import numpy as np

from .station import Retry


def _middle(labels, label, box):
    x, y, w, h, _ = map(int, box)
    rows, cols = labels.shape
    if min(x, y, cols - x - w, rows - y - h) < 8 or min(w, h) < 120:
        raise Retry("framing")
    # At each scanline, internal print may split a bright page into many runs.
    # Only the outside limits of that connected component are relevant.
    half = int(h * 0.15)
    mid = y + h // 2
    band = labels[mid - half : mid + half + 1, x : x + w] == label
    if not band.any(axis=1).all():
        raise Retry("missing_row")
    left = band.argmax(axis=1)
    right = w - band[:, ::-1].argmax(axis=1)
    widths = right - left
    if widths.min() < 100 or np.ptp(widths) > np.median(widths) * 0.02:
        raise Retry("variable_span")
    offsets = np.arange(-half, half + 1)

    def intercept(edge):
        points = np.column_stack((edge, offsets)).astype(np.float32)
        vx, vy, cx, cy = cv2.fitLine(points, cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
        if abs(vy) < 0.995:
            raise Retry("side_tilt")
        slope = vx / vy
        centre = cx - slope * cy
        if max(abs(edge - (centre + slope * offsets))) > 3:
            raise Retry("side_residual")
        return float(centre)

    return intercept(right) - intercept(left)


def ratio(gray):
    """Estimate lower width / upper width. No ruler or target values used."""
    if (
        not isinstance(gray, np.ndarray)
        or gray.ndim != 2
        or gray.dtype != np.uint8
        or min(gray.shape) < 480
        or max(gray.shape) > 4096
    ):
        raise Retry("frame")
    smooth = cv2.GaussianBlur(gray, (5, 5), 1.2)
    low, high = np.percentile(smooth, [10, 90])
    if high - low < 70:
        raise Retry("contrast")
    values = []
    for weight in (0.4, 0.5, 0.6):
        mask = (smooth > low + weight * (high - low)).astype(np.uint8)
        _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
        ids = [i for i in range(1, len(stats)) if stats[i, 4] >= mask.size * 0.01]
        if len(ids) != 2:
            raise Retry("page_count")
        a, b = sorted(ids, key=lambda i: stats[i, 1])
        if stats[a, 1] + stats[a, 3] >= stats[b, 1]:
            raise Retry("overlap")
        top = _middle(labels, a, stats[a])
        bottom = _middle(labels, b, stats[b])
        values.append(bottom / top)
    if np.ptp(values) > 0.005 or not 0 < min(values) <= max(values) < 1:
        raise Retry("unstable_ratio")
    return float(np.median(values))


def estimate(frozen_ratio, upper_mm):
    if (
        type(frozen_ratio) is not float
        or not 0 < frozen_ratio < 1
        or type(upper_mm) not in (int, float)
        or not 0 < upper_mm <= 300
    ):
        raise ValueError("Check ratio and ruler span in mm")
    return round(frozen_ratio * upper_mm, 1)


def review_width(predicted_mm, first_mm, second_mm):
    """Compare reported estimate with the combined independent tape envelope."""
    if any(
        type(v) not in (int, float) or not 0 < v <= 500
        for v in (predicted_mm, first_mm, second_mm)
    ):
        raise ValueError("Check widths in mm")
    lo, hi = sorted((first_mm, second_mm))
    if hi - lo > 1:
        return "unstable"
    if hi - 2 <= predicted_mm <= lo + 2:
        return "consistent"
    if predicted_mm < lo - 8 or predicted_mm > hi + 8:
        return "outside"
    return "uncertain"
