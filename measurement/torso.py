"""Upper-torso silhouette diagnostics. Public/synthetic frames only.

All lengths are apparent at the surveyed line. No fitting inputs or truth
values enter this module. The captured profile contains no images or poses.
"""

import math
from dataclasses import dataclass
from statistics import median

import cv2
import numpy as np

from .girth_study import ellipse_mm
from .station import TARGET, Retry, detect

# Corner tags lie outside the 800 px test pattern. The three separate
# vertical tags check registration after mapping the screen into its plane.
BOARD_CORNERS = np.float32([[-40, -40], [840, -40], [840, 840], [-40, 840]])


def display_plane(frame):
    return registered_display(frame)[0]


def _border_center(image, x, y):
    """Measure the outside of a decoded 33 px square on the fixture plane."""
    patch = image[y - 24 : y + 25, x - 24 : x + 25]
    gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    candidates = []
    for contour in contours:
        u, v, w, h = cv2.boundingRect(contour)
        if (
            min(u, v) <= 0
            or max(u + w, v + h) >= 49
            or not 30 <= w <= 36
            or not 30 <= h <= 36
        ):
            continue
        m = cv2.moments(contour)
        if m["m00"] >= 0.9 * (w - 1) * (h - 1):
            candidates.append(
                np.array([x - 24 + m["m10"] / m["m00"], y - 24 + m["m01"] / m["m00"]])
            )
    if len(candidates) != 1:
        raise Retry("board_registration")
    return candidates[0]


def registered_display(frame):
    """Return the rectified board with same-frame reference measurements."""
    tags = detect(frame)
    if not set(TARGET).issubset(tags):
        raise Retry("show_synthetic_board")
    corners = np.float32([tags[i] for i in TARGET])
    if (
        not cv2.isContourConvex(corners)
        or cv2.contourArea(corners, oriented=True) <= 0
        or np.min(np.linalg.norm(corners - np.roll(corners, 1, axis=0), axis=1)) < 500
    ):
        raise Retry("board_geometry")
    matrix = cv2.getPerspectiveTransform(corners, BOARD_CORNERS)
    image = cv2.warpPerspective(frame, matrix, (800, 800))
    check = detect(image)
    for i in range(3):
        code = i + 10
        target = (40, 640 - 240 * i)
        if code not in tags and code not in check:
            raise Retry("board_registration")
        centre = _border_center(image, *target)
        if not math.dist(centre, target) <= 2:
            raise Retry("board_registration")
        if code in tags:
            # Resampling can lose a decode. All available ID detections must
            # agree with the independently measured exterior of the square.
            source = np.asarray(tags[code], np.float64).reshape(1, 1, 2)
            projected = cv2.perspectiveTransform(source, matrix)[0, 0]
            if not math.dist(centre, projected) <= 2:
                raise Retry("board_registration")
        if code in check and not math.dist(centre, check[code]) <= 2:
            raise Retry("board_registration")
        check[code] = centre
    return image, check


@dataclass(frozen=True)
class Profile:
    shoulder_mm: float
    hip_mm: float
    # Descending levels would depend on image orientation. Store ascending
    # heights above the projected floor, in steps of 10 mm.
    first_cm: int
    widths_mm: tuple[float, ...]

    def at(self, cm):
        return self.widths_mm[cm - self.first_cm]


