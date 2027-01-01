"""Synthetic rod sensitivity to camera yaw and visible surface depth.

Compare scenarios only. Do not infer a camera pose or correct a real reading.
"""

from math import isfinite, radians

import cv2
import numpy as np

from .rod_trial import predict
from .station import Retry


def simulate(
    *, length_mm, bottom_mm, lens_mm, tape_distance_mm, side_mm, near_mm, yaw_deg
):
    """Project a rigid vertical test span next to the 30–190 cm reference.

    The level, ideal camera points at the tape. tape_distance_mm is its
    optical depth there. Positive yaw brings the right side of the wall
    closer. near_mm measures protrusion from the tape face, normal to the
    wall. Both visible tips have the same protrusion in this experiment.
    """
    inputs = (
        length_mm,
        bottom_mm,
        lens_mm,
        tape_distance_mm,
        side_mm,
        near_mm,
        yaw_deg,
    )
    if not all(
        type(v) in (float, int) and abs(v) <= 10000 and isfinite(v) for v in inputs
    ):
        raise Retry("simulation_input")
    if not (
        length_mm > 0
        and bottom_mm >= 0
        and lens_mm > 0
        and tape_distance_mm > 0
        and abs(yaw_deg) < 90
        and side_mm != 0
    ):
        raise Retry("simulation_geometry")

    # Position the optical axis at lens height on the tape. The 2040 mm
    # datum is common to the two virtual objects, never read from a case.
    points = [(0, lens_mm - (2040 - tick), 0) for tick in range(300, 1901, 400)]
    points.extend(
        (side_mm, lens_mm - z, -near_mm) for z in (bottom_mm + length_mm, bottom_mm)
    )
    world = np.asarray(points, dtype=np.float64)
    rotation = np.array([0.0, radians(yaw_deg), 0.0])
    translation = np.array([0.0, 0.0, float(tape_distance_mm)])
    matrix, _ = cv2.Rodrigues(rotation)
    if np.any((world @ matrix.T + translation)[:, 2] <= 0):
        raise Retry("behind_camera")
    intrinsics = np.array(
        [[1600.0, 0.0, 960.0], [0.0, 1600.0, 1280.0], [0.0, 0.0, 1.0]]
    )
    px, _ = cv2.projectPoints(world, rotation, translation, intrinsics, None)
    px = px.reshape(-1, 2)
    if not np.all((px >= 0) & (px < [1920, 2560])):
        raise Retry("outside_frame")
    return predict(px[:5].tolist(), px[5:].tolist())
