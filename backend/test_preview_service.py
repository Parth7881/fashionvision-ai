"""Offline only. Fixtures and simulated approval decisions never enter the API app."""

import base64
import json
import secrets
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path
from threading import Barrier
from typing import ClassVar
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent / ".deps"))
import httpx
import psycopg
import test_api
from fashion_api import expiry
from fashion_api.main import create_app
from fashion_api.preview_assets import Asset, Key
from fashion_api.preview_engine import UTC, Engine, Grant, Review
from fashion_api.preview_media import clean_png, prepare_still
from fashion_api.preview_shapes import V16, request_shapes
from fashion_api.preview_transport import FashnTransport


class Replay:
    def __init__(self, case, *, outfits=False, provision=True):
        if provision:
            with psycopg.connect(**case.admin) as c:
                c.execute(
                    """INSERT INTO fv.preview_budget(store_id,cap,valid_from,valid_until)
                       VALUES (%s,1,now(),now()+interval '1 hour')""",
                    (case.shop,),
                )
        self.prediction = str(uuid4())
        root = Path(__file__).resolve().parents[1] / "output/imagegen/part3-04"
        self.person = prepare_still((root / "person.png").read_bytes())
        self.shirt = clean_png((root / "shirt.png").read_bytes())
        self.worn = clean_png((root / "worn.png").read_bytes())
        self.shop = case.shop
        self.variant = case.shirt
        self.calls = []
        self.consent = True
        self.epoch = uuid4()
        self.review_flag = True
        self.asset_colour = "teal"
        self.crash = False
        self.hook = None
        self.engine = Engine(
            self.resolve,
            self.review,
            FashnTransport(
                "local-test-only",
                max_submissions=1,
                transport=httpx.MockTransport(self.respond),
            ),
        )
        self.app = create_app(
            case.db,
            secrets.token_bytes(32),
            preview_engine=self.engine,
            outfits=outfits,
            camera_station="2000,2000,1,1,500",
        )

    def resolve(self, s):
        if s.store != self.shop or str(s.variant) != self.variant or s.edition != 1:
            return None
        asset = Asset(
            Key(str(s.store), self.variant, self.asset_colour, "1"),
            sha256(self.shirt).hexdigest(),
            "short_sleeve_tee",
            "flat_front",
            True,
            True,
            True,
            True,
            True,
        )
        return Grant(
            s,
            self.epoch,
            datetime.now(UTC) + timedelta(minutes=1),
            asset,
            self.shirt,
            self.person,
            self.consent,
            True,
            True,
        )

    def review(self, s, binding, digest, raw):
        # Simulated reviewer only, never a release decision.
        return Review(
            s,
            binding,
            sha256(self.worn).digest(),
            True,
            True,
            True,
            True,
            self.review_flag,
            True,
        )

    def respond(self, request):
        assert request.url.host == "api.fashn.ai"
        return httpx.Response(
            200,
            json=self.transport(
                request.method,
                request.url.path,
                json.loads(request.content) if request.content else None,
            ),
        )

    def transport(self, method, path, data):
        self.calls.append(method)
        if self.crash:
            raise TimeoutError
        if self.hook:
            self.hook()
        if method == "POST":
            assert path == "/v1/run" and data["model_name"] == "tryon-v1.6"
            assert (
                base64.b64decode(data["inputs"]["garment_image"].split(",")[1])
                == self.shirt
            )
            return {"id": self.prediction}
        assert path == "/v1/status/" + self.prediction
        return {
            "id": self.prediction,
            "status": "completed",
            "output": ["data:image/png;base64," + base64.b64encode(self.worn).decode()],
        }


