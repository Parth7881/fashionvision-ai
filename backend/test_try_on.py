"""Disposable PostgreSQL and actual store/auth/website API. No external I/O."""

import asyncio
import base64
import hashlib
import secrets
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent / ".deps"))
import cv2
import httpx
import numpy as np
import psycopg
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fashion_api import expiry, try_release
from fashion_api.access import Failure
from fashion_api.main import create_app
from fashion_api.preview_engine import UTC
from fashion_api.try_desk import LABELS
from fashion_api.try_desk import request as desk_request
from fashion_api.try_ops import health, reconcile
from fashion_api.try_review import INPUT, OUTPUT
from fashion_api.try_sessions import pairing_code
from fashion_api.try_vault import Runtime, configure, publish
from test_preview_service import Preview


class Paired(Preview):
    def setUp(self):
        super().setUp()
        self.runtime = Runtime(
            "https://store.invalid",
            AESGCM(secrets.token_bytes(32)),
            self.replay.engine.transport,
            "a" * 64,
        )
        self.app = create_app(self.db, secrets.token_bytes(32), try_on=self.runtime)
        with psycopg.connect(**self.admin) as c:
            c.execute("""INSERT INTO fv.render_pool(enabled,remaining,until_at) VALUES(true,1,now()+interval '1 hour')
                 ON CONFLICT(singleton) DO UPDATE SET enabled=true,remaining=1""")
            c.execute(
                "INSERT INTO fv.try_reviewer VALUES (%s,%s)", (self.shop, self.owner)
            )
            publish(
                c,
                self.runtime.cipher,
                self.shop,
                UUID(self.shirt),
                1,
                uuid4(),
                datetime.now(UTC) + timedelta(hours=1),
                self.replay.shirt,
            )
            c.execute(
                "INSERT INTO fv.try_tick VALUES(%s,clock_timestamp())", (self.shop,)
            )
            c.execute(
                """INSERT INTO fv.try_release(approval,store_id,build,proof,until_at)
                    VALUES (%s,%s,%s,%s,now()+interval '1 hour')""",
                (
                    uuid4(),
                    self.shop,
                    bytes.fromhex(self.runtime.build),
                    secrets.token_bytes(32),
                ),
            )
        # The cluster spans all cases. Installation health counts overdue visits
        # across every branch, including those owned by completed test cases.
        self.addCleanup(self._close_branch)
        self.shared = True
        self.viewer = None

    def _close_branch(self):
        with psycopg.connect(**self.admin) as c:
            self.assertEqual(try_release.stop(c, self.shop)["pending"], 0)
            self.assertEqual(
                c.execute(
                    "SELECT count(*) FROM fv.try_visit WHERE store_id=%s",
                    (self.shop,),
                ).fetchone()[0],
                0,
            )

    def pair(self, action="status", status=200, **kw):
        return self.phone_v2(
            self.path + "/pair",
            dict(
                action=action,
                revision=1,
                display_version=1 if self.shared else 2,
                look_id=self.look if self.shared else None,
                **kw,
            ),
            status,
            key=self.k,
        )

    def scan(self, shared):
        if not shared:
            self.choice(False, 1)
        self.shared = shared
        png = base64.b64decode(self.pair("open")["qr"])
        url = cv2.QRCodeDetector().detectAndDecode(
            cv2.imdecode(np.frombuffer(png, dtype=np.uint8), 0)
        )[0]
        self.assertTrue(url.startswith(self.runtime.origin + "/try-on#"))
        self.code = url.split("#")[1]
        return url

    def web(self, path, body=None, status=200, actor=None, mode=None):
        async def call():
            headers = {}
            token = self.tokens[actor] if actor else self.viewer
            if token:
                headers["Authorization"] = "Bearer " + token
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url=self.runtime.origin,
            ) as client:
                if isinstance(body, bytes):
                    headers.update(
                        {
                            "Content-Type": "image/png",
                            "X-Preview-Consent": mode or self.mode,
                        }
                    )
                    return await client.post(
                        "/try-on/" + path, headers=headers, content=body
                    )
                return await client.post("/try-on/" + path, headers=headers, json=body)

        r = asyncio.run(call())
        self.assertEqual(status, r.status_code, r.text[:120])
        self.assertEqual(r.headers["cache-control"], "no-store")
        return r.json()

    @property
    def mode(self):
        return "adult-" + ("shared" if self.shared else "private") + "-reviewed-v1"

    def connect(self, shared):
        self.scan(shared)
        resp = self.web("claim", {"code": self.code})
        self.viewer = resp["token"]
        self.web("claim", {"code": self.code}, 409)
        self.assertEqual(self.web("advance"), {"stage": "matched"})
        self.assertEqual(resp["match"], self.pair()["match"])
        self.pair("confirm", match=resp["match"])
        self.assertEqual(self.web("advance")["looks"][0]["look"], self.look)
        self.web("upload/" + self.look, self.replay.person)

    def test_paired_qr_roundtrip(self):
        # Indices 26 and 131 had unreadable masks on the pinned Windows build.
        for index in (26, 131):
            candidates = [
                hashlib.sha256(str(i).encode()).hexdigest() for i in (index, 0, 1, 2)
            ]
            with patch(
                "fashion_api.try_sessions.secrets.token_hex", side_effect=candidates
            ):
                code, encoded = pairing_code(self.runtime.origin)
            image = cv2.imdecode(
                np.frombuffer(base64.b64decode(encoded), dtype=np.uint8), 0
            )
            self.assertEqual(
                cv2.QRCodeDetector().detectAndDecode(image)[0],
                self.runtime.origin + "/try-on#" + code,
            )
        with patch("fashion_api.try_sessions.qr", return_value=None) as unreadable:
            with self.assertRaises(Failure):
                pairing_code(self.runtime.origin)
            self.assertEqual(unreadable.call_count, 4)

    def test_paired_racing_claims(self):
        self.scan(False)

        async def race():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url=self.runtime.origin,
            ) as client:
                return await asyncio.gather(
                    *(
                        client.post("/try-on/claim", json={"code": self.code})
                        for _ in range(2)
                    )
                )

        responses = sorted(asyncio.run(race()), key=lambda r: r.status_code)
        self.assertEqual([r.status_code for r in responses], [200, 409])
        self.assertNotIn("token", responses[1].json())
        self.viewer = responses[0].json()["token"]
        self.assertEqual(self.web("advance"), {"stage": "matched"})
        self.assertEqual(self.pair()["match"], responses[0].json()["match"])

    def test_paired_reviewer_client(self):
        self.connect(False)
        snap = self.web("review/next", actor="astaff")
        with httpx.Client(
            transport=httpx.MockTransport(lambda req: httpx.Response(200, json=snap)),
            base_url=self.runtime.origin,
        ) as client:
            result = desk_request(client, "next", {})
            self.assertEqual(result["binding"], snap["binding"])
            self.assertEqual(len(result["images"]), 2)
            for image in result["images"]:
                self.assertLessEqual(image.width, 360)
                self.assertLessEqual(image.height, 405)
                self.assertEqual(image.mode, "RGB")
            snap["tee"] = "invalid!"
            with self.assertRaises(ValueError):
                desk_request(client, "next", {})

    def review(self, approve=True):
        snap = self.web("review/next", actor="astaff")
        self.assertIn(snap["stage"], ("intake", "review"))
        self.assertEqual(
            self.web("review/next", {"known": snap["binding"]}, actor="astaff"),
            {"stage": "current", "binding": snap["binding"]},
        )
        b = {
            "id": snap["id"],
            "binding": snap["binding"],
            "checks": dict.fromkeys(snap["checks"], True),
        }
        if not approve:
            b["checks"][snap["checks"][-1]] = False
        self.web("review/decision", b, actor="astaff")
        self.web("review/decision", b, 409, actor="astaff")

    def render(self):
        self.review()
        self.assertEqual(self.web("advance")["stage"], "rendering")
        self.due()
        self.assertEqual(self.web("advance")["stage"], "review")
        self.assertNotIn("png", self.pair())
        self.assertEqual(self.web("advance"), {"stage": "review"})
        self.assertEqual(self.replay.calls, ["POST", "GET"])

    def test_paired_private(self):
        self.connect(False)
        self.render()
        self.review()
        self.assertEqual(base64.b64decode(self.web("advance")["png"]), self.replay.worn)
        self.assertEqual(self.web("visible"), {"stage": "ready"})
        self.assertEqual(self.pair(), {"stage": "connected"})
        self.web("withdraw")
        self.web("advance", status=409)
        self.web("visible", status=409)

    def test_paired_shared(self):
        self.connect(True)
        self.render()
        self.review()
        self.assertEqual(base64.b64decode(self.pair()["png"]), self.replay.worn)
        self.choice(False, 1)
        self.web("advance", status=409)

    def test_paired_review_denied(self):
        self.connect(False)
        self.web("review/next", status=403, actor="bstaff")
        self.web("review/next", status=403, actor="a0")
        self.review(False)
        self.assertFalse(self.replay.calls)
        self.assertEqual(self.web("advance"), {"stage": "rejected"})

    def test_paired_blocked_output(self):
        self.connect(True)
        self.render()
        self.review(False)
        self.assertEqual(self.web("advance"), {"stage": "rejected"})
        self.assertNotIn("png", self.pair())

    def test_paired_budget(self):
        self.connect(False)
        self.review()
        with psycopg.connect(**self.admin) as c:
            c.execute("UPDATE fv.render_pool SET remaining=0")
        self.web("advance", status=403)
        self.assertFalse(self.replay.calls)
        self.assertEqual(self.ledger()[0], 0)

    def test_paired_revoked_asset(self):
        self.connect(True)
        self.review()
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.try_asset SET withdrawn_at=now() WHERE store_id=%s",
                (self.shop,),
            )
        self.web("advance", status=409)
        self.assertFalse(self.replay.calls)

    def test_paired_one_use(self):
        self.connect(False)
        self.web("upload/" + self.look, self.replay.person, status=409)
        self.pair("close")
        self.web("advance", status=409)
        self.assertEqual(self.web("review/next", actor="astaff")["stage"], "idle")

    def test_paired_receipt(self):
        self.connect(True)
        self.render()
        self.review()
        report = (
            "prediction_id,settlement,removal_evidence_sha256\n"
            + self.replay.prediction
            + ",charged,"
            + "a" * 64
            + "\n"
        ).encode()
        with psycopg.connect(**self.admin) as c:
            with self.assertRaises(ValueError), c.transaction():
                reconcile(c, report + b"missing,charged,\n")
            self.assertEqual(reconcile(c, report)["new_settlements"], 1)
            self.assertEqual(reconcile(c, report)["new_settlements"], 0)
            self.assertIn("disabled_or_empty", health(c)["alerts"])
            self.assertFalse(
                c.execute("SELECT remaining FROM fv.render_pool").fetchone()[0]
            )
            self.assertEqual(
                c.execute(
                    """SELECT decision,removal_proof FROM fv.preview_attempt
                WHERE provider_digest=sha256(convert_to(%s,'UTF8'))""",
                    (self.replay.prediction,),
                ).fetchone(),
                ("approved", bytes.fromhex("aa" * 32)),
            )
        self.assertEqual(self.ledger(), (1, 1, 0, 1, 0, 0))

    def test_paired_expire_reissue(self):
        self.scan(False)
        with psycopg.connect(**self.admin) as c:
            c.execute("UPDATE fv.try_visit SET expires=now() WHERE id=%s", (self.k,))
            self.assertIn("overdue", health(c)["alerts"])
            c.execute(
                """INSERT INTO fv.expiry_assignment(login_oid,store_id)
              SELECT oid,%s FROM pg_roles WHERE rolname=SESSION_USER
              ON CONFLICT(login_oid) DO UPDATE SET store_id=excluded.store_id""",
                (self.shop,),
            )
        self.web("claim", {"code": self.code}, 409)
        self.assertEqual(expiry.tick(self.admin)["visits_purged"], 1)
        self.k = str(uuid4())
        self.assertEqual(self.pair("open")["stage"], "issued")
        self.web("claim", {"code": self.code}, 409)

    def test_paired_invalid_modes(self):
        self.scan(False)
        r = self.web("claim", {"code": self.code})
        self.viewer = r["token"]
        self.pair(
            "confirm",
            409,
            match="123" + r["match"][3:] if r["match"][:3] != "123" else "000000",
        )
        self.web("upload/" + self.look, self.replay.person, 409)
        self.pair("confirm", match=r["match"])
        self.web(
            "upload/" + self.look,
            self.replay.person,
            409,
            mode="adult-shared-reviewed-v1",
        )
        self.web("upload/" + self.look, b"invalid", 422)
        self.assertFalse(self.replay.calls)

    def test_paired_withdraw_in_flight(self):
        self.connect(True)
        self.review()
        self.replay.hook = lambda: self.web("withdraw")
        self.web("advance", status=409)
        self.pair(status=409)
        self.assertEqual(self.ledger(), (1, 1, 0, 0, 0, 1))

    def test_paired_read_during_submission(self):
        self.connect(False)
        self.review()
        observed = []
        self.replay.hook = lambda: observed.append(self.web("advance"))
        self.assertEqual(self.web("advance"), {"stage": "rendering"})
        self.assertEqual(observed, [{"stage": "rendering"}])
        self.assertEqual(self.replay.calls, ["POST"])

    def test_paired_operator_commands(self):
        import io
        import json
        import os
        from contextlib import redirect_stdout
        from tempfile import TemporaryDirectory

        from fashion_api import try_ops

        signing = Ed25519PrivateKey.generate()
        setup = {
            "FV_TRY_OPS_SERVICE": "synthetic",
            "FV_TRY_ORIGIN": self.runtime.origin,
            "FV_TRY_IMAGE_SHA256": self.runtime.image_digest,
            "FV_TRY_APPROVER": signing.public_key().public_bytes_raw().hex(),
        }
        connect = psycopg.connect

        def run(*args):
            output = io.StringIO()
            with (
                patch.dict(os.environ, setup),
                patch.object(sys, "argv", ["try_ops", *map(str, args)]),
                patch.object(
                    try_ops.psycopg,
                    "connect",
                    side_effect=lambda **kw: connect(**self.admin),
                ),
                redirect_stdout(output),
            ):
                code = try_ops.main()
            return code, json.loads(output.getvalue())

        with TemporaryDirectory() as folder:
            payload, sig, apk = (
                Path(folder) / n for n in ("approval.json", "signature", "fixture.apk")
            )
            apk.write_bytes(b"synthetic signed-artifact stand-in")
            now = datetime.now(UTC)
            raw = (
                try_release.Approval(
                    purpose="fv-try-on-026",
                    approval=uuid4(),
                    store=self.shop,
                    origin=self.runtime.origin,
                    image=self.runtime.image_digest,
                    apk=hashlib.sha256(apk.read_bytes()).hexdigest(),
                    p6_evidence="1" * 64,
                    rollback_evidence="2" * 64,
                    alert_evidence="3" * 64,
                    valid_from=now - timedelta(minutes=1),
                    valid_until=now + timedelta(minutes=5),
                )
                .model_dump_json()
                .encode()
            )
            payload.write_bytes(raw)
            sig.write_bytes(signing.sign(raw))
            self.assertEqual(run("stop", "--store", self.shop)[0], 0)
            self.assertEqual(run("monitor", self.shop)[0], 2)
            self.assertEqual(
                run("activate", payload, sig, apk), (0, {"activated": True})
            )
            self.assertEqual(run("monitor", self.shop)[0], 0)
            self.assertEqual(run("stop", "--store", self.shop)[0], 0)
            self.assertIn("no_active_release", run("monitor", self.shop)[1]["alerts"])
            with self.assertRaises(ValueError):
                run("activate", payload, sig, apk)

    def test_paired_startup(self):
        from fashion_api.try_on import check_release_schema

        check_release_schema(self.db)
        with psycopg.connect(**self.admin, autocommit=True) as c:
            c.execute("ALTER TABLE fv.try_visit DISABLE TRIGGER fence_pairing")
            try:
                with self.assertRaises(ValueError):
                    check_release_schema(self.db)
            finally:
                c.execute("ALTER TABLE fv.try_visit ENABLE TRIGGER fence_pairing")

    def test_paired_release(self):
        with psycopg.connect(**self.admin) as c:
            self.assertEqual(try_release.stop(c, self.shop)["pending"], 0)
        self.pair("open", 403)
        key = Ed25519PrivateKey.generate()
        public = key.public_key().public_bytes_raw()
        now = datetime.now(UTC)
        grant = try_release.Approval(
            purpose="fv-try-on-026",
            approval=uuid4(),
            store=self.shop,
            origin=self.runtime.origin,
            image=self.runtime.image_digest,
            apk="b" * 64,
            p6_evidence="c" * 64,
            rollback_evidence="d" * 64,
            alert_evidence="e" * 64,
            valid_from=now - timedelta(minutes=1),
            valid_until=now + timedelta(minutes=5),
        )
        raw = grant.model_dump_json().encode()
        sig = key.sign(raw)
        scope = (public, grant.image, grant.origin, grant.apk)
        for args in [
            (raw + b" ", sig, *scope),
            (raw, sig, *scope[:-1], "f" * 64),
            (raw, sig, public, "f" * 64, *scope[2:]),
        ]:
            with self.assertRaises(ValueError):
                try_release.verify(*args)
        valid = try_release.verify(raw, sig, *scope)
        with psycopg.connect(**self.admin) as c:
            self.assertEqual(try_release.activate(c, *valid), {"activated": True})
            self.assertFalse(try_release.status(c, self.shop, grant.build)["alerts"])
            self.assertIn(
                "wrong_build", try_release.status(c, self.shop, bytes(32))["alerts"]
            )
            self.assertIn(
                "no_active_release",
                try_release.status(c, self.other, grant.build)["alerts"],
            )
            with self.assertRaises(ValueError):
                try_release.drain(c, self.shop)
        self.connect(True)
        with psycopg.connect(**self.admin) as c:
            with self.assertRaises(ValueError):
                try_release.drain(c, self.shop)
            self.assertEqual(try_release.stop(c, self.shop)["purged"], 1)
            with self.assertRaises(ValueError):
                try_release.activate(c, *valid)
        self.web("advance", status=409)

    def test_paired_stop_in_flight(self):
        self.connect(True)
        self.review()

        def halt():
            with psycopg.connect(**self.admin) as c:
                # Global stop clears every current visit, including the in-flight operation.
                total = c.execute("SELECT count(*) FROM fv.try_visit").fetchone()[0]
                self.assertGreaterEqual(total, 1)
                report = try_release.stop(c)
                self.assertEqual((report["purged"], report["pending"]), (total, 0))
                self.assertEqual(
                    c.execute("SELECT count(*) FROM fv.try_visit").fetchone()[0], 0
                )

        self.replay.hook = halt
        self.web("advance", status=409)
        self.assertEqual(self.ledger(), (1, 1, 0, 0, 0, 1))
        with psycopg.connect(**self.admin) as c:
            self.assertFalse(
                c.execute("SELECT enabled FROM fv.render_pool").fetchone()[0]
            )
            c.execute("UPDATE fv.render_pool SET enabled=true")
            self.assertEqual(
                c.execute(
                    """SELECT state,binding,external_id,ticket FROM fv.preview_job
                WHERE request_key=%s""",
                    (self.k,),
                ).fetchone(),
                ("cancelled", None, None, None),
            )
        self.web("advance", status=409)
        self.assertEqual(self.replay.calls, ["POST"])

    def test_paired_locked_rollback(self):
        self.connect(False)
        with psycopg.connect(**self.admin) as ops:
            with psycopg.connect(**self.admin) as active:
                active.execute(
                    "SELECT id FROM fv.try_visit WHERE store_id=%s FOR UPDATE",
                    (self.shop,),
                )
                r = try_release.stop(ops, self.shop)
                self.assertEqual((r["pending"], r["alerts"]), (1, ["drain_pending"]))
            self.web("advance", status=409)
            self.assertEqual(try_release.drain(ops, self.shop)["purged"], 1)
            self.assertEqual(try_release.drain(ops, self.shop)["purged"], 0)

    def test_paired_wrong_build_and_expiry(self):
        from dataclasses import replace

        self.connect(True)
        original = self.app
        self.app = create_app(
            self.db,
            secrets.token_bytes(32),
            try_on=replace(self.runtime, image_digest="f" * 64),
        )
        self.web("advance", status=409)
        self.app = original
        self.assertEqual(self.web("advance")["stage"], "intake")
        with psycopg.connect(**self.admin) as c:
            c.execute(
                """UPDATE fv.try_release SET opened_at=now()-interval '2 hours',
                until_at=now()-interval '1 second' WHERE store_id=%s""",
                (self.shop,),
            )
        self.web("advance", status=409)
        self.assertFalse(self.replay.calls)

    def test_paired_worker_loss(self):
        self.connect(True)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.try_tick SET last_ok=now()-interval '91 seconds' WHERE store_id=%s",
                (self.shop,),
            )
            self.assertIn("expiry_worker", try_release.blockers(c, self.shop))
            c.execute(
                """INSERT INTO fv.expiry_assignment(login_oid,store_id)
              SELECT oid,%s FROM pg_roles WHERE rolname=SESSION_USER
              ON CONFLICT(login_oid) DO UPDATE SET store_id=excluded.store_id""",
                (self.shop,),
            )
        self.web("advance", status=409)
        self.assertEqual(self.web("review/next", actor="astaff")["stage"], "idle")
        expiry.tick(self.admin)
        self.assertEqual(self.web("advance")["stage"], "intake")
        self.assertFalse(self.replay.calls)

    def test_paired_config_and_kill(self):
        self.assertEqual(set(LABELS), set(INPUT + OUTPUT))
        settings = {
            "FV_TRY_ORIGIN": "https://store.invalid",
            "FV_TRY_KEY": secrets.token_hex(32),
            "FV_HANDOFF_KEY": secrets.token_hex(32),
            "FV_TRY_PROFILE": "tryon-v1.6",
            "FV_TRY_IMAGE_SHA256": self.runtime.image_digest,
            "FV_TRY_MAX": "1",
            "FV_TRY_PROVIDER_TOKEN": "unused",
        }
        self.assertEqual(configure(settings).origin, self.runtime.origin)
        with self.assertRaises(ValueError):
            configure(dict(settings, FV_TRY_KEY=settings["FV_HANDOFF_KEY"]))
        self.connect(True)
        self.review()
        with psycopg.connect(**self.admin) as c:
            c.execute("UPDATE fv.render_pool SET enabled=false")
        self.web("advance", status=409)
        self.assertFalse(self.replay.calls)
        self.web("withdraw")


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(
        Paired(n) for n in vars(Paired) if n.startswith("test_paired_")
    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
