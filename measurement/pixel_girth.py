"""Synthetic level pinhole orbit. No device calibration or sizing authority."""

import json
import math
from dataclasses import astuple, dataclass, replace

import cv2
import numpy as np

from measurement.angular_girth import Bounds, perspective

# Fixed fixture in delivered image coordinates. No phone metadata inferred.
WIDTH, CENTRE, FOCAL, RADIUS = 1920, 959.5, 1400, 1500


@dataclass(frozen=True)
class Budget:
    """Absolute bounds around the assumed camera, including residual errors."""

    edge_px: float
    centre_px: float
    focal_px: float
    radius_mm: float
    yaw_deg: float


ZERO = Budget(0, 0, 0, 0, 0)


def linearize(row, before, after):
    """Invert a fixed monotone synthetic response on 11 known grey levels.

    Two identical ramps are a fixture requirement. They cannot establish
    stability between observations or detect spatially varying processing.
    """
    if not all(
        isinstance(a, np.ndarray) and a.dtype == np.uint8 and a.ndim == 1 and a.size
        for a in (row, before, after)
    ):
        return None
    if (
        len(before) != 11
        or not np.array_equal(before, after)
        or np.any(before[1:] <= before[:-1])
        or before[0] == 0
        or before[-1] == 255
        or row.min() < before[0]
        or row.max() > before[-1]
    ):
        return None
    return np.rint(np.interp(row, before, np.arange(25, 226, 20))).astype(np.uint8)


def _tone(values):
    return np.rint(25 + 200 * ((values.astype(float) - 25) / 200) ** 2).astype(np.uint8)


def edges(row):
    """One isolated high-contrast bar on a uniform background, pixel centres at integers."""
    if (
        not isinstance(row, np.ndarray)
        or row.dtype != np.uint8
        or row.ndim != 1
        or row.size < 64
    ):
        return None
    bg = np.concatenate((row[:8], row[-8:]))
    mid = row.size // 2
    fg = row[mid - 4 : mid + 4]
    black, white = float(np.mean(bg)), float(np.mean(fg))
    if abs(white - black) < 80 or np.ptp(bg) > 4 or np.ptp(fg) > 4:
        return None
    coverage = (row.astype(float) - black) / (white - black)
    occupied = np.flatnonzero(coverage >= 0.5)
    if not len(occupied):
        return None
    first, last = int(occupied[0]), int(occupied[-1])
    if (
        first < 16
        or last >= row.size - 16
        or last - first + 1 != len(occupied)
        or last - first < 24
    ):
        return None
    # Refuse an extra transition, a clipped edge or a nonuniform plateau.
    if (
        np.max(abs(coverage[: first - 6])) > 0.04
        or np.max(abs(coverage[last + 7 :])) > 0.04
        or np.max(abs(coverage[first + 6 : last - 5] - 1)) > 0.04
        or np.min(np.diff(coverage[:mid])) < -0.04
        or np.max(np.diff(coverage[mid:])) > 0.04
    ):
        return None
    # Integrating coverage preserves the edge position under a symmetric
    # unit-mass blur when its support stays within the integration window.
    left, right = first - 0.5, last + 0.5
    start, end = first - 6, last + 7
    refined_left = first + 5.5 - float(np.sum(coverage[start : first + 6]))
    refined_right = last - 5.5 + float(np.sum(coverage[last - 5 : end]))
    return (left, right), (refined_left, refined_right)


def _step_profiles():
    """Every quantized fractional step within one pixel of a coarse edge."""
    offsets = np.arange(-200, 201) / 200
    coverage = np.clip(np.arange(-8, 8)[None, :] + 1 - offsets[:, None], 0, 1)
    codes = np.rint(25 + 200 * coverage).astype(np.uint8)
    return offsets, cv2.GaussianBlur(codes, (9, 1), 1.1)


_OFFSETS, _STEPS = _step_profiles()


def _supported_edge(row, coarse, fine, profiles):
    cut = int(coarse + 0.5)
    # One code for interpolation and rounding in this fixed synthetic curve.
    compatible = np.max(np.abs(profiles - row[cut - 8 : cut + 8]), axis=1) <= 1
    possible = _OFFSETS[compatible] + coarse
    # Include half a quantization step on either side of each position.
    return possible.size > 0 and np.max(abs(possible - fine)) + 0.0025 <= 0.1


