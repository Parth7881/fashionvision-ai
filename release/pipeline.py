"""Default offline rehearsal. Explicit native lane for managed artifacts. No deployment."""

import argparse
import re
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import catalogue as cat
import linux
import quality

ROOT = cat.ROOT
PY = sys.executable
CV = ROOT / "measurement/.venv/Scripts/python.exe"
STAFF = ROOT / "staff"


def check(*args, cwd=ROOT):
    subprocess.run(args, cwd=cwd, timeout=2700, check=True)


def contracts():
    for variant in [
        "",
        "outfits",
        "preview",
        "try-on",
        "staff-outfits",
        "staff-setup",
        "desk",
        "guest",
        "customer",
    ]:
        check(
            PY,
            "-B",
            "backend/export_contract.py",
            "--check",
            *(["--" + variant] if variant else []),
        )
    with TemporaryDirectory(dir=ROOT / "tmp") as tmp:
        for variant, dest in [
            ("", "src/contract.d.ts"),
            ("-desk", "src/desk-api.d.ts"),
            ("-customer", "guest/api.d.ts"),
        ]:
            target = Path(tmp) / "api.d.ts"
            check(
                "node",
                "node_modules/openapi-typescript/bin/cli.js",
                f"../backend/openapi{variant}.json",
                "-o",
                target,
                cwd=STAFF,
            )
            if target.read_text(encoding="utf8") != (STAFF / dest).read_text(
                encoding="utf8"
            ):
                raise ValueError("Stale client contract " + dest)
    check("node", "node_modules/typescript/bin/tsc", "--noEmit", cwd=STAFF)
    check(
        "node", "node_modules/typescript/bin/tsc", "-p", "guest", "--noEmit", cwd=STAFF
    )
    check("node", "--test", "test/*.test.mjs", cwd=STAFF)
    check("node", "guest/build.mjs", "--check", cwd=STAFF)


def baseline():
    check(
        ROOT / "backend/.deps/bin/ruff.exe",
        "check",
        "--no-cache",
        "backend/fashion_api",
        "backend/test_api.py",
        "backend/test_scheduled.py",
        "backend/export_contract.py",
        "backend/package_try_on.py",
        "release",
    )
    check(PY, "-B", "architecture/check_contract.py")
    check(PY, "-B", "-m", "unittest", "discover", "-s", "architecture")
    check(PY, "-B", "backend/test_release_package.py")
    check(PY, "-B", "release/test_release.py")
    check(PY, "-B", "release/test_native.py")
    check(PY, "-B", "release/test_approval.py")
    check(PY, "-B", "release/test_quality.py")
    check(PY, "-B", "release/test_switch.py")
    check(PY, "-B", "release/test_services.py")
    check(PY, "-B", "release/test_notification_profile.py")
    check(PY, "-B", "release/test_custody.py")


def integrations():
    for suite in (
        "database/test_database",
        "backend/test_api",
        "backend/test_branch_desk",
    ):
        check(PY, "-B", suite + ".py")
    for suite in (
        "test_guest",
        "test_customer",
        "test_guest_browser",
        "test_scheduled",
    ):
        check(CV, "-B", "backend/" + suite + ".py")
    check("powershell.exe", "-NoProfile", "-File", "release/mobile.ps1")


def exercise(folder, identity):
    with TemporaryDirectory(dir=ROOT / "tmp") as tmp:
        repeat = Path(tmp) / "context.tar"
        check(
            PY,
            "-B",
            "backend/package_try_on.py",
            "tmp/p7-wheelhouse",
            repeat,
            "--reader-wheels",
            "tmp/reader-wheels",
        )
        if cat.sha(repeat) != cat.sha(folder / "linux/input.tar"):
            raise ValueError("API inputs changed since build")
    check(PY, "-B", "backend/test_linux_release.py", identity, "--staff-setup")
    check(
        PY,
        "-B",
        "tool/check_android.py",
        "--release-bundle",
        folder / "android/app-release.aab",
        cwd=ROOT / "mobile",
    )


def archive_image():
    """Read only a public Dockerfile. Never send a host directory or a project archive."""
    target = ROOT / "tmp" / "archive-image.id"
    target.parent.mkdir(exist_ok=True)
    subprocess.run(
        [
            "docker",
            "--context",
            "desktop-linux",
            "build",
            "--pull=false",
            "--iidfile",
            target,
            "-",
        ],
        input=(ROOT / "release" / "Dockerfile.archive").read_bytes(),
        check=True,
        timeout=600,
    )


def archive_id():
    target = ROOT / "tmp" / "archive-image.id"
    if not target.is_file():
        raise ValueError(
            "Prepare the isolated recovery image with release/pipeline.py archive-image"
        )
    ref = target.read_text(encoding="ascii").strip()
    if not re.fullmatch("sha256:[0-9a-f]{64}", ref):
        raise ValueError("Expected immutable archive image")
    return ref


