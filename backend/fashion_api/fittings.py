"""First fitting API. Conservative, replaceable chart matcher for integration."""

import re
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

from psycopg.types.json import Jsonb

from . import outfit_ranking, pairings, station
from .access import Failure, digest
from .camera import CameraAnalysis, intervals
from .contracts import Analysis, Fitting, Label, Look, LookItem, Ranked, Shortlist

VERSION = "manual-chart-v5"
COMPANION = {"shirt": "trousers", "trousers": "shirt"}
CM_PER_UNIT = {"cm": Decimal(1), "in": Decimal("2.54")}
DIMENSIONS = {"shirt": "chest", "trousers": "waist"}
TRIAL_MARGIN_MM = Decimal(10)
_NUMBER = r"[0-9]{1,6}(?:\.[0-9]{1,6})?"
_SOURCE_RANGE = re.compile(rf"({_NUMBER})(?:[ ]*[-–][ ]*({_NUMBER}))?")
_DB_STEP = Decimal("0.001")


def start(c, key, selection):
    fingerprint = digest(selection.model_dump_json())
    prior = c.execute(
        """SELECT r.fitting_id,r.request_digest,f.revision
        FROM fv.fitting_request r LEFT JOIN fv.fitting f ON (f.store_id,f.id)=(r.store_id,r.fitting_id)
        WHERE request_key=%s""",
        (key,),
    ).fetchone()
    if prior:
        if prior["request_digest"] != fingerprint:
            raise Failure(409, "request_key_reused")
        if prior["revision"] != 1:
            raise Failure(409, "fitting_no_longer_current")
        return Fitting(fitting_id=prior["fitting_id"], revision=1)
    row = c.execute(
        """INSERT INTO fv.fitting(collection,category,requested_type)
       VALUES (%s,%s,%s) RETURNING id,revision""",
        (selection.collection, selection.category, selection.requested_type),
    ).fetchone()
    c.execute(
        """INSERT INTO fv.fitting_request(request_key,fitting_id,request_digest)
               VALUES (%s,%s,%s)""",
        (key, row["id"], fingerprint),
    )
    return Fitting(fitting_id=row["id"], revision=row["revision"])


def current(c, fid, revision=None):
    row = c.execute("SELECT * FROM fv.fitting WHERE id=%s", (fid,)).fetchone()
    if not row:
        raise Failure(404, "fitting_unavailable")
    if revision is not None and revision != row["revision"]:
        raise Failure(409, "stale_revision")
    return row


def revise(c, fid, body):
    return c.execute(
        "SELECT fv.revise_fitting(%s,%s,%s,%s,%s) AS revision",
        (fid, body.revision, body.collection, body.category, body.requested_type),
    ).fetchone()["revision"]


def finish(c, fid, revision):
    row = c.execute("SELECT revision FROM fv.fitting WHERE id=%s", (fid,)).fetchone()
    if row and row["revision"] != revision:
        raise Failure(409, "stale_revision")
    if (
        not row
        and not c.execute(
            "SELECT 1 FROM fv.fitting_request WHERE fitting_id=%s", (fid,)
        ).fetchone()
    ):
        raise Failure(404, "fitting_unavailable")
    c.execute("SELECT fv.finish_fitting(%s,%s)", (fid, revision))


def body_range(row):
    """Verify normalized bounds but compare against the exact supplier values."""
    factor = CM_PER_UNIT.get(row["source_unit"])
    if factor is None or not row["source_ref"].strip():
        return None
    match = _SOURCE_RANGE.fullmatch(row["source_value"].strip())
    if not match:
        return None
    first, last = match.groups()
    low, high = Decimal(first) * factor, Decimal(last or first) * factor
    if not 0 < low <= high:
        return None
    # PostgreSQL numeric(9,3) rounds positive ties away from zero.
    if (
        low.quantize(_DB_STEP, rounding=ROUND_HALF_UP) != row["min_cm"]
        or high.quantize(_DB_STEP, rounding=ROUND_HALF_UP) != row["max_cm"]
    ):
        return None
    return low, high


