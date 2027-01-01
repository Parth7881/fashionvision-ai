"""Only loopback ASGI and a local signed identity fixture. No external accounts."""

import json
import secrets
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import test_guest
from cryptography.hazmat.primitives.asymmetric import ec
from fashion_api import customer, guest, staff

ROOT = "/v3/account"
ADDRESS = "case@example.invalid"
httpx = test_guest.httpx


class Mail:
    def __init__(self):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.issuer = staff.StaffIssuer(
            "https://shopper.supabase.co/auth/v1",
            "local",
            self.key.public_key(),
            secrets.token_bytes(32),
        )
        self.provider = customer.Provider(
            self.issuer, "sb_publishable_fixture_only", httpx.MockTransport(self.reply)
        )
        self.claims = {}
        self.owners = {}
        self.sent = []

    def reply(self, request):
        import jwt

        assert str(request.url).startswith(self.issuer.issuer + "/")
        assert request.headers["apikey"] == self.provider.publishable
        body = json.loads(request.content)
        email = body["email"]
        assert email.endswith("@example.invalid")
        if request.url.path.endswith("/otp"):
            self.sent.append(body)
            return httpx.Response(200, json={})
        assert request.url.path.endswith("/verify") and body["type"] == "email"
        if body["token"] != "164802":
            return httpx.Response(400, json={})
        sub = self.owners.setdefault(email, str(uuid4()))
        now = int(time.time())
        claims = {
            "sub": sub,
            "iss": self.issuer.issuer,
            "email": email,
            "exp": now + 3600,
            "iat": now,
            "aud": "authenticated",
            "role": "authenticated",
            "session_id": str(uuid4()),
            "is_anonymous": False,
            **self.claims,
        }
        token = jwt.encode(
            claims, self.key, algorithm="ES256", headers={"kid": "local"}
        )
        return httpx.Response(
            200,
            json={
                "access_token": token,
                "user": {
                    "id": sub,
                    "email": email,
                    "email_confirmed_at": "2026-01-01T00:00:00Z",
                },
            },
        )


