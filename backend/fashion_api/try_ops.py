"""Protected operator commands. Use a scoped libpq service outside the checkout."""

import argparse
import csv
import io
import json
import os
import re
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from uuid import UUID

import psycopg
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from psycopg.rows import dict_row

from . import try_release
from .try_vault import publish


def reconcile(c, statement):
    """Match exact provider IDs. Refuse conflicts and roll back the complete file."""
    reader = csv.DictReader(
        io.StringIO(statement.decode("utf-8-sig"), newline=""), strict=True
    )
    if reader.fieldnames != ["prediction_id", "settlement", "removal_evidence_sha256"]:
        raise ValueError("Unexpected statement")
    evidence = sha256(statement).digest()
    seen = set()
    applied = 0
    for row in reader:
        key = row["prediction_id"]
        status = row["settlement"]
        proof = row["removal_evidence_sha256"]
        if (
            None in row
            or not key
            or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", key)
            or key in seen
            or status not in ("charged", "no_charge")
            or proof is None
            or (proof and not re.fullmatch(r"[a-f0-9]{64}", proof))
        ):
            raise ValueError("Invalid statement row")
        seen.add(key)
        data = c.execute(
            """SELECT ticket,settlement,removal_proof FROM fv.preview_attempt
                   WHERE provider_digest=%s FOR UPDATE""",
            (sha256(key.encode("ascii")).digest(),),
        ).fetchone()
        if not data or data[1] not in (None, status):
            raise ValueError("Unmatched or conflicting settlement")
        if data[1] is None:
            if not c.execute(
                "SELECT fv.settle_preview(%s,%s,%s)", (data[0], status, evidence)
            ).fetchone()[0]:
                raise ValueError("Settlement conflict")
            applied += 1
        if proof:
            raw = bytes.fromhex(proof)
            if raw == bytes(32) or data[2] not in (None, raw):
                raise ValueError("Invalid or conflicting proof")
            if data[2] is None:
                c.execute(
                    """UPDATE fv.preview_attempt SET removal_proof=%s,removed_at=clock_timestamp()
                    WHERE ticket=%s""",
                    (raw, data[0]),
                )
    if not seen:
        raise ValueError("Empty statement")
    return {"matched": len(seen), "new_settlements": applied}


def health(c):
    row = (
        c.cursor(row_factory=dict_row).execute("SELECT * FROM fv.try_health").fetchone()
    )
    alerts = [k for k in ("overdue", "unsettled", "unverified_removal") if row[k]]
    if not row["remaining"]:
        alerts.append("disabled_or_empty")
    if (row["decision_p95_seconds"] or 0) > 50:
        alerts.append("slow_review")
    return dict(row, alerts=alerts)


def main():
    parser = argparse.ArgumentParser()
    p = parser.add_subparsers(dest="command", required=True)
    p.add_parser("health")
    for command in ("stop", "drain"):
        target = p.add_parser(command)
        target.add_argument("--store", type=UUID)
    p.add_parser("monitor").add_argument("store", type=UUID)
    release = p.add_parser("activate")
    release.add_argument("approval", type=Path)
    release.add_argument("signature", type=Path)
    release.add_argument("apk", type=Path)
    p.add_parser("reconcile").add_argument("file", type=Path)
    a = p.add_parser("publish")
    for name in ("store", "variant", "evidence"):
        a.add_argument(name, type=UUID)
    a.add_argument("revision", type=int)
    a.add_argument("until", type=datetime.fromisoformat)
    a.add_argument("file", type=Path)
    a.add_argument("--rights-and-image-reviewed", action="store_true", required=True)
    args = parser.parse_args()
    with psycopg.connect(
        service=os.environ["FV_TRY_OPS_SERVICE"], connect_timeout=5
    ) as c:
        c.execute("SET LOCAL statement_timeout='15s'")
        if args.command == "health":
            result = health(c)
        elif args.command == "stop":
            result = try_release.stop(c, args.store)
        elif args.command == "drain":
            result = try_release.drain(c, args.store)
        elif args.command == "monitor":
            build = sha256(
                (
                    os.environ["FV_TRY_IMAGE_SHA256"]
                    + "|"
                    + os.environ["FV_TRY_ORIGIN"]
                ).encode()
            ).digest()
            result = health(c)
            result["alerts"].extend(try_release.status(c, args.store, build)["alerts"])
        elif args.command == "activate":
            with (
                args.approval.open("rb") as f,
                args.signature.open("rb") as sig,
                args.apk.open("rb") as package,
            ):
                digest = sha256()
                for chunk in iter(lambda: package.read(1048576), b""):
                    digest.update(chunk)
                approval, proof = try_release.verify(
                    f.read(4097),
                    sig.read(65),
                    bytes.fromhex(os.environ["FV_TRY_APPROVER"]),
                    os.environ["FV_TRY_IMAGE_SHA256"],
                    os.environ["FV_TRY_ORIGIN"],
                    digest.hexdigest(),
                )
            result = try_release.activate(c, approval, proof)
        else:
            with args.file.open("rb") as f:
                raw = f.read(7000001)
            if len(raw) > 7000000:
                raise ValueError("Too large")
            if args.command == "reconcile":
                result = reconcile(c, raw)
            else:
                if args.until.tzinfo is None or args.until <= datetime.now(
                    args.until.tzinfo
                ):
                    raise ValueError("Expiry")
                publish(
                    c,
                    AESGCM(bytes.fromhex(os.environ["FV_TRY_KEY"])),
                    args.store,
                    args.variant,
                    args.revision,
                    args.evidence,
                    args.until,
                    raw,
                )
                result = {"published": True}
    print(json.dumps(result, default=str))
    return 2 if result.get("alerts") else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, KeyError, OSError, csv.Error, psycopg.Error):
        raise SystemExit(
            "Operation refused. Check permission, scope, configuration and input."
        ) from None
