"""Branch desk acceptance using the HTTP boundary and disposable PostgreSQL."""

import asyncio
import secrets
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).parent / ".deps"))
import httpx
import psycopg
import test_api
from fashion_api.main import create_app


class Desk(test_api.ApiChecks):
    def setUp(self):
        super().setUp()
        self.disabled = self.app
        self.app = create_app(
            self.db, secrets.token_bytes(32), staff_desktop=True, branch_desk=True
        )

    def test_capability_boundary(self):
        path = "/capabilities"
        self.call(None, path, version=3, status=401)
        self.call("astaff", path, version=3, status=403)
        self.assertEqual(
            self.call("a0", path, version=3).json(),
            {
                "fitting_version": 2,
                "camera": "off",
                "guest":False,
                "outfits": False,
                "paired": False,
                "previews": False,
                "idle_seconds": 120,
                "max_looks": 10,
            },
        )
        self.app = create_app(
            self.db, secrets.token_bytes(32), outfits=True, camera_station="trial"
        )
        data = self.call("a0", path, version=3).json()
        self.assertTrue(data["outfits"])
        self.assertEqual(data["camera"], "trial")

    def test_webview_stock_preflight(self):
        async def check():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app), base_url="https://test"
            ) as client:
                for path in [
                    "/v2/desk/stock-version",
                    "/v3/stock/snapshot",
                    "/v3/stock/changes",
                    "/v3/capabilities",
                ]:
                    for origin in (
                        "https://tauri.localhost",
                        "https://unknown.invalid",
                    ):
                        r = await client.options(
                            path,
                            headers={
                                "Origin": origin,
                                "Access-Control-Request-Method": "GET",
                                "Access-Control-Request-Headers": "authorization",
                            },
                        )
                        self.assertEqual(
                            r.headers.get("access-control-allow-origin"),
                            origin
                            if origin == "https://tauri.localhost"
                            and path != "/v3/capabilities"
                            else None,
                        )

        asyncio.run(check())

    def test_sync_replay_and_isolation(self):
        path = "/stock/snapshot"
        self.call(None, path, status=401, version=3)
        self.call("a0", path, status=403, version=3)
        start = self.call("astaff", path, version=3).json()
        self.assertEqual(start["overview"]["available"], 0)
        changes = "/stock/changes?limit=2&after=" + start["cursor"]
        self.call("bstaff", changes, status=409, version=3)
        self.call("astaff", changes + "x", status=409, version=3)
        self.call("a0", changes, status=403, version=3)
        self.call(
            "astaff", changes.replace("limit=2", "limit=101"), status=422, version=3
        )
        self.assertEqual(self.call("acash", changes, version=3).json()["revisions"], [])
        self.receive("aa", self.shirt)
        key = str(uuid4())
        for _ in range(2):
            sale = self.call("acash", "/sales", {"piece_tags": ["aa"]}, key=key).json()
        self.call(
            "acash", "/returns", {"sale_id": sale["sale_id"], "piece_tags": ["aa"]}
        )
        part = self.call("acash", changes, version=3).json()
        self.assertEqual(part, self.call("astaff", changes, version=3).json())
        self.assertEqual(part["revisions"], ["1", "2"])
        self.assertTrue(part["more"])
        end = self.call(
            "astaff", "/stock/changes?after=" + part["cursor"], version=3
        ).json()
        self.assertEqual(end["revisions"], ["3"])
        self.assertFalse(end["more"])
        final = self.call("acash", path, version=3).json()
        self.assertEqual(final["cursor"], end["cursor"])
        self.assertEqual(final["overview"]["available"], 1)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.piece SET sale_id=%s WHERE store_id=%s AND tag='aa'",
                (sale["sale_id"], self.shop),
            )
        self.assertEqual(
            self.call("astaff", path, status=503, version=3).json()["code"],
            "stock_inconsistent",
        )

    def test_sync_concurrent_snapshot_and_gap(self):
        path = "/stock/snapshot"

        def read():
            return self.call("acash", path, version=3).json()

        start = read()["cursor"]

        def run(i):
            if i % 3:
                self.receive("batch-" + str(i), self.shirt)
            else:
                state = read()["overview"]
                self.assertEqual(state["available"], int(state["revision"]))

        with ThreadPoolExecutor(max_workers=5) as pool:
            list(pool.map(run, range(60)))
        state = read()
        self.assertEqual(state["overview"]["available"], 40)
        device = self.call("a0", "/catalogue").json()
        self.assertEqual(sum(i["quantity"] for i in device["items"]), 40)
        self.assertEqual(str(device["stock_revision"]), state["overview"]["revision"])
        # A failed multi-tag sale must leave neither a visible gap nor a partial sale.
        self.call("acash", "/sales", {"piece_tags": ["batch-1", "missing"]}, status=409)
        self.assertEqual(read()["cursor"], state["cursor"])
        self.assertEqual(read()["overview"]["available"], 40)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.store SET stock_revision=stock_revision+1 WHERE id=%s",
                (self.shop,),
            )
        self.assertEqual(
            self.call(
                "astaff", "/stock/changes?after=" + start, status=409, version=3
            ).json()["code"],
            "reset_required",
        )
        self.call("astaff", path, status=503, version=3)

    def view(self, user="astaff"):
        return self.call(user, "/desk/overview", version=2).json()

    def test_stock_version_is_private_read_only_and_branch_scoped(self):
        path = "/desk/stock-version"
        self.assertNotIn("/v2" + path, self.disabled.openapi()["paths"])

        def read(actor):
            return self.call(actor, path, version=2).json()

        before = read("astaff")
        self.assertEqual(
            before, {"store_id": str(self.shop), "revision": self.view()["revision"]}
        )
        self.assertEqual(read("acash"), before)
        self.call("a0", path, version=2, status=403)
        self.call(None, path, version=2, status=401)
        other = read("bstaff")
        self.receive("last", self.shirt)
        stocked = read("acash")
        self.assertGreater(int(stocked["revision"]), int(before["revision"]))
        key = str(uuid4())
        for _ in range(2):
            self.call("acash", "/sales", {"piece_tags": ["last"]}, key=key)
        sold = read("astaff")
        self.assertEqual(int(sold["revision"]), int(stocked["revision"]) + 1)
        self.assertEqual(self.view()["available"], 0)
        self.assertEqual(read("bstaff"), other)

    def change(self, body, user="astaff", status=204, key=None):
        return self.call(user, "/desk/change", body, status, key, version=2).status_code

    def member(self):
        return next(x for x in self.view()["roster"]["members"] if not x["self"])

    def access(self, role="catalogue_editor"):
        m = self.member()
        return {
            "action": "access",
            "target": m["id"],
            "version": m["version"],
            "role": role,
            "publish": False,
        }

    def test_counts(self):
        self.assertNotIn("/v2/desk/overview", self.disabled.openapi()["paths"])
        self.assertEqual(self.view()["unreceived"], 2)
        self.receive("aa", self.shirt)
        self.receive("bb", self.shirt)
        self.call(
            "bstaff", "/stock/receipts", {"piece_tag": "cc", "variant_id": self.foreign}
        )
        sale = self.call("acash", "/sales", {"piece_tags": ["aa", "bb"]}).json()
        result = self.view()
        self.assertEqual(
            [
                result[k]
                for k in (
                    "available",
                    "published",
                    "empty",
                    "unreceived",
                    "sales",
                    "sold",
                    "returned",
                )
            ],
            [0, 2, 2, 1, 1, 2, 0],
        )
        self.call(
            "astaff", "/returns", {"sale_id": sale["sale_id"], "piece_tags": ["bb"]}
        )
        result = self.view("acash")
        self.assertEqual(
            [result[k] for k in ("available", "empty", "returned", "drafts", "roster")],
            [1, 1, 1, None, None],
        )
        self.assertEqual(sum(r["quantity"] for r in result["recent"]), 1)
        self.assertEqual(self.view("bstaff")["sold"], 0)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.edition SET retired_at=now() WHERE variant_id=%s",
                (self.shirt,),
            )
        self.assertEqual(self.view()["available"], 0)

    def test_permissions_and_history(self):
        for user, code in [("a0", 403), ("me", 403), (None, 401)]:
            self.call(user, "/desk/overview", status=code, version=2)
        body = self.access()
        self.change(body, "acash", 403)
        self.change(body, "bstaff", 409)
        self.change(body | {"target": str(self.owner)}, status=403)
        self.change(body | {"role": "owner", "publish": True}, status=422)
        self.call("acash", "/desk/history", status=403, version=2)
        events = self.call("astaff", "/desk/history", version=2).json()["events"]
        self.assertEqual([e["result"] for e in events], ["denied", "denied"])
        self.assertEqual(
            len(self.call("bstaff", "/desk/history", version=2).json()["events"]), 1
        )
        with psycopg.connect(**self.admin) as c:
            c.execute("SET LOCAL ROLE fv_backend")
            with (
                self.assertRaises(psycopg.errors.InsufficientPrivilege),
                c.transaction(),
            ):
                c.execute("SELECT * FROM fv.desk_event")

    def test_access_and_retry(self):
        key = str(uuid4())
        body = self.access() | {"publish": True}
        self.change(body, key=key)
        self.change(body, key=key)
        self.change(body | {"publish": False}, status=409, key=key)
        self.change(body, status=409)
        self.assertTrue(self.member()["publish"])
        self.call("acash", "/desk/overview", status=401, version=2)
        self.assertEqual(self.view("bcash")["role"], "cashier")
        self.change(self.access("disabled"))
        self.assertFalse(self.member()["active"])
        self.assertFalse(self.member()["publish"])

    def test_owner_transfer(self):
        cfg = self.staff_issuer()
        self.app = create_app(
            self.db, secrets.token_bytes(32), cfg, staff_desktop=True, branch_desk=True
        )
        account, sub = self.staff_link(role="catalogue_editor")

        def select():
            return self.call(
                self.staff_jwt(sub),
                "/sessions/select-store",
                {"store_id": str(self.shop)},
                version=2,
            ).json()["access_token"]

        token = select()
        self.assertIsNone(self.view(token)["sales"])
        m = next(x for x in self.view()["roster"]["members"] if x["id"] == str(account))
        self.change(
            {
                "action": "access",
                "target": m["id"],
                "version": m["version"],
                "role": "owner",
                "publish": False,
            }
        )
        self.call(token, "/desk/overview", status=401, version=2)
        token = select()
        other = next(
            x
            for x in self.view(token)["roster"]["members"]
            if x["id"] == str(self.owner)
        )
        self.change(
            {
                "action": "access",
                "target": other["id"],
                "version": other["version"],
                "role": "disabled",
                "publish": False,
            },
            token,
        )
        self.call("astaff", "/desk/overview", status=401, version=2)
        self.assertEqual(self.view(token)["role"], "owner")

    def test_history_pages(self):
        body = self.access()
        for _ in range(26):
            self.change(body, "acash", 403)
        first = self.call("astaff", "/desk/history", version=2).json()
        cursor = first["before"]
        self.assertEqual(len(first["events"]), 25)
        self.assertEqual(cursor, first["events"][-1]["id"])
        ids = [int(e["id"]) for e in first["events"]]
        self.assertEqual(ids, sorted(set(ids), reverse=True))
        self.change(body)
        page = self.call("astaff", "/desk/history?before=" + cursor, version=2).json()
        self.assertEqual(len(page["events"]), 1)
        self.assertIsNone(page["before"])
        self.assertLess(int(page["events"][0]["id"]), int(cursor))
        self.call("astaff", "/desk/history?before=0", status=422, version=2)

    def test_competing_owners_cannot_disable_both(self):
        cfg = self.staff_issuer()
        self.app = create_app(
            self.db, secrets.token_bytes(32), cfg, staff_desktop=True, branch_desk=True
        )
        account, sub = self.staff_link()
        token = self.call(
            self.staff_jwt(sub),
            "/sessions/select-store",
            {"store_id": str(self.shop)},
            version=2,
        ).json()["access_token"]
        users = ["astaff", token]
        members = {x["id"]: x for x in self.view()["roster"]["members"]}

        def disable(i):
            target = str([account, self.owner][i])
            return self.change(
                {
                    "action": "access",
                    "target": target,
                    "version": members[target]["version"],
                    "role": "disabled",
                    "publish": False,
                },
                users[i],
                status=None,
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(disable, [0, 1]))
        self.assertEqual(sorted(outcomes), [204, 401])
        current = self.view(users[outcomes.index(204)])["roster"]["members"]
        self.assertEqual(sum(m["active"] and m["role"] == "owner" for m in current), 1)

    def test_two_writers(self):
        body = self.access()
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(
                pool.map(
                    lambda pub: self.change(body | {"publish": pub}, status=None),
                    [True, False],
                )
            )
        self.assertEqual(sorted(outcomes), [204, 409])

    def test_time_zone(self):
        body = {
            "action": "zone",
            "zone": "Asia/Kolkata",
            "version": self.view()["version"],
        }
        self.change(body | {"zone": "Invalid/Zone"}, status=409)
        self.change(body)
        self.change(body, status=409)
        self.assertEqual(self.view()["zone"], "Asia/Kolkata")
        self.assertEqual(self.view("bstaff")["zone"], "UTC")
        self.receive("east", self.shirt)
        self.call("acash", "/sales", {"piece_tags": ["east"]})
        now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
        midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
        for when, expected in [(midnight - timedelta(seconds=1), 0), (midnight, 1)]:
            with psycopg.connect(**self.admin) as c:
                c.execute(
                    "UPDATE fv.stock_operation SET occurred_at=%s WHERE store_id=%s AND operation='sale'",
                    (when, self.shop),
                )
            self.assertEqual(self.view()["sold"], expected)

    def test_revoke(self):
        phone = next(
            x for x in self.view()["roster"]["devices"] if x["id"] == str(self.phone)
        )
        body = {
            "action": "revoke",
            "target": phone["id"],
            "expires": phone["expires"],
            "limit": None,
        }
        self.change(body, "bstaff", 409)
        self.change(body, "acash", 403)
        self.call("a0", "/catalogue")
        key = str(uuid4())
        self.change(body, key=key)
        self.change(body, key=key)
        self.call("a0", "/catalogue", status=401)
        self.call("a1", "/catalogue")

    def test_pending_renewal_cannot_bypass_limit(self):
        desk = self.app
        private, encoded, grant, old = self.rotatable(ttl=300)
        auth = self.app
        key = str(uuid4())
        body, challenge = self.renew_challenge(old, encoded, request=key)
        self.app = desk
        cap = datetime.now(timezone.utc) + timedelta(seconds=60)  # noqa: UP017 (Python 3.10)
        change = {
            "action": "limit",
            "target": grant["device_id"],
            "expires": grant["expires_at"],
            "limit": None,
            "until": cap.isoformat(),
        }
        self.change(change | {"until": grant["expires_at"]}, status=409)
        self.change(change)
        self.change(change, status=409)
        self.app = auth
        renewed = self.renew(old, body, self.signed(private, challenge), key).json()
        self.assertLessEqual(self.ends(renewed), cap)


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(Desk(k) for k in vars(Desk) if k.startswith("test_"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
