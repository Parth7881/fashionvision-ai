"""Sales counter contract against disposable PostgreSQL."""

import secrets
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import test_api
from fashion_api.main import create_app


class Counter(test_api.ApiChecks):
    def setUp(self):
        super().setUp()
        self.legacy = self.app
        self.receive("T1", self.shirt)
        self.receive("T2", self.pant)
        self.receive("T3", self.shirt)
        self.app = create_app(
            self.db,
            secrets.token_bytes(32),
            staff_desktop=True,
            branch_desk=True,
            counter=True,
        )

    def ask(self, data, path="action", who="acash", status=200, key=None):
        return self.call(who, "/counter/" + path, data, status, key, version=2)

    def view(self, who="acash", **query):
        return self.ask(query, "view", who).json()

    def prepare(self, kind="sale", tags=("T1",), sale=None, who="acash", status=200):
        return self.ask(
            {
                "action": "prepare",
                "kind": kind,
                "tags": list(tags),
                "sale": sale,
                "inspected": kind != "sale",
                "reason": None if kind in ("sale", "return") else "seam checked",
            },
            who=who,
            status=status,
        ).json()

    def resolve(self, j, op="confirm", who="acash", status=200, key=None):
        return self.ask({"action": op, "job": j["id"]}, who=who, status=status, key=key)

    def done(self, kind="sale", tags=("T1",), sale=None, who="acash"):
        draft = self.prepare(kind, tags, sale, who)
        result = self.resolve(draft, who=who).json()
        self.resolve(result, "close", who)
        return result["operation"]

    def desk(self):
        return self.call("astaff", "/desk/overview", version=2).json()

    def test_race_and_retry(self):
        a = self.prepare(tags=("T1", "T2"))
        b = self.prepare(tags=("T2", "T3"), who="astaff")
        with ThreadPoolExecutor(2) as pool:
            res = list(
                pool.map(
                    lambda p: self.resolve(p[0], who=p[1], status=None),
                    [(a, "acash"), (b, "astaff")],
                )
            )
        self.assertEqual(sorted(r.status_code for r in res), [200, 409])
        self.assertEqual(self.desk()["available"], 1)
        self.assertEqual(self.desk()["sold"], 2)

    def test_return_to_original_branch_after_session_loss(self):
        config = self.staff_issuer()
        self.app = create_app(
            self.db,
            secrets.token_bytes(32),
            config,
            staff_desktop=True,
            branch_desk=True,
            counter=True,
        )
        _, subject = self.staff_link("cashier")

        def login():
            return self.call(
                self.staff_jwt(subject),
                "/sessions/select-store",
                {"store_id": str(self.shop)},
                version=2,
            ).json()["access_token"]

        before = login()
        snapshot = self.call(before, "/stock/snapshot", version=3).json()
        job = self.prepare(who=before)
        recorded = self.resolve(job, who=before).json()
        self.call(before, "/sessions/end", {}, status=204, version=2)
        self.ask({}, "view", before, status=401)
        self.assertIsNone(self.view("bstaff")["pending"])
        self.assertIsNone(self.view("acash")["pending"])
        after = login()
        self.assertNotEqual(before, after)
        self.assertEqual(self.view(after)["pending"], recorded)
        self.assertEqual(
            self.call(
                after, "/stock/changes?after=" + snapshot["cursor"], version=3
            ).json()["revisions"],
            ["4"],
        )
        self.resolve(recorded, "close", who=after)
        self.assertIsNone(self.view(after)["pending"])
        fresh = self.call(after, "/stock/snapshot", version=3).json()["overview"]
        self.assertEqual(
            (fresh["sold"], fresh["available"], fresh["revision"]), (1, 2, "4")
        )

    def test_checked_snapshots_match_inspections(self):
        def count():
            return self.call("astaff", "/stock/snapshot", version=3).json()["overview"][
                "available"
            ]

        sale = self.done(tags=("T1", "T2"))
        self.assertEqual(count(), 1)
        self.done("hold", ("T1", "T2"), sale)
        self.assertEqual(count(), 1)
        self.done("release", ("T2",), sale, "astaff")
        self.assertEqual(count(), 2)
        self.done("write_off", ("T1",), sale, "astaff")
        self.assertEqual(count(), 2)

    def test_audit_isolates_corrupt_receipt_and_preserves_healthy_branch(self):
        import psycopg

        self.done()

        def audit():
            with psycopg.connect(**self.admin) as c:
                c.execute("SET LOCAL ROLE fv_stock_audit")
                return c.execute("SELECT * FROM fv.audit_stock()").fetchone()[1]

        initial = audit()
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.counter_job SET items=jsonb_set(items,'{0,tag}',to_jsonb('wrong'::text)) WHERE store_id=%s",
                (self.shop,),
            )
        self.call("astaff", "/stock/snapshot", version=3, status=503)
        self.assertEqual(audit(), initial + 1)
        self.assertEqual(audit(), initial + 1)
        self.assertFalse(self.call("a0", "/catalogue").json()["items"])
        self.call(
            "astaff",
            "/stock/receipts",
            {"piece_tag": "new", "variant_id": self.shirt},
            status=503,
        )
        self.call("bstaff", "/stock/snapshot", version=3)
        with (
            self.assertRaises(psycopg.errors.InsufficientPrivilege),
            psycopg.connect(**self.admin) as c,
        ):
            c.execute("SET LOCAL ROLE fv_backend")
            c.execute("SELECT * FROM fv.audit_stock()")

    def test_recover(self):
        j = self.prepare()
        self.assertEqual(self.view()["pending"], j)
        self.assertIsNone(self.view("astaff")["pending"])
        self.resolve(j, who="astaff", status=409)
        key = str(uuid4())
        with ThreadPoolExecutor(3) as pool:
            replies = list(
                pool.map(lambda _: self.resolve(j, key=key).json(), range(3))
            )
        self.assertTrue(all(r == replies[0] for r in replies))
        self.resolve(j, "cancel", key=key, status=409)
        self.assertEqual(self.view()["pending"], replies[0])
        self.prepare(tags=("T2",), status=409)
        self.resolve(j, "close")
        self.assertIsNone(self.view()["pending"])
        self.assertEqual(self.resolve(j, key=key).json(), replies[0])
        self.assertEqual(self.desk()["available"], 2)

    def second_client(self):
        # Separate ASGI instance and HTTP connections, same branch ledger.
        other = Counter()
        other.tokens = self.tokens
        other.cookies = {}
        other.app = create_app(
            self.db,
            secrets.token_bytes(32),
            staff_desktop=True,
            branch_desk=True,
            counter=True,
        )
        return other

    def test_receipt_across_instances_after_close_and_resale(self):
        other = self.second_client()
        prepared = self.prepare()
        key = str(uuid4())
        start = Barrier(2, timeout=12)

        def submit(client):
            start.wait()
            return client.resolve(prepared, key=key).json()

        with ThreadPoolExecutor(2) as pool:
            first, replay = pool.map(submit, [self, other])
        self.assertEqual(first, replay)
        self.assertEqual(first["state"], "committed")
        sale = first["operation"]
        self.assertIsNotNone(sale)
        self.assertEqual([r["id"] for r in other.view()["recent"]], [sale])
        self.assertEqual(self.desk()["available"], 2)
        # Another principal must never receive this actor's cached result.
        other.resolve(prepared, key=key, who="astaff", status=409)
        other.resolve(prepared, key=key, who="bstaff", status=409)
        other.resolve(prepared, "close")
        other.done("return", sale=sale)
        resale = self.done()
        new_job = other.prepare(tags=("T2",))
        other.resolve(new_job, key=key, status=409)
        self.assertEqual(other.resolve(prepared, key=key).json(), first)
        self.assertEqual(self.view()["pending"], new_job)
        self.assertEqual([r["id"] for r in self.view()["recent"]], [resale, sale])
        self.assertEqual(
            [e["kind"] for e in self.view(sale=sale)["events"]], ["sale", "return"]
        )
        self.assertEqual(self.desk()["available"], 2)

    def test_distinct_keys_for_one_job_do_not_duplicate_a_sale(self):
        other = self.second_client()
        prepared = self.prepare(tags=("T1", "T2"))
        start = Barrier(2, timeout=12)

        def confirm(client):
            key = str(uuid4())
            start.wait()
            return key, client.resolve(prepared, key=key, status=None)

        with ThreadPoolExecutor(2) as pool:
            outcomes = list(pool.map(confirm, [self, other]))
        self.assertEqual(sorted(r.status_code for _, r in outcomes), [200, 409])
        key, response = next(pair for pair in outcomes if pair[1].status_code == 200)
        receipt = response.json()
        self.assertEqual(other.view()["pending"], receipt)
        self.assertEqual(self.resolve(prepared, key=key).json(), receipt)
        self.assertEqual(len(self.view()["recent"]), 1)
        (event,) = other.view(sale=receipt["operation"])["events"]
        self.assertEqual(event["kind"], "sale")
        self.assertCountEqual(event["tags"], ["T1", "T2"])
        self.assertEqual(self.desk()["available"], 1)

    def test_partial_return_and_resale(self):
        sale = self.done(tags=("T1", "T2"))
        self.done("return", sale=sale)
        self.assertEqual(
            [i["status"] for i in self.view(sale=sale)["items"]],
            ["returned", "eligible"],
        )
        new = self.done()
        self.prepare("return", sale=sale, status=409)
        self.prepare("return", tags=("T1", "T2"), sale=new, status=409)
        self.assertEqual(len(self.view(tag="T1")["recent"]), 2)
        self.assertEqual(self.view(tag="T")["recent"], [])
        self.assertEqual(self.desk()["available"], 1)

    def test_inspection_release(self):
        sale = self.done()
        self.done("hold", sale=sale)
        self.assertEqual(self.desk()["available"], 2)
        self.assertEqual(self.desk()["returned"], 1)
        self.assertEqual(self.view(held=True)["recent"][0]["held"], 1)
        self.prepare("return", sale=sale, status=409)
        self.prepare("release", sale=sale, status=403)
        self.prepare(status=409)
        self.done("release", sale=sale, who="astaff")
        self.assertEqual(self.desk()["available"], 3)
        self.assertEqual(self.desk()["returned"], 1)
        self.assertEqual(self.view(held=True)["recent"], [])
        self.assertEqual(
            [e["kind"] for e in self.view(sale=sale)["events"]],
            ["sale", "hold", "release"],
        )
        self.done()

    def test_write_off_and_legacy_guard(self):
        sale = self.done()
        self.done("hold", sale=sale)
        app = self.app
        for stage in ("hold", "write_off"):
            if stage == "write_off":
                self.done(stage, sale=sale, who="astaff")
            self.assertEqual(self.view(sale=sale)["items"][0]["status"], stage)
            self.app = self.legacy
            r = self.call(
                "acash", "/returns", {"sale_id": sale, "piece_tags": ["T1"]}, 409
            )
            self.assertEqual(r.json()["code"], "piece_unavailable")
            self.app = app
        self.prepare("release", sale=sale, who="astaff", status=409)
        self.prepare(status=409)
        self.assertEqual(self.desk()["available"], 2)

    def test_conflict_even_if_available_again(self):
        stale = self.prepare()
        sale = self.done(who="astaff")
        self.done("return", sale=sale, who="astaff")
        self.resolve(stale, status=409)
        self.resolve(stale, "cancel")
        self.assertEqual(self.desk()["available"], 3)

    def test_roles_and_branch(self):
        import psycopg

        sale = self.done()
        self.ask({"sale": sale}, "view", "bstaff", 404)
        self.prepare("return", sale=sale, who="bstaff", status=409)
        self.ask({"tags": ["T1"]}, "basket", "bstaff", 409)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.membership SET staff_role='catalogue_editor' WHERE account_id=%s",
                (self.reviewers["acash"],),
            )
        for who in ("acash", "me", "a0"):
            self.ask({}, "view", who, 403)
            self.ask({"tags": ["T2"]}, "basket", who, 403)
            self.prepare(who=who, status=403)

    def test_validation(self):
        self.ask({"tags": ["T1", "T2"]}, "basket")
        for tags in ([], ["T1", "T1"], ["T1 "], ["T1\n"], [str(x) for x in range(101)]):
            self.ask({"tags": tags}, "basket", status=422)
        self.ask(
            {
                "action": "prepare",
                "kind": "return",
                "tags": ["T1"],
                "sale": str(uuid4()),
            },
            status=422,
        )
        self.ask(
            {
                "action": "prepare",
                "kind": "hold",
                "inspected": True,
                "tags": ["T1"],
                "sale": str(uuid4()),
            },
            status=422,
        )
        self.ask(
            {
                "action": "prepare",
                "kind": "sale",
                "tags": ["T1"],
                "fitting_id": str(uuid4()),
            },
            status=422,
        )
        self.prepare(tags=("T1", "missing"), status=409)
        self.assertEqual(self.desk()["available"], 3)

    def test_legacy_switch(self):
        self.call("acash", "/sales", {"piece_tags": ["T1"]}, 409)
        app = self.app
        self.app = self.legacy
        self.ask({}, "view", status=404)
        key = str(uuid4())
        old = self.call("acash", "/sales", {"piece_tags": ["T1"]}, key=key).json()
        self.app = app
        self.assertEqual(
            old, self.call("acash", "/sales", {"piece_tags": ["T1"]}, key=key).json()
        )
        self.call(
            "acash", "/returns", {"sale_id": old["sale_id"], "piece_tags": ["T1"]}, 409
        )
        self.done("return", sale=old["sale_id"])

    def test_limits(self):
        import psycopg

        tags = ["T" + str(i) for i in range(1, 101)]
        with psycopg.connect(**self.admin) as c:
            c.execute("SET LOCAL ROLE fv_backend")
            c.execute(
                "SELECT set_config('fv.store_id',%s,true),set_config('fv.actor_id',%s,true),set_config('fv.kind','staff',true)",
                (str(self.shop), str(self.reviewers["astaff"])),
            )
            c.execute(
                "SELECT fv.apply_stock(gen_random_uuid(),'receive',ARRAY['T'||x],%s::uuid) FROM generate_series(4,100) x",
                (self.shirt,),
            )
        self.ask({"tag": "x" * 196609}, "view", status=413)
        self.ask({"tag": chr(0)}, "view", status=422)
        sale = self.done(tags=tags)
        self.assertEqual(len(self.view(sale=sale)["items"]), 100)
        self.assertEqual(self.desk()["available"], 0)
        self.done("return", tags=tags, sale=sale)
        self.assertEqual(self.desk()["available"], 100)

    def test_mixed_split(self):
        sale = self.done(tags=("T1", "T2", "T3"))
        self.done("hold", tags=("T1", "T2"), sale=sale)
        self.done("return", tags=("T3",), sale=sale)
        self.done("write_off", tags=("T1",), sale=sale, who="astaff")
        self.done("release", tags=("T2",), sale=sale, who="astaff")
        self.assertEqual(self.desk()["returned"], 3)
        self.assertEqual(self.desk()["available"], 2)
        self.assertEqual(
            [it["status"] for it in self.view(sale=sale)["items"]],
            ["write_off", "release", "returned"],
        )

    def test_cancel(self):
        j = self.prepare()
        self.resolve(j, "close", status=409)
        self.resolve(j, "cancel")
        self.resolve(j, status=409)
        self.assertFalse(self.view()["recent"])
        self.assertEqual(self.desk()["available"], 3)


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(
        Counter(k) for k in vars(Counter) if k.startswith("test_")
    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
