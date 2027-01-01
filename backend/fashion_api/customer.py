"""Owner-only catalogue visits. No provider tokens or email addresses reach history."""

import hmac
import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal
from uuid import UUID

import httpx
from fastapi import Request, Response
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import Field, field_validator

from . import contracts as t
from . import fittings, staff
from .access import Failure, Key, digest, transaction
from .guest import COOKIE as GUEST

COOKIE = "__Host-fv-account"
CODE_SECONDS = 300
SESSION_SECONDS = 900
ROOT = "/v3/account"
TOKEN = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class Provider:
    pins: staff.StaffIssuer
    publishable: str = field(repr=False)
    transport: httpx.BaseTransport | None = field(default=None, repr=False)

    def post(self, path, body):
        try:
            with httpx.Client(
                transport=self.transport,
                trust_env=False,
                follow_redirects=False,
                timeout=5,
            ) as client:
                resp = client.post(
                    self.pins.issuer + path,
                    json=body,
                    headers={"apikey": self.publishable},
                )
        except httpx.HTTPError:
            raise Failure(503, "identity_unavailable", True) from None
        if resp.status_code == 429:
            raise Failure(429, "try_later", True)
        if resp.status_code in (400, 422):
            if path == "/otp":
                return None  # Do not disclose registration status.
            raise Failure(401, "code_unavailable")
        if resp.status_code != 200 or len(resp.content) > 65536:
            raise Failure(503, "identity_unavailable", True)
        try:
            return resp.json()
        except (ValueError, RecursionError):
            raise Failure(503, "identity_unavailable") from None

    def verify(self, email, code):
        raw = self.post("/verify", {"email": email, "token": code, "type": "email"})
        try:
            token = raw["access_token"]
            if not isinstance(token, str):
                raise TypeError
            identity, claims = staff.verified_claims(
                self.pins,
                HTTPAuthorizationCredentials(scheme="Bearer", credentials=token),
            )
            if (
                claims.get("email") != email
                or raw["user"]["id"] != str(identity.subject)
                or raw["user"]["email"] != email
                or not raw["user"].get("email_confirmed_at")
            ):
                raise ValueError
            return identity
        except (
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            Failure,
            OverflowError,
        ):
            raise Failure(401, "code_unavailable") from None


def configure(env):
    names = {n: n.replace("FV_STAFF_", "FV_CUSTOMER_") for n in staff.VARIABLES}
    pub = env.get("FV_CUSTOMER_PUBLISHABLE_KEY", "")
    if not pub and not any(env.get(n) for n in names.values()):
        return None
    pins = staff.configure({n: env.get(v, "") for n, v in names.items()})
    if (
        not pins
        or not re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co/auth/v1", pins.issuer)
        or not re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]{16,200}", pub)
        or pins.issuer == env.get("FV_STAFF_ISSUER")
    ):
        raise ValueError(
            "Separate customer Supabase issuer and publishable key required"
        )
    return Provider(pins, pub)


class Address(t.Model):
    email: str = Field(min_length=5, max_length=254)

    @field_validator("email")
    @classmethod
    def clean(cls, v):
        v = v.strip().lower()
        if (
            not re.fullmatch(
                r"[a-z0-9!#$%&'*+/=?^_{}|~.-]{1,64}@[a-z0-9.-]+\.[a-z]{2,63}", v
            )
            or v.startswith(".")
            or ".@" in v
            or ".." in v
            or any(
                not s or len(s) > 63 or s.startswith("-") or s.endswith("-")
                for s in v.split("@")[1].split(".")
            )
        ):
            raise ValueError("Invalid email")
        return v


class Begin(Address):
    purpose: Literal["login", "register"]


class Verify(Address):
    code: str = Field(pattern=r"^[0-9]{6}$")


class Session(t.Model):
    stage: Literal["signed_out", "code", "verified"]
    label: str | None = None
    expires: datetime | None = None
    csrf: str | None = None
    automatic: bool = False


class Scope(t.Model):
    mode: Literal["once", "also_future", "automatic"]


class Receipt(t.Model):
    visit_id: UUID


class Summary(t.Model):
    id: UUID
    saved_at: datetime
    brand: str
    garment: str
    items: int
    favourite: bool
    version: int


