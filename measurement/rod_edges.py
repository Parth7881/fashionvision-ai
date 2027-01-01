"""Offline pixel cross-check for a vertical rod with a reflective tip."""

import numpy as np

from .station import Retry


def audit_strip(gray, top, bottom):
    """Check manually marked rows in a tight, upright grayscale strip.

    Include background on both sides and above and below the rod. Coordinates
    are relative to the strip. Bottom is the first row after the rod. A stable
    silhouette cannot identify an occluded tip or establish a physical scale.
    """
    if not isinstance(gray, np.ndarray) or gray.ndim != 2 or gray.dtype != np.uint8:
        raise Retry("strip_format")
    height, width = gray.shape
    if not (100 <= height <= 8192 and 10 <= width <= min(height // 4, 256)):
        raise Retry("strip_shape")
    if (
        type(top) is not int
        or type(bottom) is not int
        or not 0 <= top < bottom <= height
    ):
        raise Retry("tip_rows")

    # Discard one bright and one dark outlier per row. Contrast against the
    # surrounding wall can survive a silver cap that an absolute cutoff misses.
    values = np.partition(gray, (1, width - 2), axis=1)
    contrast = values[:, -2] - values[:, 1]
    bounds = []
    for threshold in (35, 50, 65):
        active = np.pad(contrast > threshold, 1)
        changes = np.flatnonzero(active[1:] != active[:-1]).reshape(-1, 2)
        runs = [(int(a), int(b)) for a, b in changes if b - a >= 3]
        if len(runs) != 1:
            raise Retry("ambiguous_strip")
        start, stop = runs[0]
        if min(start, height - stop) < 5 or stop - start < 4 * width:
            raise Retry("strip_framing")
        bounds.append((start, stop))

    # Compare all settings with each other as well as the manual annotation.
    if np.ptp([*bounds, (top, bottom)], axis=0).max() > 2:
        raise Retry("tip_disagreement")
    return bounds[1]
