"""Disposable stores, genuine DB roles and HTTP, generated inputs only."""

import secrets
import sys
import unittest
from pathlib import Path
from uuid import UUID, uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent / ".deps"))
import psycopg
import test_ranking_store as base
from fashion_api import manual, pairings
from fashion_api.chart_review import ReviewError
from fashion_api.main import create_app

EMPTY = {"preferred": [], "colours": [], "colour_opt_in": False}


def ref(vid, revision=1):
    return {"variant_id": str(vid), "revision": revision}


class Integration(base.Store):
    def setUp(self):
        super().setUp()
        self.disabled = self.app
        self.app = create_app(
            self.db, secrets.token_bytes(32), outfits=True, camera_station=base.STATION
        )
        self.top = UUID(self.shirt), 1
        self.bottom = UUID(self.pant), 1

    def staff_pair(self, actor="astaff", decision=None, version="0", status=200, **kw):
        body = {"shirt_code": "item-shirt", "trousers_code": "item-trousers"}
        path = "/outfit-pairs/inspect"
        if decision:
            body.update(
                shirt=ref(self.shirt),
                trousers=ref(self.pant),
                expected_version=version,
                decision=decision,
            )
            path = "/outfit-pairs/publish"
        return self.call(actor, path, body | kw, status, version=2).json()

    def open_review(self):
        self.app = create_app(
            self.db,
            secrets.token_bytes(32),
            staff_desktop=True,
            outfits=True,
            outfit_reviews=True,
        )

    def test_review_scope(self):
        self.assertNotIn("/v2/outfit-pairs/publish", self.app.openapi()["paths"])
        self.open_review()
        for actor in ("a0", "acash", "me"):
            self.staff_pair(actor, status=403)
            self.staff_pair(actor, "approved", status=403)
        self.assertEqual(self.staff_pair("bstaff"), [])
        self.staff_pair("bstaff", "approved", status=409)
        self.staff_pair(decision="approved", reviewer=str(self.owner), status=422)
        self.staff_pair(decision="approved", shirt=ref(self.foreign), status=409)
        self.staff_pair(decision="approved", shirt=ref(self.shirt, 2), status=409)
        self.staff_pair(decision="approved", version="9999999999999999999", status=422)
        self.assertEqual(self.staff_pair()[0]["version"], "0")

    def test_catalogue_volume(self):
        from time import perf_counter

        self.open_review()
        with psycopg.connect(**self.admin) as c:
            c.execute("""CREATE TEMP TABLE inventory AS SELECT i, gen_random_uuid() AS id,
                CASE WHEN i<=1000 THEN 'shirt' ELSE 'trousers' END AS kind
                FROM generate_series(1,2000) i""")
            c.execute(
                """INSERT INTO fv.variant(store_id,id,supplier_key)
                  SELECT %s,id,'test-'||i FROM inventory""",
                (self.shop,),
            )
            c.execute(
                """INSERT INTO fv.edition(store_id,variant_id,revision,style_id,brand,collection,category,
                  garment_type,colour,size_label,size_system,display_code,published_at,size_market)
                  SELECT %s,id,1,'style-'||i,'Test','men','formal',kind,'grey',
                  CASE WHEN i<=1000 THEN 'M' ELSE '32' END,
                  CASE WHEN i<=1000 THEN 'alpha' ELSE 'waist-us' END,
                  CASE WHEN i<=45 THEN 'duplicate' ELSE 'product-'||i END,now(),'IN'
                  FROM inventory""",
                (self.shop,),
            )
            c.execute(
                """INSERT INTO fv.piece(store_id,tag,variant_id)
                  SELECT %s,'test-'||i,id FROM inventory WHERE i<>2000""",
                (self.shop,),
            )
            absent = str(
                c.execute("SELECT id FROM inventory WHERE i=2000").fetchone()[0]
            )
        self.staff_pair(shirt_code="duplicate", status=409)
        self.assertEqual(
            len(
                self.staff_pair(shirt_code="product-500", trousers_code="product-1500")
            ),
            1,
        )
        self.staff_pair(decision="excluded")
        self.start("full_set")
        begin = perf_counter()
        result = self.submit()
        elapsed = perf_counter() - begin
        self.assertEqual(result["look_count"], 10)
        looks = self.display()
        self.assertEqual(len(looks), 10)
        for look in looks:
            ids = {e["variant_id"] for e in look["items"]}
            self.assertEqual(len(ids), 2)
            self.assertNotIn(absent, ids)
            self.assertNotEqual(ids, {self.shirt, self.pant})
            for e in look["items"]:
                if e["fit_status"] == "fit_unconfirmed":
                    self.assertIsNone(e["recommended_size"])
        print(
            f"2002 editions, 2001 stocked, one ASGI rank request {elapsed * 1000:.1f} ms"
        )

    def test_editor_and_stale_session(self):
        self.open_review()
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.membership SET staff_role='catalogue_editor' WHERE account_id=%s",
                (self.owner,),
            )
        v = self.staff_pair(decision="approved")
        self.assertEqual(self.staff_pair(decision="approved", version=v["version"]), v)
        self.start("full_set")
        self.assertEqual(self.submit()["look_count"], 1)
        self.display()
        self.staff_pair(decision="excluded", version=v["version"])
        self.read(status=409)

    def test_staff_to_ranking(self):
        self.open_review()
        row = self.staff_pair()[0]
        self.assertEqual(row["shirt"]["variant_id"], str(self.shirt))
        published = self.staff_pair(decision="excluded")
        self.staff_pair(decision="approved", status=409)
        self.assertEqual(self.staff_pair(), [published])
        self.start("full_set")
        self.assertEqual(self.submit()["look_count"], 0)
        with psycopg.connect(**self.admin) as c:
            self.assertEqual(
                c.execute(
                    "SELECT reviewer FROM fv.pairing_review WHERE store_id=%s",
                    (self.shop,),
                ).fetchall(),
                [(self.owner,)],
            )
            c.execute(
                "UPDATE fv.membership SET staff_role='cashier' WHERE account_id=%s",
                (self.owner,),
            )
        self.staff_pair(decision="neutral", version=published["version"], status=403)

    def test_racing_reviewers(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        self.open_review()
        gate = Barrier(2)

        def submit(action):
            gate.wait(timeout=5)
            return self.staff_pair(decision=action, status=None)

        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(submit, ["approved", "excluded"]))
        self.assertEqual(sum(r.get("code") == "pair_changed" for r in results), 1)
        self.assertIn(self.staff_pair()[0], results)

    def review(self, decision, version=0, *, actor="astaff", top=None, bottom=None):
        with psycopg.connect(**self.admin) as c:
            return pairings.decide(
                c,
                self.shop,
                self.reviewers[actor],
                top or self.top,
                bottom or self.bottom,
                decision,
                expected_version=version,
            )

    def submit(self, status=200, *, prefs=EMPTY, camera=False, key=None):
        data = base.CAMERA if camera else base.MANUAL
        route = (
            "/camera-outfit-recommendations" if camera else "/outfit-recommendations"
        )
        return self.phone_v2(
            self.base + route,
            data.model_dump(mode="json") | {"preferences": prefs},
            status,
            key=key,
        )

    def read(self, status=200):
        return self.phone_v2(
            self.base + "/shortlist?revision=1&display_version=1", status=status
        )

    def display(self):
        self.phone_v2(
            self.base + "/display-choice",
            {"revision": 1, "display_version": 0, "show_on_device": True},
        )
        return self.read()["looks"]

    def test_review_history(self):
        for actor in ("acash", "bstaff"):
            with self.assertRaises(ReviewError):
                self.review("approved", actor=actor)
        for top in (self.bottom, (UUID(self.foreign), 1), (self.top[0], 2)):
            with self.assertRaises(ReviewError):
                self.review("approved", top=top)
        v = self.review("approved")
        self.assertEqual(self.review("approved", v), v)
        with self.assertRaises(ReviewError):
            self.review("excluded")
        w = self.review("excluded", v)
        self.assertGreater(w, v)
        self.assertGreater(self.review("neutral", w), w)
        self.start("full_set")
        self.assertEqual(self.submit()["look_count"], 1)

    def test_policy_not_writable_by_phone(self):
        self.review("approved")
        with manual.device(self.db, self.auth) as c:
            self.assertEqual(
                len(c.execute("SELECT version FROM fv.pairing_review").fetchall()), 1
            )
            for sql in (
                "SELECT reviewer FROM fv.pairing_review",
                "DELETE FROM fv.pairing_review",
                "UPDATE fv.pairing_review SET decision='neutral'",
                "INSERT INTO fv.pairing_review DEFAULT VALUES",
            ):
                with (
                    self.assertRaises(psycopg.errors.InsufficientPrivilege),
                    c.connection.transaction(),
                ):
                    c.execute(sql)
        auth = self.auth.model_copy(update={"credentials": self.tokens["b0"]})
        with manual.device(self.db, auth) as c:
            self.assertEqual(
                c.execute("SELECT version FROM fv.pairing_review").fetchall(), []
            )

    def test_preference_contract(self):
        self.start("shirt")
        for claims in (
            {"approved": []},
            {"store_id": str(self.shop)},
            {"preferred": [ref(self.shirt)] * 2},
            {"colours": ["grey"]},
            {"colour_opt_in": True},
            {"colours": ["grey"] * 2, "colour_opt_in": True},
            {"preferred": [ref(uuid4()) for _ in range(5)]},
        ):
            self.submit(422, prefs=EMPTY | claims)
        for p in (
            {"preferred": [ref(self.foreign)]},
            {"preferred": [ref(self.shirt, 2)]},
            {"colours": ["absent"], "colour_opt_in": True},
        ):
            self.assertEqual(
                self.submit(409, prefs=EMPTY | p)["code"], "preference_unavailable"
            )
        self.call("acash", "/sales", {"piece_tags": ["pants-a"]})
        self.submit(409, prefs=EMPTY | {"preferred": [ref(self.pant)]})

    def test_item_preference_and_retry(self):
        self.adjacent_shirt(brand="Second", low=92, high=99)
        self.start("shirt")
        last = self.replay(base.MANUAL).baseline[-1].ids[0]
        prefs = EMPTY | {"preferred": [ref(*last), ref(self.pant)]}
        key = str(uuid4())
        result = self.submit(prefs=prefs, key=key)
        self.assertEqual(
            self.submit(prefs=EMPTY | {"preferred": prefs["preferred"][::-1]}, key=key),
            result,
        )
        self.submit(409, key=key)
        self.submit(409)
        self.assertEqual(self.display()[0]["items"][0]["variant_id"], str(last[0]))
        self.assertNotIn("preferences", str(self.read()))
        self.phone_v2(self.base + "/finish", {"revision": 1}, 204)
        self.assertIsNone(self.phone_v2("/device/active-fitting")["active"])

    def test_approval_stale_on_withdrawal(self):
        self.adjacent_shirt(brand="Second", low=92, high=99)
        self.start("shirt")
        last = self.replay(base.MANUAL).baseline[-1].ids[0]
        v = self.review("approved", top=last)
        key = str(uuid4())
        self.submit(key=key)
        self.assertEqual(self.display()[0]["items"][0]["variant_id"], str(last[0]))
        self.review("excluded", v, top=last)
        self.assertEqual(self.read(409)["code"], "pairing_changed")
        self.assertEqual(self.submit(409, key=key)["code"], "pairing_changed")

    def test_exclusion_set(self):
        self.review("excluded")
        self.start("full_set")
        self.assertEqual(self.submit(camera=True)["look_count"], 0)

    def test_rollback_keeps_exclusion(self):
        self.review("excluded")
        self.app = self.disabled
        self.start("trousers")
        self.submit(404)
        self.submit(404, camera=True)
        self.assertEqual(len(self.published(base.MANUAL)[0]), 1)

    def test_camera_sale(self):
        self.start("full_set")
        result = self.submit(
            camera=True, prefs=EMPTY | {"colours": ["grey"], "colour_opt_in": True}
        )
        self.assertEqual(result["rules_version"], "camera-chart-v1")
        self.assertEqual(
            [p["fit_status"] for p in self.display()[0]["items"]], ["chart_match"] * 2
        )
        self.call("acash", "/sales", {"piece_tags": ["pants-a"]})
        item = self.read()["looks"][0]["items"][1]
        self.assertFalse(item["available"])
        self.assertIsNone(item["recommended_size"])

    def test_saved_exclusion_after_finish(self):
        path, sid, _, claim = self.issue()
        self.call(None, "/claims", claim, browser="phone")
        self.call("me", "/claims/complete", {}, browser="phone")
        saved = f"/me/shortlists/{sid}"
        self.call("a0", path + "/finish", {"revision": 1}, 204)
        v = self.review("approved")
        original = self.call("me", saved).json()
        self.assertEqual(len(original["looks"][0]["items"]), 2)
        v = self.review("excluded", v)
        self.call("me", saved, status=404)
        self.review("neutral", v)
        self.assertEqual(original, self.call("me", saved).json())
        self.call("other", saved, status=404)

    def test_label_sale(self):
        self.start("trousers")
        self.submit()
        self.assertEqual(self.display()[0]["items"][0]["fit_status"], "label_match")
        self.call("acash", "/sales", {"piece_tags": ["pants-a"]})
        self.assertIsNone(self.read()["looks"][0]["items"][0]["recommended_size"])


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(
        Integration(n) for n in vars(Integration) if n.startswith("test_")
    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
