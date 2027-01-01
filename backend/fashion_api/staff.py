"""Staff bootstrap with a dedicated provider token.

Identity comes from the signature and pinned issuer. Selecting a store requires
an active link and membership. Email and mutable metadata never grant access.
"""

import hmac
import math
from base64 import urlsafe_b64encode
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from typing import Annotated
from uuid import UUID

import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from fastapi import APIRouter, Depends
from starlette.middleware.cors import CORSMiddleware

from . import contracts as types
from .access import Bearer, Failure, Key, digest, transaction

# datetime.UTC only exists on Python 3.11+; this backend must run on 3.10.
UTC = timezone.utc  # noqa: UP017
ALGORITHM = "ES256"
AUDIENCE = "authenticated"
SUFFIX = "/auth/v1"
PREFIX = "https://"
DOMAIN = b"fashion-vision/staff-session/v1"
MAX_TOKEN = 4096
MAX_SESSION = timedelta(minutes=15)
REQUIRED = ["iss", "aud", "sub", "exp", "iat", "role", "session_id", "is_anonymous"]
UNTRUSTED = frozenset({"jku", "jwk", "x5u", "x5c", "x5t", "x5t#S256", "crit"})
VARIABLES = (
    "FV_STAFF_ISSUER",
    "FV_STAFF_JWT_KID",
    "FV_STAFF_JWT_PUBLIC_KEY",
    "FV_STAFF_TOKEN_KEY",
)


@dataclass(frozen=True)
class StaffIssuer:
    """One pinned asymmetric key for one exact staff issuer."""

    issuer: str
    kid: str
    public_key: ec.EllipticCurvePublicKey
    token_key: bytes = field(repr=False)


@dataclass(frozen=True)
class Identity:
    subject: UUID
    session: UUID
    expires_at: datetime
    issued_at: datetime


class DesktopOrigins:
    """Opt-in browser access for the bundled staff WebView only."""

    paths = frozenset(
        {
            "/v2/memberships",
            "/v2/sessions/select-store",
            "/v2/sessions/current",
            "/v2/sessions/end",
        }
    )

    def __init__(
        self,
        app,
        *,
        outfits=False,
        setup=False,
        desk=False,
        imports=False,
        receiving=False,
        counter=False,
    ):
        self.app = app
        if counter:
            self.paths = self.paths | {
                "/v2/counter/" + name for name in ("view", "basket", "action")
            }
        if receiving:
            self.paths = self.paths | {
                "/v2/receiving/" + name
                for name in ("search", "detail", "action", "label", "differences")
            }
        if imports:
            self.paths = self.paths | {
                "/v2/imports/" + name
                for name in ("upload", "queue", "review", "action")
            }
        if desk:
            self.paths = self.paths | {
                "/v2/desk/overview",
                "/v2/desk/stock-version",
                "/v3/stock/snapshot",
                "/v3/stock/changes",
                "/v2/desk/change",
                "/v2/desk/history",
                "/v2/desk/report",
            }
        if setup:
            from .onboarding import PATHS

            self.paths = self.paths | PATHS
        if outfits:
            self.paths = self.paths | {
                "/v2/outfit-pairs/inspect",
                "/v2/outfit-pairs/publish",
            }
        self.desktop = CORSMiddleware(
            app,
            allow_origins=["https://tauri.localhost"],
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Idempotency-Key", "Content-Type"],
        )

    async def __call__(self, scope, receive, send):
        target = self.desktop if scope.get("path") in self.paths else self.app
        await target(scope, receive, send)


class Branch(types.Model):
    store_id: UUID
    name: str
    staff_role: str


class Directory(types.Model):
    branches: list[Branch]


class Choice(types.Model):
    store_id: UUID


class Grant(types.Model):
    access_token: str
    token_type: str = "bearer"
    store_id: UUID
    staff_role: str
    expires_at: datetime


