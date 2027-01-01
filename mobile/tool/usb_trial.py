"""Opt-in supervised test aid for the USB pilot. FV_USB_TRIAL=1 only.

Four physical Android cases run serially inside one supervised session against
the disposable cluster and the real staff issuer: abandon, expire, revoke and
retry. Nothing here is deployed and no route is added: usb_pilot.py asks for
wrap() only when the operator sets FV_USB_TRIAL=1, and wrap() checks again.

Control is by file, in the pilot's own TMP folder:

    arm          one word, one shot, consumed by the request it waits for
    unavailable  while present, fitting and active-fitting answer 503
    events       append-only evidence, emptied at startup

The wrapper is pure ASGI and follows the inner_send pattern of uvicorn's
middleware/message_logger.py: it inspects the http.response.start message only,
so a delay begins after the real handler has already committed its transaction.
Scope, headers, bodies, tokens and identifiers are never copied into evidence;
every recorded line is a fixed word from this module plus an HTTP status.
"""

import asyncio
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row

UTC = timezone.utc  # noqa: UP017
ROOT = Path(__file__).resolve().parents[2]
TMP = ROOT / "tmp" / "fv171"
ARM = TMP / "arm"
UNAVAILABLE = TMP / "unavailable"
EVENTS = TMP / "events"
START = time.monotonic()

# Only these words are accepted, and only from the request each one waits for.
COMMANDS = ("abandon", "expire", "revoke", "retry")
WAITS_FOR = {"enrol": ("abandon", "expire"), "fitting": ("revoke",)}
ABANDON_DELAY = 7.0
ACTIVE_DELAY = 8.0
SHORT_DEVICE = timedelta(seconds=6)
EXPIRE_DEADLINE = 300.0

# The pilot speaks to six endpoints. Anything else is passed straight through.
ENDPOINTS = (
    ("POST", re.compile(r"^/v2/devices/enrol/?$"), "enrol"),
    ("POST", re.compile(r"^/v2/devices/renew/?$"), "renew"),
    ("POST", re.compile(r"^/v2/devices/[^/]+/owner-logout/?$"), "logout"),
    ("GET", re.compile(r"^/v2/device/active-fitting/?$"), "active"),
    ("GET", re.compile(r"^/v1/catalogue"), "catalogue"),
    ("POST", re.compile(r"^/v2/fittings/?$"), "fitting"),
)

WORD = re.compile(r"[^a-z0-9 _-]")
BUSY_BODY = b'{"detail":"service_unavailable"}'
EXPIRY_COLUMNS = ("expires_at", "renew_until")
REVOKED_COLUMNS = ("revoked_at", "revoked")
_ABSENT = object()


def _record(text):
    """Append one sanitised line: fixed words, HTTP statuses, elapsed seconds."""
    TMP.mkdir(parents=True, exist_ok=True)
    clean = WORD.sub("", text.lower())[:64].strip()
    with EVENTS.open("a", encoding="ascii") as handle:
        handle.write(f"{int(time.monotonic() - START):05d} {clean}\n")


def _endpoint(scope):
    method, path = scope.get("method", ""), scope.get("path", "")
    for verb, pattern, name in ENDPOINTS:
        if method == verb and pattern.match(path):
            return name
    return None


def _column(row, names):
    for name in names:
        if name in row:
            return row[name]
    return _ABSENT


def _marked(value):
    return bool(value) if isinstance(value, bool) else value is not None


def _owner_session(c, store, owner):
    """The same role and request context the API itself sets, nothing wider."""
    c.execute("SET LOCAL ROLE fv_backend")
    c.execute(
        """SELECT set_config('fv.kind','staff',true),set_config('fv.actor_id',%s,true),
                set_config('fv.store_id',%s,true)""",
        (str(owner), str(store)),
    )


