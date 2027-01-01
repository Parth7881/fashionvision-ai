"""Offline managed release authorization. This module holds no signing keys."""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import catalogue as cat
import native
import quality
import release_inventory as ri
from native import checked, trusted

sys.path.insert(0, str(cat.ROOT / "backend/.deps"))
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

PUBLIC = {"builderKey", "reviewerKey"}
PINS = {"plan", "native", "inventory", "previous", "compatibility", "context", "image"}
FIELDS = (
    PUBLIC
    | PINS
    | {
        "builder",
        "reviewer",
        "revision",
        "environment",
        "operation",
        "notBefore",
        "expires",
    }
)
INITIAL = {"generation": 0}
DOC = "provenance.json"
REVIEW = "approval.json"


def fingerprint(data):
    return cat.digest(cat.encode(data))


def hex64(x):
    return isinstance(x, str) and re.fullmatch("[a-f0-9]{64}", x) and x != "0" * 64


def validate(p, now):
    checked(
        set(p) == FIELDS and all(hex64(p[k]) for k in PINS | PUBLIC),
        "Invalid policy fields",
    )
    for field in ["builder", "reviewer", "environment"]:
        checked(
            isinstance(p[field], str)
            and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}", p[field]),
            "Invalid identity",
        )
    checked(
        p["builderKey"] != p["reviewerKey"] and p["builder"] != p["reviewer"],
        "Independent reviewer required",
    )
    checked(
        isinstance(p["revision"], str)
        and re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", p["revision"])
        and int(p["revision"], 16) > 0,
        "Expected immutable revision",
    )
    checked(p["operation"] in ("pair", "backend", "rollback"), "Unknown action")
    start, end = p["notBefore"], p["expires"]
    checked(
        type(start) is type(end) is int and 0 <= start <= now < end <= start + 86400,
        "Approval outside allowed window",
    )


def transition(policy, current, plan):
    checked(fingerprint(current) == policy["previous"], "Stale controller state")
    generation = current.get("generation")
    checked(type(generation) is int and generation >= 0, "Invalid generation")
    action = policy["operation"]
    if generation == 0:
        checked(
            current == INITIAL and action == "pair", "First approval must be a pair"
        )
    else:
        checked(
            set(current)
            == {
                "generation",
                "environment",
                "native",
                "plan",
                "image",
                "priorImage",
                "compatibility",
                "android",
                "windows",
                "policy",
            }
            and current["environment"] == policy["environment"],
            "Wrong environment or state",
        )
        checked(
            all(
                hex64(current[k])
                for k in ["plan", "native", "image", "compatibility", "policy"]
            )
            and type(current["android"]) is int
            and current["android"] > 0
            and (current["priorImage"] is None or hex64(current["priorImage"])),
            "Invalid history",
        )
        if action == "pair":
            checked(
                plan["previousAndroid"] >= current["android"]
                and native.version(plan["previousWindows"])
                >= native.version(current["windows"])
                and policy["native"] != current["native"],
                "Native version floor regressed",
            )
        else:
            checked(
                policy["compatibility"] == current["compatibility"]
                and policy["native"] == current["native"]
                and policy["plan"] == current["plan"]
                and plan["androidCode"] == current["android"]
                and plan["windowsVersion"] == current["windows"],
                "Incompatible backend transition",
            )
            checked(policy["image"] != current["image"], "Repeated backend")
            if action == "rollback":
                checked(
                    policy["image"] == current["priorImage"], "Unknown recovery image"
                )
            else:
                checked(
                    policy["image"] != current["priorImage"],
                    "Recovery requires explicit rollback",
                )
    return {
        "generation": generation + 1,
        "environment": policy["environment"],
        "native": policy["native"],
        "image": policy["image"],
        "plan": policy["plan"],
        "android": plan["androidCode"],
        "windows": plan["windowsVersion"],
        "compatibility": policy["compatibility"],
        "priorImage": None if action == "pair" else current["image"],
        "policy": fingerprint(policy),
    }


