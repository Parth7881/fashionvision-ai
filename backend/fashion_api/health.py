"""Single-process ASGI health and bounded operational metrics."""

import os
import secrets
import threading
import time

from fastapi import Request, Response

from .access import Failure, transaction


def probe(db):
    with transaction(dict(db, connect_timeout=2)) as c:
        c.execute("SET LOCAL statement_timeout='1s'")
        return c.execute("""SELECT * FROM fv.service_health()
            WHERE NOT pg_is_in_recovery() AND current_setting('transaction_read_only')='off'
            AND to_regclass('fv.customer_visit') IS NOT NULL""").fetchone()


class Traffic:
    def __init__(self, app, state):
        self.app = app
        self.state = state

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith(
            ("/v1/", "/v2/", "/v3/", "/try-on")
        ):
            return await self.app(scope, receive, send)
        start = time.monotonic()
        status = 500

        async def record(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        lock, values = self.state
        with lock:
            values["inflight"] += 1
        try:
            await self.app(scope, receive, record)
        except BaseException:
            status = 500
            raise
        finally:
            with lock:
                values["inflight"] -= 1
                values["requests_total"] += 1
                values["errors_total"] += int(status >= 500)
                values["slow_total"] += int(time.monotonic() - start >= 1)


def install(app, db, preview_build=None):
    lock = threading.Lock()
    values = {"inflight": 0, "requests_total": 0, "errors_total": 0, "slow_total": 0}
    app.add_middleware(Traffic, state=(lock, values))
    secret = os.environ.get("FV_METRICS_TOKEN", "")

    def check():
        try:
            return probe(db)
        except Failure:
            return None

    @app.get("/health/live", include_in_schema=False)
    async def live():
        return Response(status_code=204)

    @app.get("/health/ready", include_in_schema=False)
    def ready():
        return Response(status_code=200 if check() else 503)

    @app.get("/internal/metrics", include_in_schema=False)
    def metrics(request: Request):
        supplied = request.headers.getlist("authorization")
        if (
            len(secret) < 32
            or len(supplied) != 1
            or not secrets.compare_digest(
                supplied[0].encode(), ("Bearer " + secret).encode()
            )
        ):
            return Response(status_code=404)
        with lock:
            sample = values.copy()
        result = check()
        sample["ready"] = int(bool(result))
        if result:
            sample["expiry_stale"] = result["stale"]
            sample["expiry_oldest_seconds"] = result["oldest"]
            # Missing watch metrics page independently. Checkout readiness must
            # not depend on optional rendering or a slow inventory inspection.
            try:
                with transaction(dict(db, connect_timeout=2)) as c:
                    c.execute("SET LOCAL statement_timeout='1s'")
                    watches = c.execute(
                        "SELECT * FROM fv.scheduled_health(%s::bytea)", (preview_build,)
                    ).fetchone()
                sample.update(watches)
            except Failure:
                pass
        return Response(
            "".join(f"fv_{key} {v}\n" for key, v in sample.items()),
            media_type="text/plain; version=0.0.4",
        )