def connected_box(image, labels, stats, head, points):
    """A missing mask bridge may be a segmentation error or a real gap.

    Only combine existing boxes when the narrow neck strip is continuous
    in the original image against similar light or dark backgrounds. Never
    paint mask pixels or change chest scanlines.
    """
    h, w = labels.shape
    cx = round(w * (points[11].x + points[12].x) / 2)
    sy = int(h * (points[11].y + points[12].y) / 2)
    if not 0 <= cx < w:
        raise Retry("framing")
    body = labels[sy, cx]
    if not body or body == head:
        return stats[head]
    x, y, width, height, _ = map(int, stats[head])
    u, v, bw, bh, _ = map(int, stats[body])
    span = v + bh - y
    end = y + height
    if not (
        0.42 * h <= span
        and 0.07 * span < height < 0.2 * span
        and 0 < v - end <= 0.05 * span
        and v < sy
        and abs(x + width / 2 - cx) < 0.035 * span
    ):
        raise Retry("framing")
    radius, offset = round(0.012 * span), round(0.10 * span)
    if radius < 3 or cx - offset - radius < 0 or cx + offset + radius >= w:
        raise Retry("framing")
    # Bounding-box extrema can be off-axis. Verify the entire interruption
    # on the centre column from the final head pixel to the first torso one.
    above = np.flatnonzero(labels[:sy, cx] == head)
    below = np.flatnonzero(labels[: sy + 1, cx] == body)
    if not above.size or not below.size:
        raise Retry("framing")
    start, stop = int(above[-1]) + 1, int(below[0])
    if not 0 < stop - start <= 0.05 * span or np.any(labels[start:stop, cx]):
        raise Retry("framing")
    gray = cv2.cvtColor(image[start:stop], cv2.COLOR_BGR2GRAY).astype(float)
    left, right = (
        np.median(gray[:, a - radius : a + radius], axis=1)
        for a in (cx - offset, cx + offset)
    )
    contrast = gray[:, cx - radius : cx + radius] - ((left + right) / 2)[:, None]
    if np.any(np.abs(left - right) > 15) or not (
        np.all(contrast < -35) or np.all(contrast > 35)
    ):
        raise Retry("framing")
    return (min(x, u), y, max(x + width, u + bw) - min(x, u), span, 0)


def _edge(row, guess, radius):
    """Locate one contrast transition near the segmentation boundary."""
    left = guess - radius
    right = guess + radius
    if left < 0 or right > row.size:
        raise Retry("torso_clipped")
    region = row[left:right].astype(float)
    a, b = np.median(region[:3]), np.median(region[-3:])
    if abs(a - b) < 32:
        raise Retry("torso_contrast")
    normalized = (region - a) / (b - a)
    above = normalized >= 0.5
    changes = np.flatnonzero(above[:-1] != above[1:])
    if len(changes) != 1:
        raise Retry("torso_ambiguous_edge")
    i = int(changes[0])
    step = normalized[i + 1] - normalized[i]
    if i < 2 or i >= len(region) - 3 or step < 0.15:
        raise Retry("torso_soft_edge")
    return left + i + (0.5 - normalized[i]) / step


def _width(gray, mask, y, x, k):
    # Median across a thin horizontal strip before searching for the edges.
    rows = slice(y - 1, y + 2)
    if y < 1 or y + 2 > len(gray) or not 0 <= x < gray.shape[1]:
        raise Retry("torso_clipped")
    prob = np.median(mask[rows], axis=0)
    if prob[x] < 0.8:
        raise Retry("torso_missing")
    limits = []
    for threshold in (0.3, 0.5, 0.7):
        inside = prob >= threshold
        changes = np.flatnonzero(inside[:-1] != inside[1:]) + 1
        if inside[0] or inside[-1] or len(changes) != 2:
            raise Retry("torso_obstructed")
        limits.append(changes)
    if np.max(np.ptp(limits, axis=0)) > k * 2:
        raise Retry("torso_uncertain_mask")
    row = np.median(gray[rows], axis=0)
    radius = max(6, round(2 * k))
    left, right = (_edge(row, i, radius) for i in limits[1])
    if not left < x < right or right - left < 2 * radius:
        raise Retry("torso_missing")
    return float((right - left) * 10 / k)


