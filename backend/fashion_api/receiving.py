"""Online piece intake. Prepare never increments stock. Labels read committed pieces."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter
from psycopg.types.json import Jsonb
from pydantic import Field

from .access import Bearer, Failure, Key, stock, transaction
from .contracts import Model, Revision
from .imports import staff

Page = Annotated[int, Field(strict=True, ge=0, le=1000000)]
Tag = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")]


class Item(Model):
    variant: UUID
    revision: Revision
    sku: str
    code: str | None
    brand: str
    style: str
    colour: str
    size: str
    market: str | None
    system: str
    garment: str
    quantity: int
    snapshot: str
    sourced: bool


class Intent(Model):
    id: UUID
    variant: UUID
    revision: Revision
    tag: str
    state: Literal["prepared", "received"]
    piece: UUID | None
    stock_no: str | None
    code: str | None
    size: str
    colour: str


class Search(Model):
    query: str = Field(max_length=128)
    page: Page = 0


class Matches(Model):
    items: list[Item]
    more: bool
    pending: Intent | None


class Lookup(Model):
    variant: UUID
    page: Page = 0
    tag: str = Field(default="", max_length=128)


class Chart(Model):
    dimension: str
    landmark: str
    basis: str
    source_unit: str
    source_value: str
    source_ref: str
    minimum: str | None
    maximum: str | None


class Edition(Model):
    revision: Revision
    code: str | None
    published: datetime
    retired: datetime | None
    reviewed: bool
    chart: list[Chart]


class Detail(Model):
    item: Item
    tags: list[str]
    more: bool
    history: list[Edition]
    pending: Intent | None


class Target(Model):
    variant: UUID
    revision: Revision


class Prepare(Target):
    action: Literal["prepare"]
    tag: Tag


class Resolve(Model):
    action: Literal["receive", "cancel", "close"]
    intent: UUID


class Count(Target):
    action: Literal["count"]
    snapshot: str = Field(pattern=r"^[0-9]{1,19}$")
    observed: int = Field(strict=True, ge=0, le=2147483647)


class Correct(Target):
    action: Literal["correct"]


class Result(Model):
    action: Literal["prepare", "receive", "cancel", "close", "count", "correct"]
    id: UUID
    piece: UUID | None = None
    stock_no: str | None = None
    difference: int | None = None
    expected: int | None = None


class LabelRequest(Target):
    tag: str = Field(min_length=1, max_length=128, pattern=r"^[ -~]+$")


class Label(Model):
    item: Item
    piece: UUID
    tag: str
    png: str = Field(max_length=100000)


class Difference(Model):
    variant: UUID
    code: str | None
    actor: UUID
    happened: datetime
    expected: int
    observed: int
    snapshot: str


class Audit(Model):
    rows: list[Difference]
    more: bool


ITEMS = """
 SELECT e.variant_id AS variant,e.revision,v.supplier_key AS sku,e.display_code AS code,
 e.brand,e.style_id AS style,e.colour,e.size_label AS size,e.size_system AS system,
 e.size_market AS market,e.garment_type AS garment,
 (SELECT count(*) FROM fv.piece p WHERE p.store_id=e.store_id AND p.variant_id=e.variant_id AND p.sale_id IS NULL) AS quantity,
 s.stock_revision::text AS snapshot,EXISTS(SELECT FROM fv.supplier_row r WHERE r.store_id=e.store_id AND r.variant=e.variant_id AND r.edition_no=e.revision) AS sourced
 FROM fv.edition e JOIN fv.variant v ON (v.store_id,v.id)=(e.store_id,e.variant_id)
 JOIN fv.store s ON s.id=e.store_id
 WHERE e.store_id=fv.store_id() AND e.published_at IS NOT NULL AND e.retired_at IS NULL