def strip_edges(rows, patches, before, after):
    """Control for a straight vertical edge and co-imaged 11-step grey ramp.

    A synthetic strip spans 65 aligned scanlines. Accept only the simulated
    +/-1 intensity jitter, without mixing sloped edges or separate features.
    """
    if (
        not isinstance(before, np.ndarray)
        or before.shape != (11,)
        or before.dtype != np.uint8
    ):
        return None
    profiles = []
    for block in (rows, patches):
        if (
            not isinstance(block, np.ndarray)
            or block.dtype != np.uint8
            or block.ndim != 2
            or block.shape[0] != 65
            or block.shape[1] == 0
            or np.any(np.ptp(block, axis=0) > 2)
        ):
            return None
        # A range of exactly two in the bounded integer jitter model pins
        # the original code to the midpoint. An isolated one-step change
        # at a known clipping endpoint is consistent with the plateau.
        lo, hi = block.min(axis=0), block.max(axis=0)
        profile = np.where(hi - lo == 2, lo + 1, np.median(block, axis=0)).astype(
            np.uint8
        )
        profile[(hi - lo == 1) & (lo == before[0])] = before[0]
        profile[(hi - lo == 1) & (hi == before[-1])] = before[-1]
        profiles.append(profile)
    row, current = profiles
    if not np.array_equal(before, current):
        return None
    pair = edges(linearize(row, before, after))
    if pair is None:
        return None
    # The co-imaged ramp may stay unchanged under local processing. Check
    # both transitions against the fixed optical model as well.
    profiles = np.interp(_STEPS, np.arange(25, 226, 20), current)
    (left, right), (l, r) = pair
    end = len(row) - 1
    if not _supported_edge(row, left, l, profiles) or not _supported_edge(
        row[::-1], end - right, end - r, profiles
    ):
        return None
    return l, r


def strip_study():
    """Fixed-phase replay. Score refusals, silent misses and usable endpoints separately."""
    rng = np.random.default_rng(352)
    x = np.arange(128)
    levels = np.arange(25, 226, 20, dtype=np.uint8)
    ramp = _tone(levels)
    results = {}
    for mode in ("clean", "noise", "changed", "local"):
        counts = {
            "attempts": 256,
            "row_refused": 0,
            "row_within": 0,
            "strip_refused": 0,
            "strip_within": 0,
        }
        for _ in range(counts["attempts"]):
            left, right = np.array([32, 96]) + rng.uniform(-0.5, 0.5, 2)
            area = np.maximum(0, np.minimum(x + 0.5, right) - np.maximum(x - 0.5, left))
            grey = np.rint(25 + 200 * area).astype(np.uint8)
            blurred = cv2.GaussianBlur(grey[None, :], (9, 1), 1.1)[0]
            frame = np.concatenate((blurred, levels))
            response = _tone(frame)
            if mode in ("changed", "local"):
                response = np.rint(
                    25 + 200 * ((frame.astype(float) - 25) / 200) ** 1.5
                ).astype(np.uint8)
                if mode == "local":
                    response[128:] = ramp
            strip = np.tile(response, (65, 1))
            if mode == "noise":
                strip = np.clip(
                    strip.astype(int) + rng.integers(-1, 2, strip.shape), 25, 225
                ).astype(np.uint8)
            single = edges(linearize(strip[0, :128], ramp, ramp))
            multi = strip_edges(strip[:, :128], strip[:, 128:], ramp, ramp)
            for key, pair in (("row", single[1] if single else None), ("strip", multi)):
                if pair is None:
                    counts[key + "_refused"] += 1
                elif max(abs(pair[0] - left), abs(pair[1] - right)) <= 0.1:
                    counts[key + "_within"] += 1
        results[mode] = counts
    return results


def _finite(x):
    return type(x) in (float, int) and -1e6 <= x <= 1e6


def assess(frames, budget):
    """Map rectified pixel endpoints to normalized rays and propagate bounds.

    frames contains (azimuth_deg, left_px, right_px). A single centred orbit,
    level optical axis and common rigid section are supplied assumptions.
    """
    if not isinstance(budget, Budget) or not all(
        _finite(x) and x >= 0 for x in astuple(budget)
    ):
        return None
    if budget.focal_px >= FOCAL or budget.radius_mm >= RADIUS:
        return None
    if not isinstance(frames, (list, tuple)) or not 3 <= len(frames) <= 180:
        return None
    rays, seen = [], set()
    max_error = 0
    for frame in frames:
        if (
            not isinstance(frame, (list, tuple))
            or len(frame) != 3
            or not all(map(_finite, frame))
        ):
            return None
        angle, left, right = frame
        if (
            angle in seen
            or not 0 <= angle < 360
            or not budget.edge_px <= left < CENTRE < right <= WIDTH - 1 - budget.edge_px
        ):
            return None
        seen.add(angle)
        lo, hi = (left - CENTRE) / FOCAL, (right - CENTRE) / FOCAL
        for x in (lo, hi):
            # If x=(p-c)/f, the exact change is (dp-dc-x*df)/(f+df).
            error = (budget.edge_px + budget.centre_px + abs(x) * budget.focal_px) / (
                FOCAL - budget.focal_px
            )
            if error >= abs(x):
                return None
            max_error = max(max_error, error)
        rays.append((angle, lo, hi))
    return perspective(
        rays,
        RADIUS,
        Bounds(max_error * RADIUS, budget.radius_mm / RADIUS, budget.yaw_deg),
    )