def configure(environ):
    """Return the staff issuer, or None when the whole block is absent."""
    present = {n: environ[n] for n in VARIABLES if environ.get(n, "").strip()}
    if not present:
        return None
    missing = [n for n in VARIABLES if n not in present]
    if missing:
        raise ValueError("Incomplete staff issuer configuration: " + ", ".join(missing))
    # A raw PEM key legitimately ends with a newline; every other value stays strict.
    padded = [
        n
        for n, v in present.items()
        if (v.rstrip("\n") if n == "FV_STAFF_JWT_PUBLIC_KEY" else v) != v.strip()
    ]
    if padded:
        raise ValueError("Surrounding whitespace in: " + ", ".join(padded))
    issuer = present["FV_STAFF_ISSUER"]
    host = issuer[len(PREFIX) : -len(SUFFIX)]
    if (
        not issuer.startswith(PREFIX)
        or not issuer.endswith(SUFFIX)
        or not host
        or issuer.split() != [issuer]
        or any(c in host for c in "/?#@\\")
    ):
        raise ValueError("The staff issuer must be an exact HTTPS URL ending /auth/v1")
    kid = present["FV_STAFF_JWT_KID"]
    if kid.split() != [kid]:
        raise ValueError("The staff key identifier must be a single opaque word")
    key = _public_key(present["FV_STAFF_JWT_PUBLIC_KEY"])
    try:
        token_key = bytes.fromhex(present["FV_STAFF_TOKEN_KEY"])
    except ValueError as exc:
        raise ValueError("The staff token key must be hex encoded") from exc
    if len(token_key) < 32:
        raise ValueError("A server-only staff token key of 32 bytes or more is needed")
    return StaffIssuer(issuer, kid, key, token_key)


def _public_key(pem):
    try:
        key = load_pem_public_key(pem.replace("\\n", "\n").encode("utf-8"))
    except (ValueError, TypeError) as exc:
        raise ValueError("The staff public key must be a PEM P-256 public key") from exc
    if not isinstance(key, ec.EllipticCurvePublicKey) or not isinstance(
        key.curve, ec.SECP256R1
    ):
        # Every configuration mistake must surface as ValueError to the caller.
        raise ValueError("The staff public key must be a PEM P-256 public key")  # noqa: TRY004
    return key


def _rejected():
    # One generic answer for every verification failure, with nothing echoed.
    return Failure(401, "invalid_token")


