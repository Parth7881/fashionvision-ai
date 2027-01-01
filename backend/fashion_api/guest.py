"""Private, temporary catalogue access. A scanned link is never read authority."""

import hmac
import re
import secrets
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import Field

from . import contracts as t
from . import fittings, manual
from .access import Bearer, Failure, Key, digest, transaction

COOKIE = "__Host-fv-guest"
Version = Annotated[int, Query(ge=1, le=2147483647)]
ROOT = Path(__file__).parent
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "X-Robots-Tag": "noindex, nofollow, noarchive",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


class Issue(t.Current):
    display_version: t.Revision


class Ticket(t.Model):
    pass_id: UUID
    expires: datetime
    qr: str = Field(max_length=100000)


class Match(t.Model):
    stage: Literal["issued", "pending", "approved", "closed"]
    reservation_id: UUID | None
    match_code: str | None
    expires: datetime


class Decision(Issue):
    pass_id: UUID
    fitting_id: UUID
    action: Literal["approve", "reject"]


class Reserve(t.Model):
    token: str = Field(pattern="^[a-f0-9]{64}$")


class Bound(t.Model):
    reservation_id: UUID


class Visit(t.Model):
    reservation_id: UUID
    expires: datetime
    stock_revision: str
    looks: list[t.Look] = Field(min_length=1, max_length=10)


def check_release(db, *, accounts=False):
    for ext in ("css", "html", "js"):
        if not (ROOT / ("guest." + ext)).read_bytes().strip():
            raise RuntimeError("Guest web asset missing")
    required = (
        "guest_issue(uuid,integer,integer,uuid,bytea)",
        "guest_device_status(uuid,integer,integer,uuid,uuid,text,uuid)",
        "guest_reserve(bytea,bytea,text)",
        "guest_visit(bytea,uuid)",
        "guest_status(bytea)",
    )
    if accounts:
        required += (
            "customer_verify(bytea,bytea,bytea,text,uuid,timestamptz)",
            "customer_save(bytea,bytea,uuid,uuid,text)",
            "customer_detail(bytea,uuid)",
            "customer_remove(bytea,uuid,integer,uuid)",
        )
    with transaction(db) as c:
        for signature in required:
            if not c.execute(
                "SELECT has_function_privilege(to_regprocedure(%s),'EXECUTE') AS ready",
                ("fv." + signature,),
            ).fetchone()["ready"]:
                raise RuntimeError("Guest visit migration required")


