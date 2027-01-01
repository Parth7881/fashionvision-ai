"""Device-pumped preview queue. Never hold a DB transaction across provider I/O."""

from hashlib import sha256
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field, StrictBool

from . import contracts as t
from . import fittings, manual
from .access import Bearer, Failure, Key, transaction
from .preview_engine import Scope


class Request(t.Current):
    display_version: t.Revision
    look_id: UUID
    action: Literal["start", "read", "cancel"]
    consent: StrictBool


class Result(t.Model):
    look_id: UUID
    revision: int
    display_version: int
    state: Literal["pending", "ready", "unavailable", "cancelled"]
    png: str | None = Field(default=None, max_length=6_000_000)


def authorize(c, fid, b):
    v = fittings.current(c, fid, b.revision)
    if not v["show_on_device"] or v["display_version"] != b.display_version:
        raise Failure(403, "display_not_allowed")
    return v["store_id"]


def resolve(c, engine, store, fid, b):
    details = fittings.read_shortlist(c, fid)
    look = next((x for x in details.looks if x.look_id == b.look_id), None)
    if not look:
        raise Failure(404, "look_unavailable")
    items = [
        i
        for i in look.items
        if i.role == "requested" and i.garment_type == "shirt" and i.available
    ]
    if len(items) != 1:
        return None
    item = items[0]
    scope = Scope(
        store,
        fid,
        b.revision,
        b.display_version,
        b.look_id,
        item.variant_id,
        item.revision,
        item.colour,
    )
    try:
        return engine.approved(scope)
    except (ValueError, TypeError, AttributeError, OSError, LookupError):
        return None


def job(c, fid, b, key):
    r = c.execute(
        """SELECT *,deadline>clock_timestamp() AS live,due<=clock_timestamp() AS due_now
        FROM fv.preview_job WHERE fitting_id=%s AND look_id=%s FOR UPDATE""",
        (fid, b.look_id),
    ).fetchone()
    if r and r["request_key"] != key:
        raise Failure(409, "preview_already_requested")
    return r


def stop(c, key, state):
    c.execute(
        """UPDATE fv.preview_job SET state=%s,external_id=NULL,binding=NULL,
                 fence=fence+1 WHERE request_key=%s""",
        (state, key),
    )


def routes(database, engine, responses):
    router = APIRouter(prefix="/v2", responses=responses, tags=["Supervised preview"])

    @router.post("/fittings/{fid}/preview")
    def preview(fid: UUID, body: Request, auth: Bearer, key: Key) -> Result:
        b = body

        def result(state="unavailable", data=None):
            return Result(
                look_id=b.look_id,
                revision=b.revision,
                display_version=b.display_version,
                state=state,
                png=data,
            )

        if b.consent != (b.action == "start"):
            raise Failure(422, "invalid_consent")
        with manual.device(database, auth) as c:
            store = authorize(c, fid, b)
            r = job(c, fid, b, key)
            if not r:
                if b.action == "read":
                    return result()
                if not any(
                    x.look_id == b.look_id
                    for x in fittings.read_shortlist(c, fid).looks
                ):
                    raise Failure(404, "look_unavailable")
                if (
                    b.action == "start"
                    and c.execute(
                        """SELECT FROM fv.preview_job WHERE fitting_id=%s
                       AND state IN ('queued','unknown','poll') AND deadline>clock_timestamp()""",
                        (fid,),
                    ).fetchone()
                ):
                    raise Failure(409, "preview_busy")
                grant = (
                    resolve(c, engine, store, fid, b) if b.action == "start" else None
                )
                if b.action == "start" and not grant:
                    return result()
                added = c.execute(
                    """INSERT INTO fv.preview_job(fitting_id,revision,display_version,look_id,request_key,binding,state)
                    VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING request_key""",
                    (
                        fid,
                        b.revision,
                        b.display_version,
                        b.look_id,
                        key,
                        grant.fingerprint() if grant else None,
                        "queued" if grant else "cancelled",
                    ),
                ).fetchone()
                if not added:
                    raise Failure(409, "request_key_reused")
                return result("pending" if grant else "cancelled")
            if b.action == "cancel" or r["state"] == "cancelled":
                stop(c, key, "cancelled")
                return result("cancelled")
            if not r["live"] or r["state"] in ("unknown", "blocked"):
                return result()
            grant = resolve(c, engine, store, fid, b)
            if not grant or grant.fingerprint() != r["binding"]:
                stop(c, key, "blocked")
                return result()
            if b.action == "start" or not r["due_now"]:
                return result("pending")
            submit = r["state"] == "queued"
            # A crash after committing unknown can lose a preview, never pay twice.
            lease = c.execute(
                """UPDATE fv.preview_job SET state=%s,fence=fence+1,
                 due=clock_timestamp()+interval '10 seconds'
                 WHERE request_key=%s AND deadline>clock_timestamp()
                 RETURNING fence,state,ticket,dispatch_until""",
                ("unknown" if submit else "poll", key),
            ).fetchone()
            if not lease or not lease["ticket"]:
                stop(c, key, "blocked")
                return result()
        ext = r["external_id"]
        data = None
        try:
            if submit:
                ext = engine.submit(grant, lease["dispatch_until"])
                # Record provider acceptance independently of the user session.
                # A cancelled or hidden display must still account for dispatch.
                with transaction(database) as receipt:
                    accepted = receipt.execute(
                        "SELECT fv.acknowledge_preview(%s,%s) AS ok",
                        (lease["ticket"], sha256(ext.encode("ascii")).digest()),
                    ).fetchone()["ok"]
                if not accepted:
                    return result()
                state = "poll"
            else:
                state, data = engine.poll(grant, ext)
        except (ValueError, TypeError, AttributeError, OSError, LookupError):
            # Never echo provider exceptions, request payloads or URLs.
            state = "unknown" if submit else "blocked"
        with manual.device(database, auth) as c:
            store = authorize(c, fid, b)
            row = job(c, fid, b, key)
            if not row or row["fence"] != lease["fence"]:
                return result()
            current = resolve(c, engine, store, fid, b)
            if (
                not current
                or not row["live"]
                or current.fingerprint() != row["binding"]
                or state == "blocked"
            ):
                stop(c, key, "blocked")
                return result()
            done = c.execute(
                """UPDATE fv.preview_job SET state=%s,external_id=%s,
              due=clock_timestamp()+interval '500 milliseconds'
              WHERE request_key=%s AND deadline>clock_timestamp() AND due>clock_timestamp()
              RETURNING state""",
                (state, ext, key),
            ).fetchone()
            if not done or state == "unknown":
                return result()
            return result("ready", data) if state == "ready" else result("pending")

    return router