def gate_inputs():
    files = [
        "release/approval.py",
        "release/pipeline.py",
        "release/custody.py",
        "release/attest_incident.py",
        "release/fv-checkpoint.timer",
        "release/fv-checkpoint.service",
        "release/fv-receipt-watch.timer",
        "release/fv-receipt-watch.service",
        "release/INCIDENT.md",
        "release/pitr.py",
        "release/witness.py",
        "release/recovery.py",
        "release/archive.sh",
        "release/fv-full-backup.timer",
        "release/fv-full-backup.service",
        "release/archive-repo.conf",
        "release/archive-server.conf",
        "release/Dockerfile.archive",
        "release/CONTINUITY.md",
        "release/traffic.py",
        "release/services.py",
        "release/gateway.py",
        "release/gateway.conf.in",
        "release/mobile.ps1",
        "release/compose.routes.yaml",
        "release/compose.alerts.yaml",
        "release/compose.production.yaml",
        "release/notification_profile.py",
        "release/prometheus.yml",
        "release/alertmanager.yml",
        "release/alerts.yml",
        "release/native.py",
        "release/compose.store.yaml",
        "release/compose.preview.yaml",
        "release/compose.station.yaml",
        "mobile/lib/store_release.dart",
        "mobile/tool/check_android.py",
        "mobile/tool/release_try_on.py",
        "mobile/android/app/build.gradle.kts",
        "architecture/production/readmes.csv",
        "architecture/production/EVIDENCE.md",
        "PROJECT_MEMORY/repositories.json",
        "architecture/production/analyze.py",
    ]
    for directory, pattern in [
        ("release", "test_*.py"),
        ("architecture", "test_*.py"),
        ("staff/test", "*.test.mjs"),
    ]:
        files.extend(
            path.relative_to(cat.ROOT).as_posix()
            for path in (cat.ROOT / directory).glob(pattern)
        )
    return fingerprint(
        {
            "regressions": quality.inputs(),
            "files": {name: cat.sha(cat.ROOT / name) for name in files},
        }
    )


def collect():
    """Never import evidence from a local rehearsal, recheck or prior policy."""
    import pipeline

    checked(__debug__, "Assertions must be enabled")
    pipeline.baseline()
    pipeline.contracts()
    return quality.run()


def proof(p, start, end, inputs, results):
    return {
        "profile": "managed-required-v1",
        "policy": fingerprint(p),
        "started": start,
        "finished": end,
        "inputs": inputs,
        "baseline": "passed",
        "contracts": "passed",
        "suites": results,
    }


def require_proof(p, report, now):
    checked(isinstance(report, dict), "Missing quality record")
    start, end = report.get("started"), report.get("finished")
    checked(
        type(start) is type(end) is int
        and p["notBefore"] <= start <= end <= now < p["expires"],
        "Stale or invalid quality window",
    )
    required = proof(p, start, end, gate_inputs(), quality.expected())
    checked(
        cat.encode(report) == cat.encode(required), "Incomplete or stale test evidence"
    )


def documents(p, target, report):
    # A narrow in-toto Statement profile with raw detached Ed25519 signatures.
    statement = {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [
            {"name": k, "digest": {"sha256": p[k]}}
            for k in ("image", "native", "inventory", "context")
        ],
        "predicateType": "urn:fashionvision:managed-build:v2",
        "predicate": {
            k: p[k]
            for k in ("builder", "revision", "plan", "compatibility", "environment")
        },
    }
    statement["predicate"]["quality"] = report
    review = {
        "type": "urn:fashionvision:release-approval:v1",
        "statement": fingerprint(statement),
        "decision": "approve",
        "policy": fingerprint(p),
        "target": target,
    }
    return {DOC: cat.encode(statement), REVIEW: cat.encode(review)}


def authenticate(folder, p, expected):
    cat.regular(folder)
    checked(
        {x.name for x in folder.iterdir()}
        == {DOC, REVIEW, DOC + ".sig", REVIEW + ".sig"},
        "Incomplete or unexpected evidence",
    )
    for name, role in [(DOC, "builderKey"), (REVIEW, "reviewerKey")]:
        doc = folder / name
        sig = folder / (name + ".sig")
        for file, length in [(doc, len(expected[name])), (sig, 64)]:
            cat.regular(file)
            checked(
                file.is_file() and file.stat().st_size == length,
                "Invalid evidence size",
            )
        checked(doc.read_bytes() == expected[name], "Unexpected statement")
        try:
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(p[role])).verify(
                sig.read_bytes(), expected[name]
            )
        except InvalidSignature:
            raise ValueError("Signature verification failed") from None


def verify_documents(folder, p, target, now):
    cat.regular(folder)
    path = folder / DOC
    checked(path.is_file(), "Missing provenance")
    cat.regular(path)
    checked(path.stat().st_size <= 65536, "Oversized provenance")
    try:
        statement = json.loads(path.read_bytes(), object_pairs_hook=native.unique)
        report = statement["predicate"]["quality"]
    except (TypeError, KeyError, RecursionError, UnicodeError) as exc:
        raise ValueError("Missing or malformed test evidence") from exc
    require_proof(p, report, now)
    expected = documents(p, target, report)
    authenticate(folder, p, expected)
    return expected


def record(state, p, target):
    # Controller directory must be private to the verifier on one local filesystem.
    cat.regular(state.parent)
    lock = state.with_name(state.name + ".lock")
    lock.touch(exist_ok=False)
    try:
        prior = trusted(state, p["previous"])
        checked(target["generation"] == prior["generation"] + 1, "Stale generation")
        scratch = state.with_name(uuid4().hex)
        with scratch.open("xb") as f:
            f.write(cat.encode(target))
            f.flush()
            os.fsync(f.fileno())
        validate(p, int(time.time()))
        os.replace(scratch, state)
    finally:
        lock.unlink()


