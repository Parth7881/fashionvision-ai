"""Offline diagnostics for one fixed, independently surveyed axial distance.

Input is one paired raw depth and confidence pixel per tracking frame. Start
a new review after any tracking break, motion, session or target change.
This cannot validate the pairing, the aim point or the physical reference.
"""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Sample:
    frame_ns: int
    depth_ns: int | None
    depth_mm: int | None
    confidence: int | None


def _integer(value, lower, upper):
    return type(value) is int and lower <= value <= upper


def _validate(sample):
    if not isinstance(sample, Sample) or not _integer(sample.frame_ns, 1, 2**63 - 1):
        raise ValueError("Invalid frame timestamp")
    if sample.depth_ns is sample.depth_mm is sample.confidence is None:
        return
    if not (
        _integer(sample.depth_ns, 1, sample.frame_ns)
        and _integer(sample.depth_mm, 0, 65535)
        and _integer(sample.confidence, 0, 255)
    ):
        raise ValueError("Expected a complete raw depth sample or three nulls")


def review(samples: Iterable[Sample], *, reference_mm: float) -> dict:
    """Count only new, coincident updates. Report exclusions and axial errors."""
    if (
        type(reference_mm) not in (float, int)
        or not 0 < reference_mm <= 65535
        or not isfinite(reference_mm)
    ):
        raise ValueError("Expected a positive reference in raw depth range")

    excluded = Counter()
    last_frame = last_depth = count = frames = 0
    signed = absolute = worst = 0
    for sample in samples:
        _validate(sample)
        frames += 1
        if sample.frame_ns <= last_frame:
            excluded["old_frame"] += 1
            continue
        last_frame = sample.frame_ns
        if sample.depth_ns is None:
            excluded["unavailable"] += 1
            continue
        if sample.depth_ns == last_depth:
            excluded["repeated_depth"] += 1
            continue
        # Keep a high-water mark even if the selected pixel is missing.
        last_depth = max(last_depth, sample.depth_ns)
        if sample.depth_ns != sample.frame_ns:
            excluded["unmatched_depth"] += 1
            continue
        if not sample.depth_mm or not sample.confidence:
            excluded["invalid_pixel"] += 1
            continue
        error = sample.depth_mm - reference_mm
        count += 1
        signed += error
        absolute += abs(error)
        worst = max(worst, abs(error))

    return {
        "frames": frames,
        "observations": count,
        "excluded": dict(excluded),
        "mean_signed_error_mm": signed / count if count else None,
        "mean_absolute_error_mm": absolute / count if count else None,
        "max_absolute_error_mm": worst if count else None,
        "sizing_enabled": False,
    }
