"""In-memory review of ONE scheduled engineering slot. No HTTP, writes or store decisions.

Local operator supplies the already-reviewed chart snapshot, if any. A hypothetical
margin is for sensitivity only. No reference, garment label or verdict enters freeze.
"""

import json
import sys
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from getpass import getpass
from math import isfinite
from pathlib import Path
from uuid import UUID

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent / ".deps"))

from fashion_api import contracts, fittings
from replay_public import score_wear


@dataclass(frozen=True)
class Prediction:
    mode: str
    pair: tuple[float, float] | None = field(repr=False)
    # Pydantic snapshots are mutable. Keep the complete immutable serialization.
    _choice: str | None = field(repr=False)
    _trousers: str | None = field(default=None, repr=False)
    scale_mm: int | None = None

    @property
    def blind(self):
        return self.mode == "auto" and self.scale_mm is not None

    @property
    def trousers(self):
        return (
            contracts.LookItem.model_validate_json(self._trousers)
            if self._trousers and not self.blind
            else None
        )

    @property
    def choice(self):
        return (
            contracts.LookItem.model_validate_json(self._choice)
            if self._choice and not self.blind
            else None
        )

    @property
    def variant(self):
        item = self.choice
        return (item.variant_id, item.revision) if item else None


def _check(valid):
    if not valid:
        raise ValueError("Invalid trial input")


def _pair(values):
    _check(
        type(values) is tuple
        and len(values) == 2
        and all(
            type(x) in (float, int) and 0 < x < 3000 and isfinite(x) for x in values
        )
    )
    return values


def _column(rows, garment, amount):
    """Require a complete single-source, same-market snapshot. Never take a nearest size."""
    if not rows:
        return None
    dimension = fittings.DIMENSIONS[garment]
    landmark = {"shirt": "underarm", "trousers": "waistline"}[garment]
    labels = set()
    identities = set()
    checked = []
    for source in rows:
        r = dict(source)
        _check(
            (r["garment_type"], r["dimension"], r["basis"], r["landmark"])
            == (garment, dimension, "body", landmark)
        )
        keys = (
            "brand",
            "style_id",
            "colour",
            "source_ref",
            "size_market",
            "size_system",
            "source_unit",
        )
        identity = tuple(r[k] for k in keys)
        _check(
            all(
                isinstance(s, str) and s.strip() == s and s and s.isprintable()
                for s in (*identity, r["size_label"], r["source_value"])
            )
        )
        identities.add(identity)
        _check(len(identities) == 1 and r["size_label"] not in labels)
        labels.add(r["size_label"])
        r["variant_id"] = UUID(r["variant_id"])
        _check(
            type(r["revision"]) is int
            and r["revision"] > 0
            and type(r["quantity"]) is int
            and r["quantity"] >= 0
        )
        for key in ("min_cm", "max_cm"):
            r[key] = Decimal(str(r[key]))
            _check(r[key].is_finite())
        _check(fittings.body_range(r) is not None)
        checked.append(dict(r, display_code=None))
    # Compare the entire chart BEFORE checking availability. Sold-out neighbours
    # cannot make an ambiguous chart look unambiguous.
    result = fittings.trial_candidates(
        checked,
        dimension,
        Decimal(str(amount)) / 10,
        "cm",
        error_mm=fittings.TRIAL_MARGIN_MM,
    ).get(garment, [])
    if (
        len(result) != 1
        or result[0][1] != "chart_match"
        or not result[0][0]["quantity"]
    ):
        return None
    return fittings.item(result[0], "requested").model_dump_json()


def _garment(rows, garment, amount):
    if not rows:
        return None
    columns = {}
    for row in rows:
        unit = row["source_unit"]
        _check(unit in ("cm", "in"))
        columns.setdefault(unit, []).append(row)
    choices = [_column(column, garment, amount) for column in columns.values()]
    if len(columns) == 2:
        # A neighbouring label must not disappear when switching units.
        def inventory(unit):
            return {
                UUID(r["variant_id"]): tuple(
                    r[k]
                    for k in (
                        "brand",
                        "style_id",
                        "colour",
                        "size_label",
                        "revision",
                        "quantity",
                        "size_market",
                        "size_system",
                        "source_ref",
                    )
                )
                for r in columns[unit]
            }

        _check(inventory("cm") == inventory("in"))
        if choices[0] != choices[1]:
            return None
    return choices[0]


def freeze(prediction, rows=(), *, scale_mm=None):
    if scale_mm is not None:
        _check(type(scale_mm) is int and 1 <= scale_mm <= 10)
        _check(prediction is not None)
    if prediction is None:
        return Prediction("refused", None, None)
    _check(type(prediction) is dict and set(prediction) == {"mode", "chest", "waist"})
    mode = prediction["mode"]
    _check(mode in ("auto", "marked"))
    pair = _pair((prediction["chest"], prediction["waist"]))
    if scale_mm is not None:
        _check(all(Decimal(str(x)) * 10 == int(Decimal(str(x)) * 10) for x in pair))
    if not rows or (mode == "auto" and scale_mm is None):
        return Prediction(mode, pair, None, scale_mm=scale_mm)
    # One reviewed snapshot per type. Never reuse an item ID across garments.
    groups = {"shirt": [], "trousers": []}
    ids = {}
    for row in rows:
        _check(type(row) is dict and row.get("garment_type") in groups)
        variant = UUID(row["variant_id"])
        garment = row["garment_type"]
        units = ids.setdefault(variant, {})
        unit = row["source_unit"]
        _check(unit not in units and all(g == garment for g in units.values()))
        units[unit] = garment
        groups[row["garment_type"]].append(row)

    def locked(kind, value):
        choice = _garment(groups[kind], kind, value)
        if scale_mm is not None and choice is not None:
            # Centre and endpoint windows of ±10 mm cover the full interval.
            # Half a display step protects the last decimal on re-entry.
            extra = Decimal(scale_mm) + Decimal("0.05")
            for delta in (-extra, extra):
                shifted = Decimal(str(value)) + delta
                if _garment(groups[kind], kind, shifted) != choice:
                    return None
        return choice

    return Prediction(
        mode, pair, locked("shirt", pair[0]), locked("trousers", pair[1]), scale_mm
    )


