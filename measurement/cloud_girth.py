"""Offline only. Metric, floor-aligned point clouds with both arms raised.

Search torso extrema independently of tape levels and labels. This estimates
the surface under a taut loop, with unknown garment and compression error.
Never substitute these research sites for supplier landmarks.
"""

import math
from dataclasses import dataclass

import cv2
import numpy as np

from measurement.girth_study import ellipse_mm


@dataclass(frozen=True)
class Reading:
    perimeter: float
    raw: float
    ellipse: float


def _hull(points):
    return cv2.arcLength(cv2.convexHull(points.astype(np.float32)), True)


def section(points):
    """Denoise a 10 mm slab by direction before bridging concavities."""
    if (
        not isinstance(points, np.ndarray)
        or points.ndim != 2
        or points.shape[1] != 2
        or not 180 <= len(points) <= 20000
        or points.dtype.kind not in "fiu"
        or not np.isfinite(points).all()
    ):
        return None
    centre = np.percentile(points, [2, 98], axis=0).mean(axis=0)
    xy = points - centre
    radius = np.hypot(*xy.T)
    # Nearby sectors should predominantly see one surface. Reject an
    # incomplete sweep rather than calling an unobserved chord a measurement.
    n = 72
    angle = np.arctan2(xy[:, 1], xy[:, 0])
    index = np.floor(angle * n / math.tau + 0.5).astype(int) % n
    edges = np.cumsum(np.bincount(index, minlength=n))
    groups = np.split(radius[index.argsort()], edges[:-1])
    valid = np.asarray([len(g) >= 2 for g in groups])
    kept = np.flatnonzero(valid)
    if len(kept) < 0.82 * n or max(np.diff(np.r_[kept, kept[0] + n])) > 5:
        return None
    r = np.array([np.median(groups[i]) for i in kept])
    if r.min() < 40 or r.max() > 340:
        return None
    if sum(np.ptp(groups[i]) > 35 for i in kept) > len(kept) // 6:
        return None
    theta = kept * math.tau / n
    # Symmetric local median rejects single-bin spikes. Never smooth
    # across a gap between unobserved directions.
    full = np.full(n, np.nan)
    full[kept] = r
    filtered = np.median([np.roll(full, 1), full, np.roll(full, -1)], axis=0)[kept]
    r = np.where(np.isfinite(filtered), filtered, r)
    smooth = np.column_stack((r * np.cos(theta), r * np.sin(theta)))
    return Reading(
        _hull(smooth), _hull(xy), ellipse_mm(*np.ptp(smooth, axis=0).tolist())
    )


def _choose(profile, low, high, sign):
    # Require support on both sides of a candidate. Median pooling over
    # three neighbouring rows avoids selecting an isolated noisy slice.
    choices = []
    for z in range(low, high + 1, 5):
        rows = [profile.get(z + d) for d in (-5, 0, 5)]
        if None in rows:
            continue
        a, b, c = sorted(rows, key=lambda r: r.perimeter)
        if c.perimeter - a.perimeter <= 35:
            choices.append((sign * b.perimeter, z, b))
    if len(choices) < 6:
        return None
    _, level, result = min(choices)
    actual = next(level + d for d in (-5, 0, 5) if profile.get(level + d) is result)
    return level, actual, result


def locate(xyz_mm):
    """Input XYZ only. Y increases from floor, X spans the arms. Experimental adult rig."""
    if (
        not isinstance(xyz_mm, np.ndarray)
        or xyz_mm.ndim != 2
        or xyz_mm.shape[1] != 3
        or not 10000 <= len(xyz_mm) <= 500000
        or xyz_mm.dtype.kind not in "fiu"
        or not np.isfinite(xyz_mm).all()
    ):
        return {}
    data = xyz_mm[xyz_mm[:, 1].argsort()].astype(float)
    y = data[:, 1] - data[0, 1]
    height = y[-1]
    if not 1300 <= height <= 2200:
        return {}

    def slab(z):
        a, b = np.searchsorted(y, [z - 5, z + 5])
        return data[a:b][:, [0, 2]]

    # Locate the axilla region from the sudden lateral spread of raised arms.
    # Absolute widths guard only the published pose and the synthetic control.
    width = {}
    for z in range(round(0.52 * height / 5) * 5, int(0.84 * height), 5):
        strip = slab(z)
        if len(strip) >= 180:
            width[z] = np.ptp(np.percentile(strip[:, 0], [1, 99]))
    base = [v for z, v in width.items() if z <= 0.61 * height]
    if len(base) < 8:
        return {}
    wide = max(475, np.median(base) + 110)
    shoulder = next(
        (
            z
            for z in width
            if z >= 0.63 * height
            and all(width.get(z + d, 0) > wide for d in (0, 5, 10))
        ),
        None,
    )
    if shoulder is None:
        return {}
    profile = {
        z: section(slab(z))
        for z in range(shoulder - 380, shoulder - 5, 5)
        if z in width and width[z] < wide
    }
    waist = _choose(profile, shoulder - 330, shoulder - 110, 1)
    bust = _choose(profile, shoulder - 145, shoulder - 25, -1)
    if waist and bust and bust[0] - waist[0] < 60:
        return {}
    return {
        name: (row[1], row[2])
        for name, row in (("Waist", waist), ("Bust", bust))
        if row is not None
    }


def predict(xyz_mm):
    return {site: result for site, (_, result) in locate(xyz_mm).items()}
