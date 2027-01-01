"""Physical recovery checkpoint and isolated reconciliation. No public service or production promotion."""

import argparse
import json
import sys
import time
from pathlib import Path
from uuid import uuid4

import psycopg
import recovery
import witness
from psycopg import sql
from witness import check


def dbid(db):
    recovery.guard(db)
    with psycopg.connect(**db) as c:
        return recovery.origin(c)


def base_info(info, source):
    (stanza,) = info
    check(stanza["name"] == "fv" and stanza["status"]["code"] == 0)
    current = stanza["db"][-1]
    check(
        str(current["system-id"]) == source.split("/")[0]
        and str(current["version"]) == "17"
    )
    usable = [
        b
        for b in stanza["backup"]
        if b["type"] == "full"
        and b["database"]["id"] == current["id"]
        and not b["error"]
    ]
    check(usable)
    return usable


def checkpoint(db, root, info, journal_key, signer, public, previous, source):
    """Fence all writers first. Run from the independent trusted witness host."""
    recovery.guard(db)
    base = base_info(info, source)[-1]
    point = "fv_" + uuid4().hex
    with psycopg.connect(**db, autocommit=True) as c:
        check(
            recovery.origin(c) == source
            and not c.execute("SELECT pg_is_in_recovery()").fetchone()[0]
        )
        with c.transaction():
            c.execute("SET LOCAL lock_timeout='4s'")
            c.execute("SET LOCAL statement_timeout='45s'")
            # Acquire the locks before reading any protected rows.
            for table in sorted((*recovery.LEDGERS, "customer_deletion")):
                c.execute(
                    sql.SQL("LOCK TABLE fv.{} IN SHARE MODE").format(
                        sql.Identifier(table)
                    )
                )
            proof = {
                "source": source,
                "point": point,
                "ledger": recovery.ledger(c),
                "removed": c.execute(recovery.DELETE_SQL).fetchall(),
            }
            lsn, at = c.execute(
                "SELECT pg_create_restore_point(%s)::text, floor(extract(epoch from clock_timestamp()))::bigint",
                (point,),
            ).fetchone()
            wal = c.execute("SELECT pg_walfile_name(%s::pg_lsn)", (lsn,)).fetchone()[0]
        check(
            base["archive"]["stop"][:8] == wal[:8]
            and witness.number(lsn) > witness.number(base["lsn"]["stop"])
        )
        c.execute("SELECT pg_switch_wal()")
        deadline = time.monotonic() + 90
        while True:
            last = c.execute(
                "SELECT last_archived_wal FROM pg_stat_archiver"
            ).fetchone()[0]
            if last and last[:8] == wal[:8] and len(last) == 24 and last >= wal:
                break
            check(time.monotonic() < deadline)
            time.sleep(0.25)
    digest = recovery.seal(
        root / point,
        journal_key,
        b"fv-pitr-ledger-v1",
        json.dumps(proof, default=str).encode(),
    )
    record = {
        "version": 1,
        "source": source,
        "point": point,
        "lsn": lsn,
        "wal": wal,
        "backup": base["label"],
        "base": base["timestamp"]["stop"],
        "at": at,
        "journal": digest,
        "previous": previous,
    }
    return witness.issue(root, record, signer, public, previous, int(time.time()))


def evidence(root, pin, public, source, journal_key, info):
    d = witness.read(root, pin, public, source, int(time.time()))
    (base,) = [b for b in base_info(info, source) if b["label"] == d["backup"]]
    check(
        base["timestamp"]["stop"] == d["base"]
        and base["archive"]["stop"][:8] == d["wal"][:8]
    )
    proof = json.loads(
        recovery.read(
            root / d["point"], journal_key, b"fv-pitr-ledger-v1", d["journal"]
        )
    )
    check(proof["source"] == source and proof["point"] == d["point"])
    return d, proof


