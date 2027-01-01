"""Disposable store checks and generated supplier documents."""

import base64
import io
import os
import secrets
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / ".deps"))
import psycopg
import test_api
from fashion_api.imports import extract, validate
from fashion_api.main import create_app
from fashion_api.supplier_reader import FIELDS

VALUES = [
    "S001",
    "blue-m",
    "Acme",
    "B1",
    "men",
    "formal",
    "shirt",
    "blue",
    "M",
    "alpha",
    "IN",
    "body",
    "chest",
    "underarm",
    "in",
    "36-38",
]
FIELDS_MAP = dict(zip(FIELDS, VALUES, strict=True))
CSV = ",".join(FIELDS) + "\n" + ",".join(VALUES) + "\n"


class Readers(unittest.TestCase):
    def test_csv(self):
        self.assertEqual(extract("csv", CSV.encode())[0][0]["fields"], FIELDS_MAP)
        for bad in (CSV.replace("Acme", "=SUM(A1)"), "x,x\n1,2", CSV + "a,b\n"):
            self.assertTrue(extract("csv", bad.encode())[1])

    def test_validation(self):
        self.assertEqual(validate(FIELDS_MAP), ([], ["91.440", "96.520"]))
        for field, bad in (
            ("landmark", "waistline"),
            ("brand", ""),
            ("source_unit", "inch"),
            ("source_value", "98-90"),
            ("source_value", "36 cm"),
            ("size_market", "india"),
            ("basis", "?"),
        ):
            self.assertTrue(validate({**FIELDS_MAP, field: bad})[0])
        self.assertEqual(
            validate({**FIELDS_MAP, **dict.fromkeys(FIELDS[11:], "")}), ([], None)
        )

    def test_excel(self):
        from openpyxl import Workbook

        book = Workbook()
        book.active.append(FIELDS)
        book.active.append(VALUES)
        out = io.BytesIO()
        book.save(out)
        rows, err = extract("xlsx", out.getvalue())
        self.assertIsNone(err)
        self.assertEqual(rows[0]["fields"], FIELDS_MAP)
        book.active["B2"] = "=1+1"
        out = io.BytesIO()
        book.save(out)
        self.assertEqual(extract("xlsx", out.getvalue())[1], "unsafe_workbook")

    def test_pdf(self):
        from reportlab.pdfgen.canvas import Canvas

        out = io.BytesIO()
        pdf = Canvas(out)
        for n, (field, val) in enumerate(FIELDS_MAP.items()):
            pdf.drawString(40, 760 - 25 * n, field + ": " + val)
        pdf.save()
        rows, err = extract("pdf", out.getvalue())
        self.assertIsNone(err)
        self.assertEqual(rows[0]["fields"], FIELDS_MAP)
        self.assertTrue(rows[0]["preview"])

    def test_ocr(self):
        from PIL import Image, ImageDraw, ImageFont

        image = Image.new("RGB", (800, 360), "white")
        ImageDraw.Draw(image).multiline_text(
            (32, 42),
            "Brand: Acme\nColour: Blue\nCategory: formal",
            fill="black",
            font=ImageFont.load_default(size=42),
            spacing=20,
        )
        out = io.BytesIO()
        image.save(out, format="PNG")
        rows, err = extract("png", out.getvalue())
        self.assertIsNone(err)
        self.assertIn("Acme", rows[0]["excerpt"])
        self.assertTrue(validate(rows[0]["fields"])[0])
        print("OCR fixture", rows[0]["excerpt"], flush=True)


