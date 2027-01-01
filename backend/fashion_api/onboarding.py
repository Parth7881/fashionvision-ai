"""Subject-bound invitations. Owner offers originate outside the HTTP API."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter

from . import staff
from .access import Bearer, Failure, transaction
from .contracts import Empty, Model

PATHS = frozenset(
    "/v2/setup/" + end
    for end in ("inbox", "accept", "offers", "invite", "cancel", "end-access")
)


class Selection(Model):
    id: UUID


class Invitation(Model):
    recipient: UUID
    role: Literal["cashier", "catalogue_editor"]


class Sent(Invitation):
    id: UUID
    expires_at: datetime


class Offer(Selection):
    name: str
    branch: UUID | None
    role: Literal["owner", "catalogue_editor", "cashier"]
    expires_at: datetime


class Inbox(staff.Directory):
    staff_id: UUID
    offers: list[Offer]


class Accepted(Model):
    store_id: UUID


def routes(database, issuer, Verified):
    router = APIRouter(prefix="/setup")

    @router.get("/inbox")
    def inbox(who: Verified) -> Inbox:
        with transaction(database) as c:
            args = (issuer.issuer, who.subject)
            state = (
                staff.bootstrap(c, issuer, who)
                .execute("SELECT fv.staff_inbox(%s,%s) AS state", args)
                .fetchone()["state"]
            )
            branches = (
                c.execute("SELECT * FROM fv.staff_memberships(%s,%s)", args).fetchall()
                if state["linked"]
                else []
            )
            return Inbox(
                staff_id=who.subject, branches=branches, offers=state["offers"]
            )

    @router.post("/accept")
    def accept(who: Verified, body: Selection) -> Accepted:
        with transaction(database) as c:
            shop = (
                staff.bootstrap(c, issuer, who)
                .execute(
                    "SELECT fv.accept_offer(%s,%s,%s,%s) AS shop",
                    (issuer.issuer, who.subject, body.id, who.expires_at),
                )
                .fetchone()["shop"]
            )
            if shop is None:
                raise Failure(409, "offer_unavailable")
            return Accepted(store_id=shop)

    def manage(auth, recipient=None, role=None, cancel=None):
        with transaction(database, auth, ("staff",)) as c:
            rows = c.execute(
                "SELECT fv.manage_offers(%s,%s,%s,%s) AS rows",
                (issuer.issuer, recipient, role, cancel),
            ).fetchone()["rows"]
            if rows is None:
                raise Failure(409, "offer_unavailable")
            return [Sent.model_validate(row) for row in rows]

    @router.get("/offers")
    def offers(auth: Bearer) -> list[Sent]:
        return manage(auth)

    @router.post("/invite")
    def invite(auth: Bearer, body: Invitation) -> list[Sent]:
        return manage(auth, body.recipient, body.role)

    @router.post("/cancel")
    def cancel(auth: Bearer, body: Selection) -> list[Sent]:
        return manage(auth, cancel=body.id)

    @router.post("/end-access", status_code=204)
    def end_access(who: Verified, body: Empty):
        """Revoke own branch tokens. Never accepts a target from the request."""
        with transaction(database) as c:
            staff.bootstrap(c, issuer, who, reset=True)

    return router
