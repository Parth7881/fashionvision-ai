"""Independent single-writer receipt store. The trusted latest pin lives outside the backup."""

import hashlib
import json
import os
import re
import sys
from pathlib import Path
from uuid import uuid4

if (Path(__file__).resolve().parent.parent / "backend/.deps").is_dir():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend/.deps"))
from cryptography.exceptions import InvalidSignature

ZERO = "0" * 64
DOMAIN = b"fv-pitr-witness-v1\0"


def check(ok):
    if not ok:
        raise ValueError("Unverified recovery evidence")


def number(s):
    a, b = s.split("/")
    return (int(a, 16) << 32) + int(b, 16)


def validate(d):
    check(
        set(d)
        == {
            "version",
            "source",
            "point",
            "lsn",
            "wal",
            "backup",
            "base",
            "at",
            "journal",
            "previous",
        }
        and d["version"] == 1
    )
    for name, pattern in {
        "source": r"[0-9]{1,20}/[a-z_][a-z0-9_]{0,62}",
        "point": "fv_[0-9a-f]{32}",
        "lsn": "[0-9A-F]{1,8}/[0-9A-F]{1,8}",
        "wal": "[0-9A-F]{24}",
        "backup": "[0-9]{8}-[0-9]{6}F",
        "journal": "[a-f0-9]{64}",
        "previous": "[a-f0-9]{64}",
    }.items():
        check(isinstance(d[name], str) and re.fullmatch(pattern, d[name]))
    check(
        type(d["base"]) is type(d["at"]) is int
        and 0 <= d["at"] - d["base"] <= 7 * 86400
    )
    check(d["journal"] != ZERO and number(d["lsn"]) > 0)


def sync(root):
    if os.name == "posix":
        fd = os.open(root, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def write(path, body):
    with path.open("xb") as f:
        f.write(body)
        f.flush()
        os.fsync(f.fileno())
    sync(path.parent)


def read(root, pin, public, source, now):
    check(re.fullmatch("[0-9a-f]{64}", pin) and pin != ZERO)
    check((root / "head").read_bytes() == pin.encode())
    with (root / pin).open("rb") as f:
        raw = f.read(4097)
    check(64 < len(raw) <= 4096 and hashlib.sha256(raw).hexdigest() == pin)
    try:
        public.verify(raw[:64], DOMAIN + raw[64:])
    except InvalidSignature as exc:
        raise ValueError("Wrong witness") from exc
    d = json.loads(raw[64:])
    validate(d)
    check(source == d["source"] and (now is None or 0 <= now - d["at"] <= 300))
    return d


def issue(root, d, signer, public, expected, now):
    validate(d)
    check(expected == d["previous"] and 0 <= now - d["at"] <= 300)
    lock = root / "issuing"
    lock.touch(exist_ok=False)
    try:
        if expected == ZERO:
            check(not (root / "head").exists())
        else:
            prior = read(root, expected, public, d["source"], None)
            check(
                d["at"] >= prior["at"]
                and d["base"] >= prior["base"]
                and d["wal"][:8] == prior["wal"][:8]
                and number(d["lsn"]) > number(prior["lsn"])
                and d["point"] != prior["point"]
            )
        body = json.dumps(d, sort_keys=True, separators=(",", ":")).encode()
        sig = signer.sign(DOMAIN + body)
        public.verify(sig, DOMAIN + body)
        raw = sig + body
        pin = hashlib.sha256(raw).hexdigest()
        write(root / pin, raw)
        scratch = root / uuid4().hex
        write(scratch, pin.encode())
        os.replace(scratch, root / "head")
        sync(root)
        return pin
    finally:
        lock.unlink()
