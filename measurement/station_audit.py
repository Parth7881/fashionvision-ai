"""Offline rigid-target checks. Numeric CLI only, no body outputs or fit authority."""

import argparse
import json
import math
import sys
from itertools import combinations

import cv2
import numpy as np

from .depth import MIN_PX_CM
from .station import TAPE, TARGET, VOCAB, Retry, detect, measure_target, read_scale

BAND_MM = 20  # Diagnostic sensitivity only, as in the fixed-camera study.
TARGETS_MM = {"short": (500, 1300), "long": (200, 1700)}
PLAN = tuple(f"{name}-{i}" for name in TARGETS_MM for i in range(1, 4))
IDS = tuple(TAPE) + TARGET


def predict(tags):
    """Return left base/top and right base/top in mm. No reference input."""
    if not isinstance(tags, dict) or set(tags) != set(IDS):
        raise Retry("marker_missing")
    for point in tags.values():
        if (
            not isinstance(point, (list, tuple))
            or len(point) != 2
            or any(type(x) not in (int, float) or not 0 <= x < 65536 for x in point)
        ):
            raise Retry("pixel_geometry")
    scale = read_scale(tags)
    if scale.px_cm < MIN_PX_CM:
        raise Retry("depth_resolution")
    measure_target(tags, scale)
    return tuple(
        (scale.floor_y - tags[i][1]) * 10 / scale.px_cm for i in (23, 20, 22, 21)
    )


def _empty(outcome, reason):
    return {
        "outcome": outcome,
        "reason": reason,
        "worst_mm": None,
        "span_error_mm": None,
    }


def _reference(reference):
    if not isinstance(reference, dict) or set(reference) != {
        "before_mm",
        "after_mm",
        "uncertainty_mm",
        "coplanar",
        "visible",
    }:
        raise ValueError
    a, b, u = (reference[k] for k in ("before_mm", "after_mm", "uncertainty_mm"))
    if (
        type(u) is not int
        or not 1 <= u <= 100
        or any(
            not isinstance(pair, list)
            or len(pair) != 2
            or any(type(x) is not int for x in pair)
            or not 0 <= pair[0] < pair[1] <= 3000
            for pair in (a, b)
        )
        or any(type(reference[k]) is not bool for k in ("coplanar", "visible"))
    ):
        raise ValueError
    return a, b, u


def compare(reading, reference, *, target=None):
    """Expand duplicate readings by the stated per-endpoint error allowance."""
    a, b, u = _reference(reference)
    if not reference["coplanar"] or not reference["visible"]:
        return _empty("unsupported", "placement_or_visibility")
    if any(abs(x - y) > 2 * u for x, y in zip(a, b, strict=True)):
        return _empty("unsupported", "reference_changed")
    if target is not None:
        # Check the planned size class only. Score against the surveyed values.
        bottom, upper = TARGETS_MM[target]
        if any(abs((hi - lo) - (upper - bottom)) > 100 for lo, hi in (a, b)):
            return _empty("unsupported", "wrong_target")
    if len(reading) != 4 or any(
        type(v) not in (int, float) or not math.isfinite(v) for v in reading
    ):
        raise ValueError
    base, top = [(x + y) / 2 for x, y in zip(a, b, strict=True)]
    # Keep the union envelope. Repeating a ruler reading does not eliminate bias.
    low, high = [(min(x, y) - u, max(x, y) + u) for x, y in zip(a, b, strict=True)]
    if high[0] <= low[1]:
        return _empty("unsupported", "reference_overlap")
    span = (high[0] - low[1], high[1] - low[0])
    intervals = []
    errors = []
    spans = []
    for bottom, upper in (reading[:2], reading[2:]):
        delta = upper - bottom
        spans.append(delta - (top - base))
        errors.extend([bottom - base, upper - top, spans[-1]])
        for value, (lo, hi) in ((bottom, low), (upper, high), (delta, span)):
            intervals.append(
                (max(lo - value, value - hi, 0), max(abs(value - lo), abs(value - hi)))
            )
    worst = max(abs(e) for e in errors)
    outcome = "uncertain"
    if max(upper for _, upper in intervals) <= BAND_MM:
        outcome = "within"
    elif max(lower for lower, _ in intervals) > BAND_MM:
        outcome = "outside"
    return {
        "outcome": outcome,
        "worst_mm": round(worst, 3),
        "span_error_mm": round(max(map(abs, spans)), 3),
        "signed_errors_mm": [round(e, 3) for e in errors],
    }


