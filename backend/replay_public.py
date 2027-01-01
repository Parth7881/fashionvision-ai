"""Local comparison only. No store connection, supplier approval or camera input.

Public chart observations and access limits in work note 456. All rows are
compared hypothetically as body ranges. Never use them to provision stock.
"""

import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path
from uuid import UUID

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent / ".deps"))

from fashion_api import chart_review, contracts, fittings

CENTRES = range(600, 1501)
# Transcribed ranges, preserving published label order including shared endpoints.
CHARTS = {
    "T17/6457M": (
        "Marks & Spencer",
        "Navy",
        "trousers",
        "https://www.marksandspencer.in/regular-fit-italian-chinos/p/P60682265.html",
        (
            ("XS", 81, 86, 26, 28),
            ("S", 87, 94, 30, 32),
            ("M", 97, 102, 33, 35),
            ("L", 104, 109, 36, 38),
            ("XL", 112, 117, 39, 41),
            ("2XL", 119, 125, 42, 44),
            ("3XL", 126, 132, 45, 47),
            ("4XL", 132, 137, 48, 50),
            ("5XL", 142, 147, 51, 53),
        ),
    ),
    "IM33": (
        "Jockey",
        "black",
        "shirt",
        "https://www.jockey.in/products/super-combed-cotton-rich-full-sleeve-knit-shirt-black-im33",
        (
            ("S", 80, 85, 31, 33),
            ("M", 90, 95, 35, 37),
            ("L", 100, 105, 39, 41),
            ("XL", 110, 115, 43, 45),
            ("XXL", 120, 125, 47, 49),
        ),
    ),
    "IM26": (
        "Jockey",
        "black",
        "trousers",
        "https://www.jockey.in/products/super-combed-cotton-rich-elastane-stretch-woven-fabric-slim-fit-all-day-pants-black-im26",
        (
            ("S", 70, 75, 28, 30),
            ("M", 80, 85, 31, 33),
            ("L", 90, 95, 35, 37),
            ("XL", 100, 105, 39, 41),
            ("XXL", 110, 115, 43, 45),
        ),
    ),
    "T25/2965M": (
        "Marks & Spencer",
        "Blue mix",
        "shirt",
        "https://www.marksandspencer.in/cotton-rich-long-sleeve-oxford-shirt/p/P61219642.html?dwvar_P61219642_color=E4&swatchId=E4",
        (
            ("XS", 81, 86, 32, 34),
            ("S", 87, 94, 35, 37),
            ("M", 97, 102, 38, 40),
            ("L", 104, 109, 41, 43),
            ("XL", 112, 117, 44, 46),
            ("2XL", 119, 125, 47, 49),
            ("3XL", 126, 132, 50, 52),
            ("4XL", 132, 137, 52, 54),
            ("5XL", 142, 147, 56, 58),
        ),
    ),
}

# Counterexamples from the size selector. A single unmatched offered label
# is enough to require review. Absence of a sample does not establish a match.
SELECTOR_SAMPLES = {"T17/6457M": ("32-31L", "34-33L")}


def conflicts(style):
    table = CHARTS[style][-1]
    offered = SELECTOR_SAMPLES.get(style)
    labels = {row[0] for row in table}
    # Inclusive endpoints in hundredths of a centimetre. Overlap is a
    # necessary condition only. Per-point conflicts still matter.
    return {
        "selector_mismatch": None
        if offered is None
        else not labels.issuperset(offered),
        "disjoint_units": [
            label
            for label, a, b, c, d in table
            if max(a * 100, c * 254) > min(b * 100, d * 254)
        ],
    }


def columns(style):
    issues = conflicts(style)
    if issues["selector_mismatch"] or issues["disjoint_units"]:
        raise ValueError("chart_conflict")
    brand, colour, garment, url, table = CHARTS[style]
    result = []
    for unit, factor in (("cm", Decimal(1)), ("in", Decimal("2.54"))):
        rows = []
        for label, a, b, c, d in table:
            low, high = (a, b) if unit == "cm" else (c, d)
            rows.append(
                {
                    "brand": brand,
                    "style_id": style,
                    "colour": colour,
                    "garment_type": garment,
                    "size_label": label,
                    "size_system": "alpha",
                    "size_market": "IN",
                    "variant_id": label,
                    "source_ref": url,
                    "source_unit": unit,
                    "source_value": f"{low}-{high}",
                    "min_cm": low * factor,
                    "max_cm": high * factor,
                }
            )
        result.append(rows)
    return result


