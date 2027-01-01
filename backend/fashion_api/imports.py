"""Private branch imports. The reader can propose values, never publish them."""

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field

from . import supplier_reader as reader
from .access import Bearer, Failure, Key, transaction
from .contracts import Model, Revision
from .fittings import CM_PER_UNIT, DIMENSIONS, body_range

slots = threading.BoundedSemaphore(2)


class Upload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=4, max_length=5592408)
    parent: UUID | None = None


class Action(Model):
    action: Literal["correct", "approve", "publish", "cancel", "retry"]
    batch: UUID
    line: Revision | None = None
    version: Revision | None = None
    fields: dict[str, str] | None = None
    reason: str | None = None
    confirm: str | None = None


class Receipt(Model):
    batch: UUID
    variant: UUID | None = None


class Batch(Model):
    id: UUID
    correction: bool
    name: str
    state: Literal["queued", "processing", "review", "failed", "cancelled", "published"]
    created: datetime
    parent: UUID | None
    attempt: int
    issue: str | None
    parser: str | None
    retry: bool
    total: int
    remaining: int


class Queue(Model):
    batches: list[Batch]
    publisher: bool
    more: bool


class Entry(BaseModel):
    line: int
    location: str
    excerpt: str
    preview: str | None
    original: dict[str, str]
    fields: dict[str, str]
    version: int
    approved: bool
    variant: UUID | None
    issues: list[str]
    bounds: list[str] | None


class Review(Model):
    batch: Batch
    rows: list[Entry]
    publisher: bool
    fingerprint: str


def validate(f):
    issues = []
    for field in reader.FIELDS:
        val = f.get(field, "")
        if not val and field in reader.FIELDS[11:]:
            continue
        if (
            not val
            or len(val) > 128
            or not val.isprintable()
            or val != val.strip()
            or val.startswith(("=", "@", "+", "-"))
        ):
            issues.append(field)
    if f.get("collection") not in ("men", "women"):
        issues.append("collection")
    if f.get("category") not in (
        "formal",
        "casual_outing",
        "traditional_festive",
        "party_wedding",
        "sports_activewear",
        "home_nightwear",
    ):
        issues.append("category")
    if not re.fullmatch("[A-Z][A-Z0-9_-]{1,15}", f.get("size_market", "")):
        issues.append("size_market")
    if not any(f.get(k) for k in reader.FIELDS[11:]):
        return sorted(set(issues)), None
    basis = f.get("basis")
    kind = f.get("garment_type")
    if (
        basis not in ("body", "garment", "garment_flat")
        or not f.get("landmark")
        or not f.get("dimension")
    ):
        issues.append("measurement basis and landmark")
    if basis == "body" and (
        kind not in DIMENSIONS
        or f["dimension"] != DIMENSIONS[kind]
        or f["landmark"] != ("underarm" if kind == "shirt" else "waistline")
    ):
        issues.append("unsupported body chart")
    unit = CM_PER_UNIT.get(f.get("source_unit"))
    m = re.fullmatch(
        r"([0-9]{1,4}(?:\.[0-9]{1,6})?)(?: *[-–] *([0-9]{1,4}(?:\.[0-9]{1,6})?))?",
        f.get("source_value", ""),
    )
    bounds = None
    if m and unit:
        lo, hi = [
            (Decimal(s) * unit).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
            for s in (m[1], m[2] or m[1])
        ]
        if (
            0 < lo <= hi <= 500
            and body_range({**f, "min_cm": lo, "max_cm": hi, "source_ref": "supplier"})
            is not None
        ):
            bounds = [str(lo), str(hi)]
    if bounds is None:
        issues.append("range or unit")
    return sorted(set(issues)), bounds


def staff(c):
    result = c.execute(
        "SELECT fv.catalog_staff() AS ok,fv.catalog_publisher() AS publisher"
    ).fetchone()
    if not result["ok"]:
        raise Failure(403, "access_denied")
    return result["publisher"]


def extract(kind, data):
    cmd = [sys.executable, "-I", "-B", reader.__file__, kind]
    if deps := os.getenv("FV_READER_DEPS"):
        cmd.append(str(Path(deps).resolve(strict=True)))
    env = {
        k: os.environ[k]
        for k in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP")
        if k in os.environ
    }
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    process = subprocess.run(
        cmd,
        input=data,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=env,
        timeout=70,
        check=True,
    )
    if len(process.stdout) > 5_100_000:
        raise ValueError
    payload = json.loads(process.stdout)
    if "error" in payload:
        return [], payload["error"]
    rows = payload["rows"]
    if not 1 <= len(rows) <= 200:
        raise ValueError
    for r in rows:
        if set(r["fields"]) != set(reader.FIELDS) or not all(
            isinstance(x, str) for x in r["fields"].values()
        ):
            raise ValueError
    return rows, None