def extract(image, points, mask, obs, *, waist=False):
    """Run only after the one-person, upright, orientation and floor checks."""
    if obs.survey is None or mask.shape != image.shape[:2]:
        raise Retry("torso_geometry")
    h, w = mask.shape
    k, floor = obs.scale.px_cm, obs.scale.floor_y
    if k < 3 or not 0 <= mask.min() <= mask.max() <= 1:
        raise Retry("torso_resolution")
    sx, sy = (
        (points[11].x + points[12].x) * w / 2,
        (points[11].y + points[12].y) * h / 2,
    )
    hx, hy = (
        (points[23].x + points[24].x) * w / 2,
        (points[23].y + points[24].y) * h / 2,
    )
    # A search band, not an anatomical definition. Keep the arms above it.
    # Optional lower band for the synthetic waist challenge only. This cannot
    # locate the rib and iliac crest on a person from pose landmarks.
    start, end = (0.54, 0.81) if waist else (0.22, 0.48)
    top = sy + start * (hy - sy)
    bottom = sy + end * (hy - sy)
    clear = 0
    for elbow, wrist in ((13, 15), (14, 16)):
        arm = (points[elbow], points[wrist])
        visible = [p for p in arm if (p.visibility or 0) > 0.5]
        if any(
            not ((p.presence or 0) > 0.5 and 0 < p.x < 1 and 0 < p.y * h < top - 2 * k)
            for p in visible
        ):
            raise Retry("torso_arms")
        clear += len(visible) == 2
    if clear < (2 if obs.view == "front" else 1):
        raise Retry("torso_arms")
    first, last = math.ceil((floor - bottom) / k), math.floor((floor - top) / k)
    if last - first < 6:
        raise Retry("torso_band")
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    spans = []
    for cm in range(first, last + 1):
        y = round(floor - cm * k)
        x = round(sx + (hx - sx) * (y - sy) / (hy - sy))
        width = _width(gray, mask, y, x, k)
        if spans and abs(width - spans[-1]) > 15:
            raise Retry("torso_discontinuity")
        spans.append(width)
    return Profile((floor - sy) * 10 / k, (floor - hy) * 10 / k, first, tuple(spans))


def overlap(profiles):
    start = max(p.first_cm for p in profiles)
    stop = min(p.first_cm + len(p.widths_mm) for p in profiles)
    return range(start, stop)


def compatible(a, b, same_view):
    if a is None or b is None:
        return a is b
    levels = overlap((a, b))
    limit = 15 if same_view else 30
    return (
        len(levels) >= 7
        and abs(a.shoulder_mm - b.shoulder_mm) <= limit
        and abs(a.hip_mm - b.hip_mm) <= limit
        and (not same_view or all(abs(a.at(i) - b.at(i)) <= 10 for i in levels))
    )


def combine(profiles):
    levels = overlap(profiles)
    if len(levels) < 7:
        raise Retry("torso_band")
    return Profile(
        median(p.shoulder_mm for p in profiles),
        median(p.hip_mm for p in profiles),
        levels.start,
        tuple(median(p.at(cm) for p in profiles) for cm in levels),
    )


def compare(front, side, *, waist=False, require_alignment=False):
    """Smoothed ellipse maximum (waist challenge minimum) at a shared level.

    A convex section with exact orthogonal spans can range from a diamond to
    a rectangle. Report that ambiguity alongside the historical ellipse model.
    This interval is conditional geometry, never a confidence interval.
    """
    levels = overlap((front, side))
    if not compatible(front, side, False):
        raise Retry("torso_pair")
    rows = []
    for cm in levels[1:-1]:
        a, b = (median(p.at(j) for j in (cm - 1, cm, cm + 1)) for p in (front, side))
        proxy = ellipse_mm(a, b)
        if proxy is None:
            raise Retry("torso_geometry")
        rows.append((proxy, cm, a, b))
    best = (min if waist else max)(row[0] for row in rows)
    near = [i for i, row in enumerate(rows) if abs(best - row[0]) <= 2.5]
    if (
        near[0] == 0
        or near[-1] == len(rows) - 1
        or len(near) > 3
        or near[-1] - near[0] != len(near) - 1
    ):
        raise Retry("torso_level_unclear")
    proxy, cm, a, b = rows[near[len(near) // 2]]
    if require_alignment:
        sign = -1 if waist else 1
        if any(
            sign * (width - a) > 2.5 or sign * (depth - b) > 2.5
            for _, _, width, depth in rows
        ):
            raise Retry("torso_extrema_mismatch")
    return {
        "level_above_line_mm": 10 * cm,
        "apparent_width_mm": round(a, 1),
        "apparent_depth_mm": round(b, 1),
        "ellipse_proxy_mm": round(proxy, 1),
        "ideal_convex_range_mm": [
            math.floor(2 * math.hypot(a, b)),
            math.ceil(2 * (a + b)),
        ],
    }