def public_rows():
    """Synthetic stock and landmarks for two public examples only."""
    result = []
    for offset, style, dim, site in [
        (1, "IM33", "chest", "underarm"),
        (10, "IM26", "waist", "waistline"),
    ]:
        for column in columns(style):
            for number, row in enumerate(column, offset):
                result.append(
                    dict(
                        row,
                        variant_id=str(UUID(int=number)),
                        revision=1,
                        quantity=1,
                        dimension=dim,
                        basis="body",
                        landmark=site,
                    )
                )
    return result


def manual_pair(style, cm):
    """Exact manual point in each column independently. Keep conflicting results."""
    garment = CHARTS[style][2]
    dimension = fittings.DIMENSIONS[garment]
    point = contracts.Manual(source="manual", dimension=dimension, amount=cm, unit="cm")

    def match(rows):
        options = fittings.candidates(rows, {dimension: point}).get(garment, [])
        if len(options) == 1 and options[0][1] == "chart_match":
            return options[0][0]["size_label"]
        return None

    return tuple(match(rows) for rows in columns(style))


def wear_summary(counts):
    """Same denominators for chart trials and separate historical baselines."""
    if set(counts) != {
        "no_advice",
        "missing",
        "different_item",
        "fits",
        "too_small",
        "too_large",
    } or any(type(n) is not int or n < 0 for n in counts.values()):
        raise ValueError("Invalid wear counts")
    planned = sum(counts.values())
    paired = counts["fits"] + counts["too_small"] + counts["too_large"]
    return {
        "planned": planned,
        **counts,
        "paired": paired,
        "fit_among_paired": counts["fits"] / paired if paired else None,
        "observed_fits_per_plan": counts["fits"] / planned if planned else None,
    }


def score_wear(plan, outcomes):
    """Offline comparison on a frozen tuple of first choices, one per trial.

    Preserve an empty slot for no result. Outcomes are (1-based slot, variant
    UUID, edition revision, verdict). Never infer a verdict from a sale.
    Only public examples and synthetic rehearsals are in scope.
    """
    if (
        type(plan) is not tuple
        or not plan
        or any(
            item is not None and not isinstance(item, contracts.LookItem)
            for item in plan
        )
        or type(outcomes) is not list
    ):
        raise ValueError("Invalid wear plan")
    observed = {}
    counts = dict.fromkeys(
        ("no_advice", "missing", "different_item", "fits", "too_small", "too_large"), 0
    )
    for row in outcomes:
        if type(row) is not tuple or len(row) != 4:
            raise ValueError("Invalid wear record")
        slot, variant, revision, verdict = row
        if (
            type(slot) is not int
            or not 1 <= slot <= len(plan)
            or slot in observed
            or not isinstance(variant, UUID)
            or type(revision) is not int
            or revision < 1
            or type(verdict) is not str
            or verdict not in ("fits", "too_small", "too_large")
        ):
            raise ValueError("Invalid wear record")
        observed[slot] = variant, revision, verdict

    for slot, item in enumerate(plan, 1):
        if (
            item is None
            or not item.available
            or item.fit_status != "chart_match"
            or item.reason != "within_body_range"
            or not item.size_label.strip()
            or item.recommended_size != item.size_label
        ):
            counts["no_advice"] += 1
        elif slot not in observed:
            counts["missing"] += 1
        else:
            variant, revision, verdict = observed[slot]
            same = (item.variant_id, item.revision) == (variant, revision)
            counts[verdict if same else "different_item"] += 1

    return wear_summary(counts)


def report():
    result = {}
    for style in CHARTS:
        issues = conflicts(style)
        if issues["selector_mismatch"] or issues["disjoint_units"]:
            result[style] = {"url": CHARTS[style][3], "status": "excluded", **issues}
            continue
        rows = columns(style)
        counts = Counter(
            chart_review.compare_columns(*rows, Decimal(mm) / 10, error_mm=Decimal(10))
            for mm in CENTRES
        )
        examples = (78, 82, 84) if style == "IM26" else (92, 95, 98, 132)
        result[style] = {
            "url": CHARTS[style][3],
            "status": "comparison_only",
            **issues,
            "trial_10mm": dict(counts),
            "manual_cm_then_in": {
                str(cm): manual_pair(style, Decimal(cm)) for cm in examples
            },
        }
    return result


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