def process_batch(db, auth, batch):
    if not slots.acquire(blocking=False):
        return
    try:
        with transaction(db, auth, ("staff",)) as c:
            claim = c.execute("SELECT * FROM fv.import_claim(%s)", (batch,)).fetchone()
        if not claim:
            return
        try:
            rows, error = extract(
                claim["filename"].rsplit(".", 1)[-1].lower(), bytes(claim["content"])
            )
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
            rows, error = [], "reader_failed"
        with transaction(db, auth, ("staff",)) as c:
            c.execute(
                "SELECT fv.import_finish(%s,%s,%s,%s,%s)",
                (batch, claim["token"], reader.VERSION, Jsonb(rows), error),
            )
    except Failure:
        # Grant expired or DB unavailable. An expired lease can be reclaimed.
        return
    finally:
        slots.release()


BATCH = """SELECT id,name,starts_with(fingerprint,'review-') AS correction,
 CASE WHEN state='processing' AND attempt>=3 AND deadline<now() THEN 'failed' ELSE state END AS state,
 created,parent,attempt,
 CASE WHEN state='processing' AND attempt>=3 AND deadline<now() THEN 'reader_timeout' ELSE issue END AS issue,parser,
 (attempt<3 AND (state IN ('failed','queued') OR (state='processing' AND deadline<now()))) AS retry,
 (SELECT count(*) FROM fv.supplier_row WHERE batch=b.id) AS total,
 (SELECT count(*) FROM fv.supplier_row WHERE batch=b.id AND variant IS NULL) AS remaining
 FROM fv.supplier_batch b"""


def checks(c, batch, line, fields):
    problems, bounds = validate(fields)
    if c.execute(
        """SELECT 1 FROM fv.supplier_row WHERE batch=%s AND line<>%s
     AND (lower(fields->>'supplier_key')=lower(%s) OR lower(fields->>'display_code')=lower(%s)) LIMIT 1""",
        (batch, line, fields["supplier_key"], fields["display_code"]),
    ).fetchone():
        problems.append("duplicate key in batch")
    return problems, bounds


def replay(c, key, payload):
    c.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,737))", (str(key),))
    prior = c.execute(
        "SELECT payload,result FROM fv.supplier_action WHERE request_id=%s", (key,)
    ).fetchone()
    if prior:
        if prior["payload"] != payload:
            raise Failure(409, "request_key_reused")
        return Receipt.model_validate(prior["result"])
    return None


def record(c, key, payload, batch, variant=None):
    receipt = Receipt(batch=batch, variant=variant)
    c.execute(
        "INSERT INTO fv.supplier_action(request_id,payload,result) VALUES (%s,%s,%s)",
        (key, Jsonb(payload), Jsonb(receipt.model_dump(mode="json"))),
    )
    return receipt


