"""Offline hypotheses for registered orthographic masks and a level camera orbit.

No anatomy, participant capture, calibration certificate or sizing decision.
"""

from dataclasses import dataclass

import numpy as np

from measurement.angular_girth import Interval


@dataclass(frozen=True)
class Bar:
    """Synthetic vertical calibration bar with exact length and rectified pixels.

    Offset is bar depth minus axis depth. It must be independently known.
    Each endpoint rounds to the nearest pixel, so the span error is <= 1 px.
    """

    length_mm: float
    span_px: float
    offset_mm: float
    offset_error_mm: float


def _interval(focal, bar):
    if not isinstance(bar, Bar):
        return None
    length, span, d, e = bar.length_mm, bar.span_px, bar.offset_mm, bar.offset_error_mm
    if not all(
        type(x) in (float, int) and -100000 <= x <= 100000
        for x in (focal, length, span, d, e)
    ):
        return None
    if min(length, focal, span) <= 1 or e < 0:
        return None
    low = focal * length / (span + 1) - d - e
    high = focal * length / (span - 1) - d + e
    if low <= 0 or (high - low) / (high + low) > 0.002:
        return None
    return Interval(low, high)


def axis_radius(focal_px, main, check):
    """Veto disagreement without shrinking uncertainty using the second bar.

    The caller supplies independent observations. Distinct lengths guard against
    an accidental duplicate but cannot detect a shared calibration mistake.
    """
    a, b = _interval(focal_px, main), _interval(focal_px, check)
    if a is None or b is None or main.length_mm == check.length_mm:
        return None
    if max(a.low_mm, b.low_mm) > min(a.high_mm, b.high_mm):
        return None
    return a


def _extremum(profile, height):
    # Triangular smoothing. Require a unique interior peak to pixel precision.
    half = max(1, round(0.004 * height))
    ramp = np.arange(1, half + 2, dtype=float)
    kernel = np.r_[ramp, ramp[-2::-1]]
    values = np.convolve(profile, kernel / kernel.sum(), mode="valid")
    near = np.flatnonzero(values >= values.max() - 0.5)
    if near[0] == 0 or near[-1] == len(values) - 1 or np.ptp(near) > 0.015 * height:
        return None
    if len(near) != near[-1] - near[0] + 1:
        return None
    return half + round(float(np.mean(near)))


def locate(front, side, *, proportional=False):
    """Return image rows from complete, centred masks with nose to the right.

    Both views must share vertical registration. The front view must have
    separated arms through the waist band. An absent level stays absent.
    """
    if front is side:
        return None
    for m in (front, side):
        if (
            not isinstance(m, np.ndarray)
            or m.dtype != np.bool_
            or m.ndim != 2
            or min(m.shape) < 64
            or max(m.shape) > 4096
            or m.shape != front.shape
            or m[:, [0, -1]].any()
        ):
            return None
        rows = np.flatnonzero(m.any(axis=1))
        if (
            len(rows) < 400
            or rows[0] == 0
            or rows[-1] == len(m) - 1
            or np.any(np.diff(rows) != 1)
        ):
            return None
        if m is front:
            top, foot = int(rows[0]), int(rows[-1])
        elif (top, foot) != (rows[0], rows[-1]):
            return None
    height = foot - top

    def row(fraction):
        return foot - round(height * fraction)

    if proportional:
        # Fixed geometric comparator chosen on development silhouettes only.
        return {"waist": row(0.605), "chest": row(0.728)}

    out = {"waist": None, "chest": None}
    mid = front.shape[1] // 2
    start = row(0.649)
    band = front[start : row(0.56) + 1]
    if band[:, mid - 1 : mid + 1].all():
        left = np.argmax(~band[:, :mid][:, ::-1], axis=1)
        right = np.argmax(~band[:, mid:], axis=1)
        x = np.arange(front.shape[1])
        outer_left = band & (x < mid - left[:, None] - 3)
        outer_right = band & (x >= mid + right[:, None] + 3)
        if min(outer_left.sum(axis=1).min(), outer_right.sum(axis=1).min()) >= 3:
            pos = _extremum(-(left + right), height)
            if pos is not None:
                out["waist"] = start + pos
    start = row(0.77)
    band = side[start : row(0.68) + 1]
    if band[:, mid].all():
        pos = _extremum(-np.argmax(band[:, ::-1], axis=1), height)
        if pos is not None:
            out["chest"] = start + pos
    return out