def devices(observer, store):
    """Devices this pilot really enrolled; seeded fixture rows have no window.

    Observation only, on the disposable fixture's own credentials. fv_backend
    deliberately holds no direct SELECT on fv.device, so reading here must not
    widen that role or add a grant.
    """
    with psycopg.connect(**observer, row_factory=dict_row) as c:
        rows = c.execute(
            "SELECT id FROM fv.device WHERE store_id=%s AND renew_until IS NOT NULL",
            (store,),
        ).fetchall()
    return {row["id"] for row in rows}


def device_row(observer, store, device):
    """Read back only the two columns the evidence lines describe."""
    with psycopg.connect(**observer, row_factory=dict_row) as c:
        return c.execute(
            "SELECT id,expires_at,revoked_at FROM fv.device WHERE store_id=%s AND id=%s",
            (store, device),
        ).fetchone()


def revoke_device(database, store, owner, device):
    """One real owner transaction, exactly as the Windows app would issue it."""
    with psycopg.connect(**database, row_factory=dict_row) as c:
        _owner_session(c, store, owner)
        c.execute("SELECT fv.revoke_device(%s,%s)", (device, uuid4()))


async def _drain(receive):
    while True:
        message = await receive()
        if message["type"] != "http.request" or not message.get("more_body"):
            return


