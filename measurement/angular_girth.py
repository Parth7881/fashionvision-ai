"""Offline bounds on a rigid convex planar contour from projections.

Synthetic sensitivity analysis only. No masks, anatomical correspondence,
physical calibration, real camera input or sizing authority here.
"""

import json
import math
from dataclasses import dataclass

from measurement.girth_study import _references


@dataclass(frozen=True)
class Bounds:
    """Assume true width = measured width * (1 + scale error) + edge error.

    width_mm bounds both edge errors combined. angle_deg bounds each view's
    direction error relative to the same section. Errors can be correlated.
    """

    width_mm: float
    scale_fraction: float
    angle_deg: float


@dataclass(frozen=True)
class Interval:
    low_mm: float
    high_mm: float

    @property
    def midpoint_mm(self):
        return (self.high_mm + self.low_mm) / 2

    @property
    def within_target(self):
        return self.high_mm - self.low_mm <= 20


def _number(value):
    return type(value) in (int, float) and -1e6 <= value <= 1e6


def perimeter(samples, limits):
    """Return a conditional envelope, or None for unusable synthetic input.

    Each pair is (direction in degrees modulo 180, projected width in mm).
    The endpoints refer only to the convex hull of one unchanged section.
    """
    return _envelope(samples, limits, 180)


def perspective(rays, radius_mm, limits):
    converted = tangent_samples(rays, radius_mm, limits)
    if converted is None:
        return None
    return _envelope(*converted, 360)


def tangent_samples(rays, radius_mm, limits):
    """Synthetic pinhole orbit with known radius, centred aim and a level plane.

    Each view supplies (azimuth, left, right) with undistorted normalized
    coordinates (pixel - principal point) / focal length. The origin must
    lie inside the contour. width_mm bounds each edge in the centre plane,
    scale_fraction bounds radius error and angle_deg bounds yaw error.
    """
    if not (_number(radius_mm) and radius_mm > 0 and _valid(limits)):
        return None
    if not isinstance(rays, (list, tuple)) or not 3 <= len(rays) <= 180:
        return None
    supports = []
    for view in rays:
        if (
            not isinstance(view, (list, tuple))
            or len(view) != 3
            or not all(map(_number, view))
        ):
            return None
        a, left, right = view
        if not (0 <= a < 360 and left < 0 < right):
            return None
        for x, offset in ((left, 180), (right, 0)):
            # A tangent ray has normal proportional to right + x * radial.
            normal = (a + offset + math.degrees(math.atan(x))) % 360
            supports.append((normal, radius_mm * abs(x) / math.hypot(1, x)))
    # atan and x/sqrt(1+x²) have slope at most one. Include edge
    # uncertainty in both the normal direction and the support distance.
    converted = Bounds(
        limits.width_mm * (1 + limits.scale_fraction),
        limits.scale_fraction,
        limits.angle_deg + math.degrees(limits.width_mm / radius_mm),
    )
    return supports, converted


def _valid(limits):
    return (
        isinstance(limits, Bounds)
        and all(
            _number(x) and x >= 0
            for x in (limits.width_mm, limits.scale_fraction, limits.angle_deg)
        )
        and limits.scale_fraction < 1
    )


