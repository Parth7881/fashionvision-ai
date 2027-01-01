"""Check only the generated fixture rows from GridCheck instrumentation via stdin."""

import json
import re
import sys

from .station_audit import PLAN, _unique, fixture_references, review


def evaluate(lines):
    frames = {90: {}, 270: {}}
    success = False
    for raw in lines:
        line = raw.strip()
        if line.startswith("INSTRUMENTATION_CODE:"):
            if success or line != "INSTRUMENTATION_CODE: -1":
                raise ValueError("Failed or repeated instrumentation")
            success = True
        if not line.startswith("INSTRUMENTATION_RESULT: fixture_"):
            continue
        match = re.fullmatch(
            r"INSTRUMENTATION_RESULT: fixture_(90|270)_((?:long|short)-[123])=(.{1,1024})",
            line,
        )
        if success or not match:
            raise ValueError("Unexpected synthetic observation")
        rotation, slot, row = match.groups()
        group = frames[int(rotation)]
        if slot in group:
            raise ValueError("Duplicate synthetic observation")
        group[slot] = json.loads(row, object_pairs_hook=_unique)
    if not success or any(set(group) != set(PLAN) for group in frames.values()):
        raise ValueError("Incomplete instrumentation results")
    for rotation, rows in frames.items():
        batch = {"observations": rows, "references": fixture_references()}
        # Only the generated StationSampling scenes have these known distances.
        survey = {
            "independent": True,
            "fixed_optics": True,
            "distances_mm": {
                key: [z, z, 1]
                for key, z in zip(PLAN, (1950, 2000, 2050) * 2, strict=True)
            },
        }
        # StationSampling.render places the two columns at -100 and +100 mm.
        widths = {key: [200, 200, 1] for key in PLAN}
        scored = review(dict(batch, survey=survey, widths_mm=widths))
        if not scored["two_axis_within"] or scored["sizing_enabled"]:
            raise ValueError("Synthetic reference mismatch")
        for invalid in (dict.fromkeys(PLAN), fixture_references(depth_offset=1)):
            if review(dict(batch, references=invalid))["within"]:
                raise ValueError("Missing or off-plane reference accepted")
        yield rotation, max(item["worst_mm"] for item in scored["attempts"].values())


if __name__ == "__main__":
    try:
        results = list(evaluate(sys.stdin))
    except (ValueError, RecursionError, OverflowError):
        sys.exit("Synthetic station review failed. Check the full GridCheck result.")
    for rotation, error in results:
        print(
            f"Synthetic rotation {rotation}, both axes 6/6 within, maximum nominal vertical error {error} mm"
        )
