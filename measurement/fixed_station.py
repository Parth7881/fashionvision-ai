"""Synthetic G3 comparison only. Rectified 720 x 1280 pinhole, centimetres.

World X points right, Y down (floor Y=0), Z away from the camera.
The camera observes a rigid vertical segment with a visible floor contact.
No camera calibration file, human inputs, fit or height API.
"""

from dataclasses import dataclass

import cv2
import numpy as np

from .station import Retry

WIDTH, HEIGHT = 720, 1280
K = np.array([[960.0, 0.0, 360.0], [0.0, 960.0, 640.0], [0.0, 0.0, 1.0]])
# Two depths for fitting. The last two controls are independent checkpoints.
FIT = tuple((x, -h, 20) for x in (-56, 56) for h in (20, 90, 160)) + tuple(
    (x, -h, -24) for x in (-37, 37) for h in (16, 136)
)
CHECK = ((-47, -70, 0), (47, -70, 0))
LAYOUT = np.array(FIT + CHECK, dtype=float)
# Engineering checks only, specific to the synthetic renderer and resolution.
REPROJECTION_PX = 2.0
MAX_DRIFT_PX = 2.0
POSE_RESERVE_CM = 0.5  # Hypothetical sensitivity allowance, not a measured tolerance.


@dataclass(frozen=True)
class _Pose:
    centre: np.ndarray
    rotation: np.ndarray
    controls: np.ndarray


@dataclass(frozen=True)
class Comparison:
    z_cm: float
    span_cm: float
    line_span_cm: float


def _pixels(points, n):
    try:
        p = np.asarray(points)
        if p.shape != (n, 2) or p.dtype.kind not in "iuf":
            raise Retry("pixel_geometry")
        p = p.astype(float)
    except (TypeError, ValueError, OverflowError) as exc:
        raise Retry("pixel_geometry") from exc
    if not np.isfinite(p).all() or (p < 0).any() or (p >= [WIDTH, HEIGHT]).any():
        raise Retry("pixel_geometry")
    return p


def _controls(tags):
    if not isinstance(tags, dict) or set(tags) != set(range(len(LAYOUT))):
        raise Retry("station_controls")
    return _pixels([tags[i] for i in range(len(LAYOUT))], len(LAYOUT))


def calibrate(tags):
    observed = _controls(tags)
    try:
        ok, rvec, t = cv2.solvePnP(
            LAYOUT[: len(FIT)],
            observed[: len(FIT)],
            K,
            None,
            flags=cv2.SOLVEPNP_ITERATIVE,
        )
        if not ok:
            raise Retry("station_pose")
        rotation = cv2.Rodrigues(rvec)[0]
        camera = -rotation.T @ t.ravel()
        projected = cv2.projectPoints(LAYOUT, rvec, t, K, None)[0].reshape(-1, 2)
    except cv2.error as exc:
        raise Retry("station_pose") from exc
    if not (
        np.isfinite(rotation).all()
        and np.isfinite(projected).all()
        and abs(camera[0]) < 30
        and -120 < camera[1] < -60
        and -250 < camera[2] < -170
        and ((LAYOUT - camera) @ rotation[2] > 0).all()
    ):
        raise Retry("station_pose")
    residual = np.linalg.norm(projected - observed, axis=1)
    if residual[: len(FIT)].max() > REPROJECTION_PX:
        raise Retry("station_reprojection")
    if residual[len(FIT) :].max() > REPROJECTION_PX:
        raise Retry("station_checkpoint")
    return _Pose(camera, rotation, observed)


def _check_station(pose, tags):
    current = _controls(tags)
    if np.linalg.norm(current - pose.controls, axis=1).max() > MAX_DRIFT_PX:
        raise Retry("station_moved")


def measure(pose, tags, base, top):
    """Compare inferred floor position with a forced Z=0 baseline using the same top ray."""
    _check_station(pose, tags)
    points = _pixels([base, top], 2)
    if points[0, 1] <= points[1, 1]:
        raise Retry("segment_order")
    rays = np.linalg.solve(K, np.column_stack((points, np.ones(2))).T)
    bottom, upper = (pose.rotation.T @ rays).T
    c = pose.centre
    if bottom[1] <= 1e-6 or upper[2] <= 1e-6:
        raise Retry("ray_geometry")
    foot = c - bottom * (c[1] / bottom[1])
    if abs(foot[0]) > 30 or abs(foot[2]) > 18:
        raise Retry("outside_station")
    tip = c + upper * ((foot[2] - c[2]) / upper[2])
    if abs(tip[0] - foot[0]) > 1.0 or tip[1] >= 0:
        raise Retry("segment_alignment")
    line_tip = c - upper * (c[2] / upper[2])
    return Comparison(float(foot[2]), float(-tip[1]), float(-line_tip[1]))


def span_interval(pose, top, *, depth_radius_cm=None):
    """Conditional sensitivity of the top ray, independent of the observed base.

    Assumes known intrinsics, a +/-1 pixel box, and a separate physical
    constraint on top depth around Z=0. Never infer that constraint from a
    floor marking. The pose allowance is illustrative, not a confidence level.
    """
    if type(depth_radius_cm) not in (int, float) or not 0 < depth_radius_cm <= 18:
        raise Retry("unverified_depth")
    return _heights(pose, _slopes(pose, top), [-depth_radius_cm, depth_radius_cm])


def _slopes(pose, top):
    centre = _pixels([top], 1)
    corners = _pixels(centre + [[-1, -1], [-1, 1], [1, -1], [1, 1]], 4)
    rays = pose.rotation.T @ np.linalg.solve(
        K, np.column_stack((corners, np.ones(4))).T
    )
    if (rays[2] <= 1e-6).any():
        raise Retry("ray_geometry")
    # Fixed-sign denominator makes the ratio extremal at a box corner.
    return rays[:2] / rays[2]


def _heights(pose, slopes, z_bounds):
    # At each corner the height varies linearly between the two depth limits.
    depths = np.asarray(z_bounds) - pose.centre[2]
    spans = -pose.centre[1] - depths[:, None] * slopes[1]
    if not np.isfinite(spans).all() or spans.min() <= POSE_RESERVE_CM:
        raise Retry("ray_geometry")
    return float(spans.min() - POSE_RESERVE_CM), float(spans.max() + POSE_RESERVE_CM)


def pair_interval(left, right):
    """Outer bounds for simultaneous matched tips. No use of the bottom pixel.

    Intersect horizontal rays X = Cx + slope * (Z - Cz). With positive
    disparity the intersections are bounded by the extreme slope pairs.
    Ignoring X/Y correlation widens the interval. The model cannot verify
    the identity of the tip, the synchronisation or the actual calibration.
    """
    a, tags_a, top_a = left
    b, tags_b, top_b = right
    _check_station(a, tags_a)
    _check_station(b, tags_b)
    u, v = _slopes(a, top_a), _slopes(b, top_b)
    disparity = u[0, :, None] - v[0]
    if a.centre[0] >= b.centre[0] or disparity.min() <= 1e-6:
        raise Retry("pair_geometry")
    intercept_a = a.centre[0] - u[0] * a.centre[2]
    intercept_b = b.centre[0] - v[0] * b.centre[2]
    z = (intercept_b - intercept_a[:, None]) / disparity
    if not np.isfinite(z).all() or np.abs(z).max() > 18:
        raise Retry("pair_range")
    bounds = (z.min(), z.max())
    la, ha = _heights(a, u, bounds)
    lb, hb = _heights(b, v, bounds)
    if max(la, lb) > min(ha, hb):
        raise Retry("pair_disagreement")
    return max(la, lb), min(ha, hb)
