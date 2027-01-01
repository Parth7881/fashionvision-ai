"""Independent checkpoint custody, read-only freshness probe and sealed incident evidence."""

import argparse
import hashlib
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

import witness
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from witness import check

DOMAIN = b"fv-incident-v1\0"
HISTORY = b"fv-deletions-v1"
LIMIT = 7 * 86400


def current(root, store):
    a, b = (p.resolve(strict=True) for p in (root, store))
    check(a != b and a not in b.parents and b not in a.parents)
    path = store / "pin"
    check(not path.is_symlink() and path.is_file() and path.stat().st_size == 64)
    pin = path.read_text("ascii")
    check(re.fullmatch("[a-f0-9]{64}", pin))
    return pin


def probe(root, store, public, source):
    pin = current(root, store)
    record = witness.read(root, pin, public, source, int(time.time()))
    path = root / record["point"]
    check(not path.is_symlink() and path.is_file() and path.stat().st_size <= 134217756)
    with path.open("rb") as f:
        digest = hashlib.sha256()
        for chunk in iter(lambda: f.read(1048576), b""):
            digest.update(chunk)
        check(digest.hexdigest() == record["journal"])
    now = int(time.time())
    check(
        current(root, store) == pin
        and witness.read(root, pin, public, source, now) == record
    )
    return now - record["at"]


def publish(root, store, public, source, create, verify):
    """One writer per protected mount. A crash between commits requires investigation."""
    previous = current(root, store)
    lock = store / "publishing"
    witness.write(lock, previous.encode())
    try:
        check(current(root, store) == previous)
        if previous == witness.ZERO:
            check(not (root / "head").exists())
        else:
            witness.read(root, previous, public, source, None)
        pin = create(previous)
        check(pin != previous)
        record = witness.read(root, pin, public, source, int(time.time()))
        check(record["previous"] == previous)
        verify(pin)
        scratch = store / uuid4().hex
        witness.write(scratch, pin.encode())
        check(current(root, store) == previous)
        check(witness.read(root, pin, public, source, int(time.time())) == record)
        os.replace(scratch, store / "pin")
        witness.sync(store)
        check(current(root, store) == pin)
        return pin
    finally:
        lock.unlink()
        witness.sync(store)


def rows(items, through):
    check(isinstance(items, list))
    result = {}
    operations = set()
    for row in items:
        check(isinstance(row, list) and len(row) == 4)
        ident, owner, op, stamp = row
        check(all(str(UUID(x)) == x for x in (ident, owner, op)))
        stamp = re.sub(
            r"\.(\d{1,5})(?=[+-])", lambda m: "." + m[1].ljust(6, "0"), stamp
        )
        instant = datetime.fromisoformat(stamp)
        check(
            instant.utcoffset() is not None and 0 <= instant.timestamp() < through + 1
        )
        check(ident not in result and (owner, op) not in operations)
        result[ident] = (owner, op, instant)
        operations.add((owner, op))
    return result


def bounds(at, through, signed, now):
    check(all(type(t) is int for t in (at, through, signed)))
    check(0 < at <= through <= signed <= now and now - at <= LIMIT)


def attest(folder, signer, public, key, source, pin, report):
    """Offline incident authority only. Input from independently reconciled, fenced records."""
    import recovery

    check(
        set(report) == {"incident", "through", "removed", "writers_fenced", "complete"}
    )
    check(report["writers_fenced"] is True and report["complete"] is True)
    check(signer.public_key().public_bytes_raw() != public.public_bytes_raw())
    check(signer.private_bytes_raw() != key)
    signed = int(time.time())
    bounds(report["incident"], report["through"], signed, signed)
    rows(report["removed"], report["through"])
    history = recovery.seal(
        folder / "history", key, HISTORY, json.dumps(report).encode()
    )
    witness.sync(folder)
    body = json.dumps(
        {"source": source, "pin": pin, "signed": signed, "history": history},
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    raw = signer.sign(DOMAIN + body) + body
    witness.write(folder / "incident", raw)
    return hashlib.sha256(raw).hexdigest()


class Incident:
    def __init__(self, store, folder, authority, digest):
        self.store, self.folder = store, folder
        self.authority, self.digest = authority, digest

    def open(self, root, pin, public, source, key):
        import recovery

        check(current(root, self.store) == pin)
        check(self.authority.public_bytes_raw() != public.public_bytes_raw())
        with (self.folder / "incident").open("rb") as f:
            raw = f.read(4097)
        check(64 < len(raw) <= 4096 and hashlib.sha256(raw).hexdigest() == self.digest)
        self.authority.verify(raw[:64], DOMAIN + raw[64:])
        data = json.loads(raw[64:])
        check(set(data) == {"source", "pin", "signed", "history"})
        check(data["source"] == source and data["pin"] == pin)
        report = json.loads(
            recovery.read(self.folder / "history", key, HISTORY, data["history"])
        )
        check(
            set(report)
            == {"incident", "through", "removed", "writers_fenced", "complete"}
        )
        check(report["writers_fenced"] is True and report["complete"] is True)
        bounds(report["incident"], report["through"], data["signed"], int(time.time()))
        record = witness.read(root, pin, public, source, report["incident"])
        check(current(root, self.store) == pin)
        return record, report


def main():
    p = argparse.ArgumentParser()
    for name in ("root", "custody", "public"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--source", required=True)
    args = p.parse_args()
    pub = Ed25519PublicKey.from_public_bytes(args.public.read_bytes())
    age = probe(args.root, args.custody, pub, args.source)
    print(json.dumps({"age_seconds": age, "warning": age >= 240}))
    if age >= 240:
        raise SystemExit(2)


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 - suppress private storage details
        raise SystemExit(
            "Checkpoint unavailable or invalid. Investigate immediately."
        ) from None
