"""Synthetic-only target plane comparison. No capture, body estimate or sizing.

Render distinct ArUco tags at two axial depths in simultaneous, level rectified
views. Compare measured spans and disparities without feeding the true target
depth to either estimator. The one-pixel bound covers a DIFFERENCE of two
coordinates in this ideal renderer, not a claimed physical calibration.
"""

import json
from collections import Counter
from math import isfinite
from time import perf_counter

import cv2
import numpy as np

from .depth import MAX_RESIDUAL_CM
from .station import TAPE, TARGET, VOCAB, Retry, detect, measure_target, read_scale

TAPE_CM = 204
LENS_CM = 74
SPAN_CM = 21
ERROR_PX = 1.0
GAPS_CM = (-10, -5, -3, -1, 0, 1, 3, 5, 10)
PHASES = (0.0, 0.25, 0.49, 0.75)


def render(focal, camera_x, target_depth, phase, span=SPAN_CM):
    """Project centres separately, then rasterize with nearest-pixel centres."""
    scale = focal // 408
    canvas = np.full((400 * scale, 480 * scale), 255, np.uint8)
    k = np.array(
        [[focal, 0, 240 * scale + phase], [0, focal, 232 * scale + phase], [0, 0, 1]],
        dtype=float,
    )
    points = {i: (-42, LENS_CM - y, TAPE_CM) for i, y in TAPE.items()}
    bottom = 30 if span > 60 else 79
    top = bottom + span
    for i, (x, y) in zip(
        TARGET, [(-7, top), (7, top), (7, bottom), (-7, bottom)], strict=True
    ):
        points[i] = (x, LENS_CM - y, target_depth)
    projected, _ = cv2.projectPoints(
        np.array(list(points.values()), dtype=float),
        np.zeros(3),
        np.array([-camera_x, 0, 0], dtype=float),
        k,
        None,
    )
    for code, (x, y) in zip(points, np.rint(projected[:, 0]).astype(int), strict=True):
        # Integer-centred odd squares. Size is irrelevant to the centre estimators.
        radius = round(5 * focal / points[code][2])
        patch = canvas[y - radius : y + radius + 1, x - radius : x + radius + 1]
        patch[:] = cv2.aruco.generateImageMarker(VOCAB, code, 2 * radius + 1)
    return canvas


def ratio_bounds(target_px, tape_px):
    """Conservative target-to-tape pixel ratio, including denominator error."""
    if any(not isfinite(x) or x <= ERROR_PX for x in (target_px, tape_px)):
        raise Retry("invalid_span")
    return (
        (target_px - ERROR_PX) / (tape_px + ERROR_PX),
        (target_px + ERROR_PX) / (tape_px - ERROR_PX),
    )


def single(tags, span=SPAN_CM, span_error=0):
    """Bound the target scale relative to an ideal, exact tape span."""
    if not (isfinite(span) and 0 <= span_error < span):
        raise Retry("invalid_length")
    scale = read_scale(tags)
    _, height = measure_target(tags, scale)
    tape_span = max(TAPE.values()) - min(TAPE.values())
    low, high = ratio_bounds(height * scale.px_cm, tape_span * scale.px_cm)
    return low * tape_span / (span + span_error), high * tape_span / (span - span_error)


def stereo(left, right):
    """Disparity ratio cancels the common focal length and baseline.

    Reject inconsistent geometry. Use median disparity per plane and retain
    the full error bound even if all tags agree, since errors can be shared.
    """
    for tags in (left, right):
        measure_target(tags, read_scale(tags))

    def disparity(ids):
        shifts = np.array([left[i] - right[i] for i in ids], dtype=float)
        dx, dy = shifts.T
        if (
            not np.isfinite(shifts).all()
            or np.max(np.abs(dy)) > ERROR_PX
            or np.ptp(dx) > 2 * ERROR_PX
            or dx.min() <= ERROR_PX
        ):
            raise Retry("inconsistent_pair")
        return float(np.median(dx))

    return ratio_bounds(disparity(TARGET), disparity(TAPE))


def classify(bounds):
    """A consistent reference is never sufficient evidence of body position."""
    low, high = bounds
    if not 0 < low <= high < float("inf"):
        raise Retry("invalid_interval")
    margin = MAX_RESIDUAL_CM / LENS_CM
    if high < 1 - margin or low > 1 + margin:
        return "conflict"
    if low >= 1 - margin and high <= 1 + margin:
        return "consistent"
    return "uncertain"


def compare(focal, baseline, span=SPAN_CM, span_error=0, *, actual_offset=0):
    """Change rendered length independently of the estimator's nominal span."""
    if not abs(actual_offset) <= span_error:
        raise ValueError("Simulated target outside the declared uncertainty")
    counts = Counter(consistent=0, uncertain=0, conflict=0)
    by_gap = {}
    errors = wrong = 0
    started = perf_counter()
    for gap in GAPS_CM:
        outcomes = Counter()
        for phase in PHASES:
            depth = TAPE_CM - gap
            try:
                left = detect(render(focal, 0, depth, phase, span + actual_offset))
                if baseline:
                    right = detect(
                        render(focal, baseline, depth, phase, span + actual_offset)
                    )
                    bounds = stereo(left, right)
                else:
                    bounds = single(left, span, span_error)
                result = classify(bounds)
            except Retry as failure:
                outcomes["blocked_" + str(failure)] += 1
                continue
            # Truth is used only for scoring, after the independent decision.
            ratio = TAPE_CM / depth
            if not bounds[0] <= ratio <= bounds[1]:
                errors += 1
            aligned = abs(LENS_CM * (ratio - 1)) <= MAX_RESIDUAL_CM
            if result == ("conflict" if aligned else "consistent"):
                wrong += 1
            outcomes[result] += 1
        counts.update(outcomes)
        by_gap[str(gap)] = dict(outcomes)
    return {
        "focal_px": focal,
        "baseline_cm": baseline,
        "target_span_cm": span,
        "target_span_bound_cm": span_error,
        "simulated_span_offset_cm": actual_offset,
        "counts": dict(counts),
        "by_gap_cm": by_gap,
        "read_failures": sum(
            n for name, n in counts.items() if name.startswith("blocked_")
        ),
        "outside_bound": errors,
        "wrong_decisions": wrong,
        "elapsed_ms": round((perf_counter() - started) * 1000, 2),
    }


def run():
    return {
        "scope": "synthetic markers only, baseline 0 means single view",
        "lens_height_cm": LENS_CM,
        "tape_depth_cm": TAPE_CM,
        "difference_error_px": ERROR_PX,
        "projected_tolerance_cm": MAX_RESIDUAL_CM,
        "pixel_phases": PHASES,
        "manual_height_required": True,
        "depth_verified": False,
        "sizing_enabled": False,
        "usable_height_cm": None,
        "groups": [compare(focal, base) for focal in (408, 816) for base in (0, 30, 60)]
        + [compare(focal, 0, 120, error) for focal in (408, 816) for error in (0, 1)],
        "length_stress": [
            compare(816, 0, 120, bound, actual_offset=sign * bound)
            for bound in (0.25, 0.5, 1.0)
            for sign in (-1, 1)
        ],
    }


if __name__ == "__main__":
    report = run()
    print(json.dumps(report, indent=2, allow_nan=False))
    raise SystemExit(
        int(
            any(
                g["read_failures"] or g["wrong_decisions"] or g["outside_bound"]
                for g in report["groups"] + report["length_stress"]
            )
        )
    )
