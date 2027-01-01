"""Standalone manual-v2 expiry worker. Never started by the HTTP app."""

import json
import os
import signal
from threading import Event

import psycopg


def tick(database):
    """Commit a single bounded pass before reporting aggregate counts."""
    with psycopg.connect(**database) as conn:
        conn.execute("SET LOCAL ROLE fv_expiry")
        conn.execute("SET LOCAL statement_timeout = '10s'")
        conn.execute("SET LOCAL lock_timeout = '1s'")
        closed, overdue, oldest = conn.execute(
            "SELECT * FROM fv.expiry_tick()"
        ).fetchone()
        scrubbed = conn.execute("SELECT fv.scrub_expired_previews()").fetchone()[0]
        removed = conn.execute("SELECT fv.customer_cleanup()").fetchone()[0]
        guests = conn.execute("SELECT fv.purge_guests()").fetchone()[0]
        visits = conn.execute("SELECT fv.expire_try_visits()").fetchone()[0]
        conn.execute("SELECT fv.expiry_healthy(%s::bigint)", (oldest,))
    counts = {"closed": closed, "overdue": overdue, "oldest_seconds": oldest}
    if removed:
        counts["account_rows_purged"] = removed
    if scrubbed:
        counts["previews_scrubbed"] = scrubbed
    if guests:
        counts["guests_purged"] = guests
    if visits:
        counts["visits_purged"] = visits
    return counts


def report(event):
    print(json.dumps(event), flush=True)


def run(database, stop, emit=report):
    """No overlapping ticks. Allow a supervisor to restart an interrupted run."""
    failures = 0
    while not stop.is_set():
        try:
            counts = tick(database)
        except psycopg.Error:
            # A driver error may include host, login, statement or input values.
            failures += 1
            emit({"event": "expiry_failed", "consecutive": failures})
            delay = min(60, 5 * 2 ** min(failures - 1, 4))
        else:
            failures = 0
            emit({"event": "expiry_checked", **counts})
            busy = (
                counts.get("account_rows_purged", 0) >= 500
                or (counts["overdue"] and counts["closed"])
                or counts.get("previews_scrubbed") == 100
            )
            delay = (
                2
                if busy
                or counts.get("guests_purged") == 100
                or counts.get("visits_purged") == 100
                else 30
            )
        stop.wait(delay)


def main():
    service = os.environ.get("FV_EXPIRY_SERVICE")
    if not service:
        raise SystemExit("Set FV_EXPIRY_SERVICE to a dedicated libpq service name.")
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    run({"service": service, "connect_timeout": 5}, stop)


if __name__ == "__main__":
    main()