def reconcile(db, root, pin, public, source, journal_key, info):
    """Only on an isolated restore with no clients, no outbound traffic and archiving disabled."""
    recovery.guard(db)
    d, proof = evidence(root, pin, public, source, journal_key, info)
    with psycopg.connect(**db, autocommit=True) as c:
        check(recovery.origin(c) == source)
        check(
            c.execute(
                """SELECT pg_is_in_recovery() AND pg_get_wal_replay_pause_state()='paused'
        AND pg_last_wal_replay_lsn()=%s::pg_lsn AND current_setting('archive_mode')='off'
        AND current_setting('recovery_target_name')=%s
        AND current_setting('listen_addresses')='127.0.0.1'""",
                (d["lsn"], d["point"]),
            ).fetchone()[0]
        )
        with c.transaction():
            check(recovery.ledger(c) == proof["ledger"])
        witness.read(root, pin, public, source, int(time.time()))
        c.execute("SELECT pg_wal_replay_resume()")
        deadline = time.monotonic() + 30
        while c.execute("SELECT pg_is_in_recovery()").fetchone()[0]:
            check(time.monotonic() < deadline)
            time.sleep(0.1)
        # No application entry point, even if quarantine fails.
        maintenance = dict(
            db, dbname="template1" if db["dbname"] == "postgres" else "postgres"
        )
        with psycopg.connect(**maintenance, autocommit=True) as control:
            control.execute(
                sql.SQL("ALTER DATABASE {} ALLOW_CONNECTIONS false").format(
                    sql.Identifier(db["dbname"])
                )
            )
            check(
                not control.execute(
                    "SELECT 1 FROM pg_stat_activity WHERE datname=%s AND pid<>%s AND backend_type='client backend'",
                    (db["dbname"], c.info.backend_pid),
                ).fetchone()
            )
        with c.transaction():
            replayed = recovery.quarantine(c, proof)
            check(recovery.ledger(c) == proof["ledger"])
            check(
                c.execute(
                    "SELECT NOT datallowconn FROM pg_database WHERE datname=current_database()"
                ).fetchone()[0]
            )
        witness.read(root, pin, public, source, int(time.time()))
    return {"sealed": True, "replayed": replayed, "lsn": d["lsn"]}


def main():
    """Read pgBackRest info JSON from stdin. Keys and libpq parameters are private files."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PrivateKey,
        Ed25519PublicKey,
    )

    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("issue", "verify", "reconcile"):
        cmd = commands.add_parser(action)
        for name in ("root", "public", "key"):
            cmd.add_argument("--" + name, required=True, type=Path)
        cmd.add_argument("--source", required=True)
        cmd.add_argument("--pin", required=True)
        if action != "verify":
            cmd.add_argument("--db", required=True, type=Path)
        if action == "issue":
            cmd.add_argument("--signing", required=True, type=Path)
    args = parser.parse_args()
    public = Ed25519PublicKey.from_public_bytes(args.public.read_bytes())
    key = args.key.read_bytes()
    info = json.load(sys.stdin)
    if args.action != "verify":
        db = json.loads(args.db.read_bytes())
        recovery.guard(db)
    if args.action == "issue":
        secret = args.signing.read_bytes()
        check(key != secret)
        signer = Ed25519PrivateKey.from_private_bytes(secret)
        print(
            json.dumps(
                {
                    "pin": checkpoint(
                        db, args.root, info, key, signer, public, args.pin, args.source
                    )
                }
            )
        )
    elif args.action == "verify":
        record, _ = evidence(args.root, args.pin, public, args.source, key, info)
        print(
            json.dumps(
                {name: record[name] for name in ("point", "backup", "wal", "at", "lsn")}
            )
        )
    else:
        print(
            json.dumps(
                reconcile(db, args.root, args.pin, public, args.source, key, info)
            )
        )


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 - never print database or credential details on CLI failure
        raise SystemExit(
            "Recovery validation failed. Preserve isolation and investigate."
        ) from None