def observe_frames(frames):
    """Freeze seven centres per upright grayscale frame before opening references."""
    observations = {}
    failures = {}
    shape = None
    for expected, (key, frame) in zip(PLAN, frames, strict=True):
        if key != expected:
            raise ValueError("Unexpected station slot")
        observations[key] = None
        if frame is None:
            failures[key] = "missing_frame"
            continue
        if (
            not isinstance(frame, np.ndarray)
            or frame.ndim != 2
            or frame.dtype != np.uint8
            or min(frame.shape) == 0
        ):
            failures[key] = "frame_format"
            continue
        if shape is None:
            shape = frame.shape
        if frame.shape != shape:
            failures[key] = "frame_dimensions"
            continue
        try:
            tags = {i: p.tolist() for i, p in detect(frame).items()}
            predict(tags)
        except Retry as exc:
            failures[key] = str(exc)
        except cv2.error:
            failures[key] = "detector_error"
        else:
            observations[key] = {str(i): p for i, p in tags.items()}
    return observations, failures


def _conflicts(observations, predictions):
    """Check fixed-optics distance order independently within each target."""
    repeated = set()
    unordered = set()
    unresolved = set()
    for target in TARGETS_MM:
        keys = [
            k
            for k in PLAN
            if k.startswith(target + "-") and not isinstance(predictions[k], dict)
        ]
        for near, far in combinations(keys, 2):
            a, b = observations[near], observations[far]
            shrink = (a["10"][1] - a["12"][1]) - (b["10"][1] - b["12"][1])
            if all(tuple(a[str(i)]) == tuple(b[str(i)]) for i in IDS):
                repeated.update((near, far))
            # With constant focal length in pixels, the 1200 mm tape span
            # must shrink with distance. Neither the rod nor its survey sets it.
            elif shrink <= 0:
                unordered.update((near, far))
            elif shrink <= 2:
                # Four centre rows, each +/- half a pixel at pixel resolution.
                # Require disjoint spans even if the detector returns fractions.
                # This is a minimum separation check, not proof of camera travel.
                unresolved.update((near, far))
    return {
        **dict.fromkeys(unresolved, "distance_unresolved"),
        **dict.fromkeys(unordered, "distance_order"),
        **dict.fromkeys(repeated, "duplicate_observation"),
    }


def _survey_check(survey, batch, attempts):
    """Necessary fixed-pinhole consistency only. Never infer travel from the pixels."""
    if (
        not isinstance(survey, dict)
        or set(survey) != {"independent", "fixed_optics", "distances_mm"}
        or any(type(survey[k]) is not bool for k in ("independent", "fixed_optics"))
    ):
        raise ValueError
    rows = survey["distances_mm"]
    if not isinstance(rows, dict) or set(rows) != set(PLAN):
        raise ValueError
    for row in rows.values():
        if row is not None and (
            not isinstance(row, list)
            or len(row) != 3
            or any(type(v) is not int or v <= 0 for v in row)
        ):
            raise ValueError
    if not survey["independent"] or not survey["fixed_optics"]:
        return "unverified_setup", None
    if any(a["outcome"] != "within" for a in attempts.values()):
        return "incomplete_comparison", None
    lower, upper = 0.0, math.inf
    for key in PLAN:
        if rows[key] is None:
            return "missing_distance", None
        a, b, u = rows[key]
        if abs(a - b) > 2 * u:
            return "distance_changed", None
        zmin, zmax = min(a, b) - u, max(a, b) + u
        # Each interval must lie strictly inside its own 50 mm sampling bin.
        centre = 1900 + 50 * int(key[-1])
        if zmin <= centre - 25 or zmax >= centre + 25:
            return "distance_slot", None
        tags = batch["observations"][key]
        before, after, e = _reference(batch["references"][key])
        shortest = min(before[1], after[1]) - max(before[0], after[0]) - 2 * e
        longest = max(before[1], after[1]) - min(before[0], after[0]) + 2 * e
        # f = image span * distance / object span. Test both target edges
        # independently against the same nominal 1200 mm reference plane.
        for base, top, hmin, hmax in (
            ("10", "12", 1200, 1200),
            ("23", "20", shortest, longest),
            ("22", "21", shortest, longest),
        ):
            span = tags[base][1] - tags[top][1]
            # Half-pixel row quantization per endpoint, not a detector accuracy claim.
            lower = max(lower, (span - 1) * zmin / hmax)
            upper = min(upper, (span + 1) * zmax / hmin)
    if lower > upper:
        return "inconsistent_projection", None
    return None, [lower, upper]