async def _unavailable(send):
    await send(
        {
            "type": "http.response.start",
            "status": 503,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(BUSY_BODY)).encode("ascii")),
                (b"retry-after", b"1"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": BUSY_BODY})


class Trial:
    """Serial one-shot control around the real pilot application."""

    def __init__(self, app, database, store, owner, observer=None):
        self.app = app
        self.database = database
        self.store = store
        self.owner = owner
        # Revocation stays on the API's own role; observation does not.
        self.observer = observer or database
        self.gate = asyncio.Lock()
        self.busy = None
        self.latest = None
        self.saved = None
        self.deadline = None

    def reset(self):
        """Startup: no stale one-shot, no stale outage, empty evidence file."""
        TMP.mkdir(parents=True, exist_ok=True)
        ARM.unlink(missing_ok=True)
        UNAVAILABLE.unlink(missing_ok=True)
        EVENTS.write_text("", encoding="ascii")
        _record("trial ready")

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            try:
                await self.app(scope, receive, send)
            finally:
                self._restore()
            return
        name = _endpoint(scope) if scope["type"] == "http" else None
        if name is None:
            await self.app(scope, receive, send)
            return
        await self._http(name, scope, receive, send)

    async def _http(self, name, scope, receive, send):
        command = await self._command(name)
        if name in ("fitting", "active") and UNAVAILABLE.exists():
            await _drain(receive)
            await _unavailable(send)
            _record(f"{name} 503 outage")
            return
        if command == "expire" and not self._shorten():
            self.busy = command = None
        if command == "revoke":
            try:
                await self._revoke()
            finally:
                self.busy = None
        delay = 0.0
        if command == "abandon":
            delay = ABANDON_DELAY
        elif name == "active" and self.busy == "expire":
            delay = ACTIVE_DELAY
        before = await self._known() if name == "enrol" else set()
        seen = {}

        async def inner_send(message):
            if message["type"] == "http.response.start":
                seen["status"] = message["status"]
                if name == "enrol" and 200 <= message["status"] < 300:
                    # The phone may ask for owner-logout the moment it reads
                    # this response, so pin the id before the status goes out.
                    await self._track(before)
                if delay and 200 <= message["status"] < 300:
                    # The handler has committed; only the client is kept waiting.
                    seen["delayed"] = True
                    _record(f"{name} delay start")
                    await asyncio.sleep(delay)
            await send(message)

        try:
            await self.app(scope, receive, inner_send)
        finally:
            status = seen.get("status", 0)
            _record(f"{name} {status}")
            await self._after(name, status, seen.get("delayed", False))

    async def _command(self, name):
        """Take the one-shot word when this endpoint is the one it waits for."""
        async with self.gate:
            if self.deadline and time.monotonic() > self.deadline:
                _record("expire abandoned")
                self._restore()
            try:
                raw = ARM.read_text(encoding="ascii", errors="ignore").strip().lower()
            except OSError:
                return None
            if not raw:
                return None
            if raw not in COMMANDS:
                ARM.unlink(missing_ok=True)
                _record("command unknown")
                return None
            if raw == "retry":
                ARM.unlink(missing_ok=True)
                UNAVAILABLE.touch()
                _record("outage armed")
                return None
            if raw not in WAITS_FOR.get(name, ()):
                return None
            if self.busy:
                _record("command busy")
                return None
            ARM.unlink(missing_ok=True)
            self.busy = raw
            _record(f"command {raw}")
            return raw

    def _shorten(self):
        """Shorten the real device window in this process alone, for one case."""
        try:
            from fashion_api import enrolment, renewal
        except ImportError:
            _record("expire unsupported")
            return False
        modules = [
            m
            for m in (enrolment, renewal)
            if isinstance(getattr(m, "MAX_DEVICE", None), timedelta)
        ]
        if len(modules) != 2:
            _record("expire unsupported")
            return False
        self.saved = [(m, m.MAX_DEVICE) for m in modules]
        for module in modules:
            module.MAX_DEVICE = SHORT_DEVICE
        self.deadline = time.monotonic() + EXPIRE_DEADLINE
        _record("expire window short")
        return True

    def _restore(self):
        for module, value in self.saved or ():
            module.MAX_DEVICE = value
        if self.saved:
            _record("expire window restored")
        self.saved = None
        self.deadline = None
        if self.busy == "expire":
            self.busy = None

    async def _track(self, before):
        """Pin the device this enrolment created, or nothing at all."""
        fresh = (await self._known()) - before
        if len(fresh) == 1:
            self.latest = fresh.pop()
            _record("device tracked")
            return
        # A kept id would make the next observation describe the wrong device.
        self.latest = None
        _record("device not tracked")

    async def _after(self, name, status, delayed):
        ok = 200 <= status < 300
        if name == "logout" and ok:
            await self._state(REVOKED_COLUMNS, "revocation")
        if name == "active" and delayed and self.busy == "expire":
            await self._state(EXPIRY_COLUMNS, "expiry")
            self._restore()
        if name == "enrol" and self.busy == "abandon":
            self.busy = None
        if name == "enrol" and not ok and self.busy == "expire":
            # The short window must not outlive the request that asked for it.
            self._restore()

    async def _known(self):
        try:
            return await asyncio.to_thread(devices, self.observer, self.store)
        except psycopg.Error:
            _record("database unavailable")
            return set()

    async def _state(self, columns, kind):
        """Read the tracked device back from the database, never from a token."""
        if self.latest is None:
            _record("device unknown")
            return
        try:
            row = await asyncio.to_thread(
                device_row, self.observer, self.store, self.latest
            )
        except psycopg.Error:
            _record("database unavailable")
            return
        if row is None:
            _record("device missing")
            return
        value = _column(row, columns)
        if value is _ABSENT:
            _record(f"device {kind} column unknown")
        elif kind == "revocation":
            _record("device revoked" if _marked(value) else "device live")
        elif value is None:
            _record("device expiry unset")
        else:
            _record("device expired" if value <= datetime.now(UTC) else "device live")

    async def _revoke(self):
        if self.latest is None:
            _record("revoke skipped no device")
            return
        try:
            await asyncio.to_thread(
                revoke_device, self.database, self.store, self.owner, self.latest
            )
        except psycopg.Error:
            _record("revoke failed")
            return
        _record("revoke committed")


def wrap(app, database, store, owner, observer=None):
    """Return the plain application unless the operator opted in explicitly."""
    if os.environ.get("FV_USB_TRIAL") != "1":
        return app
    trial = Trial(app, database, store, owner, observer)
    trial.reset()
    return trial