def measure_fit(row, inputs):
    dimension = DIMENSIONS.get(row["garment_type"])
    entered = inputs.get(dimension)
    if not entered:
        return "fit_unconfirmed", "measurement_missing"
    if isinstance(entered, Label):
        if (row["size_label"], row["size_system"]) != (
            entered.size_label,
            entered.size_system,
        ):
            return None
        return "label_match", "requested_label"
    value = entered.amount * CM_PER_UNIT[entered.unit]
    return _range_fit(row, value, value)


def _range_fit(row, low_cm, high_cm):
    if row["min_cm"] is None:
        return "fit_unconfirmed", "body_range_missing"
    bounds = body_range(row)
    if bounds is None:
        return "fit_unconfirmed", "body_range_unverified"
    if high_cm < bounds[0] or low_cm > bounds[1]:
        return None
    if low_cm < bounds[0] or high_cm > bounds[1]:
        return "fit_unconfirmed", "measurement_uncertain"
    return "chart_match", "within_body_range"


def size_group(row):
    return row["brand"], row["style_id"], row["colour"], row["garment_type"]


def candidates(rows, inputs):
    return _group_candidates(rows, lambda row: measure_fit(row, inputs))


def trial_candidates(rows, dimension, amount, unit, *, error_mm):
    """Offline sensitivity check on complete, single-market chart groups.

    error_mm is an assumed total bound for a scenario. This cannot establish
    that bound or feed a live recommendation. Always test the full margin.
    """
    if (
        dimension not in DIMENSIONS.values()
        or unit not in CM_PER_UNIT
        or not isinstance(amount, Decimal)
        or not amount.is_finite()
        or not 0 < amount <= 1000000
        or amount.as_tuple().exponent < -6
    ):
        raise ValueError("Invalid trial measurement")
    eligible = (row for row in rows if DIMENSIONS.get(row["garment_type"]) == dimension)
    if (
        not isinstance(error_mm, Decimal)
        or not error_mm.is_finite()
        or not 0 < error_mm <= TRIAL_MARGIN_MM
    ):
        return _group_candidates(
            eligible, lambda _: ("fit_unconfirmed", "uncertainty_unverified")
        )
    centre = amount * CM_PER_UNIT[unit]
    margin = TRIAL_MARGIN_MM / 10
    return _group_candidates(
        eligible, lambda row: _range_fit(row, centre - margin, centre + margin)
    )


def _group_candidates(rows, match):
    groups = {}
    charts = {}
    for row in rows:
        # A different market/system cannot disqualify a neighbouring size,
        # even if the point lies outside that neighbour's published range.
        key = size_group(row)
        charts.setdefault(key, set()).add(
            (row.get("size_market"), row.get("size_system"))
        )
        fit = match(row)
        if fit:
            groups.setdefault(key, []).append((row, *fit))
    choices = {}
    for key, group in groups.items():
        supported = [g for g in group if g[1] != "fit_unconfirmed"]
        row, status, reason = (supported or group)[0]
        # A missing chart cannot eliminate a neighbouring stocked size.
        # Known mismatches and nonmatching explicit labels were excluded above.
        if supported and len(group) > 1:
            status, reason = "fit_unconfirmed", "ambiguous_range"
        elif status == "chart_match" and len(charts[key]) != 1:
            status, reason = "fit_unconfirmed", "incompatible_size_charts"
        choices.setdefault(row["garment_type"], []).append((row, status, reason))
    for options in choices.values():
        options.sort(
            key=lambda opt: (opt[1] == "fit_unconfirmed", opt[0]["variant_id"])
        )
    return choices


