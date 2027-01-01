"""Store-scoped reporting snapshots and versioned staff commands."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from psycopg.types.json import Jsonb
from pydantic import AwareDatetime, Field, model_validator

from .access import Bearer, Failure, Key, transaction
from .contracts import Model

Role = Literal["owner", "cashier", "catalogue_editor"]


class Member(Model):
    id: UUID
    staff_id: UUID | None
    self: bool
    active: bool
    role: Role
    publish: bool
    version: UUID


class Phone(Model):
    id: UUID
    state: Literal["active", "expired", "revoked"]
    expires: datetime
    renew: datetime | None
    limit: datetime | None
    revoked: datetime | None


class Roster(Model):
    members: list[Member]
    devices: list[Phone]


class Recent(Model):
    code: str | None
    variant: UUID
    size: str
    quantity: int
    published: datetime


class StockVersion(Model):
    store_id: UUID
    revision: str


class Overview(Model):
    store_id: UUID
    role: Role
    zone: str
    version: UUID
    revision: str
    observed_at: datetime
    available: int
    published: int
    empty: int
    unreceived: int
    drafts: int | None
    sales: int | None
    sold: int | None
    returned: int | None
    recent: list[Recent]
    roster: Roster | None


class Daily(Model):
    day: date
    fittings: int
    linked_fittings: int
    sales: int
    linked_sales: int
    sold: int
    returned: int
    held: int
    released: int
    written_off: int


class Report(Model):
    store_id: UUID
    zone: str
    observed_at: datetime
    revision: str
    days: list[Daily]


class Access(Model):
    action: Literal["access"]
    target: UUID
    version: UUID
    role: Literal["owner", "cashier", "catalogue_editor", "disabled"]
    publish: bool = Field(strict=True)

    @model_validator(mode="after")
    def editor_only(self):
        if self.publish and self.role != "catalogue_editor":
            raise ValueError("Publication grants are editor-only")
        return self


class Zone(Model):
    action: Literal["zone"]
    version: UUID
    zone: str = Field(max_length=80, pattern=r"^[A-Za-z0-9_+\-/]+$")


class Revoke(Model):
    action: Literal["revoke"]
    target: UUID
    expires: AwareDatetime
    limit: AwareDatetime | None


class Limit(Model):
    action: Literal["limit"]
    target: UUID
    expires: AwareDatetime
    limit: AwareDatetime | None
    until: AwareDatetime


class Event(Model):
    id: str
    actor: UUID
    target: UUID | None
    action: str
    previous: str | None
    value: str | None
    result: Literal["saved", "conflict", "denied"]
    happened_at: datetime


class History(Model):
    events: list[Event]
    before: str | None


# One statement, including the store revision, availability and role.
# Use the same visibility boundary as fitting. Never sum operations as units.
SNAPSHOT = """
WITH scope AS MATERIALIZED (
 SELECT id,reporting_zone,settings_version,stock_revision,fv.staff_role() AS role,
        statement_timestamp() AS cutoff FROM fv.store WHERE id=fv.store_id() AND fv.stock_clear()
), balances AS MATERIALIZED (
 SELECT variant_id,count(*) AS received,count(*) FILTER(WHERE sale_id IS NULL) AS qty
 FROM fv.piece WHERE store_id=fv.store_id() GROUP BY variant_id
), items AS MATERIALIZED (
 SELECT e.display_code AS code,e.variant_id AS variant,e.size_label AS size,
        e.published_at AS published,coalesce(b.qty,0) AS quantity,b.received
 FROM fv.edition e LEFT JOIN balances b USING(variant_id)
 WHERE e.store_id=fv.store_id() AND e.published_at IS NOT NULL AND e.retired_at IS NULL
), daily AS (
 SELECT count(DISTINCT op.id) FILTER(WHERE op.operation='sale') AS sales,
        count(*) FILTER(WHERE op.operation='sale') AS sold,
        count(*) FILTER(WHERE op.operation IN ('return','hold')) AS returned
 FROM scope s JOIN fv.stock_operation op ON op.store_id=s.id
 JOIN fv.stock_event ev ON ev.operation_id=op.id AND ev.store_id=op.store_id
 WHERE s.role IN ('owner','cashier') AND op.operation IN ('sale','return','hold')
 AND op.occurred_at>=date_trunc('day',s.cutoff,s.reporting_zone) AND op.occurred_at<=s.cutoff
)
SELECT s.id AS store_id,s.role,s.reporting_zone AS zone,s.settings_version AS version,
       s.stock_revision::text AS revision,s.cutoff AS observed_at,
       (SELECT coalesce(sum(quantity),0)::bigint FROM items) AS available,
       (SELECT count(*) FROM items) AS published,
       (SELECT count(*) FROM items WHERE quantity=0) AS empty,
       (SELECT count(*) FROM items WHERE received IS NULL) AS unreceived,
       CASE WHEN s.role<>'cashier' THEN (SELECT count(*) FROM fv.edition
            WHERE store_id=s.id AND published_at IS NULL) + {supplier_drafts} END AS drafts,
       CASE WHEN s.role<>'catalogue_editor' THEN daily.sales END AS sales,
       CASE WHEN s.role<>'catalogue_editor' THEN daily.sold END AS sold,
       CASE WHEN s.role<>'catalogue_editor' THEN daily.returned END AS returned,
       coalesce((SELECT jsonb_agg(to_jsonb(r) ORDER BY published DESC,variant) FROM
              (SELECT code,variant,size,quantity,published FROM items
               ORDER BY published DESC,variant LIMIT 5) r),'[]') AS recent,
       fv.desk_roster() AS roster
