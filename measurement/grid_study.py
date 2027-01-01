"""Offline grid geometry diagnostic. Public point files only. No metric output."""

import hashlib
import io
import json
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np

from .rectified_station import map_plane

ROOT = Path(__file__).parent
VIEWS = ("one", "two", "three", "four", "five")
GRID = np.array([(x, y) for y in range(8) for x in range(8)], dtype=np.float32)
EDGE = np.any((GRID == 0) | (GRID == 7), axis=1)
ANCHORS = [0, 7, 63, 56]
CHECK = EDGE.copy()
CHECK[ANCHORS] = False
BAND_PCT = 1.0  # Sensitivity experiment only. Percent of seven pitches.


def load_views():
    hashes = dict(
        line.split()[::-1]
        for line in (ROOT / "msr-zhang.sha256").read_text("ascii").splitlines()
    )
    views = []
    for name in VIEWS:
        filename = f"imagepoints{name}.txt"
        raw = (ROOT / "models" / "msr-zhang" / filename).read_bytes()
        if hashlib.sha256(raw).hexdigest() != hashes[filename]:
            raise ValueError("grid digest mismatch")
        corners = np.loadtxt(io.BytesIO(raw))
        if corners.shape != (64, 8):
            raise ValueError("invalid grid file")
        # Use the same indexed corner on every square. A pixel centroid
        # of four vertices is not invariant under perspective projection.
        views.append(corners[:, :2])
    return np.stack(views)


def _pixels(p):
    if p.shape != (64, 2) or not np.isfinite(p).all():
        raise ValueError("incomplete grid")
    return p.astype(np.float64)


def vertical(points):
    """Single vertical pixel scale at the left edge, as an unguarded control."""
    p = _pixels(points)
    extent = p[0, 1] - p[56, 1]
    if extent <= 0:
        raise ValueError("invalid scale")
    return (p - p[0]) * np.array([7, -7]) / extent


def rectify(points):
    """Fit four anchors only. Interior and extra edge points are unseen."""
    p = _pixels(points)
    return map_plane(p, p[ANCHORS], GRID[ANCHORS])


def fit(training):
    """Estimate the effective optics of the delivered 640x480 grid coordinates."""
    if training.shape not in ((3, 64, 2), (4, 64, 2)):
        raise ValueError("three or four training grids required")
    obj = np.column_stack((GRID[EDGE], np.zeros(EDGE.sum(), dtype=np.float32)))
    images = [_pixels(view)[EDGE].astype(np.float32) for view in training]
    rms, k, dist, _, _ = cv2.calibrateCamera(
        [obj] * len(images),
        images,
        (640, 480),
        None,
        None,
        flags=cv2.CALIB_ZERO_TANGENT_DIST | cv2.CALIB_FIX_K3,
    )
    if (
        not np.isfinite(rms)
        or not np.isfinite(k).all()
        or not np.isfinite(dist).all()
        or min(k[0, 0], k[1, 1]) <= 0
    ):
        raise ValueError("invalid lens fit")
    return k, dist


def apply_lens(view, lens):
    k, dist = lens
    p = cv2.undistortPoints(_pixels(view), k, dist, P=k)
    return _pixels(p.reshape(-1, 2))


def correct(views, index):
    """Fit intrinsics and two radial terms without the evaluation view."""
    if views.shape != (5, 64, 2) or not 0 <= index < 5:
        raise ValueError("five views required")
    return apply_lens(views[index], fit(np.delete(views, index, axis=0)))


def score(prediction):
    """Vertical errors as a percentage of the full grid height, never cm."""
    delta = (_pixels(prediction) - GRID) * (100 / 7)
    check = float(np.max(np.abs(delta[CHECK])))
    errors = delta[~EDGE, 1].reshape(6, 6)
    spans = errors[-1] - errors[0]
    worst = float(np.max(np.abs(errors)))
    span = float(np.max(np.abs(spans)))
    return {
        "endpoints": int(errors.size),
        "spans": int(spans.size),
        "edge_max_pct": check,
        "boundary_ok": check <= BAND_PCT,
        "mean_abs_endpoint_pct": float(np.mean(np.abs(errors))),
        "worst_endpoint_pct": worst,
        "worst_span_pct": span,
        "interior_ok": max(worst, span) <= BAND_PCT,
    }


def study(views):
    rows = []
    for i, name in enumerate(VIEWS):
        for method in ("vertical", "plane", "lens_plane"):
            try:
                if method == "vertical":
                    points = vertical(views[i])
                elif method == "plane":
                    points = rectify(views[i])
                else:
                    points = rectify(correct(views, i))
                result = score(points)
            except (cv2.error, ValueError):
                result = {"refused": True}
            rows.append({"view": name, "method": method, **result})
    return rows


def main():
    views = load_views()
    start = perf_counter()
    rows = study(views)
    print(
        json.dumps(
            {
                "elapsed_ms": (perf_counter() - start) * 1000,
                "unit": "percent of seven grid pitches",
                "band_pct": BAND_PCT,
                "sizing_enabled": False,
                "rows": rows,
            },
            allow_nan=False,
            indent=2,
        )
    )
    return int(any(row.get("refused") for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
