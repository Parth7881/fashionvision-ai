"""Run the Part 4 local comparison on synthetic inventory. No network or customer data."""

import json
import sys
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from math import ceil
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parent / ".deps"))
from fashion_api.contracts import Analysis
from fashion_api.outfit_ranking import VERSION, Signals, compare

SHOP = UUID(int=888)
MANUAL = Analysis.model_validate(
    {
        "revision": 1,
        "observations": [
            {"dimension": "chest", "source": "manual", "unit": "cm", "amount": 98},
            {"dimension": "waist", "source": "manual", "unit": "cm", "amount": 81},
        ],
    }
)


def ref(number):
    return UUID(int=number), 1


def fitting(kind):
    return {
        "store_id": SHOP,
        "revision": 1,
        "requested_type": kind,
        "collection": "men",
        "category": "formal",
    }


def garment(number, kind="shirt", **changes):
    shirt = kind == "shirt"
    lo, hi = (96, 101) if shirt else (80, 83)
    return {
        "store_id": SHOP,
        "variant_id": ref(number)[0],
        "revision": 1,
        "published_at": "synthetic",
        "retired_at": None,
        "stock_revision": 1,
        "quantity": 1,
        "collection": "men",
        "category": "formal",
        "garment_type": kind,
        "style_id": str(number),
        "brand": "Fixture",
        "colour": "navy",
        "display_code": None,
        "size_label": "M" if shirt else "32",
        "size_system": "alpha" if shirt else "waist-us",
        "size_market": "IN",
        "review_id": UUID(int=10000 + number),
        "min_cm": Decimal(lo),
        "max_cm": Decimal(hi),
        "source_unit": "cm",
        "source_value": f"{lo}-{hi}",
        "source_ref": "synthetic",
    } | changes


def signals(*, preferred=(), approved=(), excluded=(), colours=(), consent=False):
    def pairs(entries):
        return frozenset((ref(a), ref(b)) for a, b in entries)

    return Signals(
        SHOP,
        frozenset(map(ref, preferred)),
        pairs(approved),
        pairs(excluded),
        frozenset(colours),
        consent,
    )


@dataclass(frozen=True)
class Scenario:
    name: str
    kind: str
    policy: Signals
    target: tuple[int, ...] | None
    sold: tuple[int, ...] = ()


# Fixed expectations are for rule diagnostics, never customer relevance labels.
CASES = (
    Scenario("neutral", "shirt", signals(), (1, 3)),
    Scenario("curated", "shirt", signals(approved=[(2, 4)]), (2, 4)),
    Scenario("reverse", "trousers", signals(approved=[(2, 3)]), (3, 2)),
    Scenario("set", "full_set", signals(approved=[(1, 4)]), (1, 4)),
    Scenario("explicit", "shirt", signals(preferred=[2]), (2, 3)),
    Scenario("colour-on", "shirt", signals(colours=["teal"], consent=True), (2, 3)),
    Scenario("colour-off", "shirt", signals(colours=["teal"]), (1, 3)),
    Scenario("sold-favourite", "shirt", signals(preferred=[2]), (1, 3), (2,)),
    Scenario("requested-only", "shirt", signals(), (1,), (3, 4)),
    Scenario("no-set", "full_set", signals(), None, (3, 4)),
    Scenario("no-stock", "shirt", signals(), None, (1, 2, 3, 4)),
    Scenario(
        "no-compatible-pair",
        "shirt",
        signals(excluded=[(1, 3), (1, 4), (2, 3), (2, 4)]),
        (1,),
    ),
)


def evaluate():
    summary = {name: Counter() for name in ("baseline", "challenger")}
    details = []
    for case in CASES:
        rows = [
            garment(1),
            garment(2, colour="teal"),
            garment(3, "trousers"),
            garment(4, "trousers", colour="sand"),
        ]
        for row in rows:
            if row["variant_id"].int in case.sold:
                row["quantity"] = None
        replay = compare(rows, fitting(case.kind), MANUAL, case.policy)
        detail = {
            "case": case.name,
            "request": case.kind,
            "target": case.target,
            "snapshot": replay.snapshot,
            "policy": replay.policy,
        }
        for name, totals in summary.items():
            looks = getattr(replay, name)
            order = [tuple(k[0].int for k in look.ids) for look in looks]
            detail[name] = order
            totals["looks"] += len(looks)
            totals["distinct_companions_per_case_sum"] += len(
                {x[1] for x in order if len(x) == 2}
            )
            totals["no_result"] += int(not order)
            totals["sold_pieces"] += sum(i in case.sold for x in order for i in x)
            totals["denied_pairings"] += sum(
                tuple(ref(i) for i in (pair[::-1] if case.kind == "trousers" else pair))
                in case.policy.excluded
                for pair in order
                if len(pair) == 2
            )
            totals["unsupported_sizes"] += sum(
                p.recommended_size is not None
                and (
                    p.basis != "chart_match"
                    or p.recommended_size
                    != ("M" if p.edition[0].int in (1, 2) else "32")
                )
                for look in looks
                for p in look.pieces
            )
            if case.target is None:
                totals["expected_empty"] += 1
                totals["correct_empty"] += int(not order)
            else:
                totals["nonempty_targets"] += 1
                totals["rule_top1"] += int(case.target in order[:1])
                totals["rule_hit3"] += int(case.target in order[:3])
        details.append(detail)
    return {
        "scope": "synthetic rule diagnostics only",
        "version": VERSION,
        "totals": summary,
        "cases": details,
    }


def benchmark():
    rows = [garment(n, "shirt" if n <= 500 else "trousers") for n in range(1, 1001)]
    policy = signals(approved=[(n, n + 500) for n in range(1, 501)])
    elapsed = []
    for i in range(31):
        start = perf_counter_ns()
        result = compare(rows, fitting("shirt"), MANUAL, policy)
        if i:
            elapsed.append((perf_counter_ns() - start) / 1e6)
    assert len(result.challenger) == 10
    return {
        "editions": len(rows),
        "samples": len(elapsed),
        "median_ms": round(median(elapsed), 2),
        "p95_ms": round(sorted(elapsed)[ceil(0.95 * len(elapsed)) - 1], 2),
    }


if __name__ == "__main__":
    report = evaluate()
    if "--timing" in sys.argv:
        report["offline_comparison"] = benchmark()
    print(json.dumps(report, indent=2, sort_keys=True))
