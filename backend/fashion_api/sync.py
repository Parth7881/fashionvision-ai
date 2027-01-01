"""Authenticated feature negotiation and resumable branch invalidations."""

import hmac
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query

from . import desk
from .access import Bearer, Failure, transaction
from .contracts import Model


class Capabilities(Model):
    guest: bool
    fitting_version: Literal[2]
    outfits: bool
    previews: bool
    paired: bool
    camera: Literal["off", "trial", "registered"]
    idle_seconds: Literal[120]
    max_looks: Literal[10]


def capabilities(db, responses, outfits, previews, paired, camera, guest):
    api = APIRouter(prefix="/v3", responses=responses)
    supported = Capabilities(
        fitting_version=2,
        guest=guest,
        outfits=outfits,
        previews=previews,
        paired=paired,
        camera=camera,
        idle_seconds=120,
        max_looks=10,
    )

    @api.get("/capabilities")
    def features(auth: Bearer) -> Capabilities:
        with transaction(db, auth, ("device",)):
            return supported

    return api


class Snapshot(Model):
    overview: desk.Overview
    cursor: str


class Changes(Model):
    store_id: UUID
    revision: str
    revisions: list[str]
    cursor: str
    more: bool


# Compute the watermark, displayed quantities and independent event check under
# one statement snapshot. Keep full history out of the polling hot path.
CHECK = """
SELECT a.*,fv.current_stock_matches() AS consistent FROM ({query}) a
"""

PAGE = """
SELECT s.id AS store_id,s.stock_revision AS head,fv.stock_clear() AS clear,
 ARRAY(SELECT stock_revision FROM fv.stock_operation
 WHERE store_id=s.id AND stock_revision>%s ORDER BY stock_revision LIMIT %s) AS revisions
 FROM fv.store s WHERE s.id=fv.store_id()
"""


def stock_routes(db, responses, secret, imports):
    api = APIRouter(prefix="/v3/stock", responses=responses)
    check = CHECK.format(query=desk.snapshot_query(imports))

    def cursor(branch, rev):
        tag = hmac.digest(
            secret, f"fv-stock-v3/{branch}/{rev}".encode(), "sha256"
        ).hex()
        return f"{rev}.{tag}"

    @api.get("/snapshot")
    def stock_snapshot(auth: Bearer) -> Snapshot:
        with transaction(db, auth, ("staff",)) as c:
            row = c.execute(check).fetchone()
            if not row:
                raise Failure(503, "stock_inconsistent")
            if not row.pop("consistent"):
                raise Failure(503, "stock_inconsistent")
            view = desk.Overview.model_validate(row)
            return Snapshot(overview=view, cursor=cursor(view.store_id, view.revision))

    @api.get("/changes")
    def stock_changes(
        auth: Bearer,
        after: Annotated[str, Query(max_length=84)],
        limit: Annotated[int, Query(ge=1, le=100)] = 64,
    ) -> Changes:
        with transaction(db, auth, ("staff",)) as c:
            offset = after.partition(".")[0]
            if not (
                offset.isascii()
                and offset.isdecimal()
                and len(offset) <= 19
                and int(offset) < 2**63
            ):
                raise Failure(409, "reset_required")
            start = int(offset)
            row = c.execute(PAGE, (start, limit)).fetchone()
            if not row:
                raise Failure(403, "access_denied")
            if not row["clear"]:
                raise Failure(503, "stock_inconsistent")
            branch, head = row["store_id"], row["head"]
            end = min(start + limit, head)
            if (
                not after.isascii()
                or not hmac.compare_digest(after, cursor(branch, start))
                or start > head
                or row["revisions"] != list(range(start + 1, end + 1))
            ):
                raise Failure(409, "reset_required")
            return Changes(
                store_id=branch,
                revision=str(head),
                revisions=list(map(str, row["revisions"])),
                cursor=cursor(branch, end),
                more=end < head,
            )

    return api
