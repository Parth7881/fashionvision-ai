"""Compile public body charts for the isolated Android lab, never live stock."""

import json
import re
import sys
from decimal import Decimal
from itertools import pairwise
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent / ".deps"))

from fashion_api.fittings import TRIAL_MARGIN_MM, body_range
from field_trial import freeze
from replay_public import columns, public_rows


def bands(style):
    # Only these disjoint examples permit a simple intersection. Stop the
    # build if a future chart adds labels, reorders rows or overlaps a peer.
    if style not in ("IM33", "IM26") or TRIAL_MARGIN_MM != 10:
        raise ValueError("Review lab chart and margin")
    cm, inches = columns(style)
    result = []
    for label, a, b in zip(("S", "M", "L", "XL", "XXL"), cm, inches, strict=True):
        if a["size_label"] != label or b["size_label"] != label:
            raise ValueError("Review label order")
        low = max(a["min_cm"], b["min_cm"]) * 100 + TRIAL_MARGIN_MM * 10
        high = min(a["max_cm"], b["max_cm"]) * 100 - TRIAL_MARGIN_MM * 10
        if not 0 < int(low) == low <= high == int(high) < 30000:
            raise ValueError("No exact lab interval in tenths of mm")
        result.append((int(low), int(high)))
    for col in (cm, inches):
        if any(a["max_cm"] >= b["min_cm"] for a, b in pairwise(col)):
            raise ValueError("Review overlapping labels")
    return result


def _text(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 &./_+-]{0,39}", value):
        raise ValueError("Unsupported display field")
    return value


def _product(rows):
    if not rows:
        return "_"
    by_label = {}
    by_unit = {}
    for row in rows:
        item = dict(
            row, min_cm=Decimal(str(row["min_cm"])), max_cm=Decimal(str(row["max_cm"]))
        )
        interval = body_range(item)
        if interval is None:
            raise ValueError("Unverifiable interval")
        by_unit.setdefault(row["source_unit"], []).append(interval)
        by_label.setdefault(_text(row["size_label"]), []).append(interval)
    # Include even unavailable sizes in the overlap check. There must be
    # no hidden ambiguity anywhere in a compiled chart.
    for column in by_unit.values():
        if any(a[1] >= b[0] for a, b in pairwise(sorted(column))):
            raise ValueError("Ambiguous chart")
    choices = []
    available = {r["size_label"] for r in rows if r["quantity"] > 0}
    for label, intervals in by_label.items():
        low = max(a for a, b in intervals) * 100 + TRIAL_MARGIN_MM * 10
        high = min(b for a, b in intervals) * 100 - TRIAL_MARGIN_MM * 10
        if not 0 < int(low) == low <= high == int(high) < 30000:
            raise ValueError("No exact portable interval")
        if label in available:
            choices.append((int(low), int(high), label))
    if not choices:
        return "_"
    fields = [
        _text(rows[0][key])
        for key in ("brand", "style_id", "colour", "size_market", "size_system")
    ]
    return "|".join(
        [*fields, ";".join(f"{label},{a},{b}" for a, b, label in sorted(choices))]
    )


def compile_catalog(rows):
    """One complete reviewed chart per type. Only public display fields and bounds leave here."""
    if not isinstance(rows, list) or not 1 <= len(rows) <= 128 or TRIAL_MARGIN_MM != 10:
        raise ValueError("Check chart count and margin")
    # Exercise the exact field validator, including units, group identity,
    # duplicate IDs and cross-column consistency. Discard its fixture choice.
    freeze({"mode": "marked", "chest": 1, "waist": 1}, rows)
    products = [
        _product([r for r in rows if r["garment_type"] == kind])
        for kind in ("shirt", "trousers")
    ]
    if products == ["_", "_"]:
        raise ValueError("No eligible garment")
    return "~".join(products)


if __name__ == "__main__":
    try:
        if len(sys.argv) > 2:
            raise ValueError("Expected at most one chart")
        source = (
            public_rows()
            if len(sys.argv) == 1
            else json.loads(
                Path(sys.argv[1]).read_text(encoding="utf-8"), parse_float=Decimal
            )
        )
        print(compile_catalog(source))
    except (ArithmeticError, KeyError, TypeError, ValueError, AttributeError, OSError):
        sys.exit("Invalid public lab chart. Check the reviewed snapshot.")
