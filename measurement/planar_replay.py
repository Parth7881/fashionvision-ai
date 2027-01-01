"""Synthetic planar silhouettes only. No connection to capture or sizing."""

from dataclasses import dataclass

import cv2
import numpy as np

from .station import TAPE, Retry, detect, read_scale
from .torso import _edge


@dataclass(frozen=True)
class Slice:
    left: float
    right: float
    row: int
    wall: tuple
    pitch: float

    @property
    def width(self):
        return self.right - self.left


def boundary(gray, mask, x, y, pitch):
    """Refine both sides independently. Reject weak, multiple or moving edges."""
    if (
        gray.ndim != 2
        or mask.shape != gray.shape
        or not np.isfinite(mask).all()
        or not 2 <= pitch <= 20
    ):
        raise Retry("bad_geometry")
    h, w = gray.shape
    if not 3 <= y < h - 3 or not 0 < x < w - 1:
        raise Retry("clipped")
    radius = round(5 * pitch)
    edges = []
    for j in range(y - 2, y + 3):
        prob = mask[j]
        inside = prob >= 0.5
        changes = np.flatnonzero(inside[:-1] != inside[1:]) + 1
        if len(changes) != 2 or prob[x] < 0.8 or inside[0] or inside[-1]:
            raise Retry("obstructed")
        row = np.median(gray[j - 1 : j + 2], axis=0)
        pair = [_edge(row, int(i), radius) for i in changes]
        if not pair[0] < x < pair[1] or pair[1] - pair[0] < 2 * radius:
            raise Retry("missing")
        edges.append(pair)
    if np.max(np.ptp(edges, axis=0)) > 2:
        raise Retry("unstable")
    return tuple(map(float, np.median(edges, axis=0)))


def observe(frame, engine):
    tags = detect(frame)
    scale = read_scale(tags)
    poses, mask = engine.observe(frame)
    if len(poses) != 1:
        raise Retry("pose")
    p = poses[0]
    h, w = frame.shape[:2]

    def centre(axis):
        return (
            2 * (getattr(p[11], axis) + getattr(p[12], axis))
            + getattr(p[23], axis)
            + getattr(p[24], axis)
        ) / 6

    x, y = round(w * centre("x")), round(h * centre("y"))
    a, b = boundary(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), mask, x, y, scale.px_cm)
    return Slice(a, b, y, tuple(tuple(tags[i]) for i in TAPE), scale.px_cm)


def planar_width(left, right):
    """Rectified parallel virtual cameras and a flat, static cutout only."""
    if right is None:
        raise Retry("no_independent_depth")
    wall = np.asarray(left.wall, dtype=float) - np.asarray(right.wall, dtype=float)
    shifts = np.array([left.left - right.left, left.right - right.right])
    if (
        wall.shape != (3, 2)
        or not np.isfinite(wall).all()
        or not np.isfinite(shifts).all()
        or not 2 <= left.pitch <= 20
        or not 2 <= right.pitch <= 20
        or min(left.width, right.width) <= 0
        or abs(left.pitch / right.pitch - 1) > 0.005
        or abs(left.row - right.row) > 5
        or np.max(abs(wall[:, 1])) > 1
        or np.ptp(wall[:, 0]) > 1
        or np.ptp(shifts) > 2
        or min(shifts) < 40
        or min(wall[:, 0]) < 40
    ):
        raise Retry("unmatched_views")
    ratio = float(np.median(wall[:, 0]) / np.mean(shifts))
    if not 0.75 <= ratio <= 1.05:
        raise Retry("depth_range")
    return ratio, ratio * (left.width + right.width) / (left.pitch + right.pitch)
