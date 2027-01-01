"""Offline vendor contract comparison. No transport, credentials or media input."""

import json
import sys
from dataclasses import dataclass
from decimal import Decimal
from io import BytesIO
from pathlib import Path

from fixtures import PALETTE, fixture
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from fashion_api.preview_shapes import GOOGLE, MAX, V16, request_shapes

# Snapshot in millionths of USD per output for these specific profiles only.
PRICES = {MAX: 75000, V16: 75000, GOOGLE: 60000}
PAIRS = ("teal-v1", "rust-v1")


def _png(image):
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def plans():
    """Separate geometric mannequin and flat garment. Only for input parity."""
    mannequin = fixture("teal-v1", "print")
    person = _png(mannequin)
    for garment in PAIRS:
        flat = Image.new("RGB", mannequin.size, "white")
        draw = ImageDraw.Draw(flat)
        draw.polygon(
            [
                (95, 58),
                (54, 76),
                (14, 145),
                (54, 161),
                (69, 135),
                (65, 255),
                (175, 255),
                (171, 135),
                (186, 161),
                (226, 145),
                (186, 76),
                (145, 58),
                (120, 79),
            ],
            fill=PALETTE[garment],
        )
        draw.rectangle((139, 111, 154, 126), fill="#FFDE99")
        product = _png(flat)
        yield person, product, request_shapes(person, product)


@dataclass(frozen=True)
class Observation:
    pair: str
    status: str
    ms: int
    charge_micro_usd: int | None
    identity: bool | None
    detail: bool | None


def summarize(expected, observations):
    """One final outcome per planned pair per model. Keep missing evidence explicit."""
    keys = set(expected)
    if not keys or len(keys) != len(expected):
        raise ValueError("Invalid planned pairs")
    seen = set()
    times = []
    accepted = failed = identity = detail = unreviewed = cost = 0
    billed = True
    for r in observations:
        if r.pair not in keys or r.pair in seen:
            raise ValueError("Unexpected or repeated pair")
        seen.add(r.pair)
        if type(r.ms) is not int or r.ms < 0:
            raise ValueError("Invalid elapsed time")
        times.append(r.ms)
        if r.charge_micro_usd is None:
            billed = False
        elif type(r.charge_micro_usd) is not int or r.charge_micro_usd < 0:
            raise ValueError("Invalid charge")
        else:
            cost += r.charge_micro_usd
        if r.status == "rendered":
            if any(
                x is not None and type(x) is not bool for x in (r.identity, r.detail)
            ):
                raise ValueError("Review requires boolean or missing")
            identity += r.identity is False
            detail += r.detail is False
            unreviewed += r.identity is None or r.detail is None
            accepted += r.identity is True and r.detail is True
        elif (
            r.status in ("timeout", "rejected", "error")
            and r.identity is r.detail is None
        ):
            failed += 1
        else:
            raise ValueError("Invalid outcome")
    missing = len(keys) - len(seen)
    reviewed = not missing and not unreviewed
    return {
        "missing": missing,
        "unreviewed": unreviewed,
        "failures": failed,
        "identity_failures": identity,
        "detail_failures": detail,
        "accepted_rate": accepted / len(keys) if reviewed else None,
        "p95_ms": sorted(times)[(95 * len(times) - 1) // 100] if not missing else None,
        "cost_per_accepted_usd": Decimal(cost) / (1000000 * accepted)
        if billed and reviewed and accepted
        else None,
    }


def report():
    counts = dict.fromkeys(PRICES, 0)
    for _, _, bodies in plans():
        for model in bodies:
            counts[model] += 1
    return {
        "scope": "offline simulated requests only",
        "planned_requests": sum(counts.values()),
        "paid_calls": 0,
        "winner": None,
        "catalogue_control": "original only, no render",
        "projected_usd": {
            k: format(Decimal(v * counts[k]) / 1000000, ".3f")
            for k, v in PRICES.items()
        },
        "measured": {model: summarize(PAIRS, []) for model in PRICES},
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
