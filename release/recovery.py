"""Bounded logical backup and quarantined recovery for a trusted PostgreSQL cluster.

No network target, destructive restore, data promotion or credentials on the CLI.
Use a clean recovery cluster with matching roles and an isolated admin connection.
"""

import hashlib
import json
import os
import re
import secrets
import subprocess
from datetime import timedelta, timezone
from pathlib import Path

import psycopg
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from psycopg import sql

# Keep far inside the 30-day deletion receipt retention horizon.
MAX_AGE = timedelta(days=7)
CAP = 128 * 1024 * 1024
LEDGERS = (
    "store",
    "stock_operation",
    "stock_event",
    "piece",
    "stock_quarantine",
    "counter_job",
    "counter_request",
    "inspection",
    "intake",
    "intake_log",
    "customer_visit",
    "customer_piece",
    "membership",
    "staff_link",
    "staff_reset",
)
DELETE_SQL = (
    "SELECT id,owner_id,operation,removed_at FROM fv.customer_deletion ORDER BY id"
)


def guard(db):
    if db.get("host") != "127.0.0.1" or not (1 <= int(db["port"]) <= 65535):
        raise ValueError("Only isolated loopback PostgreSQL")
    if not all(
        re.fullmatch("[a-z_][a-z_0-9]{0,62}", db[k]) for k in ("user", "dbname")
    ):
        raise ValueError("Invalid cluster parameters")
    if "options" in db and not re.fullmatch(
        r"-c statement_timeout=[0-9]+", db["options"]
    ):
        raise ValueError("Unexpected database options")
    if set(db) - {
        "host",
        "port",
        "user",
        "dbname",
        "password",
        "connect_timeout",
        "options",
    }:
        raise ValueError("Unexpected connection options")


def pg(bin_dir, db, name, *args, data=None):
    guard(db)
    tool = Path(bin_dir).resolve(strict=True) / (
        name + (".exe" if os.name == "nt" else "")
    )
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PG")}
    env["PGPASSWORD"] = db["password"]
    # pg_restore on Windows needs a seekable binary archive. Scratch must be
    # a private encrypted filesystem. The durable artifact is always encrypted.
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as scratch:
        path = Path(scratch) / "snapshot.dump"
        if data is not None:
            path.write_bytes(data)
            args = (*args, path)
        else:
            args = (*args, "--file", path)
        proc = subprocess.run(
            [
                tool,
                "--no-password",
                "-h",
                db["host"],
                "-p",
                str(db["port"]),
                "-U",
                db["user"],
                "-d",
                db["dbname"],
                *args,
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
            timeout=180,
            check=False,
        )
        if proc.returncode:
            raise RuntimeError(name + " failed, keep target offline")
        if path.stat().st_size > CAP:
            raise ValueError("Snapshot exceeds recovery profile")
        return path.read_bytes() if data is None else None


def seal(path, key, purpose, content):
    if not content or len(content) > CAP or len(key) != 32:
        raise ValueError("Invalid recovery input")
    nonce = secrets.token_bytes(12)
    payload = nonce + AESGCM(key).encrypt(nonce, content, purpose)
    with Path(path).open("xb") as f:
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())
    return hashlib.sha256(payload).hexdigest()


def read(path, key, purpose, expected):
    with Path(path).open("rb") as f:
        data = f.read(CAP + 29)
    if len(data) > CAP + 28 or not secrets.compare_digest(
        hashlib.sha256(data).hexdigest(), expected
    ):
        raise ValueError("Unapproved generation or damaged archive")
    return AESGCM(key).decrypt(data[:12], data[12:], purpose)


def origin(c):
    return c.execute("""SELECT system_identifier::text||'/'||current_database()
        FROM pg_control_system()""").fetchone()[0]


def backup(db, bin_dir, path, key):
    guard(db)
    with psycopg.connect(**db) as c:
        c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        snapshot, stamp = c.execute(
            "SELECT pg_export_snapshot(),transaction_timestamp()"
        ).fetchone()
        source = origin(c)
        dump = pg(
            bin_dir,
            db,
            "pg_dump",
            "-Fc",
            "--no-unlogged-table-data",
            "--snapshot=" + snapshot,
        )
    label = json.dumps([source, stamp.isoformat()]).encode()
    return seal(path, key, b"fv-logical-1", label + b"\n" + dump)


def ledger(c, *, exclude_deleted=False):
    hashes = {}
    c.execute("SET LOCAL TIME ZONE 'UTC'")
    for table in LEDGERS:
        h = hashlib.sha256()
        with c.cursor(name="rows") as rows:
            where = sql.SQL("")
            if exclude_deleted and table in ("customer_visit", "customer_piece"):
                field = "id" if table == "customer_visit" else "visit"
                where = sql.SQL(
                    " WHERE NOT EXISTS (SELECT FROM pg_temp.removed r WHERE r.id=t.{})"
                ).format(sql.Identifier(field))
            rows.execute(
                sql.SQL(
                    'SELECT to_jsonb(t)::text COLLATE "C" FROM fv.{} t{} ORDER BY 1'
                ).format(sql.Identifier(table), where)
            )
            for (row,) in rows:
                h.update(row.encode() + b"\n")
        hashes[table] = h.hexdigest()
    return hashes