class Preview(test_api.ApiChecks):
    shirt_colour = "teal"
    shirt_chart: ClassVar = dict(test_api.SHIRT_CHART, colour="teal")

    def setUp(self):
        super().setUp()
        self.replay = Replay(self)
        self.app = self.replay.app
        self.receive("tee", self.shirt)
        self.receive("pair", self.pant)
        self.path = (
            "/fittings/" + self.phone_v2("/fittings", test_api.SELECT)["fitting_id"]
        )
        self.phone_v2(self.path + "/recommendations", test_api.ANALYSE)
        self.choice(True, 0)
        self.look = self.phone_v2(
            self.path + "/shortlist?revision=1&display_version=1"
        )["looks"][0]["look_id"]
        self.k = str(uuid4())

    def choice(self, show, version):
        self.phone_v2(
            self.path + "/display-choice",
            {"show_on_device": show, "revision": 1, "display_version": version},
        )

    def act(self, action="read", status=200, actor="a0", key=None, **extra):
        body = {
            "revision": 1,
            "display_version": 1,
            "look_id": self.look,
            "action": action,
            "consent": action == "start",
        }
        return self.phone_v2(
            self.path + "/preview", body | extra, status, key=key or self.k, actor=actor
        )

    def due(self):
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.preview_job SET due=now() WHERE look_id=%s", (self.look,)
            )

    def submit(self):
        self.assertEqual(self.act("start")["state"], "pending")
        self.assertEqual(self.act()["state"], "pending")
        self.due()

    def test_preview_no_authority(self):
        with psycopg.connect(**self.admin) as c:
            c.execute("DELETE FROM fv.preview_budget WHERE store_id=%s", (self.shop,))
            c.execute(
                """INSERT INTO fv.preview_budget(store_id,cap,valid_from,valid_until)
                      VALUES (%s,4,now(),now()+interval '1 day')""",
                (self.other,),
            )
        self.act("start")
        self.assertEqual(self.act()["state"], "unavailable")
        with psycopg.connect(**self.admin) as c:
            c.execute(
                """INSERT INTO fv.preview_budget(store_id,cap,valid_from,valid_until)
                   VALUES (%s,1,now(),now()+interval '1 hour')""",
                (self.shop,),
            )
        self.assertEqual(self.act()["state"], "unavailable")
        self.assertFalse(self.replay.calls)

    def ledger(self):
        with psycopg.connect(**self.admin) as c:
            return c.execute(
                """SELECT used,acknowledged,uncertain,charged,no_charge,outstanding
                FROM fv.preview_accounting WHERE store_id=%s""",
                (self.shop,),
            ).fetchone()

    def second_device(self):
        other = copy(self)
        other.replay = Replay(other, provision=False)
        other.app = other.replay.app
        other.tokens = dict(self.tokens, a0=self.tokens["a1"])
        other.path = (
            "/fittings/" + other.phone_v2("/fittings", test_api.SELECT)["fitting_id"]
        )
        other.phone_v2(other.path + "/recommendations", test_api.ANALYSE)
        other.choice(True, 0)
        other.look = other.phone_v2(
            other.path + "/shortlist?revision=1&display_version=1"
        )["looks"][0]["look_id"]
        other.k = str(uuid4())
        return other

    def test_preview_last_slot_two_workers(self):
        other = self.second_device()
        barrier = Barrier(2, timeout=15)

        def run(case):
            case.act("start")
            barrier.wait()
            return case.act()["state"]

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(
                pool.map(run, [self, other]), ["pending", "unavailable"]
            )
        self.assertEqual(self.replay.calls + other.replay.calls, ["POST"])
        self.assertEqual(self.ledger(), (1, 1, 0, 0, 0, 1))

    def test_preview_hide_during_submission(self):
        self.act("start")
        self.replay.hook = lambda: self.choice(False, 1)
        self.act(status=403)
        self.assertEqual(self.ledger(), (1, 1, 0, 0, 0, 1))
        other = self.second_device()
        other.act("start")
        self.assertEqual(other.act()["state"], "unavailable")
        self.assertFalse(other.replay.calls)

    def test_preview_repeated_provider_identifier(self):
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.preview_budget SET cap=2 WHERE store_id=%s", (self.shop,)
            )
        self.submit()
        other = self.second_device()
        other.replay.prediction = self.replay.prediction
        other.act("start")
        self.assertEqual(other.act()["state"], "unavailable")
        self.assertIsNone(other.act()["png"])
        self.assertEqual(other.replay.calls, ["POST"])
        self.assertEqual(self.ledger(), (2, 1, 1, 0, 0, 2))

    def test_preview_retire_before_read(self):
        self.act("start")
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.preview_budget SET retired_at=now() WHERE store_id=%s",
                (self.shop,),
            )
        self.assertEqual(self.act()["state"], "unavailable")
        self.assertFalse(self.replay.calls)
        self.assertEqual(self.ledger(), (0, 0, 0, 0, 0, 0))

    def test_preview_expired_budget(self):
        with psycopg.connect(**self.admin) as c:
            c.execute(
                """UPDATE fv.preview_budget SET valid_from=now()-interval '1 day',
                    valid_until=now() WHERE store_id=%s""",
                (self.shop,),
            )
        self.act("start")
        self.assertEqual(self.act()["state"], "unavailable")
        self.assertFalse(self.replay.calls)

    def test_preview_owner_only(self):
        with psycopg.connect(**self.db) as c:
            c.execute("SET LOCAL ROLE fv_backend")
            for statement in [
                "SELECT * FROM fv.preview_accounting",
                "UPDATE fv.preview_budget SET cap=99",
                "DELETE FROM fv.preview_attempt",
                "SELECT fv.settle_preview(gen_random_uuid(),'charged',NULL)",
            ]:
                with (
                    self.assertRaises(psycopg.errors.InsufficientPrivilege),
                    c.transaction(),
                ):
                    c.execute(statement)

    def test_preview_delivery(self):
        self.act("start", 422, consent=False)
        self.act("start", 422, image="client media")
        self.act("start", 404, actor="a1")
        self.act("start", 404, actor="b0")
        self.act("start", 403, actor="astaff")
        self.act("start", 404, look_id=str(uuid4()))
        self.submit()
        self.act("start", 409, key=str(uuid4()))
        self.assertEqual(self.act("start")["state"], "pending")
        result = self.act()
        self.assertEqual(result["state"], "ready")
        self.assertEqual(base64.b64decode(result["png"]), self.replay.worn)
        self.assertEqual(self.replay.calls, ["POST", "GET"])
        self.assertEqual(self.act("cancel")["state"], "cancelled")
        self.assertIsNone(self.act()["png"])
        self.choice(False, 1)
        self.act(status=403)
        with psycopg.connect(**self.admin) as c:
            self.assertFalse(
                c.execute(
                    "SELECT FROM fv.preview_job WHERE look_id=%s", (self.look,)
                ).fetchone()
            )

    def test_preview_lost_submit(self):
        self.act("start")
        self.replay.crash = True
        self.assertEqual(self.act()["state"], "unavailable")
        self.act("start")
        self.act()
        self.assertEqual(self.replay.calls, ["POST"])
        self.assertEqual(self.ledger(), (1, 0, 1, 0, 0, 1))
        with psycopg.connect(**self.admin) as c:
            c.execute("SET LOCAL ROLE fv_owner")
            ticket = c.execute(
                """SELECT ticket FROM fv.preview_attempt a JOIN fv.preview_budget b
                        ON a.budget_id=b.id WHERE b.store_id=%s""",
                (self.shop,),
            ).fetchone()[0]
            settle = "SELECT fv.settle_preview(%s,%s,%s)"
            proof = sha256(b"synthetic statement").digest()
            self.assertTrue(
                c.execute(settle, (ticket, "no_charge", proof)).fetchone()[0]
            )
            self.assertFalse(
                c.execute(settle, (ticket, "charged", proof)).fetchone()[0]
            )
        self.assertEqual(self.ledger(), (1, 0, 0, 0, 1, 0))

    def test_preview_origin_and_quota(self):
        seen = []

        def redirect(request):
            seen.append(str(request.url))
            return httpx.Response(307, headers={"Location": "https://example.invalid"})

        mock = httpx.MockTransport(redirect)
        disabled = FashnTransport("local-only", transport=mock)
        payload = request_shapes(self.replay.person, self.replay.shirt)[V16]
        with self.assertRaisesRegex(ValueError, "quota"):
            disabled("POST", "/v1/run", payload)
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            disabled("GET", "/v1/status/../run", None)
        self.assertFalse(seen)
        limited = FashnTransport("local-only", max_submissions=1, transport=mock)
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            limited("POST", "/v1/run", payload)
        with self.assertRaisesRegex(ValueError, "quota"):
            limited("POST", "/v1/run", payload)
        self.assertEqual(seen, ["https://api.fashn.ai/v1/run"])

    def test_preview_wrong_result_binding(self):
        self.submit()
        original = self.replay.review
        self.replay.engine.review = lambda s, binding, digest, raw: original(
            s, bytes(32), digest, raw
        )
        self.assertEqual(self.act()["state"], "unavailable")
        self.assertIsNone(self.act()["png"])
        self.assertEqual(self.replay.calls, ["POST", "GET"])

    def test_preview_late_callback(self):
        self.submit()
        self.replay.hook = lambda: self.act("cancel")
        self.assertIsNone(self.act()["png"])

    def test_preview_cancel_before_start(self):
        self.act("cancel")
        self.assertEqual(self.act("start")["state"], "cancelled")
        self.assertFalse(self.replay.calls)

    def test_preview_held_scale(self):
        self.submit()
        self.replay.review_flag = False
        self.assertEqual(self.act()["state"], "unavailable")
        self.assertIsNone(self.act()["png"])

    def test_preview_wrong_catalogue_colour(self):
        self.replay.asset_colour = "grey"
        self.assertEqual(self.act("start")["state"], "unavailable")
        self.assertFalse(self.replay.calls)

    def test_preview_provider_echo(self):
        self.submit()
        # A valid PNG with the right aspect ratio is insufficient.
        self.replay.worn = self.replay.person
        self.assertEqual(self.act()["state"], "unavailable")
        self.assertIsNone(self.act()["png"])

    def test_preview_disguised_echo(self):
        self.submit()
        from io import BytesIO

        from PIL import Image

        with Image.open(BytesIO(self.replay.person)) as original:
            encoded = BytesIO()
            original.save(encoded, format="PNG", compress_level=6)
        self.replay.worn = encoded.getvalue()
        self.assertNotEqual(self.replay.person, self.replay.worn)

        def never(*args):
            self.fail("Identical pixels must be rejected before review")

        self.replay.engine.review = never
        self.assertEqual(self.act()["state"], "unavailable")

    def test_preview_private_trailer(self):
        expected = self.replay.person
        self.replay.person += b"private synthetic test marker"
        transport = self.replay.transport

        def inspect(method, path, data):
            if method == "POST":
                self.assertEqual(
                    base64.b64decode(data["inputs"]["model_image"].split(",")[1]),
                    expected,
                )
            reply = transport(method, path, data)
            if method == "GET":
                reply["output"] = [
                    "data:image/png;base64,"
                    + base64.b64encode(self.replay.worn + b"secret").decode()
                ]
            return reply

        self.replay.transport = inspect
        self.submit()
        self.assertEqual(base64.b64decode(self.act()["png"]), self.replay.worn)

    def test_preview_revoked_during_delivery(self):
        self.submit()
        self.replay.hook = lambda: self.choice(False, 1)
        self.act(status=403)
        self.assertEqual(self.replay.calls, ["POST", "GET"])

    def test_preview_lost_stock(self):
        self.submit()
        self.call("acash", "/sales", {"piece_tags": ["tee"]})
        self.assertIsNone(self.act()["png"])
        self.assertEqual(self.replay.calls, ["POST"])

    def test_preview_replaced_grant(self):
        self.replay.consent = False
        self.assertEqual(self.act("start")["state"], "unavailable")
        self.replay.consent = True
        self.submit()
        self.replay.epoch = uuid4()
        self.assertIsNone(self.act()["png"])
        self.assertEqual(self.replay.calls, ["POST"])

    def test_preview_expired(self):
        self.submit()
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.preview_job SET deadline=now() WHERE look_id=%s",
                (self.look,),
            )
        self.assertEqual(self.act()["state"], "unavailable")
        self.assertEqual(self.replay.calls, ["POST"])
        with psycopg.connect(**self.admin) as c:
            c.execute(
                """INSERT INTO fv.expiry_assignment(login_oid,store_id)
                    SELECT oid,%s FROM pg_roles WHERE rolname=SESSION_USER""",
                (self.other,),
            )
        self.assertNotIn("previews_scrubbed", expiry.tick(self.admin))
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.expiry_assignment SET store_id=%s WHERE store_id=%s",
                (self.shop, self.other),
            )
        self.assertEqual(expiry.tick(self.admin)["previews_scrubbed"], 1)
        self.assertNotIn("previews_scrubbed", expiry.tick(self.admin))
        with psycopg.connect(**self.admin) as c:
            self.assertEqual(
                c.execute(
                    """SELECT state,binding,external_id,ticket,dispatch_until
                FROM fv.preview_job WHERE look_id=%s""",
                    (self.look,),
                ).fetchone(),
                ("blocked", None, None, None, None),
            )
        self.assertEqual(self.ledger(), (1, 1, 0, 0, 0, 1))
        self.assertEqual(self.act("start")["state"], "unavailable")


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(
        Preview(n) for n in vars(Preview) if n.startswith("test_preview_")
    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
