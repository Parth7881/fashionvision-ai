"""Deterministic selection over fit-qualified stock and a separate offline comparison."""

import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
from heapq import nsmallest
from uuid import UUID

from . import fittings
from .camera import CameraAnalysis, intervals
from .contracts import Analysis

VERSION = "outfit-lexicographic-v2"
Edition = tuple[UUID, int]
Pair = tuple[Edition, Edition]  # shirt, trousers regardless of request direction


@dataclass(frozen=True)
class Signals:
    """Trusted, store-scoped inputs. No shopper identity or inferred colours."""

    store: UUID
    preferred: frozenset[Edition] = frozenset()
    approved: frozenset[Pair] = frozenset()
    excluded: frozenset[Pair] = frozenset()
    colours: frozenset[str] = frozenset()
    colour_opt_in: bool = False

    def __post_init__(self):
        if not isinstance(self.store, UUID) or type(self.colour_opt_in) is not bool:
            raise ValueError("Invalid preference scope")
        for group in (self.preferred, self.approved, self.excluded, self.colours):
            if not isinstance(group, frozenset):
                raise TypeError("Use immutable signals")
        if self.approved & self.excluded:
            raise ValueError("Conflicting pairing decisions")
        for pair in self.approved | self.excluded:
            if type(pair) is not tuple or len(pair) != 2:
                raise ValueError("Invalid pair")
        for key in self.preferred.union(*(self.approved | self.excluded)):
            if (
                type(key) is not tuple
                or len(key) != 2
                or not isinstance(key[0], UUID)
                or type(key[1]) is not int
                or key[1] < 1
            ):
                raise ValueError("Invalid edition")
        if any(type(c) is not str or not c.strip() for c in self.colours):
            raise ValueError("Invalid colour")


@dataclass(frozen=True)
class Piece:
    edition: Edition
    role: str
    basis: str
    reason: str
    recommended_size: str | None


@dataclass(frozen=True)
class Result:
    pieces: tuple[Piece, ...]
    # Requested fit first, companion fit next, preference, pair, colour.
    score: tuple[int, ...] = ()

    @property
    def ids(self):
        return tuple(p.edition for p in self.pieces)


@dataclass(frozen=True)
class Comparison:
    snapshot: str
    policy: str
    version: str
    fit_version: str
    baseline: tuple[Result, ...]
    challenger: tuple[Result, ...]
    counts: tuple[tuple[str, int], ...]


def _digest(value):
    return sha256(
        json.dumps(value, default=str, separators=(",", ":")).encode()
    ).hexdigest()


def _piece(i):
    return Piece(
        (i.variant_id, i.revision), i.role, i.fit_status, i.reason, i.recommended_size
    )


def _key(option):
    row = option[0]
    return row["variant_id"], row["revision"]


def _fit(option):
    return int(option[1] != "fit_unconfirmed")


def _order(result):
    return tuple(-n for n in result.score), result.ids


def select(options, requested, signals, counts):
    full = requested == "full_set"
    primary = "shirt" if full else requested
    companion = fittings.COMPANION.get(primary)
    reverse = primary == "trousers"
    colours = signals.colours if signals.colour_opt_in else frozenset()
    positive, blocked = defaultdict(set), defaultdict(set)
    for pairs, index in ((signals.approved, positive), (signals.excluded, blocked)):
        for shirt, trousers in pairs:
            key, other = (trousers, shirt) if reverse else (shirt, trousers)
            index[key].add(other)

    def features(opt):
        return (
            _fit(opt),
            int(_key(opt) in signals.preferred),
            int(opt[0]["colour"] in colours),
        )

    def other_order(opt):
        return tuple(-n for n in features(opt)), _key(opt)

    pool = sorted(options.get(companion, ()), key=other_order)
    by_id = {_key(o): o for o in pool}

    def choose(first):
        key = _key(first)
        denied = blocked.get(key, ())
        counts["blocked_pairs"] += sum(k in by_id for k in denied)
        # Only an approved edge can outrank the best non-excluded default.
        # Avoid materialising the cross product of two inventories.
        default = next((o for o in pool if _key(o) not in denied), None)
        if not default and full:
            counts["missing_set_partner"] += 1
            return None
        flags = positive.get(key, ())
        fit, preference, colour = features(first)

        def score(second):
            if second is None:
                return fit, 0, preference, 0, colour
            support, explicit, tint = features(second)
            return (
                fit,
                support,
                preference + explicit,
                int(_key(second) in flags),
                colour + tint,
            )

        best = default
        if default:
            for edge in flags:
                opt = by_id.get(edge)
                if opt and (
                    score(opt) > score(best)
                    or (score(opt) == score(best) and edge < _key(best))
                ):
                    best = opt
        pieces = [_piece(fittings.item(first, "set" if full else "requested"))]
        if best:
            pieces.append(_piece(fittings.item(best, "set" if full else "suggested")))
        return Result(tuple(pieces), score(best))

    all_results = (choose(x) for x in options.get(primary, ()))
    top = nsmallest(10, (r for r in all_results if r is not None), key=_order)
    # Among exact ties only, prefer a less repeated partner. Revisit at most
    # ten rows, preserving the primary order, fit, approvals and opt-ins.
    uses = Counter()
    for index, result in enumerate(top):
        if len(result.pieces) < 2:
            continue
        first_id, partner = result.ids
        if uses[partner]:
            flags = positive.get(first_id, ())
            denied = blocked.get(first_id, ())
            wanted = features(by_id[partner])
            partner = min(
                (
                    key
                    for key, candidate in by_id.items()
                    if key not in denied
                    and int(key in flags) == result.score[3]
                    and features(candidate) == wanted
                ),
                key=lambda key: (uses[key], key),
            )
            alternate = fittings.item(by_id[partner], result.pieces[1].role)
            top[index] = Result((result.pieces[0], _piece(alternate)), result.score)
        uses[partner] += 1
    return tuple(top)


