"""Validate an isolated Depth Probe counter line. No device or media access."""

import json
import re
import sys

FIELDS = (
    "frames",
    "waiting",
    "missing",
    "late",
    "repeated",
    "invalid",
    "fresh",
    "prior",
)
GROUPS = {**dict.fromkeys(FIELDS, 1), "lag": 6, "exact": 7, "delayed": 7}
REASONS = (
    "crop",
    "shape",
    "confidence_time_missing",
    "confidence_older",
    "confidence_newer",
    "both_zero",
    "depth_zero_only",
    "confidence_zero_only",
)
V4_GROUPS = {**GROUPS, "exactReasons": len(REASONS), "delayedReasons": len(REASONS)}
V6_GROUPS = {**V4_GROUPS, "ahead": 1}
V7_GROUPS = {**V6_GROUPS, "exactGrid": 10, "delayedGrid": 10}
FORMATS = {"v3": GROUPS, "v4": V4_GROUPS, "v6": V6_GROUPS, "v7": V7_GROUPS}
LAG_UPPER_MS = (1, 16, 33, 67, 100, None)
PAUSES = {
    "NONE",
    "BAD_STATE",
    "INSUFFICIENT_LIGHT",
    "EXCESSIVE_MOTION",
    "INSUFFICIENT_FEATURES",
    "CAMERA_UNAVAILABLE",
}


def _require(ok):
    if not ok:
        raise ValueError("Invalid Depth Probe counters")


def _parse(tokens, groups):
    values = []
    for token, (key, length) in zip(tokens, groups.items(), strict=True):
        name, sep, payload = token.partition("=")
        parts = payload.split(",")
        _require(name == key and sep and len(parts) == length)
        for part in parts:
            _require(re.fullmatch(r"0|[1-9][0-9]{0,8}", part))
            values.append(int(part))
    return values


def _coverage(values, expected):
    paired, centre, nearby, valid, upper, missing, unpaired = values
    _require(paired + missing + unpaired == expected)
    _require(centre + nearby <= paired)
    _require(centre + nearby <= valid <= 25 * centre + 24 * nearby)
    _require(upper <= valid)
    return {
        "paired": paired,
        "centre": centre,
        "neighbour_only": nearby,
        "valid_pixels": valid,
        "upper_half_pixels": upper,
        "valid_fraction": valid / (25 * paired) if paired else None,
        "confidence_missing": missing,
        "unpaired": unpaired,
    }


def _grid(counts, group):
    scanned, middle, outer, both, patches, valid, depth, conf, searches, outside = (
        counts
    )
    # A plane narrower than 15 pixels in either direction has no outer grid.
    hits = group["centre"] + group["neighbour_only"]
    _require(middle <= min(scanned, hits))
    _require(outer <= scanned - middle <= group["paired"] - hits)
    _require(both <= middle)
    _require(outer + both <= patches <= 8 * (outer + both))
    _require(patches <= valid <= 25 * patches)
    _require(valid + depth + conf <= 200 * scanned)
    _require(outside <= searches <= scanned - middle - outer)
    return {
        "scanned": scanned,
        "centre_patch_hits": middle,
        "outer_only": outer,
        "both": both,
        "outer_patch_hits": patches,
        "valid_pixels": valid,
        "depth_only": depth,
        "confidence_only": conf,
        "valid_fraction": valid / (200 * scanned) if scanned else None,
        "searches": searches,
        "outside": outside,
        "confirmed_empty": searches - outside,
    }


def _middle_bucket(bins):
    """Interval for the lower middle observation. Zero lag is excluded."""
    rank = (sum(bins) + 1) // 2
    if not rank:
        return None
    lower = 0
    for count, upper in zip(bins, LAG_UPPER_MS, strict=True):
        if rank <= count:
            return [lower, upper]
        rank -= count
        lower = upper


def _observation(frames, tracked, updates, ahead, exact, delayed):
    """Most specific evidence in this window. Never a verdict on accuracy."""
    if not frames:
        return "no_frames"
    if not tracked:
        return "waiting_for_tracking"
    if not updates:
        return "ahead_only" if ahead else "no_new_depth"
    if not (exact["paired"] or delayed["paired"]):
        return "no_paired_update"
    if exact["centre"]:
        return "aligned_centre"
    if delayed["centre"]:
        return "delayed_centre_only"
    if exact["neighbour_only"] or delayed["neighbour_only"]:
        return "neighbours_only"
    if "grid" in exact:
        grids = (exact["grid"], delayed["grid"])
        if any(g["outer_only"] for g in grids):
            return "outside_centre_patch"
        if any(g["outside"] for g in grids):
            return "outside_grid"
    return "no_valid_patch_pixels"


