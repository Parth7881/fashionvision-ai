"""Back a Flutter store-session check with a real API, PostgreSQL and signer.

Started by tool/signed_loopback_test.dart. Protocol lines go to the real stdout
with a unique prefix; everything else (unittest, PostgreSQL child tools) is
pushed to stderr and ignored by the client. No credential is ever an argument,
an environment variable, a file or a log line.
"""

import asyncio
import base64
import contextlib
import json
import socket
import sys
import unittest
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
import test_api
import uvicorn

PREFIX = "FVSIGN1 "
OUT = sys.stdout


def emit(message):
    OUT.write(PREFIX + json.dumps(message, separators=(",", ":")) + "\n")
    OUT.flush()


class Keystore:
    """In-memory stand-in for the Android Keystore installation key.

    Exactly one key exists at a time and every operation names the public key
    it expects, so a late discard can never destroy its successor.
    """

    def __init__(self):
        self._private = None
        self._public = None

    def create(self):
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec

        self._private = ec.generate_private_key(ec.SECP256R1())
        spki = self._private.public_key().public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        self._public = base64.b64encode(spki).decode()
        return {"public_key": self._public}

    def sign(self, public_key, challenge):
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec

        if self._private is None or public_key != self._public:
            raise LookupError("no such installation key")
        raw = base64.b64decode(challenge, validate=True)
        if len(raw) != 32 or base64.b64encode(raw).decode() != challenge:
            raise ValueError("challenge is not 32 canonical Base64 bytes")
        signature = self._private.sign(raw, ec.ECDSA(hashes.SHA256()))
        return {"signature": base64.b64encode(signature).decode()}

    def discard(self, public_key):
        if public_key == self._public:
            self._private = None
            self._public = None
        return {}