def compare(rows, fitting, data, signals, *, camera_station=None):
    """Replay one trusted catalogue_rows snapshot. Never accept raw rows from an API."""
    if signals.store != fitting["store_id"] or fitting["revision"] != data.revision:
        raise ValueError("Scope mismatch")
    if not isinstance(data, (Analysis, CameraAnalysis)):
        raise TypeError("Expected validated analysis")
    requested = fitting["requested_type"]
    ordered = sorted(rows, key=lambda r: r["variant_id"])
    if len({r["variant_id"] for r in ordered}) != len(ordered):
        raise ValueError("Multiple editions for a variant")
    if len({r["stock_revision"] for r in ordered}) > 1:
        raise ValueError("Mixed stock snapshots")
    for row in ordered:
        if (
            any(row[k] != fitting[k] for k in ("store_id", "collection", "category"))
            or row["published_at"] is None
            or row["retired_at"] is not None
            or (
                row["quantity"] is not None
                and (type(row["quantity"]) is not int or row["quantity"] < 0)
            )
            or (row["review_id"] is None and row["min_cm"] is not None)
        ):
            raise ValueError("Ineligible catalogue snapshot")
    camera = isinstance(data, CameraAnalysis)
    bounds = intervals(data, camera_station) if camera else None
    stocked, choices = fittings.stock_and_fit(ordered, data, bounds)
    baseline = tuple(
        Result(tuple(_piece(p) for p in look.items))
        for look in fittings.assemble(choices, requested)
    )
    decisions = sorted(
        (_key(opt), opt[1], opt[2]) for group in choices.values() for opt in group
    )
    counts = Counter(
        editions=len(ordered),
        out_of_stock=len(ordered) - len(stocked),
        stocked_units=sum(r["quantity"] for r in stocked.values()),
        stocked_variants=len(stocked),
        resolved_groups=len(decisions),
        unconfirmed=sum(status == "fit_unconfirmed" for _, status, _ in decisions),
        blocked_pairs=0,
        missing_set_partner=0,
    )
    fit_version = "camera-chart-v1" if camera else fittings.VERSION
    fields = (
        "variant_id",
        "revision",
        "garment_type",
        "style_id",
        "brand",
        "colour",
        "size_label",
        "size_system",
        "size_market",
        "quantity",
        "review_id",
        "stock_revision",
    )
    snapshot = _digest(
        (
            signals.store,
            fitting["collection"],
            fitting["category"],
            requested,
            fit_version,
            [[r[k] for k in fields] for r in ordered],
            decisions,
        )
    )
    policy = _digest(
        (
            VERSION,
            signals.store,
            sorted(signals.preferred),
            sorted(signals.approved),
            sorted(signals.excluded),
            sorted(signals.colours) if signals.colour_opt_in else [],
        )
    )
    challenger = select(choices, requested, signals, counts)
    return Comparison(
        snapshot,
        policy,
        VERSION,
        fit_version,
        baseline,
        challenger,
        tuple(sorted(counts.items())),
    )