def _numeric(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _rejected()
    if isinstance(value, float) and not math.isfinite(value):
        raise _rejected()
    # Bound before float() so a giant integer cannot overflow the conversion.
    if not 0 < value < 1e11:
        raise _rejected()
    return float(value)


def _uuid(value):
    if not isinstance(value, str) or len(value) != 36:
        raise _rejected()
    try:
        parsed = UUID(value)
    except ValueError:
        raise _rejected() from None
    if str(parsed) != value.lower():
        raise _rejected()
    return parsed


def verify(issuer, auth):
    return verified_claims(issuer, auth)[0]


def verified_claims(issuer, auth):
    """Verify against the caller's pinned issuer and key before exposing claims."""
    if auth is None or not auth.credentials:
        raise Failure(401, "authentication_required")
    token = auth.credentials
    if len(token) > MAX_TOKEN or token.count(".") != 2:
        raise _rejected()
    try:
        header = jwt.get_unverified_header(token)
    except (jwt.PyJWTError, ValueError, RecursionError):
        raise _rejected() from None
    if header.get("alg") != ALGORITHM or header.get("kid") != issuer.kid:
        raise _rejected()
    if not UNTRUSTED.isdisjoint(header):
        raise _rejected()
    try:
        claims = jwt.decode(
            token,
            issuer.public_key,
            algorithms=[ALGORITHM],
            audience=AUDIENCE,
            issuer=issuer.issuer,
            leeway=0,
            options={
                "require": REQUIRED,
                "verify_signature": True,
                "verify_exp": True,
                "verify_aud": True,
                "verify_iss": True,
                "strict_aud": True,
            },
        )
    except (jwt.PyJWTError, ValueError, RecursionError):
        raise _rejected() from None
    if not isinstance(claims, dict):
        raise _rejected()
    if claims.get("role") != AUDIENCE or claims.get("is_anonymous") is not False:
        raise _rejected()
    if claims.get("aud") != AUDIENCE or claims.get("iss") != issuer.issuer:
        raise _rejected()
    expiry = _numeric(claims.get("exp"))
    if _numeric(claims.get("iat")) > expiry:
        raise _rejected()
    return Identity(
        _uuid(claims.get("sub")),
        _uuid(claims.get("session_id")),
        datetime.fromtimestamp(expiry, UTC),
        datetime.fromtimestamp(_numeric(claims["iat"]), UTC),
    ), claims


def mint(issuer, who, store_id, key):
    """Derive the opaque branch bearer. Equal input means an equal retry answer."""
    mac = hmac.new(issuer.token_key, DOMAIN, sha256)
    for part in (
        issuer.issuer.encode("utf-8"),
        who.subject.bytes,
        who.session.bytes,
        store_id.bytes,
        key.bytes,
    ):
        mac.update(len(part).to_bytes(4, "big") + part)
    return urlsafe_b64encode(mac.digest()).decode("ascii").rstrip("=")


def device_bootstrap(c):
    """Mark this transaction as the trusted bootstrap path for definer calls."""
    c.execute("SELECT set_config('fv.kind','bootstrap',true)")
    return c


def bootstrap(c, issuer, who, *, reset=False):
    device_bootstrap(c)
    c.execute(
        "SELECT fv.check_staff_proof(%s,%s,%s,%s,%s)",
        (issuer.issuer, who.subject, who.issued_at, who.expires_at, reset),
    )
    return c


def routes(database, issuer, secret, responses, *, setup=False):
    if issuer is not None and hmac.compare_digest(issuer.token_key, secret):
        raise ValueError("The staff token key must differ from the handoff secret")
    router = APIRouter(prefix="/v2", responses=responses)

    def signed_in(auth: Bearer) -> Identity:
        if issuer is None:
            raise Failure(503, "service_unavailable", True)
        return verify(issuer, auth)

    Verified = Annotated[Identity, Depends(signed_in)]
    if setup:
        from .onboarding import routes as setup_routes

        router.include_router(setup_routes(database, issuer, Verified))

    @router.get("/sessions/current")
    def current_branch(auth: Bearer) -> Branch:
        with transaction(database, auth, ("staff",)) as c:
            row = c.execute(
                "SELECT id AS store_id,name,fv.staff_role() AS staff_role FROM fv.store"
            ).fetchone()
            if not row or not row["staff_role"]:
                raise Failure(403, "access_denied")
            return Branch(**row)

    @router.post("/sessions/end", status_code=204)
    def end_session(auth: Bearer, body: types.Empty):
        with transaction(database, auth, ("staff",)) as c:
            c.execute("SELECT fv.end_staff_session(%s)", (digest(auth.credentials),))

    @router.get("/memberships")
    def memberships(who: Verified) -> Directory:
        """Branches this pre-linked staff account may select, with its role."""
        with transaction(database) as c:
            rows = (
                bootstrap(c, issuer, who)
                .execute(
                    "SELECT * FROM fv.staff_memberships(%s,%s)",
                    (issuer.issuer, who.subject),
                )
                .fetchall()
            )
            return Directory(branches=rows)

    @router.post("/sessions/select-store")
    def select_store(body: Choice, who: Verified, key: Key) -> Grant:
        """Exchange a verified staff token for one short opaque branch session."""
        now = datetime.now(UTC)
        ends = min(who.expires_at, now + MAX_SESSION)
        if ends <= now:
            raise _rejected()
        token = mint(issuer, who, body.store_id, key)
        with transaction(database) as c:
            row = (
                bootstrap(c, issuer, who)
                .execute(
                    "SELECT * FROM fv.start_staff_session(%s,%s,%s,%s,%s,%s)",
                    (
                        issuer.issuer,
                        who.subject,
                        body.store_id,
                        digest(token),
                        ends,
                        key,
                    ),
                )
                .fetchone()
            )
            return Grant(
                access_token=token,
                store_id=row["store_id"],
                staff_role=row["staff_role"],
                expires_at=row["expires_at"],
            )

    return router