class Account(test_guest.Guest):
    def setUp(self):
        self.mail = Mail()
        self.provider = self.mail.provider
        super().setUp()
        self.reserve()
        self.save_path = "/v3/reservations/" + self.rid + "/save"
        self.item = ROOT + "/visits/" + self.rid
        self.once = {"mode": "once"}
        self.delete = {"confirm": "delete", "version": 1}

    def req(self, auth, path, body=None, status=200, key=None, **kw):
        headers = {**test_guest.HEAD, **auth, **kw}
        return self.web(path, body, status, key=key or str(uuid4()), headers=headers)

    def credentials(self, r):
        value = r.cookies[customer.COOKIE]
        self.assertIn("HttpOnly", r.headers["set-cookie"])
        return {
            "cookie": customer.COOKIE
            + "="
            + value
            + "; "
            + guest.COOKIE
            + "="
            + self.cookie,
            "x-fv-csrf": r.json()["csrf"],
        }

    def begin(self, email=ADDRESS):
        r = self.req({}, ROOT + "/code", {"email": email, "purpose": "login"})
        self.assertNotIn(email, r.text)
        self.assertFalse(self.mail.sent[-1]["create_user"])
        return self.credentials(r)

    def login(self, email=ADDRESS):
        code = self.begin(email)
        r = self.req(code, ROOT + "/verify", {"email": email, "code": "164802"})
        self.assertFalse(r.json()["automatic"])
        s = self.credentials(r)
        self.assertNotEqual(code, s)
        self.req(code, ROOT + "/visits", status=403)
        return s

    def test_customer_configuration_and_blocked_cookie(self):
        from cryptography.hazmat.primitives import serialization

        key = self.mail.issuer.public_key.public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        env = {
            "FV_CUSTOMER_ISSUER": self.mail.issuer.issuer,
            "FV_CUSTOMER_JWT_PUBLIC_KEY": key.decode(),
            "FV_CUSTOMER_JWT_KID": "local",
            "FV_CUSTOMER_TOKEN_KEY": secrets.token_hex(32),
            "FV_CUSTOMER_PUBLISHABLE_KEY": "sb_publishable_" + secrets.token_hex(20),
        }
        self.assertIsNone(customer.configure({}))
        self.assertEqual(customer.configure(env).pins.issuer, self.mail.issuer.issuer)
        for bad in [
            {"FV_STAFF_ISSUER": self.mail.issuer.issuer},
            {"FV_CUSTOMER_JWT_KID": ""},
            {"FV_CUSTOMER_PUBLISHABLE_KEY": "secret"},
        ]:
            with self.assertRaises(ValueError):
                customer.configure({**env, **bad})
        otp = self.begin()
        self.req({}, ROOT + "/verify", {"email": ADDRESS, "code": "164802"}, 401)
        self.req(
            otp,
            ROOT + "/verify",
            {"email": "other@example.invalid", "code": "164802"},
            401,
        )
        with test_guest.psycopg.connect(**self.admin) as c:
            c.execute("UPDATE fv.customer_session SET expires=now()")
        self.req(otp, ROOT + "/verify", {"email": ADDRESS, "code": "164802"}, 401)
        self.assertFalse(self.mail.owners)

    def test_cleanup_after_finish(self):
        from fashion_api import expiry

        self.action()
        a = self.login()
        self.req(a, self.save_path, self.once)
        self.finish()
        password = secrets.token_urlsafe(32)
        sql = test_guest.psycopg.sql
        with test_guest.psycopg.connect(**self.admin) as c:
            c.execute(
                sql.SQL(
                    "CREATE ROLE account_expiry LOGIN NOINHERIT PASSWORD {} IN ROLE fv_expiry"
                ).format(sql.Literal(password))
            )
            c.execute(
                "INSERT INTO fv.expiry_assignment VALUES ('account_expiry'::regrole,%s)",
                (self.shop,),
            )
            c.execute("UPDATE fv.customer_receipt SET deadline=now()")
            c.execute("UPDATE fv.customer_limit SET until_at=now()")
        config = dict(self.admin, user="account_expiry", password=password)
        first = expiry.tick(config)
        self.assertEqual(first["guests_purged"], 1)
        self.assertGreater(first["account_rows_purged"], 1)
        self.req(a, self.item)
        self.req(a, self.item + "/delete", self.delete)
        with test_guest.psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.customer_deletion SET removed_at=now()-interval '31 days'"
            )
            c.execute("UPDATE fv.customer_session SET expires=now()")
        self.assertEqual(expiry.tick(config)["account_rows_purged"], 2)
        self.req(a, self.item, status=403)

    def test_pins_attempts_and_expiry(self):
        guest.check_release(self.db, accounts=True)
        a = self.begin()
        self.req({}, ROOT + "/code", {"email": ADDRESS, "purpose": "login"}, 429)
        for claims in [
            {"iss": "other"},
            {"aud": "other"},
            {"exp": 1},
            {"email": "wrong@example.invalid"},
            {"is_anonymous": True},
        ]:
            self.mail.claims = claims
            self.req(a, ROOT + "/verify", {"email": ADDRESS, "code": "164802"}, 401)
        self.mail.claims = {}
        self.req(a, ROOT + "/verify", {"email": ADDRESS, "code": "164802"}, 401)
        self.req(a, ROOT + "/visits", status=403)
        b = self.login("other@example.invalid")
        with test_guest.psycopg.connect(**self.admin) as c:
            c.execute("UPDATE fv.customer_session SET expires=now()")
        self.req(b, ROOT + "/visits", status=403)

    def test_save_after_finish_delete_replay(self):
        a = self.login()
        self.req(a, self.save_path, self.once, 409)
        self.action()
        self.finish()
        self.req(a, ROOT + "/visits")
        k = str(uuid4())
        self.req(a, self.save_path, self.once, key=k)
        self.req(a, self.save_path, self.once, key=k)
        self.req(a, self.save_path, {"mode": "also_future"}, 409, key=k)
        self.web(self.visit, cookie=self.cookie, status=404)
        self.assertEqual(len(self.req(a, ROOT + "/visits").json()["visits"]), 1)
        first = self.req(a, self.item).json()
        self.assertEqual(first["looks"][0]["items"][0]["recommended_size"], "M")
        self.call("acash", "/sales", {"piece_tags": ["unit"]})
        changed = self.req(a, self.item).json()
        self.assertFalse(changed["looks"][0]["items"][0]["available"])
        self.assertIsNone(changed["looks"][0]["items"][0]["recommended_size"])
        op = str(uuid4())
        self.req(a, self.item + "/delete", self.delete, key=op)
        self.req(a, self.item + "/delete", self.delete, key=op)
        self.assertTrue(self.req(a, self.item + "/deletions/" + op).json()["removed"])
        self.req(a, self.save_path, self.once, 409, key=k)
        self.req(a, self.item, status=404)
        with test_guest.psycopg.connect(**self.admin) as c:
            for table in ("customer_visit", "customer_piece", "customer_receipt"):
                count = c.execute(
                    test_guest.psycopg.sql.SQL("SELECT count(*) FROM fv.{}").format(
                        test_guest.psycopg.sql.Identifier(table)
                    )
                ).fetchone()[0]
                self.assertEqual(count, 0)

    def test_isolation_and_optimistic_edits(self):
        self.action()
        a = self.login()
        self.req(a, self.save_path, self.once, 403, **{"x-fv-csrf": "x"})
        self.req(a, self.save_path, self.once, 403, Origin="https://other.invalid")
        self.req(a, self.save_path, self.once, 401, cookie=a["cookie"].split(";")[0])
        self.req(a, self.save_path, self.once)
        b = self.login("other@example.invalid")
        self.req(b, self.item, status=404)
        self.assertFalse(self.req(b, ROOT + "/visits").json()["visits"])
        patch = {"version": 1, "note": "Keep for Friday", "favourite": True}
        self.req(b, self.item + "/edit", patch, 409)
        self.req(b, self.item + "/delete", self.delete, 409)
        self.req(a, self.item + "/edit", patch)
        self.req(a, self.item + "/edit", patch, 409)
        self.req(a, self.item + "/delete", self.delete, 409)
        self.assertEqual(self.req(a, self.item).json()["note"], patch["note"])
        self.req(a, ROOT + "/logout", {})
        self.req(a, self.item, status=403)
        self.req(b, self.item, status=403, **{"x-fv-csrf": a["x-fv-csrf"]})

    def test_concurrent_owners(self):
        self.action()
        owners = [self.login(), self.login("other@example.invalid")]
        with ThreadPoolExecutor(2) as pool:
            codes = list(
                pool.map(
                    lambda a: self.req(a, self.save_path, self.once, None).status_code,
                    owners,
                )
            )
        self.assertEqual(sorted(codes), [200, 409])
        self.req(owners[codes.index(409)], self.item, status=404)

    def next_visit(self, a):
        self.ticket = self.issue(key=str(uuid4()))
        qr = test_guest.cv2.imdecode(
            test_guest.np.frombuffer(
                test_guest.base64.b64decode(self.ticket["qr"]), test_guest.np.uint8
            ),
            0,
        )
        self.pid = self.ticket["pass_id"]
        self.token = (
            test_guest.cv2.QRCodeDetector().detectAndDecode(qr)[0].split("#")[1]
        )
        self.browser_key = str(uuid4())
        self.reserve()
        self.action()
        self.save_path = "/v3/reservations/" + self.rid + "/save"
        a["cookie"] = (
            a["cookie"].split(";")[0] + "; " + guest.COOKIE + "=" + self.cookie
        )

    def test_pagination_and_new_login(self):
        self.action()
        a = self.login()
        self.req(a, self.save_path, self.once)
        with test_guest.psycopg.connect(**self.admin) as c:
            c.execute("""INSERT INTO fv.customer_visit(id,owner_id,branch,presentation,collection,category,pairing_epoch)
             SELECT gen_random_uuid(),owner_id,branch,presentation,collection,category,pairing_epoch
             FROM fv.customer_visit CROSS JOIN generate_series(1,10)""")
            c.execute("UPDATE fv.customer_limit SET until_at=clock_timestamp()")
        self.req(a, ROOT + "/logout", {})
        b = self.login()
        first = self.req(b, ROOT + "/visits").json()
        self.assertEqual(len(first["visits"]), 10)
        second = self.req(b, ROOT + "/visits?cursor=" + first["next_cursor"]).json()
        self.assertEqual([v["id"] for v in second["visits"]], [self.rid])
        self.assertIsNone(second["next_cursor"])
        self.req(b, self.item)

    def test_lost_binding_and_late_login(self):
        self.action()
        self.expire()
        a = self.login()
        self.req(a, self.save_path, self.once, 409)
        self.assertFalse(self.req(a, ROOT + "/visits").json()["visits"])

    def test_post_save_revision_and_new_subject(self):
        self.action()
        a = self.login()
        self.req(a, self.save_path, self.once)
        self.phone_v2(
            self.path + "/revise", dict(test_guest.test_api.SELECT, revision=1)
        )
        self.req(a, self.item)
        self.req(a, ROOT + "/logout", {})
        with test_guest.psycopg.connect(**self.admin) as c:
            c.execute("UPDATE fv.customer_limit SET until_at=clock_timestamp()")
        self.mail.owners.clear()
        b = self.login()
        self.req(b, self.item, status=404)
        self.assertFalse(self.req(b, ROOT + "/visits").json()["visits"])

    def test_auto_requires_opt_in_and_new_grant(self):
        a = self.login()
        self.action()
        self.req(a, self.save_path, {"mode": "automatic"}, 409)
        self.req(a, self.save_path, {"mode": "also_future"})
        self.assertTrue(self.req(a, ROOT + "/session").json()["automatic"])
        self.next_visit(a)
        self.req(a, self.save_path, {"mode": "automatic"})
        self.assertEqual(len(self.req(a, ROOT + "/visits").json()["visits"]), 2)
        self.next_visit(a)
        self.assertFalse(
            self.req(a, ROOT + "/disable-auto-save", {}).json()["automatic"]
        )
        self.req(a, self.save_path, {"mode": "automatic"}, 409)
        self.req(a, ROOT + "/visits?cursor=-1", status=422)
        self.req(
            a,
            self.item + "/edit",
            {"version": 1, "note": "\x00", "favourite": True},
            422,
        )
        self.req(a, self.item + "/delete", {"version": 1}, 422)


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(
        Account(k) for k in vars(Account) if k.startswith("test_")
    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