def _width_check(batch, vertical):
    """Test the use of vertical pitch for horizontal spans, never fit to an answer.

    For each independently measured rigid width, intersect the x focal length
    intervals for both edges, then require overlap with the y interval.
    """
    if "widths_mm" not in batch:
        return "no_width_survey", None, 0
    widths = batch["widths_mm"]
    if type(widths) is not dict or set(widths) != set(PLAN):
        raise ValueError
    for row in widths.values():
        if row is not None and (
            type(row) is not list
            or len(row) != 3
            or any(type(v) is not int or not 0 < v <= 3000 for v in row)
            or row[2] >= min(row[:2])
        ):
            raise ValueError
    if vertical is None:
        return "vertical_unverified", None, 0
    lower, upper = 0.0, math.inf
    issue, checked = None, 0
    width_uncertain = False
    for key in PLAN:
        row = widths[key]
        if row is None:
            issue = issue or "missing_width"
            continue
        before, after, error = row
        if abs(before - after) > 2 * error:
            issue = issue or "width_changed"
            continue
        a, b, u = batch["survey"]["distances_mm"][key]
        tags = batch["observations"][key]
        pitch = tags["10"][1] - tags["12"][1]
        measured_min = min(before, after) - error
        measured_max = max(before, after) + error
        for left, right in (("20", "21"), ("23", "22")):
            span = tags[right][0] - tags[left][0]
            # At most half a pixel of quantization per observed centre.
            if span <= 1:
                issue = issue or "width_unresolved"
                break
            # Focal interval overlap alone rewards a very imprecise survey.
            # Both edges must also agree across the entire reference envelope.
            prediction = 1200 * span / pitch
            if max(prediction - measured_min, measured_max - prediction) > BAND_MM:
                width_uncertain = True
            lower = max(lower, (span - 1) * (min(a, b) - u) / measured_max)
            upper = min(upper, (span + 1) * (max(a, b) + u) / measured_min)
        else:
            checked += 1
    if issue:
        return issue, None, checked
    if lower > upper:
        return "inconsistent_width_projection", None, checked
    if lower > vertical[1] or upper < vertical[0]:
        return "axis_mismatch", None, checked
    if width_uncertain:
        return "width_uncertain", None, checked
    return None, [lower, upper], checked


