"""Offline front relief hypotheses on an aligned 1 mm grid. Never reads cameras."""

import cv2
import numpy as np


def rasterize(vertices, faces, origin, rows, half):
    """Orthographic z-buffer. Interpolate triangles, keeping the frontmost hit."""
    buf = np.full((rows, 2 * half + 1), -np.inf)
    tri = vertices[faces]
    x, y, z = tri.transpose(2, 0, 1)
    x = x + half
    y = origin - y
    x0 = np.maximum(0, np.ceil(x.min(axis=1)).astype(int))
    x1 = np.minimum(2 * half, np.floor(x.max(axis=1)).astype(int))
    y0 = np.maximum(0, np.ceil(y.min(axis=1)).astype(int))
    y1 = np.minimum(rows - 1, np.floor(y.max(axis=1)).astype(int))
    area = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (y[:, 1] - y[:, 0]) * (
        x[:, 2] - x[:, 0]
    )
    active = np.flatnonzero((x1 >= x0) & (y1 >= y0) & (abs(area) > 1e-9))
    for group in range(0, len(active), 128):
        ids = active[group : group + 128]
        width = x1[ids] - x0[ids] + 1
        count = width * (y1[ids] - y0[ids] + 1)
        i = np.repeat(ids, count)
        offset = np.arange(len(i)) - np.repeat(count.cumsum() - count, count)
        line, step = np.divmod(offset, np.repeat(width, count))
        u = x0[i] + step
        v = y0[i] + line
        dx = u - x[i, 0]
        dy = v - y[i, 0]
        a = (dx * (y[i, 2] - y[i, 0]) - dy * (x[i, 2] - x[i, 0])) / area[i]
        b = (dy * (x[i, 1] - x[i, 0]) - dx * (y[i, 1] - y[i, 0])) / area[i]
        c = 1 - a - b
        hit = (a >= -1e-9) & (b >= -1e-9) & (c >= -1e-9)
        values = c * z[i, 0] + a * z[i, 1] + b * z[i, 2]
        np.maximum.at(buf, (v[hit], u[hit]), values[hit])
    buf[~np.isfinite(buf)] = np.nan
    return buf


def _peak(scores, minimum):
    """Reject broad, tied or edge peaks, including a second nearby candidate."""
    if not np.isfinite(scores).any():
        return None
    best = np.nanmax(scores)
    if best < minimum:
        return None
    candidates = np.flatnonzero(scores >= 0.9 * best)
    if (
        candidates[0] < 3
        or candidates[-1] >= len(scores) - 3
        or np.ptp(candidates) > 20
    ):
        return None
    return int(np.nanargmax(scores))


def _apex(patch):
    # A narrow plateau is allowed, but a clipped or ambiguous peak is not.
    if not np.isfinite(patch).all():
        return None
    line = patch.max(axis=1)
    near = np.flatnonzero(line >= line.max() - 0.25)
    if near[0] < 3 or near[-1] >= len(line) - 3 or np.ptp(near) > 20:
        return None
    return round(float(near.mean()))


def levels(depth, top, foot, *, apex=False):
    """Propose two surface features, never an anatomical certification.

    Inputs are signed relief in mm (larger is nearer), registered head and
    foot rows. The central column is the assumed sagittal plane. No mesh IDs.
    """
    if (
        not isinstance(depth, np.ndarray)
        or depth.ndim != 2
        or depth.dtype not in (np.float32, np.float64)
        or depth.shape[1] % 2 != 1
        or not 281 <= depth.shape[1] <= 601
        or not 100 <= len(depth) <= 1600
        or type(top) is not int
        or type(foot) is not int
        or not 1200 <= foot - top <= 2200
    ):
        return None
    result = {"chest": None, "waist": None}
    height = foot - top
    m = depth.shape[1] // 2

    def row(fraction):
        return foot - round(height * fraction)

    a, b = row(0.66), row(0.54)
    if a >= 16 and b + 16 <= len(depth):
        # Look for a local midline depression relative to both flanks.
        band = depth[a - 16 : b + 16, m - 22 : m + 23]
        if np.isfinite(band).all():
            smooth = cv2.GaussianBlur(band, (13, 13), 2.0)
            trough = (smooth[:, 7] + smooth[:, -8]) / 2 - smooth[:, 22]
            k = _peak(trough[16:-16], 0.45)
            if k is not None:
                result["waist"] = a + k
    a, b = row(0.785), row(0.655)
    if a >= 24 and b + 24 <= len(depth):
        # Paired prominences at two scales. A missing neighbourhood is
        # unknown, rather than a zero-depth surface or an interpolated hit.
        band = depth[a - 24 : b + 24]
        if not apex:
            valid = np.isfinite(band)
            core = cv2.erode(
                valid.astype(np.uint8),
                np.ones((49, 49), np.uint8),
                borderType=cv2.BORDER_CONSTANT,
                borderValue=0,
            )
            raw = np.where(valid, band, 0.0)
            relief = cv2.GaussianBlur(raw, (13, 13), 2.0) - cv2.GaussianBlur(
                raw, (49, 49), 8.0
            )
            relief[core == 0] = -np.inf
        lo, hi = round(0.036 * height), min(m - 24, round(0.08 * height))
        peaks = []
        for sign in (-1, 1):
            cols = m + sign * np.arange(lo, hi + 1)
            if apex:
                k = _apex(band[24:-24, cols])
            else:
                scores = relief[24:-24, cols].max(axis=1)
                k = _peak(scores, 0.5)
            if k is None:
                return result
            peaks.append(k)
        if abs(peaks[0] - peaks[1]) <= 8:
            result["chest"] = a + round(sum(peaks) / 2)
    return result
