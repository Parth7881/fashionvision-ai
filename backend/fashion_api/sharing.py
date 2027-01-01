"""QR handoff for catalogued looks. No image or identity is embedded in a token."""

import hmac
from datetime import datetime
from uuid import UUID

from fastapi import Request, Response
from pydantic import Field

from .access import Bearer, Failure, Key, digest, transaction
from .contracts import Empty, Model, Shortlist
from .fittings import refresh

COOKIE = "__Host-fv-reservation"


class Claim(Model):
    token: str = Field(pattern=r"^[0-9a-f]{64}$")


class Handoff(Claim):
    valid_for_seconds: int = 60
    expires_at: datetime


class Reservation(Model):
    status: str = "reserved"


class Saved(Model):
    shortlist_id: UUID


class History(Model):
    shortlist_ids: list[UUID]


def routes(api, database, secret):
    @api.post("/shortlists/{shortlist_id}/handoff")
    def issue(shortlist_id: UUID, body: Empty, auth: Bearer, key: Key) -> Handoff:
        with transaction(database, auth, ("device",)) as c:
            if not c.execute(
                "SELECT 1 FROM fv.shortlist WHERE id=%s", (shortlist_id,)
            ).fetchone():
                raise Failure(404, "shortlist_unavailable")
            token = hmac.digest(
                secret, b"fv-handoff-v1" + shortlist_id.bytes + key.bytes, "sha256"
            ).hex()
            row = c.execute(
                "SELECT fv.issue_handoff(%s,%s) AS deadline",
                (shortlist_id, digest(token)),
            ).fetchone()
            return Handoff(token=token, expires_at=row["deadline"])

    @api.post("/claims")
    def reserve(body: Claim, response: Response, key: Key) -> Reservation:
        # An independent random browser key allows an interrupted POST to recover its cookie.
        browser = hmac.digest(
            secret, b"fv-browser-v1" + bytes.fromhex(body.token) + key.bytes, "sha256"
        ).hex()
        with transaction(database) as c:
            ok = c.execute(
                "SELECT fv.reserve_claim(%s,%s) AS ok",
                (digest(body.token), digest(browser)),
            ).fetchone()
            if not ok["ok"]:
                raise Failure(409, "claim_unavailable")
        response.set_cookie(
            COOKIE,
            browser,
            max_age=600,
            path="/",
            secure=True,
            httponly=True,
            samesite="strict",
        )
        return Reservation()

    @api.post("/claims/complete")
    def complete(body: Empty, request: Request, auth: Bearer) -> Saved:
        with transaction(database, auth, ("shopper",)) as c:
            cookie = request.cookies.get(COOKIE)
            if not cookie:
                raise Failure(409, "claim_unavailable")
            row = c.execute(
                "SELECT fv.complete_claim(%s) AS id", (digest(cookie),)
            ).fetchone()
            if not row["id"]:
                raise Failure(409, "claim_unavailable")
            return Saved(shortlist_id=row["id"])

    @api.get("/me/shortlists")
    def history(auth: Bearer) -> History:
        with transaction(database, auth, ("shopper",)) as c:
            return History(
                shortlist_ids=[
                    r["id"] for r in c.execute("SELECT fv.saved_ids() AS id")
                ]
            )

    @api.get("/me/shortlists/{shortlist_id}")
    def saved(shortlist_id: UUID, auth: Bearer) -> Shortlist:
        with transaction(database, auth, ("shopper",)) as c:
            return refresh(
                c.execute("SELECT * FROM fv.saved_list(%s)", (shortlist_id,)).fetchone()
            )
