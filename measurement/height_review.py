"""Independent height comparison scorer: G3 session 1, synthetic replay only.

Compares an independent stadiometer height against the surveyed-standing-line prediction.
No provider comparison, no calibration or size claim, no image collection,
no files, no network, no telemetry, no identifier export.
"""

from __future__ import annotations

import json
import math
import sys
from typing import Any

# Reference truth, measured off-system and independent of the model.
SOURCE = "independent_stadiometer"  # origin of reference_cm only
# Model side: the calibrated standing-line mode of the replayed model. This is an
# output mode, never an origin of reference_cm and never a height input.
PREDICTION_SOURCE = "surveyed_standing_line"  # origin of height_cm only
SPLITS = ("calibration", "heldout")
LIGHTING = ("normal", "dim")
KEYS = frozenset(
    [
        "subject",
        "attempt",
        "split",
        "lighting",
        "reference_cm",
        "height_cm",
        "reference_source",
        "prediction_source",
    ]
)
ERROR = "invalid input"


class ReviewError(Exception):
    """Invalid batch. Carries no input-derived detail by design."""


def _pos_int(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ReviewError(ERROR)
    return value


def _pos_finite(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ReviewError(ERROR)
    try:
        out = float(value)  # a huge int has no float form
    except OverflowError:
        raise ReviewError(ERROR) from None
    if not math.isfinite(out) or out <= 0.0:
        raise ReviewError(ERROR)
    return out


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject objects where a later key would silently overwrite an earlier one."""
    out = dict(pairs)
    if len(out) != len(pairs):
        raise ReviewError(ERROR)
    return out


def parse_rows(rows: Any) -> list[dict[str, Any]]:
    """Validate the whole batch; any invalid row rejects everything."""
    if not isinstance(rows, list) or not rows:
        raise ReviewError(ERROR)
    seen: set[tuple[int, int]] = set()
    refs: dict[int, float] = {}
    owner: dict[int, str] = {}
    out: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != KEYS:
            raise ReviewError(ERROR)
        if row["reference_source"] != SOURCE:
            raise ReviewError(ERROR)
        if row["prediction_source"] != PREDICTION_SOURCE:
            raise ReviewError(ERROR)
        if row["split"] not in SPLITS or row["lighting"] not in LIGHTING:
            raise ReviewError(ERROR)
        subject = _pos_int(row["subject"])
        attempt = _pos_int(row["attempt"])
        if (subject, attempt) in seen:
            raise ReviewError(ERROR)
        seen.add((subject, attempt))
        reference = _pos_finite(row["reference_cm"])
        if refs.setdefault(subject, reference) != reference:
            raise ReviewError(ERROR)
        if owner.setdefault(subject, row["split"]) != row["split"]:
            raise ReviewError(ERROR)
        height = None if row["height_cm"] is None else _pos_finite(row["height_cm"])
        out.append(
            {
                "split": row["split"],
                "lighting": row["lighting"],
                "subject": subject,
                "reference_cm": reference,
                "height_cm": height,
            }
        )
    if not any(r["split"] == "heldout" for r in out):
        raise ReviewError(ERROR)
    return out


def _finite(value: float | None) -> float | None:
    """Keep Infinity and NaN out of the report; JSON cannot express them."""
    if value is not None and not math.isfinite(value):
        raise ReviewError(ERROR)
    return value


def _mean(values: list[float]) -> float | None:
    return _finite(sum(values) / len(values)) if values else None


def _group(rows: list[dict[str, Any]]) -> dict[str, Any]:
    accepted = [r for r in rows if r["height_cm"] is not None]
    diffs = [r["height_cm"] - r["reference_cm"] for r in accepted]
    by_subject: dict[int, list[float]] = {}
    for r, d in zip(accepted, diffs):
        by_subject.setdefault(r["subject"], []).append(d)
    return {
        "attempts": len(rows),
        "accepted": len(accepted),
        "refused": len(rows) - len(accepted),
        "unique_subjects": len({r["subject"] for r in rows}),
        "subjects_without_accepted": (
            len({r["subject"] for r in rows}) - len(by_subject)
        ),
        "coverage": (len(accepted) / len(rows)) if rows else None,
        "bias_cm_per_attempt": _mean(diffs),
        "mae_cm_per_attempt": _mean([abs(d) for d in diffs]),
        "bias_cm_per_subject": _mean([_mean(v) for v in by_subject.values()]),
        "mae_cm_per_subject": _mean(
            [_mean([abs(d) for d in v]) for v in by_subject.values()]
        ),
        "max_abs_cm": _finite(max((abs(d) for d in diffs), default=None)),
    }


def review(rows: Any) -> dict[str, Any]:
    """Aggregate heldout-only report. No ids or per-record values escape."""
    heldout = [r for r in parse_rows(rows) if r["split"] == "heldout"]
    return {
        "reference_source": SOURCE,
        "prediction_source": PREDICTION_SOURCE,
        "scored_split": "heldout",
        "overall": _group(heldout),
        "by_lighting": {
            name: _group([r for r in heldout if r["lighting"] == name])
            for name in LIGHTING
        },
    }


def main(argv: list[str] | None = None) -> int:
    if argv:
        print(ERROR, file=sys.stderr)
        return 2
    try:
        report = review(
            json.loads(sys.stdin.read(), object_pairs_hook=_no_duplicate_keys)
        )
    except (ReviewError, ValueError, RecursionError, OverflowError):
        print(ERROR, file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