class Imports(test_api.ApiChecks):
    def setUp(self):
        super().setUp()
        self.app = create_app(
            self.db,
            secrets.token_bytes(32),
            staff_desktop=True,
            branch_desk=True,
            catalogue_import=True,
        )

    def request(self, path, body=None, status=200, user="astaff", key=None):
        return self.call(user, "/imports/" + path, body, status, key, version=2)

    def upload(self, data=CSV, user="astaff", status=200):
        return (
            self.request(
                "upload",
                {
                    "name": "demo.csv",
                    "content": base64.b64encode(data.encode()).decode(),
                },
                status,
                user,
            )
            .json()
            .get("batch")
        )

    def review(self, b):
        return self.request("review?batch=" + b).json()

    def command(self, b, op, v=1, status=200, user="astaff", key=None, **kwargs):
        return self.request(
            "action",
            {"batch": b, "action": op, "line": 1, "version": v, **kwargs},
            status,
            user,
            key,
        )

    def test_publish(self):
        b = self.upload()
        self.assertEqual(
            self.call("astaff", "/desk/overview", version=2).json()["drafts"], 1
        )
        self.assertEqual(b, self.upload())
        self.assertEqual(self.review(b)["rows"][0]["bounds"], ["91.440", "96.520"])
        self.command(b, "publish", status=409)
        self.command(b, "approve", confirm="96", status=422)
        self.command(b, "approve", confirm="36-38")
        self.command(b, "publish", status=409)
        key = str(uuid4())
        item = self.command(b, "publish", 2, key=key).json()
        self.assertEqual(self.command(b, "publish", 2, key=key).json(), item)
        self.assertEqual(self.review(b)["batch"]["state"], "published")
        self.assertEqual(
            self.call("astaff", "/desk/overview", version=2).json()["drafts"], 0
        )
        with psycopg.connect(**self.admin) as c:
            self.assertEqual(
                c.execute(
                    "SELECT count(*) FROM fv.chart_review WHERE variant_id=%s",
                    (item["variant"],),
                ).fetchone(),
                (1,),
            )
            self.assertEqual(
                c.execute(
                    "SELECT count(*) FROM fv.piece WHERE variant_id=%s",
                    (item["variant"],),
                ).fetchone(),
                (0,),
            )
        self.receive("new-tag", item["variant"])
        self.assertEqual(
            self.call("astaff", "/desk/overview", version=2).json()["available"], 1
        )
        other = self.upload(CSV.replace("Acme", "Changed"))
        self.command(other, "approve", confirm="36-38")
        self.command(other, "publish", 2, status=409)

    def test_interrupted_reader_cannot_restore_cancelled_batch(self):
        def cancel(kind, data):
            b = self.request("queue").json()["batches"][0]["id"]
            self.command(b, "cancel")
            return extract(kind, data)

        with patch("fashion_api.imports.extract", side_effect=cancel):
            b = self.upload()
        result = self.review(b)
        self.assertEqual(result["batch"]["state"], "cancelled")
        self.assertEqual(result["rows"], [])

    def test_upload_replay_and_corrected_batch(self):
        key = str(uuid4())
        body = {"name": "book.csv", "content": base64.b64encode(CSV.encode()).decode()}
        b = self.request("upload", body, key=key).json()["batch"]
        self.assertEqual(b, self.request("upload", body, key=key).json()["batch"])
        self.request("upload", {**body, "name": "different.csv"}, status=409, key=key)
        self.request("upload", {**body, "name": "../book.csv"}, status=422)
        self.request("upload", {**body, "parent": b}, user="bstaff", status=404)
        updated = {
            **body,
            "parent": b,
            "content": base64.b64encode(
                CSV.replace("36-38", "37-38").encode()
            ).decode(),
        }
        child = self.request("upload", updated).json()["batch"]
        self.assertEqual(self.review(child)["batch"]["parent"], b)
        self.assertEqual(self.review(b)["rows"][0]["fields"]["source_value"], "36-38")

    def test_expired_ticket_is_reclaimable_then_terminal(self):
        with patch("fashion_api.imports.process_batch"):
            b = self.upload()
        for i in (1, 3):
            with psycopg.connect(**self.admin) as c:
                c.execute(
                    """UPDATE fv.supplier_batch SET state='processing',ticket=gen_random_uuid(),
                    attempt=%s,deadline=now()-interval '1 minute' WHERE id=%s""",
                    (i, b),
                )
            state = self.review(b)["batch"]
            self.assertEqual(state["retry"], i == 1)
        self.assertEqual(state["state"], "failed")
        self.command(b, "retry", status=409)

    def test_conflict_and_correction(self):
        b = self.upload()
        self.command(b, "approve", confirm="36-38")
        fields = {**FIELDS_MAP, "colour": "green"}
        self.command(b, "correct", 2, fields=fields, reason="supplier correction")
        r = self.review(b)["rows"][0]
        self.assertEqual(r["original"]["colour"], "blue")
        self.assertFalse(r["approved"])
        self.command(b, "publish", 3, status=409)
        self.command(b, "approve", 3, confirm="36-38")
        with ThreadPoolExecutor(2) as pool:
            codes = list(
                pool.map(
                    lambda _: self.command(b, "publish", 4, status=None).status_code,
                    range(2),
                )
            )
        self.assertEqual(sorted(codes), [200, 409])

    def test_scope_and_authority(self):
        b = self.upload()
        self.upload(user="acash", status=403)
        self.request("queue", user="a0", status=403)
        self.request("review?batch=" + b, user="bstaff", status=404)
        self.assertNotEqual(b, self.upload(user="bstaff"))
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.membership SET staff_role='catalogue_editor' WHERE store_id=%s AND account_id=%s",
                (self.shop, self.owner),
            )
        self.command(b, "approve", confirm="36-38")
        self.command(b, "publish", 2, status=403)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.membership SET publish_grant=true WHERE store_id=%s AND account_id=%s",
                (self.shop, self.owner),
            )
        self.command(b, "publish", 2)

    def test_cancel_and_failure(self):
        b = self.upload("invalid")
        self.assertEqual(self.review(b)["batch"]["state"], "failed")
        self.command(b, "retry")
        self.assertEqual(self.review(b)["batch"]["attempt"], 2)
        self.command(b, "cancel")
        self.command(b, "retry", status=409)
        self.assertEqual(self.review(b)["batch"]["state"], "cancelled")

    def test_duplicates_and_nonbody(self):
        b = self.upload(CSV + ",".join(VALUES))
        self.command(b, "approve", confirm="36-38", status=422)
        b = self.upload(CSV.replace(",body,", ",garment_flat,"))
        self.command(b, "approve", confirm="36-38")
        item = self.command(b, "publish", 2).json()
        with psycopg.connect(**self.admin) as c:
            self.assertEqual(
                c.execute(
                    "SELECT count(*) FROM fv.chart_review WHERE variant_id=%s",
                    (item["variant"],),
                ).fetchone(),
                (0,),
            )


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(
        cls(k) for cls in (Readers, Imports) for k in vars(cls) if k.startswith("test_")
    )


if __name__ == "__main__":
    if deps := os.getenv("FV_READER_DEPS"):
        sys.path.insert(0, str(Path(deps).resolve()))
    unittest.main(verbosity=2)
