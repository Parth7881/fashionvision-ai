"""Supervised fitting only. Derive intervals from spans, never accept a size or margin."""

import math
import re
from decimal import Decimal
from fractions import Fraction
from itertools import product
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .access import Failure
from .contracts import Current

# Tenths of a millimetre, in reference plane. Same order for each view.
Span = Annotated[int, Field(strict=True, ge=800, le=7500)]
Sample = tuple[Span, Span]  # chest, waist


class CameraAnalysis(Current):
    source: Literal["two_view_v1"]
    station: str = Field(max_length=29)
    front: tuple[Sample, Sample]
    side: tuple[Sample, Sample]

    @model_validator(mode="after")
    def stable(self):
        for first, second in (self.front, self.side):
            if any(abs(a - b) > 60 for a, b in zip(first, second)):
                raise ValueError("Unstable section")
        return self


Exposure = Annotated[int, Field(strict=True, ge=1, le=2**63 - 1)]
EXPOSURE_GAPS_NS = (2_500_000_000, 25_000_000_000, 2_500_000_000)


class DepthAnalysis(CameraAnalysis):
    """Exposure identifiers are scoped to the registered primary camera, never UTC."""

    source: Literal["two_view_depth_v2"]
    exposures_ns: tuple[Exposure, Exposure, Exposure, Exposure]

    @model_validator(mode="after")
    def check_times(self):
        t = self.exposures_ns
        for i, limit in enumerate(EXPOSURE_GAPS_NS):
            if not 0 < t[i + 1] - t[i] <= limit:
                raise ValueError("Invalid camera sequence")
        return self


def _ellipse(width, depth):
    # Independent composite integral over a quadrant. Inputs are diameters.
    return (
        math.pi
        / 512
        * math.fsum(
            math.hypot(width * math.sin(t), depth * math.cos(t))
            for t in ((i + 0.5) * math.pi / 1024 for i in range(512))
        )
    )


def survey(body, approved):
    if not approved:
        raise Failure(403, "camera_disabled")
    if body.station != approved or not re.fullmatch(
        r"[1-9][0-9]{0,4}(,[1-9][0-9]{0,4}){4}", approved
    ):
        raise Failure(422, "station_mismatch")
    ref, line, dr, dz, ppm = map(int, approved.split(","))
    if not (
        1500 <= ref <= 3000
        and 1500 <= line <= 3000
        and abs(ref - line) <= 300
        and dr < ref
        and dz < line
    ):
        raise Failure(422, "station_invalid")
    return ref, line, dr, dz, ppm


def intervals(body, approved):
    ref, line, dr, dz, ppm = survey(body, approved)
    nominal = Fraction(line, ref)
    ratio = float(nominal)
    low = Fraction(line - dz, ref + dr) * (1 - Fraction(ppm, 10**6))
    high = Fraction(line + dz, ref - dr) * (1 + Fraction(ppm, 10**6))
    error = max(1 - low / nominal, high / nominal - 1)
    if error > Fraction(1, 100):
        raise Failure(422, "station_invalid")
    values = {}
    for i, key in enumerate(("chest", "waist")):
        estimates = []
        for front, side in product(body.front, body.side):
            w, d = front[i] * ratio / 10, side[i] * ratio / 10
            if (2 * max(front[i], side[i]) + 1) * high >= 16000:
                raise Failure(422, "invalid_span")
            estimates.append(_ellipse(w, d))
        values[key] = (min(estimates), max(estimates))
    # 0.05 mm quantisation per diameter, times max station factor 1.2
    # and pi, is under 0.2 mm. Round the common scale budget outward.
    scale = math.ceil((max(b for _, b in values.values()) + 0.2) * error)
    if scale > 10:
        raise Failure(422, "scale_uncertain")
    margin = 10 + scale + 0.2
    return {
        k: (
            Decimal(math.floor((a - margin) * 10)) / 100,
            Decimal(math.ceil((b + margin) * 10)) / 100,
        )
        for k, (a, b) in values.items()
    }
