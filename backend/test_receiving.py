"""Branch-isolated inventory and correction checks."""

import base64
import secrets
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

import test_imports
from fashion_api.main import create_app


class Receiving(test_imports.Imports):
    def setUp(self):
        super().setUp()
        self.off = self.app
        self.app = create_app(
            self.db,
            secrets.token_bytes(32),
            staff_desktop=True,
            branch_desk=True,
            catalogue_import=True,
            receiving=True,
        )
        self.target = {"variant": self.shirt, "revision": 1}
        self.tag = "FV0123456789ABCDEF0123"

    def req(self, path, body=None, status=200, user="astaff", key=None):
        return self.call(
            user, "/receiving/" + path, body, status, key, version=2
        ).json()

    def act(self, action="prepare", status=200, key=None, **fields):
        return self.req("action", dict(action=action, **fields), status, key=key)

    def prepare(self):
        return self.act(**self.target, tag=self.tag)["id"]

    def detail(self):
        return self.req("detail", {"variant": self.target["variant"]})

    def test_search(self):
        for query in ("SHIRT", "shirtM", "item-shirt"):
            rows = self.req("search", {"query": query})["items"]
            self.assertEqual(
                [(r["variant"], r["quantity"]) for r in rows], [(self.shirt, 0)]
            )
        self.assertEqual(self.req("search", {"query": "%"})["items"], [])
        d = self.detail()
        self.assertTrue(d["history"][0]["reviewed"])
        self.assertEqual(d["history"][0]["chart"][0]["source_value"], "96-101")
        self.act("correct", 409, **self.target)

    def test_scope(self):
        for who in ("acash", "me", "a0"):
            self.req("search", {"query": ""}, 403, who)
        self.req("detail", {"variant": self.foreign}, 404)
        self.req(
            "action", dict(action="prepare", tag=self.tag, **self.target), 404, "bstaff"
        )
        self.call(
            "astaff",
            "/stock/receipts",
            {"piece_tag": self.tag, "variant_id": self.shirt},
            409,
        )
        self.app = self.off
        self.req("search", {"query": ""}, 404)

    def test_editor_without_publish_grant(self):
        import psycopg

        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.membership SET staff_role='catalogue_editor' WHERE store_id=%s AND account_id=%s",
                (self.shop, self.reviewers["acash"]),
            )
        i = self.req(
            "action", dict(action="prepare", tag=self.tag, **self.target), user="acash"
        )["id"]
        self.assertIsNone(self.detail()["pending"])
        self.act("receive", 409, intent=i)
        self.act(status=409, tag=self.tag, **self.target)
        receipt = self.req("action", {"action": "receive", "intent": i}, user="acash")
        self.assertEqual(
            receipt["piece"],
            self.req("label", dict(tag=self.tag, **self.target), user="acash")["piece"],
        )
        self.req("differences", status=403, user="acash")

    def test_bad_inputs(self):
        self.act(status=409, variant=self.shirt, revision=2, tag=self.tag)
        for tag in ("bad tag", "a" * 41, "x\n", "<bad>"):
            self.act(status=422, **self.target, tag=tag)
        self.act("count", 422, **self.target, snapshot="0", observed=True)

    def test_interruption(self):
        i = self.prepare()
        self.assertEqual(self.req("search", {"query": ""})["pending"]["id"], i)
        self.assertIsNone(self.req("search", {"query": ""}, user="bstaff")["pending"])
        self.act(status=409, **self.target, tag="SECOND")
        self.act("close", 409, intent=i)
        self.act("cancel", intent=i)
        self.act("receive", 409, intent=i)
        self.assertEqual(self.detail()["item"]["quantity"], 0)
        self.assertNotEqual(self.prepare(), i)

    def test_replay_race(self):
        i = self.prepare()
        key = str(uuid4())
        with ThreadPoolExecutor(4) as pool:
            results = list(
                pool.map(lambda _: self.act("receive", key=key, intent=i), range(4))
            )
        self.assertTrue(all(x == results[0] for x in results))
        self.act("cancel", 409, key=key, intent=i)
        self.act("cancel", 409, intent=i)
        self.act("receive", 409, intent=i)
        d = self.detail()
        self.assertEqual(
            (d["item"]["quantity"], d["pending"]["state"]), (1, "received")
        )
        self.assertEqual(d["pending"]["piece"], results[0]["piece"])
        self.act("close", intent=i)
        self.assertIsNone(self.detail()["pending"])
        self.act(status=409, **self.target, tag=self.tag)
        self.assertEqual(
            self.req("search", {"query": self.tag})["items"][0]["variant"], self.shirt
        )

    def test_print_and_sale(self):
        import cv2
        import numpy as np

        i = self.prepare()
        label = dict(**self.target, tag=self.tag)
        self.req("label", label, 409)
        r = self.act("receive", intent=i)
        self.req("label", dict(label, variant=self.pant), 409)
        self.req("label", label, 404, "bstaff")
        self.req("label", label, 403, "acash")
        with patch("fashion_api.try_sessions.qr", return_value=None):
            self.req("label", label, 503)
        for _ in range(2):
            result = self.req("label", label)
            image = cv2.imdecode(
                np.frombuffer(base64.b64decode(result["png"]), dtype=np.uint8), 0
            )
            self.assertEqual(cv2.QRCodeDetector().detectAndDecode(image)[0], self.tag)
            self.assertEqual(result["piece"], r["piece"])
        self.assertEqual(self.detail()["item"]["snapshot"], r["stock_no"])
        self.call("acash", "/sales", {"piece_tags": [self.tag]})
        self.req("label", label, 409)
        self.assertEqual(self.detail()["tags"], [])

    def test_discrepancy(self):
        snap = self.detail()["item"]["snapshot"]
        self.act("count", **self.target, snapshot=snap, observed=0)
        self.act("receive", intent=self.prepare())
        self.act("count", 409, **self.target, snapshot=snap, observed=5)
        snap = self.detail()["item"]["snapshot"]
        key = str(uuid4())
        for _ in range(2):
            self.assertEqual(
                self.act("count", key=key, **self.target, snapshot=snap, observed=0)[
                    "difference"
                ],
                -1,
            )
        self.assertEqual(self.detail()["item"]["quantity"], 1)
        self.req("differences", status=403, user="acash")
        self.assertFalse(self.req("differences", user="bstaff")["rows"])
        self.assertEqual(
            [(r["expected"], r["observed"]) for r in self.req("differences")["rows"]],
            [(1, 0)],
        )

    def seed(self):
        b = self.upload()
        self.command(b, "approve", confirm="36-38")
        self.target["variant"] = self.command(b, "publish", 2).json()["variant"]
        return b

    def revise(self, **fields):
        b = self.act("correct", **self.target)["id"]
        self.assertEqual(b, self.act("correct", **self.target)["id"])
        self.command(
            b,
            "correct",
            fields={**test_imports.FIELDS_MAP, **fields},
            reason="Rechecked label",
        )
        self.command(b, "approve", 2, confirm=fields.get("source_value", "36-38"))
        return b

    def test_chart_replacement(self):
        b = self.seed()
        i = self.prepare()
        key = str(uuid4())
        old = self.act("receive", key=key, intent=i)
        self.act("close", intent=i)
        batch = self.revise(source_value="34-38")
        self.assertTrue(self.review(batch)["batch"]["correction"])
        self.assertFalse(self.review(b)["batch"]["correction"])
        self.assertEqual(
            self.review(b)["fingerprint"], self.review(batch)["fingerprint"]
        )
        self.command(batch, "publish", 3)
        self.assertEqual(self.act("receive", key=key, intent=i), old)
        self.req("label", dict(**self.target, tag=self.tag), 409)
        d = self.detail()
        self.assertEqual([r["revision"] for r in d["history"]], [2, 1])
        self.assertTrue(d["history"][0]["reviewed"])
        self.assertEqual(d["tags"], [self.tag])
        self.assertEqual(d["history"][0]["chart"][0]["source_value"], "34-38")
        self.assertEqual(d["item"]["snapshot"], old["stock_no"])

    def test_stale_prepare(self):
        self.seed()
        i = self.prepare()
        self.command(self.revise(display_code="B-new"), "publish", 3)
        self.act("receive", 409, intent=i)
        self.act("cancel", intent=i)
        self.assertEqual(self.detail()["item"]["quantity"], 0)

    def test_sku_change(self):
        self.seed()
        self.command(self.revise(colour="red"), "publish", 3, status=409)
        self.assertEqual(self.detail()["item"]["colour"], "blue")


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(
        Receiving(k) for k in vars(Receiving) if k.startswith("test_")
    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
