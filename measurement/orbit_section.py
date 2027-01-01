"""Offline point estimate for a single rigid, level, isolated convex section.

Cauchy's perimeter integral over support normals, not raw view azimuths.
No distance, site, arm segmentation or body measurement inferred here.
"""

import math
from dataclasses import dataclass

import numpy as np

from measurement.angular_girth import Interval, perspective, tangent_samples


@dataclass(frozen=True)
class Estimate:
    point_mm: float
    interval: Interval

    @property
    def within_budget(self):
        # Only a conditional geometric test, before reference or site errors.
        return (
            max(
                self.point_mm - self.interval.low_mm,
                self.interval.high_mm - self.point_mm,
            )
            <= 10
        )


def integrate(samples):
    """Positive quadrature exact for support harmonics 0 through 4.

    Correct the local angular trapezoid weights by the minimum-norm change
    matching the nine moments. Do not extrapolate from a missing sector.
    """
    if not isinstance(samples, (list, tuple)) or not 16 <= len(samples) <= 360:
        return None
    for item in samples:
        if (
            not isinstance(item, (list, tuple))
            or len(item) != 2
            or any(type(v) not in (int, float) for v in item)
            or not 0 <= item[0] < 360
            or not 0 < item[1] <= 1_000_000
        ):
            return None
    angles, distances = np.asarray(sorted(samples), dtype=float).T
    gaps = np.diff(np.append(angles, angles[0] + 360))
    if gaps.min() < 1e-7 or gaps.max() > 50:
        return None
    base = np.deg2rad((gaps + np.roll(gaps, 1)) / 2)
    phase = np.arange(1, 5)[:, None] * np.deg2rad(angles)
    modes = np.vstack((np.ones(len(angles)), np.cos(phase), np.sin(phase)))
    target = np.zeros(9)
    target[0] = math.tau
    try:
        delta, _, rank, _ = np.linalg.lstsq(modes, target - modes @ base, rcond=1e-10)
    except np.linalg.LinAlgError:
        return None
    weights = base + delta
    if (
        rank != 9
        or np.min(weights) <= 0
        or not np.allclose(modes @ weights, target, rtol=0, atol=1e-9)
    ):
        return None
    return float(weights @ distances)


def recover(views, radius_mm, limits):
    """Return a research estimate only with full orbit coverage and envelope agreement."""
    band = perspective(views, radius_mm, limits)
    if band is None:
        return None
    angles = sorted(v[0] for v in views)
    steps = np.diff(angles + [angles[0] + 360])
    if min(steps) < 0.01 or max(steps) > 50:
        return None
    samples, _ = tangent_samples(views, radius_mm, limits)
    point = integrate(samples)
    if point is None or not band.low_mm <= point <= band.high_mm:
        return None
    return Estimate(point, band)


def visible_core(views, radius_mm, limits):
    """Exploratory estimate for masks where limbs only ADD pixels.

    Never return an uncertainty interval here. A surviving ray can still
    include a limb. This cannot detect a convex, consistently enlarged mask.
    """
    pair = tangent_samples(views, radius_mm, limits)
    if pair is None:
        return None
    samples, converted = pair
    angles = sorted(v[0] for v in views)
    steps = np.diff(angles + [angles[0] + 360])
    if min(steps) < 0.01 or max(steps) > 50:
        return None
    theta, h = np.asarray(samples).T
    # Bound a change in support due to uncertain direction. Outer readings
    # bound the extent even when some are inflated by foreground clutter.
    gaps = np.diff(np.r_[np.sort(theta), min(theta) + 360])
    half = math.radians(gaps.max() / 2 + converted.angle_deg)
    if half >= math.pi / 2:
        return None
    error = converted.width_mm + h * converted.scale_fraction
    extent = max(h + error) / math.cos(half)
    error += 2 * extent * math.sin(math.radians(converted.angle_deg) / 2)
    if min(h - error) <= 0:
        return None
    # On line n_i . p = h_i - error_i, every other normal j gives a
    # linear inequality in t, the distance along that line. Infeasibility
    # proves even the smallest plausible reading is outside the hull.
    diff = np.deg2rad(theta[None, :] - theta[:, None])
    slopes = np.sin(diff)
    rhs = (h + error)[None, :] - (h - error)[:, None] * np.cos(diff)
    positive = slopes > 1e-12
    negative = slopes < -1e-12
    bounds = np.divide(rhs, slopes, out=np.zeros_like(rhs), where=positive | negative)
    low = np.max(np.where(negative, bounds, -np.inf), axis=1)
    high = np.min(np.where(positive, bounds, np.inf), axis=1)
    parallel_conflict = np.any(~(positive | negative) & (rhs < -1e-9), axis=1)
    keep = (low <= high + 1e-9) & ~parallel_conflict
    return integrate([s for s, ok in zip(samples, keep, strict=True) if ok])


def mask_rays(frames, focal_px, *, require_gaps=True):
    """Centred rectified binary rows, known front at 0 and rear at 180.

    For both witness views require separated foreground on both sides.
    This is necessary for this arms-out experiment, insufficient to recognise
    anatomy. No automatic centring, reordering of angles or angle inference.
    """
    if (
        type(focal_px) not in (float, int)
        or not 1 <= focal_px <= 100_000
        or not isinstance(frames, (list, tuple))
        or not 8 <= len(frames) <= 180
    ):
        return None
    witnesses = set()
    size = None
    samples = []
    for frame in frames:
        if not isinstance(frame, (tuple, list)) or len(frame) != 2:
            return None
        a, mask = frame
        if (
            type(a) not in (float, int)
            or not 0 <= a < 360
            or not isinstance(mask, np.ndarray)
            or mask.dtype != np.bool_
            or mask.ndim != 1
            or not 64 <= mask.size <= 16384
            or mask.size % 2
            or size not in (None, mask.size)
        ):
            return None
        size = len(mask)
        mid = size // 2
        if mask[0] or mask[-1] or not (mask[mid - 1] and mask[mid]):
            return None
        l_end = np.flatnonzero(~mask[:mid])[-1]
        r_start = mid + np.flatnonzero(~mask[mid:])[0]
        if require_gaps and (min(a, 360 - a) <= 5 or abs(a - 180) <= 5):
            left = mask[: l_end + 1]
            right = mask[r_start:]
            if left[-3:].any() or right[:3].any() or left.sum() < 3 or right.sum() < 3:
                return None
            witnesses.add(abs(a - 180) <= 5)
        samples.append(
            (a, float(l_end + 1 - mid) / focal_px, float(r_start - mid) / focal_px)
        )
    if require_gaps and len(witnesses) != 2:
        return None
    return samples
