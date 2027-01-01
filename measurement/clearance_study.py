"""Synthetic sensitivity only. Never infer a personal gap or approve a station."""

from math import isfinite, sqrt

from .station import Retry


def conditional_axes(front, side, wall, front_gap, side_gap):
    """All lengths in cm. Centred ellipse. Gaps must refer to the same section.

    A tangent ray has slope a / sqrt(z*z-b*b) at centre depth z.
    With rear clearance g, z=wall-g-b. Swap axes for the second view.
    """
    vals = (front, side, wall, front_gap, side_gap)
    if not all(type(x) in (int, float) and isfinite(x) for x in vals):
        raise Retry("missing_geometry")
    if not (
        150 <= wall <= 300
        and 0 <= front_gap <= 30
        and 0 <= side_gap <= 30
        and 0 < front <= 80
        and 0 < side <= 80
    ):
        raise Retry("outside_study")
    f, s = wall - front_gap, wall - side_gap
    width, depth = front, side
    for _ in range(40):
        next_w = front * sqrt(f * (f - depth)) / wall
        next_d = side * sqrt(s * (s - width)) / wall
        if max(abs(next_w - width), abs(next_d - depth)) < 1e-9:
            return next_w, next_d
        width, depth = next_w, next_d
    raise Retry("unstable_geometry")
