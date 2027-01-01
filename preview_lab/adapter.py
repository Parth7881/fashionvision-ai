"""Local simulation. Each database models one synthetic visit at one store."""

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType
from uuid import uuid4

from fixtures import evaluate, fixture


@dataclass(frozen=True)
class Ticket:
    epoch: int
    rank: int
    serial: str
    garment: str


class Lab:
    # Only two synthetic, pre-ranked garments. No user-provided IDs or files.
    looks = MappingProxyType({1: "teal-v1", 2: "rust-v1"})

    def __init__(self, path, clock):
        self.clock = clock
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS visit (
            id INTEGER PRIMARY KEY CHECK(id=1), epoch INTEGER, expires INTEGER,
            consent INTEGER, shared INTEGER);
        INSERT OR IGNORE INTO visit VALUES(1,0,0,0,0);
        CREATE TABLE IF NOT EXISTS jobs (
            serial TEXT PRIMARY KEY NOT NULL, epoch INTEGER, rank INTEGER,
            garment TEXT, state TEXT, deadline INTEGER, reason TEXT, digest TEXT,
            UNIQUE(epoch,rank));
        """)

    def close(self):
        self.db.close()

    @contextmanager
    def locked(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            now = self.clock()
            visit = self.db.execute("SELECT * FROM visit").fetchone()
            if now >= visit["expires"] and visit["consent"]:
                self._invalidate()
                visit = self.db.execute("SELECT * FROM visit").fetchone()
            self.db.execute(
                """UPDATE jobs SET state='fallback',reason='timeout'
                WHERE state IN ('queued','unknown') AND deadline<=?""",
                (now,),
            )
            yield visit, now
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def _invalidate(self):
        self.db.execute("UPDATE visit SET epoch=epoch+1,consent=0,shared=0")
        self.db.execute(
            "UPDATE jobs SET state='revoked',digest=NULL WHERE state!='revoked'"
        )

    def revoke(self):
        with self.locked():
            self._invalidate()

    def allow(self):
        with self.locked() as (visit, now):
            if not visit["consent"]:
                self.db.execute(
                    "UPDATE visit SET consent=1,epoch=epoch+1,expires=?", (now + 120,)
                )
            return visit["epoch"] + (0 if visit["consent"] else 1)

    def display(self, epoch, enabled):
        with self.locked() as (v, _):
            if v["consent"] and v["epoch"] == epoch:
                self.db.execute("UPDATE visit SET shared=?", (int(enabled is True),))

    def request(self, epoch, rank, action="auto"):
        with self.locked() as (v, now):
            if (
                not v["consent"]
                or epoch != v["epoch"]
                or type(rank) is not int
                or rank not in self.looks
            ):
                return None
            if not (
                (rank == 1 and action == "auto") or (action == "tap" and v["shared"])
            ):
                return None
            row = self.db.execute(
                "SELECT * FROM jobs WHERE epoch=? AND rank=?", (epoch, rank)
            ).fetchone()
            if row:
                return Ticket(epoch, rank, row["serial"], row["garment"])
            # One outstanding job per simulated visit. Replays need no capacity.
            if self.db.execute(
                "SELECT 1 FROM jobs WHERE epoch=? AND state IN ('queued','unknown')",
                (epoch,),
            ).fetchone():
                return None
            serial = uuid4().hex
            self.db.execute(
                """INSERT INTO jobs(serial,epoch,rank,garment,state,deadline)
                VALUES(?,?,?,?,'queued',?)""",
                (serial, epoch, rank, self.looks[rank], min(now + 30, v["expires"])),
            )
            return Ticket(epoch, rank, serial, self.looks[rank])

    def _job(self, ticket, visit):
        if not visit["consent"] or ticket.epoch != visit["epoch"]:
            return None
        return self.db.execute(
            """SELECT * FROM jobs WHERE serial=? AND epoch=? AND rank=? AND garment=?""",
            (ticket.serial, ticket.epoch, ticket.rank, ticket.garment),
        ).fetchone()

    def dispatch(self, ticket):
        # Commit intent before any simulated provider work. Unknown never auto-retries.
        with self.locked() as (v, _):
            row = self._job(ticket, v)
            if not row or row["state"] != "queued":
                return False
            self.db.execute(
                "UPDATE jobs SET state='unknown' WHERE serial=?", (ticket.serial,)
            )
            return True

    def reconcile(self, ticket, fault=None):
        with self.locked() as (v, _):
            row = self._job(ticket, v)
            if not row or row["state"] != "unknown":
                return None
        # This fixture-only simulator reconstructs a known response without I/O.
        candidate = fixture(ticket.garment, fault)
        reason, difference = evaluate(ticket.garment, candidate)
        with self.locked() as (v, _):
            row = self._job(ticket, v)
            if not row or row["state"] != "unknown":
                return None
            status = "ready" if reason == "accepted" else "fallback"
            self.db.execute(
                "UPDATE jobs SET state=?, reason=?, digest=? WHERE serial=?",
                (
                    status,
                    reason,
                    sha256(candidate.tobytes()).hexdigest()
                    if status == "ready"
                    else None,
                    ticket.serial,
                ),
            )
            return status, reason, difference

    def read(self, ticket):
        # Store device only. A browser grant cannot be simulated by the caller.
        with self.locked() as (v, _):
            row = self._job(ticket, v)
            if not row or not v["shared"]:
                return "hidden", None
            if row["state"] == "ready":
                result = fixture(row["garment"])
                if sha256(result.tobytes()).hexdigest() != row["digest"]:
                    return "fallback", None
                return "ready", result
            return row["state"], None
