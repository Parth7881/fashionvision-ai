"""Supervised try-on production routes. No device authority to upload or review."""

from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import Field, StrictBool

from . import contracts as t
from .access import Bearer, Failure, Key, transaction
from .preview_media import MAX_INPUT, prepare_still
from .try_review import decide, pending
from .try_sessions import claim, device_action, intake, remove, require, viewer
from .try_worker import advance, original


class Pair(t.Current):
    display_version: t.Revision
    look_id: UUID | None = None
    action: Literal["open", "status", "confirm", "close"]
    match: str | None = Field(default=None, pattern="^[0-9]{6}$")


class Code(t.Model):
    code: str = Field(pattern="^[a-f0-9]{64}$")


class Decision(t.Model):
    id: UUID
    binding: str = Field(pattern="^[a-f0-9]{64}$")
    checks: dict[str, StrictBool] = Field(min_length=1, max_length=7)


class Known(t.Model):
    known: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")


def access(auth):
    if not auth or len(auth.credentials) != 64:
        raise Failure(401, "missing_viewer")
    return auth.credentials


def check_release_schema(db):
    # A 025-only server would still honor the old global enable flag.
    with transaction(db) as c:
        if not c.execute("""SELECT 1 AS ok WHERE
            to_regclass('fv.try_release') IS NOT NULL AND to_regclass('fv.try_tick') IS NOT NULL
            AND EXISTS(SELECT FROM pg_catalog.pg_trigger WHERE tgrelid='fv.try_visit'::regclass
              AND tgname='fence_pairing' AND tgenabled IN ('O','A'))""").fetchone():
            raise ValueError("Paired release controls require migration 026")


def routes(db, runtime, responses):
    from .try_vault import Runtime

    if isinstance(runtime, Runtime):
        options = db.get("options", "")
        db = dict(db, options=f"{options} -c fv.preview_build={runtime.build}".strip())
    router = APIRouter(responses=responses, tags=["Paired try-on"])

    @router.post("/v2/fittings/{fid}/pair")
    def pair(fid: UUID, body: Pair, auth: Bearer, key: Key):
        return device_action(db, runtime, auth, fid, key, body)

    @router.get("/try-on", include_in_schema=False)
    def site():
        return Response(
            Path(__file__).with_name("try_on.html").read_bytes(),
            media_type="text/html",
            headers={
                "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src 'self'; img-src blob: data:",
                "X-Content-Type-Options": "nosniff",
                "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
                "X-Robots-Tag": "noindex, nofollow, noarchive",
            },
        )

    @router.get("/try-on/client.js", include_in_schema=False)
    def client():
        return Response(
            Path(__file__).with_name("try_on.js").read_bytes(),
            media_type="text/javascript",
            headers={"X-Content-Type-Options": "nosniff"},
        )

    @router.post("/try-on/claim")
    def connect(body: Code):
        return claim(db, body.code)

    @router.get("/try-on/original/{look}")
    def tee(auth: Bearer, look: UUID):
        return Response(
            original(db, runtime, access(auth), look), media_type="image/png"
        )

    @router.post(
        "/try-on/upload/{look}",
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {
                    k: {"schema": {"type": "string", "format": "binary"}}
                    for k in ("image/jpeg", "image/png")
                },
            }
        },
    )
    async def upload(request: Request, look: UUID, auth: Bearer):
        token = access(auth)
        mode = request.headers.get("x-preview-consent")
        require(mode in ("adult-private-reviewed-v1", "adult-shared-reviewed-v1"))
        shared = mode == "adult-shared-reviewed-v1"
        n = request.headers.get("content-length", "")
        if (
            not n.isdecimal()
            or len(n) > 8
            or not 0 < int(n) <= MAX_INPUT
            or request.headers.get("content-type") not in ("image/jpeg", "image/png")
            or request.headers.get("content-encoding")
        ):
            raise Failure(413, "invalid_media")

        def preflight():
            with viewer(db, token) as (_, visit):
                require(visit["stage"] == "connected" and visit["shared"] == shared)

        await run_in_threadpool(preflight)
        buf = bytearray()
        async for chunk in request.stream():
            if len(buf) + len(chunk) > int(n):
                raise Failure(413, "invalid_media")
            buf.extend(chunk)
        require(len(buf) == int(n))

        def save():
            try:
                clean = prepare_still(bytes(buf))
            except ValueError:
                raise Failure(422, "invalid_media") from None
            with viewer(db, token) as (c, visit):
                return intake(c, visit, runtime, look, shared, clean)

        return await run_in_threadpool(save)

    @router.post("/try-on/advance")
    def poll(auth: Bearer):
        return advance(db, runtime, access(auth))

    @router.post("/try-on/visible")
    def visible(auth: Bearer):
        from .try_sessions import choose

        with viewer(db, access(auth)) as (c, t):
            require(t["stage"] == "ready")
            choose(c, t)
            return {"stage": "ready"}

    @router.post("/try-on/withdraw")
    def withdraw(auth: Bearer):
        with viewer(db, access(auth), closing=True) as (c, t):
            remove(c, t)
        return {"stage": "closed"}

    @router.post("/try-on/review/next")
    def queue(auth: Bearer, body: Known | None = None):
        return pending(db, runtime, auth, body.known if body else None)

    @router.post("/try-on/review/decision")
    def verdict(auth: Bearer, body: Decision):
        return decide(db, auth, body)

    return router
