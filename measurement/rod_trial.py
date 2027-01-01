"""Offline check for a near-vertical rod beside a tape in the same plane.

Inputs are manually read pixel coordinates only. No camera or file access.
"""

from itertools import pairwise, product
from math import hypot, isfinite

from .station import Retry


def _number(value, low, high):
    return type(value) in (int, float) and low <= value <= high and isfinite(value)


def _validate(points, count):
    if not isinstance(points, (list, tuple)) or len(points) != count:
        raise Retry("point_count")
    for p in points:
        if (
            not isinstance(p, (list, tuple))
            or len(p) != 2
            or not all(_number(v, 0, 65535) for v in p)
        ):
            raise Retry("point_value")


def _position(pixel, start, middle, end):
    # Invert the projectivity fixing the ends and mapping middle to 800 mm.
    t = (pixel - start) / (end - start)
    ratio = (middle - start) / (end - middle)
    return 1600 * t / (ratio + (1 - ratio) * t)


def _length(start, middle, end, a, b):
    return abs(_position(a, start, middle, end) - _position(b, start, middle, end))


def predict(marks, ends):
    """Five ordered ticks 40 cm apart (10–170 or 44–204 cm), then two rod tips."""
    _validate(marks, 5)
    _validate(ends, 2)
    x0, y0 = marks[0]
    dx, dy = marks[-1][0] - x0, marks[-1][1] - y0
    span = hypot(dx, dy)
    if span < 320 or abs(dx) > 0.07 * span:
        raise Retry("resolution_or_lean")

    def project(p):
        x, y = p[0] - x0, p[1] - y0
        return ((dx * x + dy * y) / span, (dx * y - dy * x) * 1600 / span**2)

    ticks, offsets = zip(*(project(p) for p in marks))
    if max(map(abs, offsets)) > 5 or any(a >= b for a, b in pairwise(ticks)):
        raise Retry("tape_alignment")
    middle = ticks[2]
    if abs(2 * middle - span) > 0.05 * span:
        raise Retry("perspective")
    control = (0, middle, span)
    check = max(abs(_position(ticks[i], *control) - 400 * i) for i in (1, 3))
    if check > 10:
        raise Retry("check_mark")
    (a, u), (b, v) = map(project, ends)
    if min(a, b) < 0 or max(a, b) > span or abs(a - b) < 5:
        raise Retry("endpoints")
    if (
        u * v <= 0
        or min(abs(u), abs(v)) < 15
        or max(abs(u), abs(v)) > 200
        or abs(u - v) > 20
    ):
        raise Retry("rod_alignment")

    values = (*control, a, b)
    length = _length(*values)
    # Longitudinal perturbations only. Not an uncertainty bound.
    variations = (
        _length(*(p + d for p, d in zip(values, delta)))
        for delta in product((-2, 2), repeat=5)
    )
    sensitivity = max(abs(x - length) for x in variations)
    return {
        "length_mm": round(length, 1),
        "check_mm": round(check, 2),
        "sensitivity_mm": round(sensitivity, 2),
    }


def compare(predicted, first, second, bound_mm):
    """Compare a frozen prediction with two independent realignments in mm.

    Use the full envelope of both readings plus their complete span bound.
    """
    if not all(_number(x, 1, 3000) for x in (predicted, first, second)):
        raise Retry("reference_value")
    if bound_mm is None:
        return "unverified"
    if not _number(bound_mm, 0, 3000):
        raise Retry("reference_bound")
    lo, hi = sorted((first, second))
    if hi - lo > 2 * bound_mm:
        return "unstable"
    if hi + bound_mm - 20 <= predicted <= lo - bound_mm + 20:
        return "consistent"
    if predicted < lo - bound_mm - 20 or predicted > hi + bound_mm + 20:
        return "outside"
    return "uncertain"
