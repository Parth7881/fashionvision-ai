"""Offline station review only. Never issue or install an approved profile."""

import argparse
import json
import sys

import cv2
import numpy as np

from .station import Retry
from .station_audit import PLAN, _unique, review
from .tape_diagnostic import wall_pitch

SITES = ("front_chest", "front_waist", "side_chest", "side_waist")


def ruler_ticks(gray):
    """Find an isolated row of 31 long dark cm ticks. No vertical scale input."""
    h, w = gray.shape
    k = max(5, round(h * 0.0025))
    # Suppress printed borders, retain narrow vertical strokes.
    ink = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, np.ones((1, 7), np.uint8))
    mask = cv2.morphologyEx(
        (ink >= 45).astype(np.uint8), cv2.MORPH_OPEN, np.ones((k, 1), np.uint8)
    )
    boxes = cv2.connectedComponentsWithStats(mask)[2][1:]
    ticks = [
        (x + (a - 1) / 2, y, b)
        for x, y, a, b, n in boxes.tolist()
        if 1 <= a <= min(5, b / 3)
        and k <= b <= h * 0.025
        and n >= a * b * 0.65
        and 4 < x < w - a - 4
        and 4 < y < h - b - 4
    ]
    if len(ticks) > 1500:
        raise Retry("ruler_clutter")
    matches = set()
    # Accept either upper or lower edge graduation rows. Require a unique row.
    for edge in (0, 1):
        rows = {}
        for x, y, b in ticks:
            key = y + edge * b
            for r in range(key - 2, key + 3):
                rows.setdefault(r, []).append((x, b, y))
        for row in rows.values():
            if len(row) < 31:
                continue
            row.sort()
            for i in range(len(row) - 30):
                part = row[i : i + 31]
                pitch = (part[-1][0] - part[0][0]) / 30
                if not 5 <= pitch <= w / 30:
                    continue
                if any(
                    abs(p[0] - part[0][0] - j * pitch) > max(1, pitch * 0.12)
                    for j, p in enumerate(part)
                ):
                    continue
                if max(p[1] for p in part) > 1.6 * min(p[1] for p in part):
                    continue
                matches.add((part[0], part[-1]))
                if len(matches) > 1:
                    raise Retry("ambiguous_ruler")
    if not matches:
        raise Retry("unresolved_ruler_ticks")
    left, right = matches.pop()
    return right[0] - left[0]


def photo_check(image):
    pitch, drift = wall_pitch(image)
    out = {"sizing_enabled": False, "wall_px_cm": pitch, "internal_max_mm": drift}
    try:
        span = ruler_ticks(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY))
    except Retry as exc:
        return dict(out, ruler_issue=str(exc))
    predicted = 10 * span / pitch
    return dict(
        out,
        span_px=span,
        predicted_mm=predicted,
        nominal_difference_mm=predicted - 300,
        ruler_issue="verify_printed_endpoints_and_coplanarity",
    )


def _bounded(row):
    if (
        type(row) is not list
        or len(row) != 2
        or any(type(n) is not int for n in row)
        or not 1500 <= row[0] <= 3000
        or not 0 < row[1] < row[0]
    ):
        raise ValueError("bounded distance required")
    return row


def budget(data):
    """Enclose all four surveyed centre intervals in one Android-compatible range."""
    if type(data) is not dict or set(data) != {
        "reference",
        "centres",
        "residual_ppm",
        "max_span_mm",
    }:
        raise ValueError
    ref, dr = _bounded(data["reference"])
    centres = data["centres"]
    if type(centres) is not dict or set(centres) != set(SITES):
        raise ValueError
    bounds = [_bounded(centres[key]) for key in SITES]
    lo = min(d - e for d, e in bounds)
    hi = max(d + e for d, e in bounds)
    line = (lo + hi) // 2
    dz = max(line - lo, hi - line)
    ppm = data["residual_ppm"]
    span = data["max_span_mm"]
    if (
        type(ppm) is not int
        or not 1 <= ppm <= 99999
        or type(span) is not int
        or not 1 <= span <= 10000
        or abs(ref - line) > 300
        or not 1500 <= line <= 3000
        or dz >= line
    ):
        raise ValueError
    ratio = line / ref
    low = (line - dz) / (ref + dr) * (1 - ppm / 1e6)
    high = (line + dz) / (ref - dr) * (1 + ppm / 1e6)
    err = max(1 - low / ratio, high / ratio - 1)
    return {
        "centre_mm": line,
        "centre_bound_mm": dz,
        "scale_ratio": ratio,
        "uncertainty_percent": 100 * err,
        "uncertainty_mm": err * span,
        "within_budget": err <= 0.01 and err * span <= 10,
    }


def assess(data):
    if type(data) is not dict or set(data) - {"batch", "geometry"}:
        raise ValueError
    issues = []
    result = {
        "sizing_enabled": False,
        "verified_station": False,
        "planned": len(PLAN),
        "issues": issues,
    }
    if "batch" in data:
        audit = review(data["batch"])
        result["audit"] = audit
        if not audit["two_axis_within"] or audit["within"] != len(PLAN):
            issues.append("two_axis_check_incomplete")
    else:
        issues.append("missing_rigid_checks")
    if "geometry" in data:
        result["geometry"] = budget(data["geometry"])
        if not result["geometry"]["within_budget"]:
            issues.append("scale_budget_exceeded")
        if "batch" in data and result["audit"]["two_axis_within"]:
            # Do not extrapolate the reference beyond either surveyed series.
            ref, dr = data["geometry"]["reference"]
            rows = data["batch"]["survey"]["distances_mm"]
            for series in ("short", "long"):
                a, b, u = rows[series + "-1"]
                c, d, v = rows[series + "-3"]
                if ref - dr < max(a, b) + u or ref + dr > min(c, d) - v:
                    issues.append("reference_outside_tested_range")
                    break
    else:
        issues.append("missing_bounded_geometry")
    result["numeric_checks_only"] = not issues
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--empty-wall", help="Local empty target image only. No people."
    )
    args = parser.parse_args()
    try:
        if args.empty_wall:
            result = photo_check(cv2.imread(args.empty_wall))
        else:
            raw = sys.stdin.buffer.read(32769)
            if len(raw) > 32768:
                raise ValueError
            result = assess(
                json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)
            )
        print(json.dumps(result, allow_nan=False, indent=2))
        return 0 if result.get("numeric_checks_only") else 1
    except (TypeError, ValueError, OverflowError, RecursionError, Retry, cv2.error):
        print("Invalid survey or unreadable target. No calibration.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