def _envelope(samples, limits, period):
    if not _valid(limits):
        return None
    if not isinstance(samples, (list, tuple)) or not 2 <= len(samples) <= 360:
        return None
    for sample in samples:
        if not isinstance(sample, (list, tuple)) or len(sample) != 2:
            return None
        a, w = sample
        if not (_number(a) and 0 <= a < period and _number(w) and w > 0):
            return None
    angles, widths = zip(*sorted(samples), strict=True)
    gaps = [
        math.radians(b - a)
        for a, b in zip(angles, angles[1:] + (angles[0] + period,), strict=True)
    ]
    if min(gaps) < math.radians(0.01 if period == 180 else 1e-7):
        return None
    half_gap = max(gaps) / 2
    rotation = math.radians(limits.angle_deg)
    if half_gap + rotation >= math.pi / 2:
        return None

    # A diameter (180) or radial extreme (360) projects onto an axis
    # within this angle. Rotating an axis by t moves it by 2 sin(t/2).
    extent = (max(widths) * (1 + limits.scale_fraction) + limits.width_mm) / math.cos(
        half_gap + rotation
    )
    extra = limits.width_mm + 2 * extent * math.sin(rotation / 2)
    lower = [w * (1 - limits.scale_fraction) - extra for w in widths]
    upper = [w * (1 + limits.scale_fraction) + extra for w in widths]
    if min(lower) <= 0:
        return None
    # Necessary local consistency only. The central projection is bounded
    # by the positive linear combination of its two neighbouring axes.
    if len(samples) > 2:
        for i, current in enumerate(lower):
            a, b = gaps[i - 1], gaps[i]
            if (
                current * math.sin(a + b)
                > upper[i - 1] * math.sin(b)
                + upper[(i + 1) % len(upper)] * math.sin(a)
                + 1e-8
            ):
                return None

    # The support function h satisfies h'' + h = edge lengths as atoms
    # at outward normals. Width combines opposite supports. On each gap
    # take f = cos(angle - gap centre) / cos(gap/2). Then f'' + f is
    # these weights at sampled normals. Integration by parts gives the
    # weighted sum as perimeter weighted by f, between 1 and sec(max gap/2).
    tangent = [math.tan(g / 2) for g in gaps]
    weights = [tangent[i - 1] + t for i, t in enumerate(tangent)]
    low = math.cos(half_gap) * math.fsum(
        w * x for w, x in zip(weights, lower, strict=True)
    )
    high = math.fsum(w * x for w, x in zip(weights, upper, strict=True))
    # Outward numerical padding for this fixture scale, in mm.
    return Interval(max(0, low - 1e-7), high + 1e-7)


def _width(name, w, d, degrees):
    x, y = abs(math.cos(math.radians(degrees))), abs(math.sin(math.radians(degrees)))
    if name == "ellipse":
        return math.hypot(w * x, d * y)
    if name == "stadium":
        return (w - d) * x + d
    if name == "rounded_rectangle":
        return (w - d / 2) * x + (d / 2) * y + d / 2
    raise ValueError("Unknown fixture")


def study():
    """Replay the same 12 contours across fixed sampling and error scenarios."""
    exact = Bounds(0, 0, 0)
    scenarios = {"front_diagonal_side": ([0, 45, 90], exact)}
    for count in (2, 4, 6, 8, 10, 12, 16, 24, 36):
        axes = [i * 180 / count for i in range(count)]
        scenarios[f"ideal_{count}"] = (axes, exact)
        if count >= 12:
            scenarios[f"tight_{count}"] = (axes, Bounds(0.5, 0.002, 0.1))
            scenarios[f"loose_{count}"] = (axes, Bounds(1, 0.005, 0.5))
            scenarios[f"scale_only_{count}"] = (axes, Bounds(0, 0.015, 0))
    cases = [
        (name, w, d, truth)
        for w, d in ((260, 180), (300, 200), (340, 220), (380, 240))
        for name, truth in _references(w, d).items()
    ]
    output = {}
    for key, (axes, limits) in scenarios.items():
        errors, radii = [], []
        outside = 0
        for name, w, d, truth in cases:
            # Stress a common scale and edge bias, plus alternating yaw.
            # This is one reproducible perturbation, not a noise distribution.
            samples = []
            for i, a in enumerate(axes):
                angle = a + (limits.angle_deg if i % 2 else -limits.angle_deg)
                true_span = _width(name, w, d, angle)
                measured = (true_span + limits.width_mm) / (1 - limits.scale_fraction)
                samples.append((a, measured))
            interval = perimeter(samples, limits)
            if interval is None:
                raise ValueError("Unexpected refusal on a valid fixture")
            errors.append(abs(interval.midpoint_mm - truth))
            radii.append((interval.high_mm - interval.low_mm) / 2 + 0.001)
            outside += not interval.low_mm <= truth <= interval.high_mm
        output[key] = {
            "attempts": len(cases),
            "observed": sum(e <= 10 for e in errors),
            "bounded": sum(r <= 10 for r in radii),
            "outside_interval": outside,
            "max_error_mm": round(max(errors), 4),
            "max_radius_mm": round(max(radii), 4),
        }
    return output


if __name__ == "__main__":
    print(json.dumps(study(), allow_nan=False, indent=2))
