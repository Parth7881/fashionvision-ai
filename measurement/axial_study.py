"""Single-lens axial translation study for static, centred elliptic sections.
No camera API, station approval or personal measurement output.
"""

import itertools
from dataclasses import dataclass
from math import isfinite, sqrt

from .station import Retry


@dataclass(frozen=True)
class Sample:
    wall_px_cm: float
    span_px: float


def _axis(near, far, travel, focal, other):
    # Centre z at a view with pixel span p is sqrt((f*width/p)^2+(depth/2)^2).
    # Subtract the two depths, set equal to camera travel, keep positive root.
    a, b = (focal / near) ** 2, (focal / far) ** 2
    if travel <= 0 or b <= a:
        raise Retry("unresolved_motion")
    return sqrt(
        travel**2 * (a + b)
        + travel * sqrt(4 * travel**2 * a * b + (b - a) ** 2 * other**2)
    ) / (b - a)


def _solve(pair, focal, px, wall_px, drift):
    axes = [0.0, 0.0]
    for _ in range(30):
        new = []
        for i, samples in enumerate(pair):
            near, far = samples[0], samples[-1]
            travel = (
                focal
                * (
                    1 / (far.wall_px_cm - wall_px / 120)
                    - 1 / (near.wall_px_cm + wall_px / 120)
                )
                + drift
            )
            new.append(
                _axis(near.span_px - px, far.span_px + px, travel, focal, axes[1 - i])
            )
        if max(abs(x - y) for x, y in zip(axes, new)) < 1e-9:
            return tuple(new)
        axes = new
    raise Retry("unstable_solution")


def solve(front, side, *, focal, span_error_px, wall_span_error_px, motion_bound_cm):
    """Synthetic cm. Each sweep runs near to far, with fixed, known focal in pixels.
    Bounds include total span error and signed endpoint range change from sway.
    They exclude camera uncertainty, section changes and non-elliptical shape.
    """

    def finite(x):
        return type(x) in (int, float) and isfinite(x)

    if not finite(focal) or not 300 <= focal <= 20000:
        raise Retry("unknown_intrinsics")
    if any(
        not finite(v) or not 0 <= v <= 10
        for v in (span_error_px, wall_span_error_px, motion_bound_cm)
    ):
        raise Retry("missing_bounds")
    pair = (front, side)
    for seq in pair:
        if not 4 <= len(seq) <= 200:
            raise Retry("missing_views")
        for p in seq:
            if not (
                finite(p.wall_px_cm)
                and 2 <= p.wall_px_cm <= 40
                and finite(p.span_px)
                and 40 <= p.span_px <= 4000
            ):
                raise Retry("invalid_observation")
        if any(a.wall_px_cm <= b.wall_px_cm for a, b in itertools.pairwise(seq)):
            raise Retry("camera_not_receding")
        if seq[0].wall_px_cm / seq[-1].wall_px_cm < 1.25:
            raise Retry("short_baseline")
    centre = _solve(pair, focal, 0, 0, 0)
    low, high = [
        _solve(
            pair,
            focal,
            sign * span_error_px,
            sign * wall_span_error_px,
            sign * motion_bound_cm,
        )
        for sign in (-1, 1)
    ]
    offsets = []
    for i, seq in enumerate(pair):
        if not 8 <= centre[i] <= 75:
            raise Retry("outside_study")
        shifts = [
            focal / p.wall_px_cm
            - sqrt((focal * centre[i] / p.span_px) ** 2 + (centre[1 - i] / 2) ** 2)
            for p in seq
        ]
        if min(shifts) < centre[1 - i] / 2 - 1 or max(shifts) > 60:
            raise Retry("impossible_clearance")
        if max(shifts) - min(shifts) > 2:
            raise Retry("motion_or_scale_change")
        offsets.append(shifts[0])
    errors = [max(c - l, h - c) for l, c, h in zip(low, centre, high)]
    return {
        "axes_cm": centre,
        "offsets_cm": offsets,
        "bounds_cm": list(zip(low, high)),
        "conditional_budget": all(
            err <= min(1, 0.01 * c) for err, c in zip(errors, centre)
        ),
        "sizing_enabled": False,
    }