FROM scope s CROSS JOIN daily
"""


def snapshot_query(imports):
    supplier_drafts = (
        """(SELECT count(*) FROM fv.supplier_row r
       JOIN fv.supplier_batch b ON (b.store_id,b.id)=(r.store_id,r.batch)
       WHERE r.store_id=s.id AND b.state='review' AND r.variant IS NULL)"""
        if imports
        else "0"
    )
    return SNAPSHOT.format(supplier_drafts=supplier_drafts)


def routes(db, responses, *, imports=False):
    api = APIRouter(prefix="/v2/desk", responses=responses)
    query = snapshot_query(imports)

    @api.get("/stock-version")
    def stock_version(auth: Bearer) -> StockVersion:
        # Cheap invalidation hint. The ledger still decides every sale.
        with transaction(db, auth, ("staff",)) as c:
            row = c.execute(
                """SELECT id AS store_id,stock_revision::text AS revision
                   FROM fv.store WHERE id=fv.store_id()"""
            ).fetchone()
            if not row:
                raise Failure(403, "access_denied")
            return StockVersion.model_validate(row)

    @api.get("/overview")
    def overview(auth: Bearer) -> Overview:
        with transaction(db, auth, ("staff",)) as c:
            row = c.execute(query).fetchone()
            if not row:
                raise Failure(403, "access_denied")
            return Overview.model_validate(row)

    @api.post("/change", status_code=204)
    def change(
        auth: Bearer,
        key: Key,
        body: Annotated[Access | Zone | Revoke | Limit, Field(discriminator="action")],
    ):
        with transaction(db, auth, ("staff",), staff_change=True) as c:
            result = c.execute(
                "SELECT fv.desk_change(%s,%s) AS result",
                (key, Jsonb(body.model_dump(mode="json"))),
            ).fetchone()["result"]
        # Commit the denial/conflict receipt even when the command was refused.
        if result == "denied":
            raise Failure(403, "access_denied")
        if result != "saved":
            raise Failure(409, "desk_changed")

    @api.get("/report")
    def report(auth: Bearer, days: Literal["1", "7", "30", "90"] = "7") -> Report:
        with transaction(db, auth, ("staff",)) as c:
            row = c.execute(
                """SELECT s.id AS store_id,s.reporting_zone AS zone,
                          statement_timestamp() AS observed_at,s.stock_revision::text AS revision,
                          (SELECT jsonb_agg(to_jsonb(d) ORDER BY d.day DESC)
                           FROM fv.owner_days(%s::integer) d) AS days
                   FROM fv.store s WHERE s.id=fv.store_id() AND fv.staff_role()='owner'""",
                (int(days),),
            ).fetchone()
            if not row:
                raise Failure(403, "access_denied")
            if not row["days"] or len(row["days"]) != int(days):
                raise Failure(503, "report_unavailable")
            return Report.model_validate(row)

    @api.get("/history")
    def history(
        auth: Bearer, before: Annotated[int | None, Query(gt=0, le=2**63 - 1)] = None
    ) -> History:
        with transaction(db, auth, ("staff",)) as c:
            rows = c.execute("SELECT * FROM fv.desk_history(%s)", (before,)).fetchall()
            return History(
                events=rows[:25], before=rows[24]["id"] if len(rows) > 25 else None
            )

    return api