def journal(db, path, key, archive_sha):
    """At a writer barrier. Escrow digest independently before accepting recovery."""
    guard(db)
    with psycopg.connect(**db) as c:
        c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        evidence = {
            "source": origin(c),
            "backup": archive_sha,
            "ledger": ledger(c),
            "at": c.execute("SELECT transaction_timestamp()").fetchone()[0].isoformat(),
            "removed": c.execute(DELETE_SQL).fetchall(),
        }
    return seal(path, key, b"fv-journal-1", json.dumps(evidence, default=str).encode())


def quarantine(c, evidence, *, verify_remaining=False):
    c.execute("SET LOCAL TIME ZONE 'UTC'")
    c.execute(
        "CREATE TEMP TABLE removed (LIKE fv.customer_deletion INCLUDING INDEXES) ON COMMIT DROP"
    )
    with c.cursor() as cur:
        cur.executemany("INSERT INTO removed VALUES (%s,%s,%s,%s)", evidence["removed"])
    if c.execute(
        DELETE_SQL.split(" ORDER")[0] + " EXCEPT SELECT * FROM removed"
    ).fetchone():
        raise ValueError("Incomplete deletion coverage")
    if c.execute("""SELECT 1 FROM fv.customer_visit v JOIN removed r ON v.id=r.id
                    WHERE v.owner_id<>r.owner_id""").fetchone():
        raise ValueError("Conflicting deletion identity")
    if verify_remaining:
        expected = ledger(c, exclude_deleted=True)
    count = c.execute(
        "DELETE FROM fv.customer_visit v USING removed r WHERE v.id=r.id"
    ).rowcount
    c.execute(
        "INSERT INTO fv.customer_deletion SELECT * FROM removed ON CONFLICT(id) DO NOTHING"
    )
    c.execute("DELETE FROM fv.customer_session")
    c.execute("DELETE FROM fv.customer_receipt")
    c.execute("DELETE FROM fv.guest_pass")
    c.execute("DELETE FROM fv.handoff")
    c.execute("DELETE FROM fv.expiry_assignment")
    c.execute("UPDATE fv.device SET revoked_at=now() WHERE revoked_at IS NULL")
    c.execute("UPDATE fv.api_session SET revoked_at=now() WHERE revoked_at IS NULL")
    c.execute("UPDATE fv.try_release SET stopped_at=now() WHERE stopped_at IS NULL")
    c.execute("DELETE FROM fv.try_tick")
    # A restored heartbeat cannot prove that this cluster has working observers.
    c.execute("DELETE FROM fv.preview_watch_state")
    c.execute("DELETE FROM fv.stock_watch_state")
    c.execute(
        "UPDATE fv.staff_offer SET cancelled_at=now() WHERE accepted_at IS NULL AND cancelled_at IS NULL"
    )
    if c.execute("""SELECT 1 FROM fv.preview_job WHERE state IN ('unknown','poll','queued')
                 UNION ALL SELECT 1 FROM fv.customer_visit v JOIN removed r ON r.id=v.id
                 UNION ALL SELECT 1 FROM fv.stock_quarantine""").fetchone():
        raise ValueError("Unresolved recovery work")
    if verify_remaining and ledger(c) != expected:
        raise ValueError("Unexpected changes during quarantine")
    return count


def restore(
    admin,
    bin_dir,
    archive,
    journal_file,
    backup_key,
    journal_key,
    archive_sha,
    journal_sha,
):
    from datetime import datetime

    guard(admin)
    if backup_key == journal_key:
        raise ValueError("Independent keys required")
    header, dump = read(archive, backup_key, b"fv-logical-1", archive_sha).split(
        b"\n", 1
    )
    source, at = json.loads(header)
    proof = json.loads(read(journal_file, journal_key, b"fv-journal-1", journal_sha))
    now = datetime.now(timezone.utc)  # noqa: UP017
    if (
        source != proof["source"]
        or proof["backup"] != archive_sha
        or now - datetime.fromisoformat(proof["at"]) > timedelta(minutes=5)
        or not now - MAX_AGE
        <= datetime.fromisoformat(at)
        <= datetime.fromisoformat(proof["at"])
        <= now
    ):
        raise ValueError("Recovery interval not covered")
    name = "fv_sealed_" + secrets.token_hex(12)
    target = dict(admin, dbname=name)
    ident = sql.Identifier(name)
    with psycopg.connect(**admin, autocommit=True) as control:
        control.execute(
            sql.SQL(
                "CREATE DATABASE {} TEMPLATE template0 ALLOW_CONNECTIONS false"
            ).format(ident)
        )
        try:
            control.execute(
                sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(ident)
            )
            control.execute(
                sql.SQL("ALTER DATABASE {} ALLOW_CONNECTIONS true").format(ident)
            )
            pg(
                bin_dir,
                target,
                "pg_restore",
                "--format=custom",
                "--single-transaction",
                "--exit-on-error",
                data=dump,
            )
            with psycopg.connect(**target) as c:
                removed = quarantine(c, proof)
                c.commit()
                if ledger(c) != proof["ledger"]:
                    raise ValueError("Ledger mismatch, reconcile before reopening")
        finally:
            control.execute(
                sql.SQL("ALTER DATABASE {} ALLOW_CONNECTIONS false").format(ident)
            )
    return {"database": name, "replayed": removed, "sealed": True}