def _window(values, *, seconds, from_start=True):
    _require(all(x >= 0 for x in values))
    frames, waiting, missing, late, repeated, invalid, fresh, prior = values[:8]
    ahead = values[44] if len(values) > 44 else 0
    _require(frames == waiting + missing + late + repeated + invalid + fresh + ahead)
    _require(prior <= late and sum(values[8:14]) == late)
    if from_start:
        # Only a preceding tracked frame can match. A replay requires
        # a previous depth update. The remainder can inherit either.
        _require(prior <= max(0, frames - waiting - 1))
        _require(not repeated or late + invalid + fresh + ahead > 0)
    exact = _coverage(values[14:21], fresh + invalid)
    _require(exact["centre"] == fresh)
    delayed = _coverage(values[21:28], late)
    if len(values) > 28:
        for group, counts in ((exact, values[28:36]), (delayed, values[36:44])):
            _require(sum(counts[:5]) == group["unpaired"])
            _require(sum(counts[5:]) == group["paired"] - group["centre"])
            group["reasons"] = dict(zip(REASONS, counts, strict=True))
    if len(values) > 45:
        exact["grid"] = _grid(values[45:55], exact)
        delayed["grid"] = _grid(values[55:65], delayed)
        _require(exact["grid"]["searches"] + delayed["grid"]["searches"] <= seconds)
    # The report records marginals only. Do not assume that the same
    # delayed samples have both an earlier match and a usable centre.
    centre = delayed["centre"]
    overlap = [max(0, prior + centre - late), min(prior, centre)] if late else None
    return {
        **dict(zip(FIELDS, values[:8], strict=True)),
        **({"ahead": ahead} if len(values) > 44 else {}),
        "tracked_frames": frames - waiting,
        "observation": _observation(
            frames, frames - waiting, late + invalid + fresh, ahead, exact, delayed
        ),
        "lag_bins": values[8:14],
        "median_rank_lag_ms": _middle_bucket(values[8:14]),
        "prior_with_centre_bounds": overlap,
        "exact": exact,
        "delayed": delayed,
    }


def review(line: str) -> dict:
    """Verify both snapshots and the implied remainder independently."""
    _require(isinstance(line, str) and len(line) <= 2048)
    _require(len(line.splitlines()) == 1)
    tokens = line.strip().split()
    _require(len(tokens) >= 3 and tokens[1] in FORMATS)
    groups = FORMATS[tokens[1]]
    n = len(groups)
    _require(
        len(tokens) == 5 + 2 * n and tokens[0] == "FV_DEPTH" and tokens[2] == "total"
    )
    _require(tokens[3 + n] == "first5" and tokens[-1].startswith("lastPause="))
    pause = tokens[-1].removeprefix("lastPause=")
    _require(pause in PAUSES)
    total = _parse(tokens[3 : 3 + n], groups)
    first = _parse(tokens[4 + n : -1], groups)
    rest = [a - b for a, b in zip(total, first, strict=True)]
    # Tracking loss ends a run. Waiting can only be an initial prefix.
    _require(first[0] == first[1] or rest[1] == 0)
    return {
        "total": _window(total, seconds=15),
        "first_5s": _window(first, seconds=5),
        "after_5s": _window(rest, seconds=10, from_start=False),
        "lag_upper_bounds_ms_exclusive": list(LAG_UPPER_MS),
        "last_pause": pause,
        "sizing_enabled": False,
    }


def review_comparison(data):
    """Review the two aggregate lines from one completed automatic-mode run."""
    _require(len(data) <= 2304)
    raw, control = data.splitlines()
    _require(raw.strip().startswith("FV_DEPTH v7 total "))
    result = review(raw)
    tokens = control.split()
    _require(tokens[:2] == ["FV_CONTROL", "auto"])
    values = _parse(tokens[2:], {"first": 9, "last": 9})
    keys = (
        "attempts",
        "missing",
        "invalid",
        "ahead",
        "replay",
        "delayed",
        "exact",
        "delayed_hits",
        "exact_hits",
    )
    seen = False
    for name, limit, group in (
        ("first_5s", 25, values[:9]),
        ("after_5s", 50, values[9:]),
    ):
        tracked = result[name]["tracked_frames"]
        n, missing, invalid, ahead, replay, delayed, exact, late_hits, hits = group
        _require(n <= min(limit, tracked) and bool(n) == bool(tracked))
        _require(missing + invalid + ahead + replay + delayed + exact == n)
        _require(hits <= exact and late_hits <= delayed)
        # Invalid crops may advance the high-water mark. Missing images never do.
        seen = seen or bool(invalid + ahead + delayed + exact)
        _require(not replay or seen)
        result[name]["processed"] = dict(zip(keys, group, strict=True))
    return result


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--comparison"]:
            report = review_comparison(sys.stdin.read(2305))
        else:
            _require(len(sys.argv) == 1)
            report = review(sys.stdin.read(2049))
        print(json.dumps(report, indent=2, allow_nan=False))
    except ValueError:
        sys.exit(
            "Expected a consistent FV_DEPTH report or --comparison with v7 and FV_CONTROL."
        )
