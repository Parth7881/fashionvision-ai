"""Branch checkout with online recovery, inspected returns and owner decisions."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter
from psycopg.types.json import Jsonb
from pydantic import Field, model_validator

from .access import Bearer, Failure, Key, link_sale, stock, transaction
from .contracts import Model

Kind = Literal["sale", "return", "hold", "release", "write_off"]
Tag = Annotated[
    str, Field(min_length=1, max_length=128, pattern=r"^[^\x00-\x1f\x7f]+$")
]


class Basket(Model):
    tags: list[Tag] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def distinct(self):
        if len(set(self.tags)) != len(self.tags) or any(
            t != t.strip() for t in self.tags
        ):
            raise ValueError("invalid tags")
        return self


class Start(Basket):
    action: Literal["prepare"]
    kind: Kind
    sale: UUID | None = None
    reason: str | None = Field(default=None, max_length=160)
    inspected: bool = Field(strict=True, default=False)

    @model_validator(mode="after")
    def check(self):
        if (self.kind == "sale") != (self.sale is None) or self.inspected != (
            self.kind != "sale"
        ):
            raise ValueError("check the original sale and inspection")
        if self.kind in ("sale", "return"):
            if self.reason is not None:
                raise ValueError("unexpected reason")
        elif (
            not self.reason or not self.reason.strip() or not self.reason.isprintable()
        ):
            raise ValueError("reason required")
        return self


class Resolve(Model):
    action: Literal["confirm", "cancel", "close"]
    job: UUID


class Line(Model):
    tag: str
    code: str | None
    sku: str
    colour: str | None
    size: str | None
    revision: int | None
    movement: str
    status: Literal["available", "eligible", "returned", "hold", "release", "write_off"]
    reason: str | None
    resolution: str | None


class Draft(Model):
    id: UUID
    state: Literal["prepared", "committed", "cancelled", "closed"]
    kind: Kind
    sale: UUID | None
    created: datetime
    items: list[Line]
    reason: str | None
    operation: UUID | None
    stock_no: str | None


class Browse(Model):
    sale: UUID | None = None
    tag: str = Field(default="", max_length=128, pattern=r"^[^\x00-\x1f\x7f]*$")
    page: int = Field(default=0, ge=0, le=1000000, strict=True)
    held: bool = Field(default=False, strict=True)


class Summary(Model):
    id: UUID
    created: datetime
    pieces: int
    held: int


class Movement(Model):
    id: UUID
    kind: Kind
    at: datetime
    tags: list[str]
    reason: str | None


class CounterView(Model):
    pending: Draft | None
    recent: list[Summary]
    more: bool
    items: list[Line]
    events: list[Movement]


def allow(c, owner=False):
    role = c.execute("SELECT fv.staff_role() AS role").fetchone()["role"]
    if role not in ("owner", "cashier") or (owner and role != "owner"):
        raise Failure(403, "access_denied")


def job(c, uid=None):
    row = c.execute(
        """SELECT j.id,j.state,j.kind,j.original_sale AS sale,j.items,j.created,j.reason,
    j.operation_id AS operation,o.stock_revision::text AS stock_no
    FROM fv.counter_job j LEFT JOIN fv.stock_operation o ON (o.store_id,o.id)=(j.store_id,j.operation_id)
    WHERE """
        + ("j.id=%s" if uid else "j.state IN ('prepared','committed')"),
        (uid,) if uid else (),
    ).fetchone()
    return Draft(**row) if row else None


def lines(c, tags, sale=None):
    # Look up the original edition at sale time, including retired variants.
    rows = c.execute(
        """
    WITH scope AS (SELECT %s::uuid AS sale, %s::text[] AS tags)
    SELECT p.tag,v.supplier_key AS sku,e.display_code AS code,e.size_label AS size,e.colour,e.revision,
      (SELECT max(o.stock_revision)::text FROM fv.stock_event h JOIN fv.stock_operation o
       ON (o.store_id,o.id)=(h.store_id,h.operation_id)
       WHERE (h.store_id,h.piece_id)=(p.store_id,p.id)) AS movement,
      CASE WHEN s.sale IS NULL THEN 'available' WHEN i.state IS NOT NULL THEN i.state
       WHEN p.sale_id=s.sale THEN 'eligible' ELSE 'returned' END AS status,
      a.payload->>'reason' AS reason,d.payload->>'reason' AS resolution
    FROM fv.piece p CROSS JOIN scope s
    JOIN fv.variant v ON (v.store_id,v.id)=(p.store_id,p.variant_id)
    LEFT JOIN fv.stock_operation original ON original.store_id=p.store_id AND original.id=s.sale AND original.operation='sale'
    LEFT JOIN fv.inspection i ON (i.store_id,i.piece_id,i.sale)=(p.store_id,p.id,s.sale)
    LEFT JOIN fv.stock_operation a ON (a.store_id,a.id)=(i.store_id,i.hold_id)
    LEFT JOIN fv.stock_operation d ON (d.store_id,d.id)=(i.store_id,i.decision)
    LEFT JOIN LATERAL (SELECT * FROM fv.edition x WHERE (x.store_id,x.variant_id)=(p.store_id,p.variant_id)
     AND x.published_at IS NOT NULL AND ((s.sale IS NULL AND x.retired_at IS NULL) OR
     (x.published_at<=original.occurred_at AND (x.retired_at IS NULL OR x.retired_at>original.occurred_at)))
     ORDER BY x.revision DESC LIMIT 1) e ON true
    WHERE p.store_id=fv.store_id() AND (s.tags IS NULL OR p.tag=ANY(s.tags))
    AND ((s.sale IS NULL AND p.sale_id IS NULL AND e.revision IS NOT NULL) OR
      (original.id IS NOT NULL AND EXISTS(SELECT FROM fv.stock_event h WHERE
      (h.store_id,h.piece_id,h.operation_id)=(p.store_id,p.id,s.sale))))
    ORDER BY p.tag""",
        (sale, tags),
    ).fetchall()
    if tags and len(rows) != len(tags):
        raise Failure(409, "piece_unavailable")
    return [Line(**r) for r in rows]


def checked(c, kind, tags, sale):
    allow(c, kind in ("release", "write_off"))
    rows = lines(c, tags, sale)
    needed = {
        "sale": "available",
        "return": "eligible",
        "hold": "eligible",
        "release": "hold",
        "write_off": "hold",
    }[kind]
    if any(r.status != needed for r in rows):
        raise Failure(409, "piece_unavailable")
    return rows


def apply(c, body):
    active = job(c)
    if isinstance(body, Start):
        if active:
            raise Failure(409, "unfinished_operation")
        items = checked(c, body.kind, body.tags, body.sale)
        uid = c.execute(
            """INSERT INTO fv.counter_job(kind,items,original_sale,reason)
          VALUES(%s,%s,%s,%s) RETURNING id""",
            (body.kind, Jsonb([i.model_dump() for i in items]), body.sale, body.reason),
        ).fetchone()["id"]
        return job(c, uid)
    if (
        not active
        or active.id != body.job
        or (active.state == "committed") != (body.action == "close")
    ):
        raise Failure(409, "intent_changed")
    operation = active.operation
    if body.action == "confirm":
        tags = [i.tag for i in active.items]
        if checked(c, active.kind, tags, active.sale) != active.items:
            raise Failure(409, "basket_changed")
        if active.kind in ("sale", "return"):
            operation = stock(c, active.id, active.kind, tags, sale=active.sale)["id"]
            if active.kind == "sale":
                link_sale(c, operation, None)
        else:
            operation = c.execute(
                "SELECT fv.inspect_pieces(%s) AS id", (active.id,)
            ).fetchone()["id"]
    state = {"confirm": "committed", "cancel": "cancelled", "close": "closed"}[
        body.action
    ]
    c.execute(
        "UPDATE fv.counter_job SET state=%s,operation_id=%s WHERE id=%s",
        (state, operation, active.id),
    )
    return job(c, active.id)


def routes(db, responses):
    api = APIRouter(prefix="/v2/counter", responses=responses)

    @api.post("/basket")
    def basket(body: Basket, auth: Bearer) -> list[Line]:
        with transaction(db, auth, ("staff",)) as c:
            allow(c)
            return lines(c, body.tags)

    @api.post("/view")
    def view(body: Browse, auth: Bearer) -> CounterView:
        with transaction(db, auth, ("staff",)) as c:
            allow(c)
            # Keep the list, inspection status, history and active job on the same ledger revision.
            c.execute("SELECT fv.counter_lock(true)")
            recent = c.execute(
                """SELECT o.id,o.occurred_at AS created,jsonb_array_length(o.payload->'tags') AS pieces,
             (SELECT count(*) FROM fv.inspection i WHERE i.store_id=o.store_id AND i.sale=o.id AND state='hold') AS held
             FROM fv.stock_operation o WHERE o.store_id=fv.store_id() AND operation='sale'
             AND (%s='' OR o.payload->'tags' ? %s)
             AND (NOT %s OR EXISTS(SELECT FROM fv.inspection i WHERE i.store_id=o.store_id AND i.sale=o.id AND state='hold'))
             ORDER BY stock_revision DESC LIMIT 26 OFFSET %s""",
                (body.tag, body.tag, body.held, body.page * 25),
            ).fetchall()
            items = []
            events = []
            if body.sale:
                items = lines(c, None, body.sale)
                if not items:
                    raise Failure(404, "sale_unavailable")
                events = c.execute(
                    """SELECT o.id,o.operation AS kind,o.occurred_at AS at,o.payload->'tags' AS tags,o.payload->>'reason' AS reason
                  FROM fv.stock_operation o WHERE store_id=fv.store_id() AND
                  (o.id=%s OR (operation IN ('return','hold','release','write_off') AND payload->>'sale'=%s))
                  ORDER BY stock_revision""",
                    (body.sale, str(body.sale)),
                ).fetchall()
            return CounterView(
                pending=job(c),
                recent=recent[:25],
                more=len(recent) > 25,
                items=items,
                events=events,
            )

    @api.post("/action")
    def action(body: Start | Resolve, key: Key, auth: Bearer) -> Draft:
        with transaction(db, auth, ("staff",)) as c:
            allow(c)
            c.execute("SELECT fv.counter_lock()")
            payload = body.model_dump(mode="json")
            prior = c.execute(
                "SELECT payload,result FROM fv.counter_request WHERE request_id=%s",
                (key,),
            ).fetchone()
            if prior:
                if prior["payload"] != payload:
                    raise Failure(409, "request_key_reused")
                return Draft.model_validate(prior["result"])
            result = apply(c, body)
            c.execute(
                "INSERT INTO fv.counter_request(request_id,payload,result) VALUES(%s,%s,%s)",
                (key, Jsonb(payload), Jsonb(result.model_dump(mode="json"))),
            )
            return result

    return api
