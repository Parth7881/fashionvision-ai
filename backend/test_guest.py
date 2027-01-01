"""Guest HTTP + real PostgreSQL. Only disposable authentication and generated stock."""

import asyncio
import base64
import secrets
import unittest
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import cv2
import numpy as np
import test_api
from fashion_api import expiry, guest
from fashion_api.main import create_app

httpx = test_api.httpx
psycopg = test_api.psycopg
ORIGIN = "https://shop.invalid"
HEAD = {"Origin": ORIGIN, "X-FV-Guest": "1"}
RES = "/v3/guest/reservations"
STATUS = "/v3/guest/status"


class Guest(test_api.ApiChecks):
    def setUp(self):
        super().setUp()
        self.app = create_app(
            self.db,
            secrets.token_bytes(32),
            guest_origin=getattr(self, "origin", ORIGIN),
            customer_provider=getattr(self, "provider", None),
            staff_desktop=True,
            branch_desk=True,
        )
        self.receive("unit", self.shirt)
        self.receive("bottom", self.pant)
        self.path = (
            "/fittings/" + self.phone_v2("/fittings", test_api.SELECT)["fitting_id"]
        )
        self.fid = self.path.split("/")[-1]
        self.summary = self.phone_v2(self.path + "/recommendations", test_api.ANALYSE)
        self.phone_v2(
            self.path + "/display-choice",
            {"revision": 1, "display_version": 0, "show_on_device": False},
        )
        self.args = {"revision": 1, "display_version": 1}
        self.issue_key = str(uuid4())
        self.browser_key = str(uuid4())
        self.ticket = self.issue()
        qr = cv2.imdecode(
            np.frombuffer(base64.b64decode(self.ticket["qr"]), np.uint8),
            cv2.IMREAD_GRAYSCALE,
        )
        self.url = cv2.QRCodeDetector().detectAndDecode(qr)[0]
        self.assertTrue(
            self.url.startswith(getattr(self, "origin", ORIGIN) + "/claim#")
        )
        self.token = self.url.split("#")[1]
        self.pid = self.ticket["pass_id"]

    def issue(self, status=200, key=None):
        return self.call(
            "a0",
            self.path + "/handoffs",
            self.args,
            status,
            key or self.issue_key,
            version=3,
        ).json()

    def web(
        self, path=STATUS, body=None, status=200, cookie=None, key=None, headers=HEAD
    ):
        async def send():
            h = dict(headers)
            if cookie:
                h["cookie"] = "__Host-fv-guest=" + cookie
            if body is not None:
                h["idempotency-key"] = key or self.browser_key
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app), base_url=ORIGIN
            ) as client:
                return await client.request(
                    "GET" if body is None else "POST", path, json=body, headers=h
                )

        r = asyncio.run(send())
        if status:
            self.assertEqual(r.status_code, status, r.text[:90])
        self.assertIn("no-store", r.headers.get("cache-control", ""))
        return r

    def reserve(self):
        response = self.web(RES, {"token": self.token})
        header = response.headers["set-cookie"].lower()
        for part in ("secure", "httponly", "samesite=strict", "path=/"):
            self.assertIn(part, header)
        self.cookie = response.cookies["__Host-fv-guest"]
        self.rid = response.json()["reservation_id"]
        self.visit = "/v3/guest/visit?reservation_id=" + self.rid

    def action(self, choice="approve", status=200, who="a0", key=None, rid=None):
        return self.call(
            who,
            "/reservations/" + (rid or self.rid) + "/decision",
            {
                **self.args,
                "fitting_id": self.fid,
                "action": choice,
                "pass_id": self.pid,
            },
            status,
            key,
            version=3,
        ).json()

    def check(self):
        return self.call(
            "a0",
            self.path + "/handoffs/" + self.pid + "?revision=1&display_version=1",
            version=3,
        ).json()

    def finish(self):
        self.phone_v2(self.path + "/finish", {"revision": 1}, 204)

    def test_consent_isolation_and_replay(self):
        self.assertEqual(self.ticket, self.issue())
        self.assertEqual(self.check()["stage"], "issued")
        self.call(
            "a0",
            self.path + "/handoffs",
            {**self.args, "display_version": 2},
            409,
            self.issue_key,
            version=3,
        )
        self.call(
            "a0", "/shortlists/" + self.summary["shortlist_id"] + "/handoff", {}, 404
        )
        self.call(None, "/claims", {}, 404)
        for h in (
            {},
            {"Origin": ORIGIN},
            {**HEAD, "Origin": "https://other.invalid"},
            {**HEAD, "Sec-Fetch-Site": "cross-site"},
        ):
            self.web(RES, {"token": self.token}, 403, headers=h)
        self.reserve()
        first = self.check()
        self.assertEqual(first, self.web(cookie=self.cookie).json())
        self.assertEqual(len(first["match_code"]), 6)
        self.web(self.visit, cookie=self.cookie, status=404)
        self.web(self.visit, status=401)
        self.web(cookie=self.token, status=404)
        self.action(who="a1", status=409)
        self.action(who="b0", status=409)
        self.action(who="astaff", status=403)
        self.action(rid=str(uuid4()), status=409)
        self.issue(409, str(uuid4()))
        k = str(uuid4())
        approved = self.action(key=k)
        self.assertEqual(self.action(key=k), approved)
        self.assertEqual(approved["expires"], first["expires"])
        self.action("reject", 409, key=k)
        self.web(self.visit + "1", cookie=self.cookie, status=422)
        self.web(
            self.visit.replace(self.rid, str(uuid4())), cookie=self.cookie, status=404
        )
        self.action("reject")
        self.web(self.visit, cookie=self.cookie, status=404)
        self.web(RES, {"token": self.token}, 409)
        self.assertNotEqual(self.issue(key=str(uuid4()))["pass_id"], self.pid)

    def test_first_browser_wins(self):
        def call(k):
            return self.web(RES, {"token": self.token}, None, key=k)

        keys = [str(uuid4()), str(uuid4())]
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(call, keys))
        self.assertEqual(sorted(r.status_code for r in results), [200, 409])
        i = next(i for i, r in enumerate(results) if r.status_code == 200)
        self.assertEqual(
            results[i].cookies["__Host-fv-guest"],
            call(keys[i]).cookies["__Host-fv-guest"],
        )
        self.assertFalse(results[1 - i].cookies)
        self.finish()
        self.web(cookie=results[i].cookies["__Host-fv-guest"], status=404)

    def expire(self):
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.guest_pass SET deadline=clock_timestamp() WHERE id=%s",
                (self.pid,),
            )

    def test_release_and_replacement(self):
        guest.check_release(self.db)
        self.call(
            "a0",
            self.path
            + "/handoffs/"
            + self.pid
            + "?revision=2147483648&display_version=1",
            status=422,
            version=3,
        )
        self.assertNotEqual(self.issue(key=str(uuid4()))["pass_id"], self.pid)
        self.web(RES, {"token": self.token}, 409)
        self.issue(409)

    def test_expired_pending(self):
        self.reserve()
        self.expire()
        self.action(status=409)
        self.web(cookie=self.cookie, status=404)
        self.web(RES, {"token": self.token}, 409)
        self.assertNotEqual(self.issue(key=str(uuid4()))["pass_id"], self.pid)

    def test_changed_display_closes_pending(self):
        self.reserve()
        self.phone_v2(
            self.path + "/display-choice",
            {"revision": 1, "display_version": 1, "show_on_device": True},
        )
        self.action(status=409)
        self.web(cookie=self.cookie, status=404)

    def test_expired_issue(self):
        self.expire()
        self.web(RES, {"token": self.token}, 409)
        self.issue(409)

    def test_finish_live_stock_and_purge(self):
        self.reserve()
        self.action()

        def read():
            return self.web(self.visit, cookie=self.cookie).json()["looks"][0]

        first = read()
        self.assertEqual(first["items"][0]["recommended_size"], "M")
        self.finish()
        self.assertEqual(first, read())
        self.call("acash", "/sales", {"piece_tags": ["unit"]})
        changed = read()
        self.assertEqual(first["look_id"], changed["look_id"])
        self.assertFalse(changed["items"][0]["available"])
        self.assertIsNone(changed["items"][0]["recommended_size"])
        self.expire()
        self.web(self.visit, cookie=self.cookie, status=404)
        password = secrets.token_urlsafe(32)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                psycopg.sql.SQL(
                    "CREATE ROLE guest_expiry LOGIN NOINHERIT PASSWORD {} IN ROLE fv_expiry"
                ).format(psycopg.sql.Literal(password))
            )
            c.execute(
                "INSERT INTO fv.expiry_assignment VALUES ('guest_expiry'::regrole,%s)",
                (self.shop,),
            )
        self.assertEqual(
            expiry.tick(dict(self.admin, user="guest_expiry", password=password))[
                "guests_purged"
            ],
            1,
        )
        with psycopg.connect(**self.admin) as c:
            for table in ["guest_pass", "shortlist", "observation"]:
                self.assertEqual(
                    c.execute(
                        psycopg.sql.SQL(
                            "SELECT count(*) FROM fv.{} WHERE fitting_id=%s"
                        ).format(psycopg.sql.Identifier(table)),
                        (self.fid,),
                    ).fetchone(),
                    (0,),
                )

    def test_revision_revokes(self):
        self.reserve()
        self.action()
        self.phone_v2(self.path + "/revise", dict(test_api.SELECT, revision=1))
        self.web(self.visit, cookie=self.cookie, status=404)

    def test_revocation_after_finish(self):
        self.reserve()
        self.action()
        self.finish()
        self.call(
            "astaff", "/devices/" + str(self.phone) + "/revoke", {}, 204, version=2
        )
        self.web(self.visit, cookie=self.cookie, status=404)

    def test_finish_approval_race(self):
        self.reserve()
        with ThreadPoolExecutor(2) as pool:
            decision = pool.submit(self.action, status=None)
            self.finish()
        result = decision.result()
        self.web(
            self.visit,
            cookie=self.cookie,
            status=200 if result.get("stage") == "approved" else 404,
        )


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(Guest(k) for k in vars(Guest) if k.startswith("test_"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