def routes(db, responses):
    api = APIRouter(prefix="/v2/imports", responses=responses)

    @api.post("/upload")
    def upload(body: Upload, auth: Bearer, key: Key, tasks: BackgroundTasks) -> Receipt:
        with transaction(db, auth, ("staff",)) as c:
            staff(c)
            if not body.name.isprintable() or not re.fullmatch(
                r"[^/\\:]+\.(csv|xlsx|pdf|jpg|jpeg|png)", body.name, re.IGNORECASE
            ):
                raise Failure(422, "file_type")
            try:
                source = base64.b64decode(body.content, validate=True)
            except ValueError:
                raise Failure(422, "invalid_content") from None
            if not 0 < len(source) <= 4194304:
                raise Failure(422, "file_limit")
            fingerprint = hashlib.sha256(source).hexdigest()
            payload = {
                "name": body.name,
                "parent": str(body.parent) if body.parent else None,
                "sha256": fingerprint,
            }
            if old := replay(c, key, payload):
                return old
            if (
                body.parent
                and not c.execute(
                    "SELECT 1 FROM fv.supplier_batch WHERE id=%s", (body.parent,)
                ).fetchone()
            ):
                raise Failure(404, "missing_batch")
            c.execute(
                "INSERT INTO fv.supplier_batch(name,source,fingerprint,parent) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                (body.name, source, fingerprint, body.parent),
            )
            row = c.execute(
                "SELECT id,state FROM fv.supplier_batch WHERE fingerprint=%s",
                (fingerprint,),
            ).fetchone()
            if row["state"] == "queued":
                tasks.add_task(process_batch, db, auth, row["id"])
            return record(c, key, payload, row["id"])

    @api.get("/queue")
    def queue(auth: Bearer, page: int = 0) -> Queue:
        if not 0 <= page <= 100000:
            raise Failure(422, "invalid_page")
        with transaction(db, auth, ("staff",)) as c:
            publisher = staff(c)
            rows = c.execute(
                BATCH + " ORDER BY created DESC,id LIMIT 26 OFFSET %s", (page * 25,)
            ).fetchall()
            return Queue(batches=rows[:25], more=len(rows) > 25, publisher=publisher)

    @api.get("/review")
    def review(auth: Bearer, batch: UUID) -> Review:
        with transaction(db, auth, ("staff",)) as c:
            publisher = staff(c)
            b = c.execute(BATCH + " WHERE id=%s FOR SHARE OF b", (batch,)).fetchone()
            if not b:
                raise Failure(404, "missing_batch")
            fingerprint = c.execute(
                "SELECT encode(sha256(source),'hex') AS fingerprint FROM fv.supplier_batch WHERE id=%s",
                (batch,),
            ).fetchone()["fingerprint"]
            rows = c.execute(
                """SELECT line,location,excerpt,preview,original,fields,version,
              approved IS NOT NULL AS approved,variant,
              count(*) OVER(PARTITION BY lower(fields->>'supplier_key')) AS skus,
              count(*) OVER(PARTITION BY lower(fields->>'display_code')) AS codes
              FROM fv.supplier_row WHERE batch=%s ORDER BY line""",
                (batch,),
            ).fetchall()
            for r in rows:
                issues, bounds = validate(r["fields"])
                dup = max(r.pop("skus"), r.pop("codes"))
                if dup > 1:
                    issues.append("duplicate key in batch")
                r.update(issues=issues, bounds=bounds)
            return Review(
                batch=b, rows=rows, publisher=publisher, fingerprint=fingerprint
            )

    @api.post("/action")
    def action(body: Action, auth: Bearer, key: Key, tasks: BackgroundTasks) -> Receipt:
        with transaction(db, auth, ("staff",)) as c:
            publisher = staff(c)
            if (
                (body.action != "approve" and body.confirm is not None)
                or (
                    body.action != "correct"
                    and (body.reason is not None or body.fields is not None)
                )
                or (body.confirm is not None and not body.confirm.isprintable())
            ):
                raise Failure(422, "invalid_action")
            payload = body.model_dump(mode="json")
            if old := replay(c, key, payload):
                return old
            b = body.batch
            batch = c.execute(
                "SELECT state,attempt,deadline<now() AS expired FROM fv.supplier_batch WHERE id=%s FOR UPDATE",
                (b,),
            ).fetchone()
            if not batch:
                raise Failure(404, "missing_batch")
            state = batch["state"]
            if body.action == "retry":
                if batch["attempt"] >= 3 or not (
                    state in ("failed", "queued")
                    or (state == "processing" and batch["expired"])
                ):
                    raise Failure(409, "retry_unavailable")
                tasks.add_task(process_batch, db, auth, b)
                return record(c, key, payload, b)
            if body.action == "cancel":
                if (
                    state in ("published", "cancelled")
                    or c.execute(
                        "SELECT 1 FROM fv.supplier_row WHERE batch=%s AND variant IS NOT NULL",
                        (b,),
                    ).fetchone()
                ):
                    raise Failure(409, "immutable_batch")
                c.execute(
                    "UPDATE fv.supplier_batch SET state='cancelled',ticket=NULL,deadline=NULL WHERE id=%s",
                    (b,),
                )
                return record(c, key, payload, b)
            if state != "review" or not body.line or not body.version:
                raise Failure(409, "review_unavailable")
            args = (b, body.line, body.version)
            row = c.execute(
                "SELECT fields,approved FROM fv.supplier_row WHERE batch=%s AND line=%s AND version=%s AND variant IS NULL FOR UPDATE",
                args,
            ).fetchone()
            if not row:
                raise Failure(409, "row_changed")
            if body.action == "correct":
                fields = body.fields
                if (
                    not body.reason
                    or not body.reason.strip()
                    or not body.reason.isprintable()
                    or not fields
                    or set(fields) != set(reader.FIELDS)
                    or fields == row["fields"]
                    or any(len(x) > 128 or not x.isprintable() for x in fields.values())
                ):
                    raise Failure(422, "invalid_correction")
                c.execute(
                    "UPDATE fv.supplier_row SET fields=%s,version=version+1,reviewer=NULL,approved=NULL WHERE batch=%s AND line=%s AND version=%s",
                    (Jsonb(fields), *args),
                )
            else:
                fields = row["fields"]
                issues, bounds = checks(c, b, body.line, fields)
                if issues or body.fields is not None or body.reason is not None:
                    raise Failure(422, "review_required")
                if body.action == "approve":
                    if row["approved"] or body.confirm != (
                        fields["source_value"] or fields["supplier_key"]
                    ):
                        raise Failure(422, "transcription_mismatch")
                    c.execute(
                        "UPDATE fv.supplier_row SET approved=%s,reviewer=fv.actor_id(),version=version+1 WHERE batch=%s AND line=%s AND version=%s",
                        (Jsonb({"fields": fields, "bounds": bounds}), *args),
                    )
                else:
                    if not publisher:
                        raise Failure(403, "publish_denied")
                    item = c.execute(
                        "SELECT fv.publish_supplier(%s,%s,%s) AS item", args
                    ).fetchone()["item"]
                    if not item:
                        raise Failure(409, "edition_conflict")
                    return record(c, key, payload, b, item)
            return record(c, key, payload, b)

    return api