def routes(db, secret, origin, responses, provider=None):
    if (
        not re.fullmatch(
            r"https://[a-z0-9](?:[a-z0-9.-]{0,110}[a-z0-9])?(?::[1-9][0-9]{0,4})?",
            origin,
        )
        or ".." in origin
        or (
            ":" in origin[8:]
            and (int(origin.rsplit(":", 1)[1]) > 65535 or origin.endswith(":443"))
        )
    ):
        raise ValueError("A canonical HTTPS guest origin is required")
    import cv2

    from .try_sessions import qr

    api = APIRouter(responses=responses)

    def asset(name):
        return (ROOT / ("guest." + name)).read_bytes()

    def proof(purpose, value):
        return hmac.digest(
            secret, f"fv-guest-1/{purpose}/{value}".encode(), "sha256"
        ).hex()

    def browser(request, write=False):
        if (
            request.headers.get("x-fv-guest") != "1"
            or request.headers.get("authorization") is not None
            or request.headers.get("sec-fetch-site", "same-origin") != "same-origin"
            or request.headers.get("origin", None if write else origin) != origin
            or request.url.netloc != origin[8:]
        ):
            raise Failure(403, "access_denied")

    def binding(request):
        browser(request)
        cookie = request.cookies.get(COOKIE, "")
        if not re.fullmatch("[a-f0-9]{64}", cookie):
            raise Failure(401, "guest_unavailable")
        return digest(cookie)

    @api.get("/claim", include_in_schema=False)
    @api.get("/visits/{visit_id}", include_in_schema=False)
    def shell():
        html = asset("html")
        if provider is not None:
            html = html.replace(b"<body>", b'<body data-accounts="on">')
        return HTMLResponse(html, headers=HEADERS)

    @api.get("/guest.js", include_in_schema=False)
    def script():
        return Response(asset("js"), media_type="text/javascript", headers=HEADERS)

    @api.get("/guest.css", include_in_schema=False)
    def style():
        return Response(asset("css"), media_type="text/css", headers=HEADERS)

    @api.post("/v3/fittings/{fitting_id}/handoffs")
    def issue(fitting_id: UUID, body: Issue, auth: Bearer, key: Key) -> Ticket:
        with manual.device(db, auth) as c:
            fittings.current(c, fitting_id, body.revision)
            # Reproducible for a lost reply. Try alternative masks via distinct
            # payloads only if OpenCV cannot read back the generated bitmap.
            for attempt in range(5):
                token = proof(
                    "issue",
                    f"{fitting_id}/{body.revision}/{body.display_version}/{key}/{attempt}",
                )
                try:
                    png = qr(origin + "/claim#" + token)
                except cv2.error:
                    png = None
                if png:
                    break
            else:
                raise Failure(503, "qr_unavailable", True)
            row = c.execute(
                "SELECT * FROM fv.guest_issue(%s,%s,%s,%s,%s)",
                (fitting_id, body.revision, body.display_version, key, digest(token)),
            ).fetchone()
            return Ticket(**row, qr=png)

    @api.get("/v3/fittings/{fitting_id}/handoffs/{pass_id}")
    def device_status(
        fitting_id: UUID,
        pass_id: UUID,
        revision: Version,
        display_version: Version,
        auth: Bearer,
    ) -> Match:
        with manual.device(db, auth) as c:
            return Match.model_validate(
                c.execute(
                    "SELECT * FROM fv.guest_device_status(%s,%s,%s,%s)",
                    (fitting_id, revision, display_version, pass_id),
                ).fetchone()
            )

    @api.post("/v3/reservations/{reservation_id}/decision")
    def decide(reservation_id: UUID, body: Decision, auth: Bearer, key: Key) -> Match:
        with manual.device(db, auth) as c:
            return Match.model_validate(
                c.execute(
                    "SELECT * FROM fv.guest_device_status(%s,%s,%s,%s,%s,%s,%s)",
                    (
                        body.fitting_id,
                        body.revision,
                        body.display_version,
                        body.pass_id,
                        reservation_id,
                        body.action,
                        key,
                    ),
                ).fetchone()
            )

    @api.post("/v3/guest/reservations")
    def reserve(body: Reserve, request: Request, response: Response, key: Key) -> Bound:
        browser(request, True)
        if key.version != 4:
            raise Failure(422, "invalid_input")
        cookie = proof("browser", f"{body.token}/{key}")
        with transaction(db) as c:
            row = c.execute(
                "SELECT fv.guest_reserve(%s,%s,%s) AS reservation_id",
                (
                    digest(body.token),
                    digest(cookie),
                    f"{secrets.randbelow(1000000):06d}",
                ),
            ).fetchone()
        response.set_cookie(
            COOKIE,
            cookie,
            secure=True,
            httponly=True,
            samesite="strict",
            path="/",
            max_age=600,
        )
        return Bound.model_validate(row)

    @api.get("/v3/guest/status")
    def guest_status(request: Request) -> Match:
        bh = binding(request)
        with transaction(db) as c:
            row = c.execute("SELECT * FROM fv.guest_status(%s)", (bh,)).fetchone()
            if not row:
                raise Failure(404, "guest_unavailable")
            return Match.model_validate(row)

    @api.get("/v3/guest/visit")
    def guest_visit(request: Request, reservation_id: UUID) -> Visit:
        bh = binding(request)
        with transaction(db) as c:
            row = c.execute(
                "SELECT * FROM fv.guest_visit(%s,%s)", (bh, reservation_id)
            ).fetchone()
            if not row:
                raise Failure(404, "guest_unavailable")
            # Even a legacy matched label must not advertise unavailable stock.
            result = fittings.refresh({**row, "outfit_version": True})
            return Visit(
                reservation_id=reservation_id,
                expires=row["expires"],
                stock_revision=str(result.current_stock_revision),
                looks=result.looks,
            )

    if provider is not None:
        from . import customer

        customer.mount(api, db, provider, browser, binding, shell)
    return api