def item(option, role):
    row, status, reason = option
    return LookItem(
        **{
            k: row[k]
            for k in (
                "variant_id",
                "revision",
                "garment_type",
                "brand",
                "colour",
                "size_label",
                "size_system",
                "display_code",
            )
        },
        role=role,
        fit_status=status,
        reason=reason,
        recommended_size=None if status == "fit_unconfirmed" else row["size_label"],
        caption="This is suggested for you" if role == "suggested" else None,
        available=True,
    )


def assemble(choices, requested, excluded=frozenset()):
    full = requested == "full_set"
    primary = "shirt" if full else requested
    others = choices.get(COMPANION.get(primary), [])
    if full and not others:
        return []
    looks = []
    for index, option in enumerate(choices.get(primary, [])):
        if len(looks) == 10:
            break
        items = [item(option, "set" if full else "requested")]
        if others:
            for offset in range(len(others)):
                other = others[(index + offset) % len(others)]
                pair = tuple(
                    (o[0]["variant_id"], o[0]["revision"]) for o in (option, other)
                )
                if (pair[::-1] if primary == "trousers" else pair) not in excluded:
                    items.append(item(other, "set" if full else "suggested"))
                    break
            else:
                if full:
                    continue
        looks.append(Look(rank=len(looks) + 1, look_id=uuid4(), items=items))
    return looks


def ranked_looks(options, request, signals):
    selected = outfit_ranking.select(options, request, signals, Counter())
    by_id = {
        (opt[0]["variant_id"], opt[0]["revision"]): opt
        for group in options.values()
        for opt in group
    }
    return [
        Look(
            rank=index,
            look_id=uuid4(),
            items=[item(by_id[p.edition], p.role) for p in result.pieces],
        )
        for index, result in enumerate(selected, 1)
    ]