def inspect(args, p, plan):
    checked(
        p["compatibility"] == fingerprint(cat.compatibility()),
        "Incompatible contracts or locks",
    )
    folder = args.linux.resolve(strict=True)
    native.files(folder, ["image.tar", "input.tar", "image.id"])
    # Recreate the allowlisted context instead of trusting arbitrary uploaded sources.
    with TemporaryDirectory(dir=cat.ROOT / "tmp") as tmp:
        fresh = Path(tmp) / "input.tar"
        subprocess.run(
            [
                sys.executable,
                "-B",
                "backend/package_try_on.py",
                "tmp/p7-wheelhouse",
                fresh,
                "--reader-wheels",
                "tmp/reader-wheels",
            ],
            cwd=cat.ROOT,
            check=True,
            timeout=240,
        )
        checked(
            cat.sha(fresh) == p["context"] == cat.sha(folder / "input.tar"),
            "Source context mismatch",
        )
    receipt = trusted(args.native / cat.KEY, p["native"])
    checked(
        receipt.get("profile") == native.PROFILE and receipt.get("plan") == p["plan"],
        "Wrong native profile",
    )
    details = ri.inventory(
        folder,
        args.native / native.APK,
        args.native / native.APP,
        args.native / native.installer(plan),
    )
    checked(
        fingerprint(details) == p["inventory"]
        and details["linux"]["platform"]["image"] == "sha256:" + p["image"]
        and details["artifacts"]["context"] == p["context"],
        "Unapproved inventory",
    )
    for key, name in [
        ("android", native.APK),
        ("windows", native.APP),
        ("installer", native.installer(plan)),
    ]:
        checked(
            details["artifacts"][key] == receipt["files"][name],
            "Inventory subject mismatch",
        )
    native.main([str(args.plan), p["plan"], "verify", str(args.native), p["native"]])
    checked(
        p["compatibility"] == fingerprint(cat.compatibility())
        and native.files(folder, ["image.tar", "input.tar", "image.id"])
        == {
            name: details["artifacts"][key]
            for name, key in [
                ("image.tar", "archive"),
                ("image.id", "id"),
                ("input.tar", "context"),
            ]
        },
        "Release drift during review",
    )


def run(args):
    p = trusted(args.policy, args.pin)
    checked(fingerprint(p) == args.pin, "Use canonical policy encoding")
    now = int(time.time())
    validate(p, now)
    plan = native.validate(trusted(args.plan, p["plan"]))
    current = trusted(args.state, p["previous"])
    target = transition(p, current, plan)
    if args.action == "prepare":
        checked(not args.evidence.exists(), "Use a new evidence directory")
        inputs = gate_inputs()
        results = collect()
        report = proof(p, now, int(time.time()), inputs, results)
        expected = documents(p, target, report)
    else:
        expected = verify_documents(args.evidence, p, target, now)
    inspect(args, p, plan)
    now = int(time.time())
    validate(p, now)
    checked(cat.sha(args.state) == p["previous"], "State changed during review")
    if args.action == "prepare":
        require_proof(p, report, now)
        args.evidence.mkdir(exist_ok=False)
        for name, body in expected.items():
            with (args.evidence / name).open("xb") as f:
                f.write(body)
        print("Unsigned proposals only. Independent evidence required.")
        return
    checked(
        expected == verify_documents(args.evidence, p, target, now),
        "Changed test evidence during verification",
    )
    if args.action == "record":
        record(args.state, p, target)
        print(
            "Approval recorded",
            target["generation"],
            fingerprint(target),
            "No deployment.",
        )
    else:
        print("Read-only check passed. No approval consumed or deployment.")
    return expected


def main(argv):
    cli = argparse.ArgumentParser()
    sub = cli.add_subparsers(dest="action", required=True)
    scan = sub.add_parser("inventory")
    for key in ("linux", "apk", "app", "setup", "output"):
        scan.add_argument("--" + key, type=Path, required=True)
    for action in ["prepare", "verify", "record"]:
        parser = sub.add_parser(action)
        for name in ("linux", "native", "plan", "policy", "state", "evidence"):
            parser.add_argument("--" + name, type=Path, required=True)
        parser.add_argument("--pin", required=True)
    args = cli.parse_args(argv)
    if args.action == "inventory":
        result = ri.inventory(args.linux, args.apk, args.app, args.setup)
        with args.output.open("xb") as f:
            f.write(cat.encode(result))
        print(
            "Inventory only",
            fingerprint(result),
            "compatibility",
            fingerprint(cat.compatibility()),
        )
    else:
        run(args)
