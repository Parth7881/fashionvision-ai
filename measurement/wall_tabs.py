"""Local diagnostic for three gold tabs beside a tape.

Full-frame detection uses upper edges. Windowed methods report centres.
No reference distance between tabs enters the prediction.
"""

from itertools import combinations, islice

import cv2
import numpy as np

from .rod_trial import predict
from .station import Retry


def _check_image(image):
    if (
        not isinstance(image, np.ndarray)
        or image.ndim != 3
        or image.shape[2] != 3
        or image.dtype != np.uint8
        or not (0 < min(image.shape[:2]) <= max(image.shape[:2]) <= 65535)
    ):
        raise Retry("tab_format")


def _proposals(image):
    # Search at a bounded scale so reflections do not split a large foil strip.
    height, width = image.shape[:2]
    scale = min(1, 2048 / max(height, width))
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    small = (
        cv2.resize(image, size, interpolation=cv2.INTER_AREA) if scale < 1 else image
    )
    b, g, r = cv2.split(small)
    # Gold can reflect green. Require both channels above blue, in either order.
    mask = (
        (cv2.subtract(cv2.min(r, g), b) >= 14) & (cv2.subtract(cv2.max(r, g), b) >= 32)
    ).astype(np.uint8)
    joined = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    stats = cv2.connectedComponentsWithStats(joined, connectivity=8)[2][1:]
    sx, sy = width / size[0], height / size[1]
    for x, y, w, h, area in stats[(stats[:, 2] >= 12) & (stats[:, 3] >= 4)]:
        if not (2 <= w / h <= 8 and area >= 0.48 * w * h):
            continue
        if mask[y : y + h, x : x + w].mean() < 0.42:
            continue
        if min(x, size[0] - x - w) < 2 or min(y, size[1] - y - h) < h:
            continue
        yield (round(x * sx), round(y * sy), round(w * sx), round(h * sy))


def _aligned(group):
    (x, y, w, h), (u, v, a, b), (p, q, c, d) = group
    if max(w, a, c) > 1.5 * min(w, a, c) or max(h, b, d) > 1.7 * min(h, b, d):
        return False
    if v - y < 3 * max(h, b) or q - v < 3 * max(b, d):
        return False
    # Allow camera roll. Test collinearity without assuming equal spacing.
    expected = x + (p - x) * (v - y) / (q - y)
    return abs(p - x) <= 0.07 * (q - y) and abs(u - expected) <= min(w, a, c) / 3