class Page(t.Model):
    visits: list[Summary]
    next_cursor: str | None


class Version(t.Model):
    version: t.Revision


class Edit(Version):
    note: str = Field(max_length=400)
    favourite: bool = Field(strict=True)

    @field_validator("note")
    @classmethod
    def clean(cls, value):
        if any(ord(c) < 32 and c not in "\n\t" for c in value):
            raise ValueError("Invalid note")
        return value.strip()


class Detail(Edit):
    id: UUID
    saved_at: datetime
    stock_revision: str
    looks: list[t.Look]


class Remove(Version):
    confirm: Literal["delete"]


class Removed(t.Model):
    removed: bool


def mount(api, db, provider, browser, binding, shell):
    api.add_api_route("/account", shell, include_in_schema=False)
    api.add_api_route("/account/access", shell, include_in_schema=False)
    api.add_api_route("/account/visits/{visit_id}",shell,include_in_schema=False)

    def proof(domain, value):
        return hmac.digest(
            provider.pins.token_key,
            ("customer/v1/" + domain + "/" + value).encode(),
            "sha256",
        ).hex()

    def guard(request, *, initial=False):
        browser(request, request.method == "POST")
        raw = request.cookies.get(COOKIE, "")
        if not TOKEN.fullmatch(raw):
            if initial:
                return None
            raise Failure(401, "sign_in_required")
        if not initial:
            header = request.headers.get("x-fv-csrf", "")
            if not TOKEN.fullmatch(header) or not hmac.compare_digest(
                proof("csrf", raw), header
            ):
                raise Failure(403, "access_denied")
        return digest(raw)

    def state(raw):
        if raw and TOKEN.fullmatch(raw):
            with transaction(db) as c:
                row = c.execute(
                    "SELECT * FROM fv.customer_state(%s)", (digest(raw),)
                ).fetchone()
            if row:
                return Session(
                    stage="verified" if row["verified"] else "code",
                    label=row["label"],
                    expires=row["expires"],
                    csrf=proof("csrf", raw),
                    automatic=row["automatic"],
                )
        return Session(stage="signed_out")

    def limit(name, value, cap, period):
        with transaction(db) as c:
            ok = c.execute(
                "SELECT fv.customer_throttle(%s,%s,%s) AS ok",
                (digest(proof(name, value)), cap, period),
            ).fetchone()["ok"]
        if not ok:
            raise Failure(429, "try_later", True)

    def set_cookie(response, raw, seconds):
        response.set_cookie(
            COOKIE,
            raw,
            max_age=seconds,
            secure=True,
            httponly=True,
            samesite="strict",
            path="/",
        )

    @api.get(ROOT + "/session")
    def session(request: Request) -> Session:
        browser(request)
        return state(request.cookies.get(COOKIE))

    @api.post(ROOT + "/code")
    def start(body: Begin, request: Request, response: Response) -> Session:
        old = guard(request, initial=True)
        # A shared proxy may tighten this global budget. Per-address limits are separate.
        limit("send", "global", 120, 60)
        limit("resend", body.email, 1, 60)
        limit("address", body.email, 5, 3600)
        raw = secrets.token_hex(32)
        address = digest(proof("email", body.email))
        local, host = body.email.split("@")
        label = local[:1] + "•••@" + host
        with transaction(db) as c:
            c.execute(
                "SELECT fv.customer_start(%s,%s,%s,%s)",
                (old, digest(raw), address, label),
            )
        provider.post(
            "/otp", {"email": body.email, "create_user": body.purpose == "register"}
        )
        set_cookie(response, raw, CODE_SECONDS)
        return state(raw)

    @api.post(ROOT + "/verify")
    def verify(body: Verify, request: Request, response: Response) -> Session:
        old = guard(request)
        limit("verify", body.email, 10, 900)
        address = digest(proof("email", body.email))
        with transaction(db) as c:
            ok = c.execute(
                "SELECT fv.customer_attempt(%s,%s) AS ok", (old, address)
            ).fetchone()["ok"]
        if not ok:
            raise Failure(401, "code_unavailable")
        who = provider.verify(body.email, body.code)
        raw = secrets.token_hex(32)
        with transaction(db) as c:
            c.execute(
                "SELECT fv.customer_verify(%s,%s,%s,%s,%s,%s)",
                (
                    old,
                    address,
                    digest(raw),
                    provider.pins.issuer,
                    who.subject,
                    who.expires_at,
                ),
            )
        set_cookie(response, raw, SESSION_SECONDS)
        return state(raw)

    @api.post(ROOT + "/logout")
    def end(request: Request, response: Response, body: t.Empty) -> Session:
        token = guard(request)
        b = request.cookies.get(GUEST, "")
        with transaction(db) as c:
            c.execute(
                "SELECT fv.customer_end(%s,%s,false)",
                (token, digest(b) if TOKEN.fullmatch(b) else None),
            )
        for name in [COOKIE, GUEST]:
            response.delete_cookie(
                name, secure=True, httponly=True, samesite="strict", path="/"
            )
        return Session(stage="signed_out")

    @api.post(ROOT + "/disable-auto-save")
    def disable(request: Request, body: t.Empty) -> Session:
        token = guard(request)
        with transaction(db) as c:
            c.execute("SELECT fv.customer_end(%s,NULL,true)", (token,))
        return state(request.cookies.get(COOKIE))

    @api.post("/v3/reservations/{reservation_id}/save")
    def save(reservation_id: UUID, request: Request, body: Scope, key: Key) -> Receipt:
        token = guard(request)
        b = binding(request)
        with transaction(db) as c:
            c.execute(
                "SELECT fv.customer_save(%s,%s,%s,%s,%s)",
                (token, b, reservation_id, key, body.mode),
            )
        return Receipt(visit_id=reservation_id)

    @api.get(ROOT + "/visits")
    def history(request: Request, cursor: str | None = None) -> Page:
        token = guard(request)
        if cursor is not None and (
            not re.fullmatch("[1-9][0-9]{0,18}", cursor) or int(cursor) > 2**63 - 1
        ):
            raise Failure(422, "invalid_input")
        with transaction(db) as c:
            rows = c.execute(
                "SELECT * FROM fv.customer_page(%s,%s)",
                (token, int(cursor) if cursor else None),
            ).fetchall()
        more = str(rows[9]["pos"]) if len(rows) > 10 else None
        return Page(
            visits=[
                Summary(**{k: v for k, v in r.items() if k != "pos"}) for r in rows[:10]
            ],
            next_cursor=more,
        )

    base = ROOT + "/visits/{visit_id}"

    @api.get(base)
    def detail(visit_id: UUID, request: Request) -> Detail:
        token = guard(request)
        with transaction(db) as c:
            row = c.execute(
                "SELECT * FROM fv.customer_detail(%s,%s)", (token, visit_id)
            ).fetchone()
        if not row:
            raise Failure(404, "visit_unavailable")
        current = fittings.refresh({**row, "outfit_version": True})
        return Detail(
            id=visit_id,
            saved_at=row["saved_at"],
            note=row["note"],
            favourite=row["favourite"],
            version=row["version"],
            stock_revision=str(current.current_stock_revision),
            looks=current.looks,
        )

    @api.post(base + "/edit")
    def edit(visit_id: UUID, request: Request, body: Edit) -> Version:
        token = guard(request)
        with transaction(db) as c:
            n = c.execute(
                "SELECT fv.customer_edit(%s,%s,%s,%s,%s) AS n",
                (token, visit_id, body.version, body.note, body.favourite),
            ).fetchone()["n"]
        return Version(version=n)

    @api.post(base + "/delete")
    def remove(visit_id: UUID, request: Request, body: Remove, key: Key) -> Removed:
        token = guard(request)
        with transaction(db) as c:
            removed = c.execute(
                "SELECT fv.customer_remove(%s,%s,%s,%s) AS ok",
                (token, visit_id, body.version, key),
            ).fetchone()["ok"]
        if not removed:
            raise Failure(409, "claim_unavailable")
        return Removed(removed=True)

    @api.get(base + "/deletions/{operation}")
    def recovery(visit_id: UUID, operation: UUID, request: Request) -> Removed:
        token = guard(request)
        with transaction(db) as c:
            row = c.execute(
                "SELECT fv.customer_removed(%s,%s,%s) AS ok",
                (token, visit_id, operation),
            ).fetchone()
        return Removed(removed=row["ok"])
