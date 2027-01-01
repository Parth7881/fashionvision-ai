"""Diagnostic only for the known six-badge tape. No station or body authority."""

from itertools import combinations

import numpy as np

from .station import Retry
from .wall_tabs import _check_image, _red_blocks


def wall_pitch(image):
    """Estimate vertical px/cm from outer badges. Hold four inner badges out."""
    _check_image(image)
    h, w = image.shape[:2]
    if not 600 <= h <= 4096 or not 300 <= w < h:
        raise Retry("portrait_required")
    # Overlap search strips so the operator need not position a crop.
    points = set()
    step = int(0.06 * h)
    for x in range(step, int(0.5 * w) + step, step):
        # Strong cores survive chroma bleed around compressed red badges.
        for threshold in (16, 18, 20, 24, 40, 60, 80, 100):
            points.update(_red_blocks(image, [(min(x, w - 1), 0)], threshold))
            if len(points) > 120:
                raise Retry("clutter")
    # Collapse repeat detections, never merge neighbouring graduation labels.
    groups = []
    for p in sorted(points, key=lambda q: q[1]):
        group = next(
            (
                g
                for g in groups
                if np.hypot(p[0] - g[0][0], p[1] - g[0][1]) <= h * 0.0018
            ),
            None,
        )
        if group is None:
            groups.append([p])
        else:
            group.append(p)
    dots = np.array([np.median(g, axis=0) for g in groups])
    candidates = []
    for a, b in combinations(dots, 2):
        dx, dy = b - a
        if not 0.45 * h < dy < 0.88 * h or abs(dx) > 0.04 * dy:
            continue
        col = dots[abs(dots[:, 0] - a[0] - dx * (dots[:, 1] - a[1]) / dy) < 0.002 * dy]
        slots = [col[abs(col[:, 1] - a[1] - i * dy / 5) < 0.012 * dy] for i in range(6)]
        if any(len(slot) != 1 for slot in slots):
            continue
        pitch = dy / 152.4
        residual = [
            (slot[0, 1] - a[1]) * 10 / pitch - i * 304.8 for i, slot in enumerate(slots)
        ]
        candidates.append((float(pitch), float(max(map(abs, residual)))))
    if len(candidates) != 1:
        raise Retry("missing_or_ambiguous_tape")
    return candidates[0]