def review(batch):
    if (
        not isinstance(batch, dict)
        or set(batch) - {"survey", "widths_mm"} != {"observations", "references"}
        or any(
            not isinstance(group, dict) or set(group) != set(PLAN)
            for group in (batch["observations"], batch["references"])
        )
    ):
        raise ValueError
    predictions = {}
    for key, raw in batch["observations"].items():
        if raw is None:
            predictions[key] = _empty("refused", "no_detection")
            continue
        if not isinstance(raw, dict) or not set(raw) <= set(map(str, IDS)):
            raise ValueError
        try:
            predictions[key] = predict({int(i): point for i, point in raw.items()})
        except Retry as exc:
            predictions[key] = _empty("refused", str(exc))

    conflicts = _conflicts(batch["observations"], predictions)
    attempts = {}
    for key in PLAN:
        reading = predictions[key]
        ref = batch["references"][key]
        if isinstance(reading, dict):
            if ref is not None:
                _reference(ref)
            attempts[key] = reading
        elif ref is None:
            attempts[key] = _empty("unsupported", "no_reference")
        else:
            attempts[key] = compare(reading, ref, target=key.split("-")[0])
            if key in conflicts and attempts[key]["outcome"] in ("within", "uncertain"):
                attempts[key] = _empty("unsupported", conflicts[key])
    issue, interval = "no_survey", None
    if "survey" in batch:
        issue, interval = _survey_check(batch["survey"], batch, attempts)
        if issue:
            for key, item in attempts.items():
                if item["outcome"] == "within":
                    attempts[key] = {**item, "outcome": "unsupported", "reason": issue}
    width_issue, horizontal, width_checked = _width_check(batch, interval)
    return {
        "two_axis_within": issue is None and width_issue is None and width_checked == len(PLAN),
        "width_issue": width_issue,
        "width_checked": width_checked,
        "horizontal_focal_px": horizontal,
        "survey_issue": issue,
        "focal_interval_px": interval,
        "planned": len(PLAN),
        "within": sum(v["outcome"] == "within" for v in attempts.values()),
        "attempts": attempts,
        "sizing_enabled": False,
        "usable_height_cm": None,
    }


def fixture_frames(
    *, shift=0, tape_shift=0, depth_offset=0, shape=(1280, 720), focal_px=1000
):
    """Known pinhole scene. Render tags, then let the station detector find them."""
    for key in PLAN:
        bottom, top = TARGETS_MM[key.split("-")[0]]
        camera_z = 2000 + (int(key[-1]) - 2) * 50
        points = {i: (-400, 10 * h + tape_shift, camera_z) for i, h in TAPE.items()}
        for i, x, h in (
            (20, -100, top),
            (21, 100, top),
            (22, 100, bottom),
            (23, -100, bottom),
        ):
            points[i] = (x, h + shift, camera_z + depth_offset)
        frame = np.full(shape, 224, np.uint8)
        for i, (x, h, z) in points.items():
            # Black square sizes in make_sheet.py, including the smaller target tags.
            side = round((60 if i in TAPE else 48) * focal_px / z)
            left = round(shape[1] / 2 + focal_px * x / z) - side // 2
            upper = round(shape[0] / 2 + focal_px * (900 - h) / z) - side // 2
            if (
                left < 0
                or upper < 0
                or left + side > shape[1]
                or upper + side > shape[0]
                or side < 6
            ):
                raise ValueError("Fixture marker outside renderable range")
            frame[upper : upper + side, left : left + side] = (
                cv2.aruco.generateImageMarker(VOCAB, i, side)
            )
        yield key, frame


def fixture(*, shift=0, tape_shift=0, depth_offset=0):
    frames = fixture_frames(
        shift=shift, tape_shift=tape_shift, depth_offset=depth_offset
    )
    observations, _ = observe_frames(frames)
    return {
        "observations": observations,
        "references": fixture_references(depth_offset),
    }


def fixture_references(depth_offset=0):
    """Known simulated endpoints only. Never a substitute for a physical survey."""
    references = {}
    for key in PLAN:
        bottom, top = TARGETS_MM[key.split("-")[0]]
        references[key] = {
            "before_mm": [bottom, top],
            "after_mm": [bottom, top],
            "uncertainty_mm": 2,
            "coplanar": depth_offset == 0,
            "visible": True,
        }
    return references


def _unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--example", action="store_true")
    mode.add_argument("--stdin", action="store_true")
    args = parser.parse_args()
    if args.example:
        print(json.dumps(fixture(), indent=2))
        return 0
    try:
        raw = sys.stdin.buffer.read(32769)
        if len(raw) > 32768:
            raise ValueError
        batch = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)
        result = review(batch)
    except (ValueError, RecursionError, OverflowError):
        print("Invalid station audit input", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, allow_nan=False))
    if "widths_mm" in batch and result["width_issue"]:
        return 1
    return 0 if result["within"] == result["planned"] else 1


if __name__ == "__main__":
    sys.exit(main())