def record_inputs(c, fid, data):
    for obs in data.observations:
        label = isinstance(obs, Label)
        c.execute(
            """INSERT INTO fv.observation(fitting_id,revision,dimension,source,
            size_label,size_system,amount,unit) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                fid,
                data.revision,
                obs.dimension,
                obs.source,
                obs.size_label if label else None,
                obs.size_system if label else None,
                None if label else obs.amount,
                None if label else obs.unit,
            ),
        )


def camera_candidates(rows, bounds):
    def match(row):
        dimension = DIMENSIONS.get(row["garment_type"])
        if not dimension:
            return None
        return _range_fit(row, *bounds[dimension])

    groups = _group_candidates(rows, match)
    return {
        kind: [x for x in options if x[1] == "chart_match" and x[0]["quantity"]]
        for kind, options in groups.items()
    }


def catalogue_rows(c, fitting):
    """The device's published editions, stock and reviewed charts in one read."""
    # A newly loaded catalogue can have stale planner statistics. Evaluate the
    # store-scoped chart view once, even when the planner chooses a nested loop.
    return c.execute(
        """WITH charts AS MATERIALIZED (
            SELECT store_id,variant_id,revision,review_id,min_cm,max_cm,source_unit,
                   source_value,source_ref FROM fv.reviewed_body_chart
        )
        SELECT e.*,v.review_id,v.min_cm,v.max_cm,v.source_unit,v.source_value,v.source_ref,
                  a.quantity,s.stock_revision FROM fv.edition e
        JOIN fv.store s ON e.store_id=s.id
        LEFT JOIN fv.available a USING(store_id,variant_id,revision)
        LEFT JOIN charts v USING(store_id,variant_id,revision)
        WHERE e.collection=%s AND e.category=%s ORDER BY e.variant_id""",
        (fitting["collection"], fitting["category"]),
    ).fetchall()


def stock_and_fit(rows, data, bounds):
    """Keep unstocked neighbours for camera ambiguity checks only."""
    stocked = {r["variant_id"]: r for r in rows if r["quantity"]}
    options = (
        camera_candidates(rows, bounds)
        if isinstance(data, CameraAnalysis)
        else candidates(stocked.values(), {x.dimension: x for x in data.observations})
    )
    return stocked, options


_PAIRING_CHANGED = """l.pairing_epoch <> COALESCE((SELECT max(pr.version) FROM fv.pairing_review pr
    WHERE (pr.store_id,pr.collection,pr.category)=(f.store_id,f.collection,f.category)),0)
    AS pairing_changed"""


def rank(c, fid, data: Analysis | CameraAnalysis, *, camera_station=None):
    fitting = current(c, fid, data.revision)
    camera = isinstance(data, CameraAnalysis)
    profile = None
    bounds = None
    if camera:
        if data.source == "two_view_depth_v2" and not (
            isinstance(camera_station, station.Station)
            and camera_station.require_registered
        ):
            raise Failure(403, "station_unavailable")
        if isinstance(camera_station, station.Station):
            profile = camera_station.bind(c, fitting, data)
        else:
            if (
                camera_station
                and c.execute(
                    "SELECT 1 FROM fv.station_profile WHERE store_id=%s AND device_id=%s LIMIT 1",
                    (fitting["store_id"], fitting["device_id"]),
                ).fetchone()
            ):
                raise Failure(403, "station_unavailable")
            bounds = intervals(data, camera_station)
    if not camera:
        data.observations.sort(key=lambda x: x.dimension)
    version = "camera-chart-v1" if camera else VERSION
    if profile:
        version = station.VERSION
    signature = digest(data.model_dump_json())
    previous = c.execute(
        f"""SELECT l.id AS shortlist_id,l.rules_version,l.catalogue_revision,l.stock_revision,
        l.request_digest,l.station_profile,{_PAIRING_CHANGED}
        FROM fv.shortlist l JOIN fv.fitting f ON (f.store_id,f.id)=(l.store_id,l.fitting_id)
        WHERE l.fitting_id=%s AND l.revision=%s""",
        (fid, data.revision),
    ).fetchone()
    if previous:
        if previous.pop("station_profile") != (profile and profile["id"]):
            raise Failure(409, "station_changed")
        if previous.pop("pairing_changed"):
            raise Failure(409, "pairing_changed")
        if previous.pop("request_digest") != signature:
            raise Failure(409, "revision_already_ranked")
        return Ranked(**previous)
    if profile:
        bounds = camera_station.capture(c, fitting, data, profile)
    # Retain unreviewed stock as a possible neighbour, never as chart evidence.
    rows = catalogue_rows(c, fitting)
    catalogue = digest(
        "|".join(f"{r['variant_id']}:{r['revision']}:{r['review_id']}" for r in rows)
    ).hex()
    rev = (
        rows[0]["stock_revision"]
        if rows
        else c.execute("SELECT stock_revision FROM fv.store").fetchone()[
            "stock_revision"
        ]
    )
    stocked, options = stock_and_fit(rows, data, bounds)
    reviews = {}
    for row in rows if camera else stocked.values():
        reviews.setdefault(size_group(row), []).append(row["review_id"])
    preferences = getattr(data, "preferences", None)
    epoch, signals = pairings.resolve(c, fitting, stocked, preferences)
    outfit_version = outfit_ranking.VERSION if preferences is not None else None
    if outfit_version or epoch:
        catalogue = digest(f"{catalogue}:{epoch}:{outfit_version or 'cycle'}").hex()
    looks = (
        ranked_looks(options, fitting["requested_type"], signals)
        if outfit_version
        else assemble(options, fitting["requested_type"], signals.excluded)
    )
    ranked = Ranked(
        shortlist_id=uuid4(),
        rules_version=version,
        stock_revision=rev,
        catalogue_revision=catalogue,
    )
    shortlist = Shortlist(
        **ranked.model_dump(),
        looks=looks,
        current_stock_revision=rev,
        reason=None if looks else "no_eligible_stock",
    )
    if not camera:
        record_inputs(c, fid, data)
    c.execute(
        """INSERT INTO fv.shortlist(id,fitting_id,revision,rules_version,stock_revision,
        catalogue_revision,request_digest,presentation,pairing_epoch,outfit_version,station_profile)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            ranked.shortlist_id,
            fid,
            data.revision,
            version,
            rev,
            catalogue,
            signature,
            Jsonb(shortlist.model_dump(mode="json")),
            epoch,
            outfit_version,
            profile and profile["id"],
        ),
    )
    for look in looks:
        c.execute(
            "INSERT INTO fv.outfit(id,shortlist_id,rank) VALUES (%s,%s,%s)",
            (look.look_id, ranked.shortlist_id, look.rank),
        )
        for piece in look.items:
            dependencies = None
            if piece.fit_status == "chart_match":
                row = stocked[piece.variant_id]
                selected = row["review_id"]
                # Other stocked sizes were ruled out using their own charts.
                dependencies = [selected] + [
                    rid for rid in reviews[size_group(row)] if rid != selected
                ]
            c.execute(
                """INSERT INTO fv.look_item(outfit_id,variant_id,edition_revision,item_role,
                        fit_status,evidence,available_at_ranking,chart_reviews)
                        VALUES (%s,%s,%s,%s,%s,%s,true,%s)""",
                (
                    look.look_id,
                    piece.variant_id,
                    piece.revision,
                    piece.role,
                    piece.fit_status,
                    Jsonb({"reason": piece.reason}),
                    dependencies,
                ),
            )
    return ranked


def refresh(row):
    if not row or not row["presentation"]:
        raise Failure(404, "shortlist_unavailable")
    if row.get("pairing_changed"):
        raise Failure(409, "pairing_changed")
    value = Shortlist.model_validate(row["presentation"])
    value.current_stock_revision = row["stock_revision"]
    available = set(row["available"] or [])
    confirmed = set(row["confirmed"] or [])
    for look in value.looks:
        for piece in look.items:
            piece.available = piece.variant_id in available
            key = f"{look.look_id}/{piece.variant_id}/{piece.revision}"
            # Historical legacy lists retain the requested label as a record
            # with available=false. A new outfit list has no such label advice.
            if (
                row.get("outfit_version")
                and piece.fit_status == "label_match"
                and not piece.available
            ) or (
                piece.fit_status == "chart_match"
                and (not piece.available or key not in confirmed)
            ):
                lost_review = piece.fit_status == "chart_match" and key not in confirmed
                piece.fit_status = "fit_unconfirmed"
                piece.recommended_size = None
                piece.reason = (
                    "chart_no_longer_verified" if lost_review else "size_unavailable"
                )
    return value


def read_shortlist(c, fid):
    return refresh(
        c.execute(
            f"""SELECT l.presentation,l.outfit_version,s.stock_revision,{_PAIRING_CHANGED},
            ARRAY(SELECT m.item_key FROM fv.device_confirmed_item m
                WHERE (m.store_id,m.shortlist_id)=(l.store_id,l.id)) AS confirmed,
            ARRAY(SELECT a.variant_id FROM fv.available a
                JOIN fv.edition e USING(store_id,variant_id,revision)
                JOIN fv.look_item i ON (i.store_id,i.variant_id,i.edition_revision)
                    =(a.store_id,a.variant_id,a.revision)
                JOIN fv.outfit o ON o.store_id=i.store_id AND o.id=i.outfit_id
                WHERE (o.store_id,o.shortlist_id)=(l.store_id,l.id)
                  AND fv.shows_product(l.presentation->'looks'->(o.rank-1)->'items', e)) AS available
            FROM fv.shortlist l JOIN fv.store s ON s.id=l.store_id
            JOIN fv.fitting f ON (f.store_id,f.id)=(l.store_id,l.fitting_id)
            WHERE l.fitting_id=%s""",
            (fid,),
        ).fetchone()
    )