def score(frozen, reference, bound, wear=None, trouser_wear=None):
    """Signed differences in mm. No invented allowance when reference error is unknown."""
    _check(isinstance(frozen, Prediction))
    if reference is not None:
        _pair(reference)
    if bound is not None:
        _check(
            reference is not None
            and type(bound) in (int, float)
            and 0 <= bound < 3000
            and isfinite(bound)
        )
    errors = None
    within = None
    sites = {"chest": None, "waist": None}
    if frozen.pair and reference:
        deltas = [
            Decimal(str(a)) - Decimal(str(b)) for a, b in zip(frozen.pair, reference)
        ]
        errors = list(map(float, deltas))
        if (frozen.mode == "marked" or frozen.blind) and bound is not None:
            # Keep the observed difference separate from the conservative
            # sensitivity check. Reserve half the station display step.
            reserve = Decimal(str(bound))
            if frozen.scale_mm is not None:
                reserve += Decimal(frozen.scale_mm) + Decimal("0.05")
            for site, delta in zip(sites, deltas, strict=True):
                sites[site] = abs(delta) + reserve <= fittings.TRIAL_MARGIN_MM
            within = all(sites.values())
    outcomes = [] if wear is None else [(1, *wear)]
    pants = [] if trouser_wear is None else [(1, *trouser_wear)]
    blind = None
    if frozen.blind:
        # Never print a speculative size or mix this comparison with advice.
        def compare(raw, actual):
            hypothesis = contracts.LookItem.model_validate_json(raw) if raw else None
            return score_wear((hypothesis,), actual)

        blind = {
            "within_budget": within,
            "within_by_site": sites,
            "shirt": compare(frozen._choice, outcomes),
            "trousers": compare(frozen._trousers, pants),
        }
        within = None
        sites = dict.fromkeys(sites)
    return {
        "mode": frozen.mode,
        "blind_check": blind,
        "errors_mm": errors,
        "within_budget": within,
        "within_by_site": sites,
        "wear": score_wear((frozen.choice,), outcomes),
        "trouser_wear": score_wear((frozen.trousers,), pants),
    }


def run(rows, read=getpass, show=print):
    raw = read(
        "Station result: station-marked or station-auto, chest, waist, scale bound (mm). "
        "Legacy fixture: marked or auto, chest, waist. Blank if refused: "
    ).split()
    if raw:
        raw[0] = raw[0].lower()
    station = bool(raw and raw[0] in ("station-auto", "station-marked"))
    _check(len(raw) == 4 if station else len(raw) in (0, 3))
    locked = freeze(
        {
            "mode": raw[0].removeprefix("station-"),
            "chest": float(raw[1]),
            "waist": float(raw[2]),
        }
        if raw
        else None,
        rows,
        scale_mm=int(raw[3]) if station else None,
    )
    items = {"shirt": locked.choice, "trousers": locked.trousers}
    descriptions = []
    for name, item in items.items():
        details = (
            f"{item.size_label} / {item.variant_id} / revision {item.revision}"
            if item
            else "no size"
        )
        descriptions.append(f"{name} {details}")
    if locked.blind:
        show("Locked · automatic sites · comparison only · choices hidden")
    else:
        show("Locked · offline hypothesis only · " + " · ".join(descriptions))
    values = read(
        "Independent chest and waist mm at matching levels (blank if missing): "
    ).split()
    bound = (
        read("Reference error bound in mm (blank if unknown): ").strip()
        if values
        else ""
    )

    def outcome(name):
        if items[name] is None and not (locked.blind and rows):
            return None
        wear = read(
            f"Tried {name} UUID, revision and fits/too_small/too_large (blank if unknown): "
        ).split()
        _check(len(wear) in (0, 3))
        return (UUID(wear[0]), int(wear[1]), wear[2]) if wear else None

    return score(
        locked,
        tuple(map(float, values)) if values else None,
        float(bound) if bound else None,
        outcome("shirt"),
        outcome("trousers"),
    )


if __name__ == "__main__":
    import warnings
    from getpass import GetPassWarning

    warnings.simplefilter("error", GetPassWarning)
    try:
        _check(sys.stdin.isatty() and sys.stdout.isatty() and len(sys.argv) <= 2)
        rows = []
        if len(sys.argv) == 2:
            rows = json.loads(
                Path(sys.argv[1]).read_text(encoding="utf-8"), parse_float=Decimal
            )
            _check(type(rows) is list and rows)
        print(json.dumps(run(rows)))
    except (
        ValueError,
        KeyError,
        AttributeError,
        TypeError,
        InvalidOperation,
        OverflowError,
        GetPassWarning,
        OSError,
        KeyboardInterrupt,
        EOFError,
    ):
        sys.exit("No score. Check local console, units and chart snapshot.")
