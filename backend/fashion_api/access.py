"""Trusted session boundary. HTTP input never sets database identity directly."""

from contextlib import contextmanager
from hashlib import sha256
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg.rows import dict_row

Bearer = Annotated[
    HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
]
Key = Annotated[UUID, Header(alias="Idempotency-Key")]


class Failure(Exception):
    def __init__(self, status, code, retryable=False):
        self.status = status
        self.code = code
        self.retryable = retryable


def digest(text):
    return sha256(text.encode("utf-8")).digest()


def failure_for(exc):
    # Never echo a raw PostgreSQL error or the supplied token/body.
    state = exc.sqlstate
    detail = exc.diag.message_primary
    if state == "P0001" and detail == "stock_inconsistent":
        return Failure(503, "stock_inconsistent")
    if state == "42501":
        return Failure(403, "access_denied")
    if state == "23503":
        return Failure(404, "resource_unavailable")
    if state == "23505":
        return Failure(409, "already_exists")
    if state == "22023" and detail == "request_key_reused":
        return Failure(409, "request_key_reused")
    if state in {"22023", "23514", "22003"}:
        return Failure(422, "invalid_input")
    if state == "P0001" and detail in {
        "piece_unavailable",
        "fitting_unavailable",
        "claim_unavailable",
        "handoff_unavailable",
    }:
        return Failure(409, detail)
    if isinstance(exc, psycopg.OperationalError) or state in (
        "40001",
        "40P01",
        "55P03",
        "57014",
    ):
        return Failure(503, "service_unavailable", True)
    return Failure(500, "database_error")


@contextmanager
def transaction(database, auth=None, allowed=(), *, staff_change=False):
    if allowed and not auth:
        raise Failure(401, "authentication_required")
    try:
        with psycopg.connect(**database, row_factory=dict_row) as c:
            c.execute("SET LOCAL ROLE fv_backend")
            c.execute("SET LOCAL statement_timeout='8s'")
            if allowed:
                session_sql = "SELECT * FROM fv.lookup_session(%s)"
                params = (digest(auth.credentials),)
                who = c.execute(session_sql, params).fetchone()
                if not who:
                    raise Failure(401, "invalid_session")
                if who["kind"] not in allowed:
                    raise Failure(403, "access_denied")
                c.execute(
                    """SELECT set_config('fv.store_id',%s,true),set_config('fv.actor_id',%s,true),
                            set_config('fv.kind',%s,true)""",
                    (str(who["store_id"] or ""), str(who["actor_id"]), who["kind"]),
                )
                if who["kind"] == "staff":
                    # Serialize access changes with requests using the old role.
                    # Recheck the bearer after waiting, before trusting a new role.
                    lock = (
                        "SELECT pg_advisory_xact_lock(hashtextextended(fv.store_id()::text,735))"
                        if staff_change
                        else "SELECT pg_advisory_xact_lock_shared(hashtextextended(fv.store_id()::text,735))"
                    )
                    c.execute(lock)
                    if c.execute(session_sql, params).fetchone() != who:
                        raise Failure(401, "invalid_session")
                if who["kind"] == "device":
                    # Serialize capture revisions, completion and same-device retries.
                    c.execute(
                        "SELECT pg_advisory_xact_lock(hashtextextended(fv.actor_id()::text,0))"
                    )
                    # A revocation can commit while this request is queued.
                    if c.execute(session_sql, params).fetchone() != who:
                        raise Failure(401, "invalid_session")
                if (
                    who["kind"] != "shopper"
                    and not c.execute("SELECT id FROM fv.store").fetchone()
                ):
                    raise Failure(403, "access_denied")
            yield c
    except psycopg.Error as exc:
        raise failure_for(exc) from None


def stock(c, key, action, tags, variant=None, sale=None):
    uid = c.execute(
        "SELECT fv.apply_stock(%s,%s,%s::text[],%s,%s) AS id",
        (key, action, tags, variant, sale),
    ).fetchone()["id"]
    return c.execute(
        """SELECT id,stock_revision FROM fv.stock_operation
                      WHERE store_id=fv.store_id() AND id=%s""",
        (uid,),
    ).fetchone()


def link_sale(c, uid, fitting):
    c.execute(
        """INSERT INTO fv.sale_link(sale_id,fitting_id) VALUES (%s,%s)
                 ON CONFLICT (store_id,sale_id) DO NOTHING""",
        (uid, fitting),
    )
    existing = c.execute(
        "SELECT fitting_id FROM fv.sale_link WHERE sale_id=%s", (uid,)
    ).fetchone()
    if existing["fitting_id"] != fitting:
        raise Failure(409, "request_key_reused")
