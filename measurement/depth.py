"""Experimental projection between two surveyed vertical planes.

Only for rectified, level, fixed cameras and a level floor. Distances are
axial depths from the optical centre, never the tape-to-person offset.
Nothing here establishes that a body occupies the specified plane.
"""

from dataclasses import dataclass
from math import isfinite
from numbers import Real

from .station import Retry, Scale

# Provisional engineering tolerances, not device accuracy guarantees.
MAX_RESIDUAL_CM = 1.0
GROSS_RESIDUAL_CM = 4.0
MIN_PX_CM = 2.0


def _finite(value):
    return isinstance(value, Real) and not isinstance(value, bool) and isfinite(value)


@dataclass(frozen=True)
class Survey:
    lens_height_cm: float
    camera_to_tape_cm: float
    camera_to_standing_line_cm: float

    def __post_init__(self):
        for value in (
            self.lens_height_cm,
            self.camera_to_tape_cm,
            self.camera_to_standing_line_cm,
        ):
            if not _finite(value) or value <= 0:
                raise Retry("depth_geometry")


def _check_scale(scale: Scale):
    if (
        not isinstance(scale, Scale)
        or not all(_finite(v) for v in (scale.px_cm, scale.floor_y, scale.tape_x))
        or scale.px_cm <= 0
        or scale.floor_y <= 0
        or scale.tape_x < 0
    ):
        raise Retry("depth_geometry")
    if scale.px_cm < MIN_PX_CM:
        raise Retry("depth_resolution")


def project(scale: Scale, survey: Survey) -> Scale:
    """Re-express tape scale at the standing line, keeping tape_x in frame pixels."""
    _check_scale(scale)
    if not isinstance(survey, Survey):
        raise Retry("depth_geometry")
    horizon = scale.floor_y - scale.px_cm * survey.lens_height_cm
    if not 0 < horizon < scale.floor_y:
        raise Retry("depth_geometry")
    ratio = survey.camera_to_tape_cm / survey.camera_to_standing_line_cm
    px_line = scale.px_cm * ratio
    floor_line = horizon + px_line * survey.lens_height_cm
    result = Scale(px_line, floor_line, scale.tape_x)
    _check_scale(result)
    if floor_line <= horizon:
        raise Retry("depth_geometry")
    return result


def check_floor(bottom_y: float, scale: Scale) -> float:
    """Return signed residual in cm. A small residual cannot prove depth."""
    _check_scale(scale)
    if not _finite(bottom_y):
        raise Retry("depth_geometry")
    residual = (bottom_y - scale.floor_y) / scale.px_cm
    if abs(residual) > GROSS_RESIDUAL_CM:
        raise Retry("floor")
    if abs(residual) > MAX_RESIDUAL_CM:
        raise Retry("floor_tight")
    return residual


def apparent_height_at_line_cm(top_y: float, bottom_y: float, scale: Scale) -> float:
    """Floor to visible crown. Separate from fit and anthropometry."""
    check_floor(bottom_y, scale)
    if not _finite(top_y) or not 0 <= top_y < min(bottom_y, scale.floor_y):
        raise Retry("depth_geometry")
    return (scale.floor_y - top_y) / scale.px_cm
