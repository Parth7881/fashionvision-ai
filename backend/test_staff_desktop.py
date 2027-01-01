"""Branch boundaries and grant termination for the staff desktop."""

import asyncio
import sys
import unittest
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent / ".deps"))
import httpx
import psycopg
import test_api


class Desktop(test_api.ApiChecks):
    def setUp(self):
        super().setUp()
        self.staff_issuer()
        self.account, sub = self.staff_link()
        self.proof = self.staff_jwt(sub)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "INSERT INTO fv.membership(store_id,account_id,staff_role) VALUES (%s,%s,'cashier')",
                (self.other, self.account),
            )

    def grant(self, shop, key=None, status=200):
        return self.call(
            self.proof,
            "/sessions/select-store",
            {"store_id": str(shop)},
            status,
            key=key,
            version=2,
        ).json()

    def test_desktop_signout_does_not_end_another_branch(self):
        key = str(uuid4())
        a = self.grant(self.shop, key)["access_token"]
        b = self.grant(self.other)["access_token"]
        self.assertEqual(
            self.phone_v2("/sessions/current", actor=a),
            {"store_id": str(self.shop), "name": "a", "staff_role": "owner"},
        )
        self.phone_v2("/sessions/end", {"store_id": str(self.other)}, 422, actor=a)
        self.phone_v2("/sessions/end", {}, 204, actor=a)
        self.phone_v2("/sessions/current", status=401, actor=a)
        self.call(a, "/catalogue", status=401)
        self.grant(self.shop, key, status=403)
        self.assertEqual(
            self.phone_v2("/sessions/current", actor=b)["staff_role"], "cashier"
        )
        self.phone_v2("/devices", status=403, actor=b)

    def test_desktop_identity_and_device_are_not_grants(self):
        for actor, code in [(self.proof, 401), ("a0", 403), ("me", 403)]:
            self.phone_v2("/sessions/current", status=code, actor=actor)
            self.phone_v2("/sessions/end", {}, code, actor=actor)

    def test_desktop_preflight_boundary(self):
        from fashion_api.staff import DesktopOrigins

        async def probe(app, origin, path, allowed):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                r = await client.options(
                    path,
                    headers={
                        "Origin": origin,
                        "Access-Control-Request-Method": "POST",
                        "Access-Control-Request-Headers": "authorization,content-type,idempotency-key",
                    },
                )
            self.assertEqual(
                r.headers.get("access-control-allow-origin"),
                origin if allowed else None,
            )

        origin = "https://tauri.localhost"
        path = "/v2/sessions/select-store"
        asyncio.run(probe(self.app, origin, path, False))
        self.staff_issuer()
        self.app.add_middleware(DesktopOrigins)
        asyncio.run(probe(self.app, origin, path, True))
        asyncio.run(probe(self.app, "https://untrusted.invalid", path, False))
        asyncio.run(probe(self.app, origin, "/v1/sales", False))

    def test_desktop_resume_checks_role_and_membership(self):
        token = self.grant(self.shop)["access_token"]
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.membership SET staff_role='cashier' WHERE account_id=%s AND store_id=%s",
                (self.account, self.shop),
            )
        self.assertEqual(
            self.phone_v2("/sessions/current", actor=token)["staff_role"], "cashier"
        )
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.membership SET revoked_at=now() WHERE account_id=%s AND store_id=%s",
                (self.account, self.shop),
            )
        self.phone_v2("/sessions/current", status=401, actor=token)


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(
        Desktop(n) for n in vars(Desktop) if n.startswith("test_")
    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
