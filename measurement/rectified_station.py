"""Offline rigid-target experiment. Fixed 720x1280 synthetic camera only."""

import json
from time import perf_counter

import cv2
import numpy as np

from . import station_audit as audit
from .depth import MAX_RESIDUAL_CM, MIN_PX_CM
from .station import TAPE, Retry, Scale, measure_target

# Independent of the target endpoints. Order from lower left around the frame.
FRAME = {30: (-500, 100), 31: (500, 100), 32: (500, 1800), 33: (-500, 1800)}
CHECK = {i: (-400, h * 10) for i, h in TAPE.items()}
IDS = (*FRAME, *audit.IDS)


def map_plane(pixels, quad, destination):
    """Project from a validated image quadrilateral to a known plane."""
    corners = np.asarray(quad, dtype=np.float32)
    if not cv2.isContourConvex(corners) or cv2.contourArea(corners, oriented=True) >= 0:
        raise Retry("invalid_anchors")
    matrix = cv2.getPerspectiveTransform(
        corners, np.asarray(destination, dtype=np.float32)
    )
    xyw = np.column_stack((pixels, np.ones(len(pixels)))) @ matrix.T
    w = xyw[:, 2:]
    if not (np.all(w > 1e-9) or np.all(w < -1e-9)):
        raise Retry("invalid_projection")
    xy = xyw[:, :2] / w
    if not np.isfinite(xy).all():
        raise Retry("invalid_projection")
    return xy


def predict(tags, k, dist):
    """Rectify undistorted tag centres. No surveyed target values are inputs."""
    if set(tags) != set(IDS):
        raise Retry("marker_missing")
    for point in tags.values():
        if (
            not isinstance(point, (list, tuple))
            or len(point) != 2
            or any(
                type(x) not in (int, float) or not 0 <= x < limit
                for x, limit in zip(point, (720, 1280), strict=True)
            )
        ):
            raise Retry("pixel_geometry")
    k = np.asarray(k, dtype=float)
    dist = np.asarray(dist, dtype=float)
    if (
        k.shape != (3, 3)
        or dist.shape != (5,)
        or not np.isfinite(k).all()
        or not np.isfinite(dist).all()
        or k[0, 0] <= 0
        or k[1, 1] <= 0
        or not 0 < k[0, 2] < 720
        or not 0 < k[1, 2] < 1280
        or not np.array_equal(k[2], [0, 0, 1])
        or k[0, 1] != 0
        or k[1, 0] != 0
    ):
        raise Retry("lens_geometry")
    raw = np.array([tags[i] for i in IDS], dtype=float)
    for i, length in enumerate((1000, 1700, 1000, 1700)):
        if np.linalg.norm(raw[i] - raw[(i + 1) % 4]) < MIN_PX_CM * length / 10:
            raise Retry("depth_resolution")
    pixels = cv2.undistortPoints(raw, k, dist, P=k).reshape(-1, 2)
    if not np.isfinite(pixels).all():
        raise Retry("lens_geometry")
    quad = pixels[:4].astype(np.float32)
    xy = map_plane(pixels, quad, list(FRAME.values()))
    if any(cv2.pointPolygonTest(quad, tuple(p), False) <= 0 for p in pixels[4:]):
        raise Retry("outside_frame")
    world = dict(zip(IDS, xy, strict=True))
    if any(
        np.linalg.norm(world[i] - v) > 10 * MAX_RESIDUAL_CM for i, v in CHECK.items()
    ):
        raise Retry("reference_disagreement")
    # The existing shape guard expects downward y. Its returned spans are unused.
    measure_target({i: p * [1, -1] for i, p in world.items()}, Scale(10, 0, -400))
    return tuple(float(world[i][1]) for i in (23, 20, 22, 21))


def _view(pair, angle, distance, *, shift=0, offset=0):
    """Model the forward projection separately from the OpenCV inverse."""
    k = np.array([[960.0, 0, 360], [0, 960.0, 640], [0, 0, 1.0]])
    d = np.array([-0.23, 0.10, 0.0, 0.0, 0.0])
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    base, top = pair
    target = {20: (-100, top), 21: (100, top), 22: (100, base), 23: (-100, base)}
    tags = {}
    for i, (x, h) in {**FRAME, **CHECK, **target}.items():
        z = offset if i in target else 0
        y = 900 - h - (shift if i in target else 0)
        depth = distance - s * x + c * z
        u, v = (x * c + z * s) / depth, y / depth
        r2 = u * u + v * v
        factor = 960 * (1 - 0.23 * r2 + 0.10 * r2 * r2)
        tags[i] = [round(360 + u * factor), round(640 + v * factor)]
    return tags, k, d


def _check(
    slot, angle, *, method="corrected", shift=0, offset=0, false_placement=False
):
    name, trial = slot.split("-")
    pair = audit.TARGETS_MM[name]
    tags, k, d = _view(pair, angle, 1900 + int(trial) * 50, shift=shift, offset=offset)
    try:
        if method == "original":
            reading = audit.predict({i: tags[i] for i in audit.IDS})
        else:
            if method == "plane":
                d = np.zeros(5)
            elif method == "wrong_lens":
                d[0] += 0.05
            elif method != "corrected":
                raise ValueError("unknown comparison")
            reading = predict(tags, k, d)
    except Retry as exc:
        return {"outcome": "refused", "reason": str(exc), "worst_mm": None}
    return audit.compare(
        reading,
        {
            "before_mm": list(pair),
            "after_mm": list(pair),
            "uncertainty_mm": 2,
            "coplanar": offset == 0 or false_placement,
            "visible": True,
        },
        target=name,
    )


def experiment():
    for slot in audit.PLAN:
        for angle in (-15, 0, 15):
            result = _check(slot, angle)
            yield {
                "slot": slot,
                "angle": angle,
                "original": _check(slot, angle, method="original")["outcome"],
                "plane_only": _check(slot, angle, method="plane")["outcome"],
                "corrected": result["outcome"],
                "worst_mm": result["worst_mm"],
                "off_plane": _check(slot, angle, offset=100)["outcome"],
                "false_placement": _check(
                    slot, angle, offset=100, false_placement=True
                ),
                "wrong_lens": _check(slot, angle, method="wrong_lens"),
                "shared_shift": _check(slot, angle, shift=50)["outcome"],
            }


if __name__ == "__main__":
    start = perf_counter()
    rows = list(experiment())
    print(
        json.dumps(
            {
                "synthetic": True,
                "sizing_enabled": False,
                "rows": rows,
                "elapsed_ms": (perf_counter() - start) * 1000,
            },
            allow_nan=False,
        )
    )
