"""Run only on the independent incident authority. Never install the signing key on a restore host."""

import argparse
import json
from pathlib import Path

import custody
import witness
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


def unique(pairs):
    result = dict(pairs)
    witness.check(len(pairs) == len(result))
    return result


def main():
    parser = argparse.ArgumentParser()
    for name in ("root", "custody", "public", "key", "signing", "fenced-report", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source", required=True)
    args = parser.parse_args()
    pub = Ed25519PublicKey.from_public_bytes(args.public.read_bytes())
    signer = Ed25519PrivateKey.from_private_bytes(args.signing.read_bytes())
    pin = custody.current(args.root, args.custody)
    with args.fenced_report.open("rb") as f:
        data = f.read(134217729)
    witness.check(len(data) <= 134217728 and not any(args.out.iterdir()))
    report = json.loads(data, object_pairs_hook=unique)
    witness.check(report.pop("source") == args.source and report.pop("pin") == pin)
    witness.read(args.root, pin, pub, args.source, report["incident"])
    digest = custody.attest(
        args.out, signer, pub, args.key.read_bytes(), args.source, pin, report
    )
    witness.check(custody.current(args.root, args.custody) == pin)
    print(digest)


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 - do not disclose keys or deletion details
        raise SystemExit(
            "Incident attestation refused. Keep recovery isolated."
        ) from None