class SignedPhone(test_api.ApiChecks):
    """Real owner setup data plus a loopback server for one signed session."""

    def test_signed_store_session(self):
        self.staff_issuer()
        _, subject = self.staff_link("owner")
        self.receive("top", self.shirt)
        self.receive("bottom", self.pant)
        # Synthetic M and L share the 101 cm boundary for this style.
        self.adjacent_shirt()
        # Synthetic ES256 owner proof only. Short enough that the device grant
        # inherits a 160 second stop, long enough for one real rotation.
        owner = self.staff_jwt(subject, ttl=160)
        asyncio.run(asyncio.wait_for(self.serve(owner), timeout=150))

    async def serve(self, owner):
        config = uvicorn.Config(
            self.app,
            log_level="error",
            access_log=False,
            lifespan="off",
            ws="none",
            http="h11",
            proxy_headers=False,
            log_config=None,
        )
        server = uvicorn.Server(config)
        keys = Keystore()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            serving = asyncio.create_task(server.serve(sockets=[sock]))
            try:
                while not server.started:
                    if serving.done():
                        await serving
                        self.fail("Loopback server unavailable")
                    await asyncio.sleep(0.02)
                emit(
                    {
                        "event": "ready",
                        "port": port,
                        "store_id": str(self.shop),
                        "owner": owner,
                    }
                )
                await self.commands(keys)
            finally:
                server.should_exit = True
                with contextlib.suppress(asyncio.TimeoutError):
                    await asyncio.wait_for(serving, timeout=20)

    async def commands(self, keys):
        """One request at a time, ending on stdin EOF."""
        while True:
            line = await asyncio.to_thread(sys.stdin.readline)
            if not line:
                return
            line = line.strip()
            if not line:
                continue
            request = json.loads(line)
            reply = {"id": request.get("id"), "ok": True}
            try:
                op = request.get("op")
                if op == "create":
                    reply.update(keys.create())
                elif op == "sign":
                    reply.update(keys.sign(request["public_key"], request["challenge"]))
                elif op == "discard":
                    reply.update(keys.discard(request["public_key"]))
                elif op == "revoke":
                    reply.update(await self.remote_revoke(request["device_id"]))
                elif op == "fitting_state":
                    reply.update(await asyncio.to_thread(self.fitting_state))
                elif op == "withdraw_shirt_chart":
                    reply["withdrawn"] = await asyncio.to_thread(
                        self.withdraw_shirt_chart
                    )
                elif op == "correct_shirt_label":
                    reply["corrected"] = await asyncio.to_thread(
                        self.correct_shirt_label
                    )
                else:
                    raise ValueError("unknown operation")
            except (LookupError, TypeError, ValueError) as error:
                # Expected bad-input kinds only; anything else propagates.
                # Report the kind only: context can carry keys or tokens.
                reply = {
                    "id": request.get("id"),
                    "ok": False,
                    "error": type(error).__name__,
                }
            emit(reply)

    def withdraw_shirt_chart(self):
        """Only the local fixture operator can change this synthetic approval."""
        import psycopg
        from fashion_api.chart_review import revoke

        with psycopg.connect(**self.admin) as c:
            return revoke(c, self.shop, self.shirt_review, self.owner)

    def correct_shirt_label(self):
        """Simulate an operator correction after withdrawal in the disposable store."""
        import psycopg

        with psycopg.connect(**self.admin) as c:
            updated = c.execute(
                """UPDATE fv.edition SET size_label='L'
                   WHERE store_id=%s AND variant_id=%s AND revision=1 AND size_label='M'""",
                (self.shop, self.shirt),
            )
            return updated.rowcount == 1

    def fitting_state(self):
        """Read only aggregate evidence in the disposable test store."""
        import psycopg

        with psycopg.connect(**self.admin) as c:
            row = c.execute(
                """
                WITH visits AS (
                    SELECT store_id, id, revision, ended_at, show_on_device
                    FROM fv.fitting WHERE store_id = %s AND api_version = 2
                ), lists AS (
                    SELECT v.ended_at IS NULL AND s.revision = v.revision AS live
                    FROM fv.shortlist s JOIN visits v
                      ON (s.store_id,s.fitting_id) = (v.store_id,v.id)
                ), hashes AS (
                    SELECT v.ended_at IS NULL AND f.revision = v.revision AS live
                    FROM fv.fitting_command f JOIN visits v
                      ON (f.store_id,f.fitting_id) = (v.store_id,v.id)
                    WHERE f.operation = 'rank' AND f.fingerprint IS NOT NULL
                )
                SELECT count(*) FILTER (WHERE ended_at IS NULL),
                       count(*) FILTER (WHERE ended_at IS NOT NULL),
                       (SELECT count(*) FROM fv.observation o JOIN visits v
                          ON (o.store_id,o.fitting_id,o.revision) =
                             (v.store_id,v.id,v.revision) WHERE v.ended_at IS NULL),
                       coalesce(bool_or(show_on_device)
                           FILTER (WHERE ended_at IS NULL), false),
                       (SELECT count(*) FROM fv.observation o JOIN visits v
                          ON (o.store_id,o.fitting_id) = (v.store_id,v.id)),
                       (SELECT count(*) FROM lists WHERE live),
                       (SELECT count(*) FROM hashes WHERE live),
                       (SELECT count(*) FROM lists WHERE live IS NOT TRUE),
                       (SELECT count(*) FROM hashes WHERE live IS NOT TRUE)
                FROM visits
                """,
                (self.shop,),
            ).fetchone()
        fields = (
            "active",
            "ended",
            "entries",
            "shown",
            "stored",
            "live_lists",
            "live_hashes",
            "stale_lists",
            "stale_hashes",
        )
        return dict(zip(fields, row, strict=True))

    async def remote_revoke(self, device_id):
        """The real owner operation, with server state checked either side."""
        actor = UUID(device_id)
        before = await asyncio.to_thread(self.live_sessions, actor)
        await asyncio.to_thread(self.revoke, device_id)
        after = await asyncio.to_thread(self.live_sessions, actor)
        return {"live_before": before, "live_after": after}

    def live_sessions(self, actor):
        import psycopg

        with psycopg.connect(**self.admin) as c:
            return c.execute(
                "SELECT count(*) FROM fv.api_session"
                " WHERE kind='device' AND actor_id = %s"
                " AND revoked_at IS NULL AND expires_at > now()",
                (actor,),
            ).fetchone()[0]


if __name__ == "__main__":
    suite = unittest.TestSuite([SignedPhone("test_signed_store_session")])
    # Class cleanups, including the disposable cluster, run even on failure.
    with contextlib.redirect_stdout(sys.stderr):
        outcome = unittest.TextTestRunner(stream=sys.stderr, verbosity=1).run(suite)
    sys.exit(0 if outcome.wasSuccessful() else 1)