def assemble(run=None):
    if not __debug__:
        raise ValueError("Assertions must be enabled")
    archive = archive_id()
    fresh = run is None
    run = run or uuid4().hex
    if not re.fullmatch("[0-9a-f]{32}", run):
        raise ValueError("Invalid local build")
    folder = ROOT / "tmp" / ("release-" + run)
    print("Local build", run, flush=True)
    timings = {}

    def step(name, fn, *args, **kwargs):
        print("Checking", name, flush=True)
        start = time.monotonic()
        result = fn(*args, **kwargs)
        timings[name] = round(time.monotonic() - start, 2)
        return result

    if fresh:
        folder.mkdir()
    cat.regular(folder)
    policy = cat.compatibility()
    step("baseline", baseline)
    step("contracts", contracts)
    step("monitor", check, PY, "-B", "release/test_monitor.py")
    step("monitor-production", check, PY, "-B", "release/test_monitor.py", "production")
    step("recovery", check, CV, "-B", "release/test_recovery.py")
    step("witness", check, PY, "-B", "release/test_witness.py")
    if fresh:
        regression = step("required-cases", quality.run)
        step("integrations", integrations)
        for platform in ("android", "windows"):
            step(
                platform,
                check,
                "powershell.exe",
                "-NoProfile",
                "-File",
                "release/clients.ps1",
                platform,
                run,
            )
        step("linux", linux.build, run)
    details = step("inventory", cat.inspect_build, folder)
    if fresh:
        details["requiredCases"] = regression
    if not fresh:
        step("recheck", exercise, folder, details["oci"])
    step("gateway", check, CV, "-B", "release/test_gateway.py")
    step("staging", check, CV, "-B", "release/test_stage.py", details["oci"])
    step(
        "physical-restore",
        check,
        PY,
        "-B",
        "release/test_pitr.py",
        details["oci"],
        archive,
    )
    step(
        "station-mount",
        check,
        CV,
        "-B",
        "release/test_station_mount.py",
        details["oci"],
    )
    step("traffic", check, PY, "-B", "release/test_traffic.py", details["oci"])
    step(
        "routed-stage",
        check,
        CV,
        "-B",
        "release/test_stage.py",
        details["oci"],
        "--routed",
    )
    step(
        "production-alert-drill",
        check,
        CV,
        "-B",
        "release/test_stage.py",
        details["oci"],
        "--routed",
        "--production-alerts",
    )
    details["recovery_image"] = archive
    if cat.compatibility() != policy:
        raise ValueError("Inputs changed during build")
    details.update(
        seconds=timings, mode="full" if fresh else "recheck-existing", deployable=False
    )
    # Explicit allowlist. No project directory, data, environment or credentials copied.
    ops = folder / "ops"
    ops.mkdir()
    for name in (
        "compose.yaml",
        "prometheus.yml",
        "alertmanager.yml",
        "compose.alerts.yaml",
        "DELIVERY.md",
        "alerts.yml",
        "recovery.py",
        "witness.py",
        "pitr.py",
        "custody.py",
        "attest_incident.py",
        "fv-checkpoint.timer",
        "fv-checkpoint.service",
        "fv-receipt-watch.timer",
        "fv-receipt-watch.service",
        "INCIDENT.md",
        "archive.sh",
        "archive-repo.conf",
        "archive-server.conf",
        "Dockerfile.archive",
        "fv-full-backup.timer",
        "fv-full-backup.service",
        "compose.routes.yaml",
        "compose.production.yaml",
        "notification_profile.py",
        "traffic.py",
        "services.py",
        "compose.store.yaml",
        "compose.preview.yaml",
        "compose.station.yaml",
        "SERVICES.md",
        "CONTINUITY.md",
        "gateway.py",
        "gateway.conf.in",
        "compose.gateway.yaml",
        "GATEWAY.md",
    ):
        (ops / name).write_bytes((ROOT / "release" / name).read_bytes())
    migrations = folder / "migrations"
    migrations.mkdir()
    for p in (ROOT / "database/migrations").glob("*.sql"):
        (migrations / p.name).write_bytes(p.read_bytes())
    (folder / "components.cdx.json").write_bytes(cat.encode(cat.inventory()))
    approved = cat.seal(folder, policy, details)
    cat.verify(folder, approved, policy)
    print("LOCAL ONLY", approved, flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["archive-image"]:
        archive_image()
        raise SystemExit(0)
    if sys.argv[1:2] == ["approval"]:
        import approval

        approval.main(sys.argv[2:])
        raise SystemExit(0)
    if sys.argv[1:2] == ["native"]:
        import native

        native.main(sys.argv[2:])
        raise SystemExit(0)
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--recheck",
        help="Recheck prebuilt local components without repeating native builds or full integration suites",
    )
    parser.add_argument("--verify", nargs=2, metavar=("DIRECTORY", "APPROVED_SHA256"))
    opts = parser.parse_args()
    if opts.verify:
        cat.verify(Path(opts.verify[0]), opts.verify[1], cat.compatibility())
        print("Verified local candidate only")
    else:
        assemble(opts.recheck)