"""


def current(c, variant, rev=None):
    row = c.execute(ITEMS + " AND e.variant_id=%s", (variant,)).fetchone()
    if not row:
        raise Failure(404, "resource_unavailable")
    if rev is not None and row["revision"] != rev:
        raise Failure(409, "edition_conflict")
    return Item(**row)


def pending(c):
    return c.execute("""SELECT i.id,i.variant,i.edition_no AS revision,i.tag,i.state,i.piece,
    i.stock_no::text,e.display_code AS code,e.size_label AS size,e.colour
    FROM fv.intake i JOIN fv.edition e ON (e.store_id,e.variant_id,e.revision)=(i.store_id,i.variant,i.edition_no)
    WHERE i.state IN ('prepared','received')""").fetchone()


def apply(c, b, key):
    if isinstance(b, Resolve):
        intent = pending(c)
        if not intent or intent["id"] != b.intent:
            raise Failure(409, "intent_changed")
        if (b.action == "close") != (intent["state"] == "received"):
            raise Failure(409, "intent_changed")
        if b.action == "receive":
            current(c, intent["variant"], intent["revision"])
            op = stock(c, b.intent, "receive", [intent["tag"]], intent["variant"])
            row = c.execute(
                """UPDATE fv.intake i SET state='received',piece=e.piece_id,stock_no=%s
            FROM fv.stock_event e WHERE i.id=%s AND i.store_id=e.store_id AND e.operation_id=%s
            RETURNING i.piece,i.stock_no::text""",
                (op["stock_revision"], b.intent, op["id"]),
            ).fetchone()
            if not row:
                raise Failure(409, "piece_unavailable")
            return Result(action=b.action, id=b.intent, **row)
        c.execute(
            "UPDATE fv.intake SET state=%s WHERE id=%s",
            ("closed" if b.action == "close" else "cancelled", b.intent),
        )
        return Result(action=b.action, id=b.intent)
    item = current(c, b.variant, b.revision)
    if isinstance(b, Prepare):
        if c.execute("SELECT FROM fv.piece WHERE tag=%s", (b.tag,)).fetchone():
            raise Failure(409, "already_exists")
        uid = c.execute(
            "INSERT INTO fv.intake(variant,edition_no,tag) VALUES(%s,%s,%s) RETURNING id",
            (b.variant, b.revision, b.tag),
        ).fetchone()["id"]
        return Result(action=b.action, id=uid)
    if isinstance(b, Count):
        if b.snapshot != item.snapshot:
            raise Failure(409, "stock_changed")
        return Result(
            action=b.action,
            id=key,
            expected=item.quantity,
            difference=b.observed - item.quantity,
        )
    batch = c.execute(
        "SELECT fv.start_correction(%s,%s) AS batch", (b.variant, b.revision)
    ).fetchone()["batch"]
    if not batch:
        raise Failure(409, "source_required")
    return Result(action=b.action, id=batch)


def routes(db, responses):
    api = APIRouter(prefix="/v2/receiving", responses=responses)

    @api.post("/search")
    def search(body: Search, auth: Bearer) -> Matches:
        with transaction(db, auth, ("staff",)) as c:
            staff(c)
            rows = c.execute(
                ITEMS
                + """
            AND (strpos(lower(concat_ws(' ',e.display_code,v.supplier_key,e.brand,e.style_id,e.colour,e.garment_type,e.size_label)),lower(%s))>0
            OR EXISTS(SELECT FROM fv.piece p WHERE p.store_id=e.store_id AND p.variant_id=e.variant_id AND p.tag=%s))
            ORDER BY e.display_code,e.variant_id LIMIT 26 OFFSET %s""",
                (body.query, body.query, body.page * 25),
            ).fetchall()
            return Matches(items=rows[:25], more=len(rows) > 25, pending=pending(c))

    @api.post("/detail")
    def detail(body: Lookup, auth: Bearer) -> Detail:
        with transaction(db, auth, ("staff",)) as c:
            staff(c)
            c.execute("SELECT fv.intake_lock()")
            item = current(c, body.variant)
            tags = c.execute(
                """SELECT tag FROM fv.piece WHERE variant_id=%s AND sale_id IS NULL AND strpos(tag,%s)>0
            ORDER BY tag LIMIT 51 OFFSET %s""",
                (body.variant, body.tag, body.page * 50),
            ).fetchall()
            history = c.execute(
                """SELECT e.revision,e.display_code AS code,e.published_at AS published,e.retired_at AS retired,
            EXISTS(SELECT FROM fv.reviewed_body_chart r WHERE (r.store_id,r.variant_id,r.revision)=(e.store_id,e.variant_id,e.revision)) AS reviewed,
            COALESCE((SELECT jsonb_agg(jsonb_build_object('dimension',dimension,'landmark',landmark,'basis',basis,
            'source_unit',source_unit,'source_value',source_value,'source_ref',source_ref,'minimum',min_cm::text,'maximum',max_cm::text) ORDER BY dimension,landmark)
            FROM fv.chart_value v WHERE (v.store_id,v.variant_id,v.revision)=(e.store_id,e.variant_id,e.revision)),'[]'::jsonb) AS chart
            FROM fv.edition e WHERE e.variant_id=%s AND e.published_at IS NOT NULL ORDER BY e.revision DESC""",
                (body.variant,),
            ).fetchall()
            return Detail(
                item=item,
                tags=[r["tag"] for r in tags[:50]],
                more=len(tags) > 50,
                history=history,
                pending=pending(c),
            )

    @api.post("/action")
    def action(
        body: Prepare | Resolve | Count | Correct, auth: Bearer, key: Key
    ) -> Result:
        with transaction(db, auth, ("staff",)) as c:
            staff(c)
            c.execute("SELECT fv.intake_lock()")
            payload = body.model_dump(mode="json")
            prior = c.execute(
                "SELECT payload,result FROM fv.intake_log WHERE actor=fv.actor_id() AND request_id=%s",
                (key,),
            ).fetchone()
            if prior:
                if prior["payload"] != payload:
                    raise Failure(409, "request_key_reused")
                return Result.model_validate(prior["result"])
            result = apply(c, body, key)
            c.execute(
                "INSERT INTO fv.intake_log(request_id,payload,result) VALUES(%s,%s,%s)",
                (key, Jsonb(payload), Jsonb(result.model_dump(mode="json"))),
            )
            return result

    @api.post("/label")
    def label(body: LabelRequest, auth: Bearer) -> Label:
        with transaction(db, auth, ("staff",)) as c:
            staff(c)
            item = current(c, body.variant, body.revision)
            piece = c.execute(
                """SELECT p.id FROM fv.piece p JOIN fv.edition e USING(store_id,variant_id)
            WHERE p.variant_id=%s AND p.tag=%s AND p.sale_id IS NULL AND e.revision=%s AND e.retired_at IS NULL AND e.published_at IS NOT NULL""",
                (body.variant, body.tag, body.revision),
            ).fetchone()
            if not piece:
                raise Failure(409, "piece_unavailable")
            try:
                import cv2

                from .try_sessions import qr
            except ImportError as exc:
                raise Failure(503, "label_unavailable", True) from exc
            try:
                png = qr(body.tag)
            except cv2.error:
                png = None
            if not png:
                raise Failure(503, "label_unavailable", True)
            return Label(item=item, piece=piece["id"], tag=body.tag, png=png)

    @api.get("/differences")
    def differences(auth: Bearer, page: int = 0) -> Audit:
        if not 0 <= page <= 1000000:
            raise Failure(422, "invalid_input")
        with transaction(db, auth, ("staff",)) as c:
            if (
                c.execute("SELECT fv.staff_role() AS role").fetchone()["role"]
                != "owner"
            ):
                raise Failure(403, "access_denied")
            rows = c.execute(
                """SELECT e.variant_id AS variant,e.display_code AS code,l.actor,l.happened,
            (l.result->>'expected')::int AS expected,(l.payload->>'observed')::int AS observed,l.payload->>'snapshot' AS snapshot
            FROM fv.intake_log l JOIN fv.edition e ON e.store_id=l.store_id AND e.variant_id=(l.payload->>'variant')::uuid AND e.revision=(l.payload->>'revision')::int
            WHERE l.payload->>'action'='count' AND l.result->>'difference'<>'0'
            ORDER BY l.happened DESC,l.request_id,l.actor LIMIT 26 OFFSET %s""",
                (page * 25,),
            ).fetchall()
            return Audit(rows=rows[:25], more=len(rows) > 25)

    return api
