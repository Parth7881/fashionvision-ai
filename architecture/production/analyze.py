"""Offline, read-only source inventory and capacity model. Run with --write to refresh."""
import argparse
import csv
import json
import math
import re
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def slots(stores, visits, fraction, renders, seconds, utilization):
    if min(stores, visits, renders, seconds) <= 0 or not 0 <= fraction <= 1 or not 0 < utilization < 1:
        raise ValueError("Invalid planning assumption")
    rate = stores * visits * fraction * renders / 60
    return rate, math.ceil(rate * seconds / utilization)


def report():
    index = json.loads((ROOT / "PROJECT_MEMORY/repositories.json").read_text(encoding="utf-8"))
    with (HERE / "readmes.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not all(int(r["characters"]) > 0 and re.fullmatch("[0-9a-f]{40}", r["blob_sha"]) for r in rows):
        raise ValueError("Missing README evidence")
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE inventory(repo TEXT PRIMARY KEY, area TEXT, policy TEXT, original TEXT);
        CREATE TABLE scan(repo TEXT PRIMARY KEY, blob TEXT);
    """)
    db.executemany("INSERT INTO inventory VALUES (?,?,?,?)", [
        (r["repo"], r["section"], r["status"], r["readme_blob_sha"]) for r in index["rows"]
    ])
    db.executemany("INSERT INTO scan VALUES (?,?)", [(r["repo"], r["blob_sha"]) for r in rows])
    db.execute("PRAGMA query_only=ON")
    joined = " FROM inventory JOIN scan USING(repo) "
    total, changed = db.execute("SELECT count(*), sum(blob<>original)" + joined).fetchone()
    if total != len(rows) or total != len(index["rows"]):
        raise ValueError("Review the new or missing repositories")
    spec = json.loads((ROOT / "backend/openapi.json").read_text(encoding="utf-8"))
    methods = {m.upper() + " " + p for p, v in spec["paths"].items()
               for m in v if m in ("get", "post", "put", "patch", "delete")}
    out = ["# Architecture evidence · Baseline A", "[Master](README.md) · [Sources](SOURCES.md)",
           f"Local API operations {len(methods)}. Public README scans {total}. Same blob {total-changed}. Changed {changed}.",
           "A changed blob triggers review, never an automatic upgrade.",
           "## Capacity sensitivity", "Fixed illustrative inputs per store 1 fitting/min, 50% opt in, 12 s per job, 70% utilization. No retries. These are scenario assumptions, not observations.",
           "| Stores | Jobs per opted-in visit | Jobs/min | Slots | Billable attempts per hour |",
           "|---|---|---|---|---|"]
    for shops in [1, 10, 50]:
        for count in [1, 10]:
            rate, n = slots(shops, 1, .5, count, 12, .7)
            out.append(f"| {shops} | {count} | {rate*60:g} | {n} | {rate*3600:.0f} |")
    out += ["", "At ten stores, speculative generation of ten looks multiplies attempted calls tenfold. Start with one. Multiply hourly attempts by the verified unit price plus any retries and storage. Simulate bursts before reserving capacity.",
            "## Source coverage", "| Area | Scanned | Different blob |", "|---|---:|---:|"]
    for area, count, drift in db.execute("SELECT area,count(*),sum(blob<>original)" + joined + "GROUP BY area ORDER BY area"):
        out.append(f"| {area} | {count} | {drift} |")
    out += ["", "## Register detail", "| Repository | Existing use policy | README |", "|---|---|---|"]
    for repo, policy, diff in db.execute("SELECT repo,policy,blob<>original" + joined + "ORDER BY lower(repo)"):
        out.append(f"| {repo} | {policy} | {'Review change' if diff else 'Matched'} |")
    db.close()
    out += ["", "## Frozen local surface", "Changes require reviewing client compatibility before refreshing this snapshot.", "```", *sorted(methods), "```"]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    target = HERE / "EVIDENCE.md"
    expected = report()
    if args.write:
        target.write_text(expected, encoding="utf-8")
    if target.read_text(encoding="utf-8") != expected:
        raise SystemExit("Architecture evidence drift")
    print(expected.splitlines()[2])
