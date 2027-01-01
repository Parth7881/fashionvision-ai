"""Separate, restart-safe database clocks for preview and stock supervision."""

import argparse
import signal
import time
from threading import Event

import psycopg

JOBS = {
    "preview": (
        "SET LOCAL ROLE fv_preview_watch",
        "SET LOCAL statement_timeout='15s'",
        "SELECT fv.run_preview_watch()",
    ),
    "stock": (
        "SET LOCAL ROLE fv_stock_watch",
        "SET LOCAL statement_timeout='5min'",
        "SELECT fv.run_stock_watch()",
    ),
}


def tick(job, database):
    role, deadline, query = JOBS[job]
    with psycopg.connect(**database) as conn:
        conn.execute(role)
        conn.execute(deadline)
        conn.execute("SET LOCAL lock_timeout='3s'")
        conn.execute("SET LOCAL idle_in_transaction_session_timeout='15s'")
        completed = conn.execute(query).fetchone()[0]
    return completed


def run(job, database, stop, emit=print):
    delay = 0
    while not stop.is_set():
        start = time.monotonic()
        try:
            tick(job, database)
        except (psycopg.Error, OSError):
            # Neither database diagnostics nor connection strings belong in logs.
            if not delay:
                emit(f"{job} check failed, retrying", flush=True)
            delay = min(30, delay * 2 or 2)
            stop.wait(delay)
        else:
            if delay:
                emit(f"{job} connection restored", flush=True)
            delay = 0
            stop.wait(max(1, 30 - (time.monotonic() - start)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("job", choices=JOBS)
    job = parser.parse_args().job
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    database = {
        "service": job + "_watch",
        "connect_timeout": 4,
        "keepalives": 1,
        "keepalives_idle": 20,
        "keepalives_interval": 5,
        "keepalives_count": 3,
        "tcp_user_timeout": 30000,
    }
    run(job, database, stop)


if __name__ == "__main__":
    main()