def _upper_edge(image, box):
    x, y, w, h = box
    # Sample the tape-side quarter. Refine vertically on the original pixels.
    left, right = x + round(0.10 * w), x + round(0.40 * w)
    start, end = y - h, y + 2 * h
    if start < 0 or end > image.shape[0]:
        raise Retry("tab_window")
    profile = np.median(image[start:end, left:right, 0], axis=1)
    border = max(2, h // 4)
    above, below = np.median(profile[:border]), np.median(profile[-border:])
    if abs(above - below) > 25:
        raise Retry("tab_background")
    contrast = min(above, below) - profile
    tops = []
    for cutoff in (35, 50, 65):
        rows = np.flatnonzero(contrast >= cutoff)
        if len(rows) < 3 or np.any(np.diff(rows) > 3):
            raise Retry("tab_profile")
        if abs(rows[0] - h) > 0.35 * h or abs(rows[-1] + 1 - 2 * h) > 0.4 * h:
            raise Retry("tab_boundary")
        tops.append(int(rows[0]))
    if max(tops) - min(tops) > 2:
        raise Retry("tab_unstable")
    return (left + right - 1) / 2, start + tops[1]


def detect_wall_tabs(image):
    """Return three top-down upper-edge points for right-of-tape strips."""
    _check_image(image)
    boxes = sorted(islice(_proposals(image), 33), key=lambda box: box[1])
    if not 3 <= len(boxes) <= 32:
        raise Retry("tab_count")
    groups = (group for group in combinations(boxes, 3) if _aligned(group))
    match = next(groups, None)
    if match is None or next(groups, None) is not None:
        raise Retry("tab_ambiguous")
    return [_upper_edge(image, box) for box in match]


def automatic_wall_spans(image, marks):
    """Detect the strips automatically. Five tape ticks are still supplied."""
    points = detect_wall_tabs(image)
    full = predict(marks, [points[0], points[2]])
    height, width = image.shape[:2]
    if any(x >= width or y >= height for x, y in marks):
        raise Retry("tab_scale_bounds")
    # The sampled quarter is the tape side only for strips to the right.
    x0, y0 = marks[0]
    dx, dy = marks[-1][0] - x0, marks[-1][1] - y0
    if dy <= 0 or any((x - x0) * dy <= (y - y0) * dx for x, y in points):
        raise Retry("tab_scale_side")
    return {
        "method": "automatic_upper_edge",
        "upper_edges": points,
        "full": full,
        "upper": predict(marks, points[:2]),
        "lower": predict(marks, points[1:]),
    }


def _red_blocks(image, tabs, threshold):
    # Inspect only a narrow strip beside the gold tabs. Bound component work
    # even on a high-resolution phone image. No known tab distance enters here.
    height, width = image.shape[:2]
    x0 = max(0, int(min(x for x, _ in tabs) - height * 0.09))
    x1 = min(width, int(max(x for x, _ in tabs) + 1))
    crop = image[:, x0:x1]
    if height > 4096:
        crop = cv2.resize(
            crop,
            (max(1, round(4096 * (x1 - x0) / height)), 4096),
            interpolation=cv2.INTER_AREA,
        )
    sy, sx = height / crop.shape[0], (x1 - x0) / crop.shape[1]
    blue, green, red = cv2.split(crop)
    strength = cv2.subtract(red, cv2.max(blue, green))
    mask = (strength >= threshold).astype(np.uint8)
    stats = cv2.connectedComponentsWithStats(mask, connectivity=8)[2][1:]
    found = []
    for x, y, w, h, n in stats.tolist():
        if (
            min(w, h) >= 3
            and max(w, h) <= 0.007 * len(crop)
            and 0.36 <= w / h <= 1.5
            and n >= max(10, 0.42 * w * h)
            and x > 0
            and x + w < crop.shape[1]
            and y > 0
            and y + h < len(crop)
            and strength[y : y + h, x : x + w].max() >= threshold + 10
        ):
            found.append((x0 + (x + w / 2) * sx - 0.5, (y + h / 2) * sy - 0.5))
            if len(found) > 64:
                raise Retry("tape_clutter")
    return sorted(found, key=lambda p: p[1])


def _foot_chain(image, tabs, threshold):
    dots = _red_blocks(image, tabs, threshold)
    matches = []
    for (x, y), (u, v) in combinations(dots, 2):
        dy = v - y
        if not 0.5 * len(image) < dy < 0.86 * len(image) or abs(u - x) > 0.07 * dy:
            continue

        # Collinearity and direction are checked separately from pitch.
        def offset(point, x=x, y=y, u=u, dy=dy):
            return (point[0] - x - (u - x) * (point[1] - y) / dy) * 1524 / dy

        if not all(y <= p[1] <= v and 12 <= offset(p) <= 125 for p in tabs):
            continue
        # Red metric tens may share this column. Only consecutive foot
        # positions can contribute. Keep ambiguity within each slot fatal.
        column = [p for p in dots if abs(offset(p)) <= 6]
        slots = [
            [p for p in column if abs((p[1] - y) / dy - i / 5) <= 0.03]
            for i in range(6)
        ]
        if any(len(slot) != 1 for slot in slots):
            continue
        if any(abs((p[1] - y) / dy - i / 5) <= 0.05 for p in column for i in (-1, 6)):
            continue
        matches.append([slot[0] for slot in slots])
    if len(matches) != 1:
        raise Retry("tape_not_unique")
    return np.asarray(matches[0], dtype=float)


def foot_wall_spans(image):
    """Wall plane only. Known tape with six consecutive red one-foot badges.

    Badge centres are proxies for graduation positions. A repeated different
    pattern could imitate this tape. No support for arbitrary rulers or people.
    """
    tabs = detect_wall_tabs(image)
    dots = _foot_chain(image, tabs, 24)
    other = _foot_chain(image, tabs, 18)
    if np.max(np.abs(dots - other)) > max(2, len(image) * 0.001):
        raise Retry("tape_unstable")
    axis = dots[-1] - dots[0]

    # The first and last badges span five international feet. Fit the
    # projective term with badge 3 only. Keep badges 2, 4 and 5 for validation.
    def fraction(points):
        return (np.asarray(points) - dots[0]) @ axis / (axis @ axis)

    t = fraction(dots)
    k = 1.5 * t[2] / (1 - t[2])
    if not 0.9 <= k <= 1.1:
        raise Retry("tape_perspective")

    def position(a):
        return 1524 * a / (k + (1 - k) * a)

    residual = float(np.max(np.abs(position(t) - 304.8 * np.arange(6))))
    if residual > 10:
        raise Retry("tape_check")
    f = fraction(tabs)
    if not 0 <= f[0] < f[1] < f[2] <= 1:
        raise Retry("tape_range")
    top, middle, bottom = position(f)
    return {
        "method": "six_foot_badges_wall_only",
        "upper_mm": round(float(middle - top), 1),
        "lower_mm": round(float(bottom - middle), 1),
        "full_mm": round(float(bottom - top), 1),
        "check_mm": round(residual, 2),
        "sizing_enabled": False,
    }


def _gold_extents(crop, cutoffs):
    _check_image(crop)
    height, width = crop.shape[:2]
    if not (10 <= height <= 256 and 16 <= width <= 512):
        raise Retry("tab_window")
    blue, green, red = cv2.split(crop.astype(np.int16))
    chroma = np.minimum(red, green) - blue
    for cutoff in cutoffs:
        mask = ((chroma >= cutoff) & (red + 15 >= green)).astype(np.uint8)
        # Join narrow specular gaps. Preserve empty padding to detect clipping.
        joined = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        stats = cv2.connectedComponentsWithStats(joined, connectivity=8)[2][1:]
        candidates = stats[stats[:, cv2.CC_STAT_AREA] >= 12]
        if len(candidates) != 1:
            raise Retry("tab_ambiguous")
        x, y, w, h, _ = map(int, candidates[0])
        if (
            min(x, y, width - x - w, height - y - h) < 2
            or h < 3
            or w < 10
            or not 1.75 <= w / h <= 12
            or mask[y : y + h, x : x + w].mean() < 0.42
        ):
            raise Retry("tab_shape")
        yield x, y, x + w - 1, y + h - 1


def tab_centre(crop):
    """Require one complete, horizontal gold patch stable across cutoffs."""
    edges = list(_gold_extents(crop, (25, 40, 55)))
    if np.ptp(edges, axis=0).max() > 2:
        raise Retry("tab_unstable")
    left, top, right, bottom = edges[1]
    return (left + right) / 2, (top + bottom) / 2


def _vertical_edges(crop):
    left, top, right, bottom = next(_gold_extents(crop, (25,)))
    # The blue signal drops on gold even when red and green lose saturation.
    inset = (right - left + 1) // 4
    profile = np.median(crop[:, left + inset : right + 1 - inset, 0], axis=1)
    above, below = np.median(profile[:3]), np.median(profile[-3:])
    if abs(above - below) > 25 or min(top, len(profile) - bottom - 1) < 4:
        raise Retry("tab_background")
    contrast = min(above, below) - profile
    edges = [(top, bottom)]
    for cutoff in (35, 50, 65):
        rows = np.flatnonzero(contrast >= cutoff)
        # Bridge up to two highlight rows, never join separate broad bands.
        if len(rows) < 3 or np.any(np.diff(rows) > 3):
            raise Retry("tab_profile")
        edges.append((int(rows[0]), int(rows[-1])))
    return (left + right) / 2, edges


def vertical_centre(crop):
    """Require both vertical boundaries to be stable on a neutral wall."""
    x, edges = _vertical_edges(crop)
    if np.ptp(edges, axis=0).max() > 2:
        raise Retry("tab_vertical_disagreement")
    start, stop = edges[2]
    return x, (start + stop) / 2


def midpoint_audit(crop):
    """Exploratory centre only. This cannot certify either physical edge."""
    x, edges = _vertical_edges(crop)
    heights = [b - a + 1 for a, b in edges]
    centres = [(a + b) / 2 for a, b in edges]
    if max(heights) > 2 * min(heights) or max(centres) - min(centres) > 1:
        raise Retry("tab_midpoint_disagreement")
    return x, float(np.median(centres))


def wall_spans(image, marks, windows, *, method="extent"):
    """Three top-down non-overlapping (left, top, right, bottom) half-open boxes."""
    _check_image(image)
    methods = {
        "extent": tab_centre,
        "vertical": vertical_centre,
        "midpoint": midpoint_audit,
    }
    if type(method) is not str or method not in methods:
        raise Retry("tab_method")
    locate = methods[method]
    if not isinstance(windows, (list, tuple)) or len(windows) != 3:
        raise Retry("tab_boxes")
    height, width = image.shape[:2]
    previous = 0
    centres = []
    for box in windows:
        if (
            not isinstance(box, (list, tuple))
            or len(box) != 4
            or any(type(v) is not int for v in box)
        ):
            raise Retry("tab_boxes")
        left, top, right, bottom = box
        if not (0 <= left < right <= width and previous <= top < bottom <= height):
            raise Retry("tab_boxes")
        previous = bottom
        x, y = locate(image[top:bottom, left:right])
        centres.append((left + x, top + y))
    return {
        "method": method,
        "centres": centres,
        "full": predict(marks, [centres[0], centres[2]]),
        "upper": predict(marks, centres[:2]),
        "lower": predict(marks, centres[1:]),
    }