def threshold(frames, field):
    """One-at-a-time sensitivity for the fixed fixture. Other errors are zero."""
    initial = assess(frames, ZERO)
    if initial is None or not initial.within_target:
        return None
    # WIDTH exceeds every valid single uncertainty (px, mm or degrees)
    # for this fixture, so the upper endpoint always fails.
    low, high = 0.0, float(WIDTH)
    while high - low > 0.00001:
        mid = (low + high) / 2
        interval = assess(frames, replace(ZERO, **{field: mid}))
        if interval is not None and interval.within_target:
            low = mid
        else:
            high = mid
    return low


def _simulate(count):
    # Independent forward projection and analytic pixel coverage of a rigid box.
    vertices = np.array([[x, 0, z] for x in (-190.0, 190.0) for z in (-120.0, 120.0)])
    camera = np.array([[FOCAL, 0, CENTRE], [0, FOCAL, 539.5], [0, 0, 1.0]])
    centres = np.arange(WIDTH)
    ideal = []
    readings = {"whole": [], "fractional": [], "nonlinear": [], "corrected": []}
    ramp = _tone(np.arange(25, 226, 20, dtype=np.uint8))
    maxima = dict.fromkeys(readings, 0.0)
    for i in range(count):
        angle = 360 * i / count
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        rotation = np.array([[c, 0, s], [0, -1, 0], [s, 0, -c]])
        projected, _ = cv2.projectPoints(
            vertices, rotation, np.array([0.0, 0.0, RADIUS]), camera, None
        )
        left, right = float(projected[:, 0, 0].min()), float(projected[:, 0, 0].max())
        ideal.append((angle, left, right))
        fraction = np.maximum(
            0, np.minimum(centres + 0.5, right) - np.maximum(centres - 0.5, left)
        )
        grey = np.rint(25 + 200 * fraction).astype(np.uint8)
        blurred = cv2.GaussianBlur(grey[None, :], (9, 1), 1.1)[0]
        pair = edges(blurred)
        # A monotonic tone curve can leave the plateaus intact while
        # biasing the edge position. Geometry alone cannot detect this.
        distorted = _tone(blurred)
        curved = edges(distorted)
        corrected = edges(linearize(distorted, ramp, ramp))
        if pair is None or curved is None or corrected is None:
            raise ValueError("Missing edge on clean synthetic fixture")
        for name, (l, r) in zip(
            readings, (*pair, curved[1], corrected[1]), strict=True
        ):
            readings[name].append((angle, l, r))
            maxima[name] = max(maxima[name], abs(l - left), abs(r - right))
    return ideal, readings, maxima


def experiment():
    """Compare complete schedules. Hold supplied uncertainties separate from truth."""
    views = {}
    worst = {"whole": 0.0, "fractional": 0.0}
    scenarios = {
        "whole": Budget(0.5, 0, 0, 0, 0),
        "fractional": Budget(0.025, 0, 0, 0, 0),
        "tight": Budget(0.10, 0.10, 0.5, 1, 0.05),
        "combined": Budget(0.35, 0.4, 1.5, 2, 0.15),
    }
    for count in (16, 24, 36):
        ideal, readings, maxima = _simulate(count)
        for key, value in worst.items():
            worst[key] = max(value, maxima[key])
        result = {
            "count": count,
            "single_limits": {k: threshold(ideal, k) for k in vars(ZERO)},
        }
        for key, budget in scenarios.items():
            detector = "whole" if key == "whole" else "fractional"
            interval = assess(readings[detector], budget)
            if interval is None:
                raise ValueError("Invalid synthetic camera")
            result[key] = {
                "within": interval.within_target and maxima[detector] <= budget.edge_px,
                "half_width_mm": (interval.high_mm - interval.low_mm) / 2,
                "error_mm": abs(interval.midpoint_mm - 1240),
            }
        # Compare the same fixed budget on a held-out response curve. The
        # reference check is only possible here because the fixture is known.
        for key in ("nonlinear", "corrected"):
            measured = assess(readings[key], scenarios["tight"])
            narrow = measured is not None and measured.within_target
            result[key] = {
                "edge_max_px": maxima[key],
                "interval_only": narrow,
                "within": narrow and maxima[key] <= scenarios["tight"].edge_px,
            }
        views[str(count)] = result
    return {"edge_max_px": worst, "views": views}


if __name__ == "__main__":
    print(
        json.dumps({**experiment(), "strip": strip_study()}, indent=2, allow_nan=False)
    )
