"""PostgreSQL 17 crash drill. Generated cluster, archive volume and separate witness. No host ports."""

import json
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fixture_vault import certificates
from test_monitor import DOCKER, HERE

SETUP = r"""
set -eu
umask 077
mkdir -m700 "$PGDATA"
install -m600 /input/client.key /secrets/client.key
install -m600 /input/ca.crt /input/client.crt /secrets/
cp /ops/archive-repo.conf "$PGBACKREST_CONFIG"
sed -i '/^archive-async/i start-fast=y' "$PGBACKREST_CONFIG"
"""
BOOT = r"""
set -eu
pg_ctl -l /lab/log -w -t 40 -o "-k /tmp -h 127.0.0.1 -c archive_mode=$1 -c archive_command='pgbackrest --stanza=fv archive-push %p' -c archive_timeout=60 -c hot_standby=on" start
"""


def run(image, archive):
    for ref in [image, archive]:
        if not re.fullmatch("sha256:[0-9a-f]{64}", ref):
            raise ValueError("Image must be immutable")
    uid = "fvdr" + uuid4().hex
    name = uid + "db"

    def docker(*args, data=None, negative=False):
        p = subprocess.run(
            [*DOCKER, *args], input=data, capture_output=True, timeout=150, check=False
        )
        if negative:
            if not p.returncode or p.returncode >= 125:
                raise AssertionError("Expected application rejection")
            return p.stderr + p.stdout
        if p.returncode:
            print(
                "Failed", args[0], (p.stderr + p.stdout).decode(errors="replace")[-670:]
            )
            raise RuntimeError("Disposable recovery drill failed")
        return p.stdout

    def script(cmd, *args, data=None, negative=False):
        return docker(
            "exec",
            "-i",
            name,
            "sh",
            "-ec",
            cmd,
            "sh",
            *args,
            data=data,
            negative=negative,
        )

    def query(statement):
        return (
            script(
                "psql -XqAt -v ON_ERROR_STOP=1 -h /tmp -U postgres",
                data=statement.encode(),
            )
            .decode()
            .strip()
        )

    def archive_command(*args, negative=False):
        return script('sh /ops/archive.sh "$@"', *args, negative=negative)

    with TemporaryDirectory(dir=HERE.parent / "tmp") as tmp:
        root = Path(tmp)
        receipts = root / "receipts"
        receipts.mkdir()
        (receipts / "journal").write_bytes(secrets.token_bytes(32))
        client_certs = root / "client"
        server_certs = root / "server"
        certificates(client_certs, server_certs)
        secret = server_certs / "pass"
        secret.write_text(secrets.token_hex(32))
        ops = root / "ops"
        ops.mkdir()
        for filename in (
            "archive-repo.conf",
            "archive.sh",
            "pitr.py",
            "custody.py",
            "witness.py",
            "recovery.py",
        ):
            (ops / filename).write_bytes(
                (HERE / filename).read_bytes().replace(b"\r\n", b"\n")
            )
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        signer = Ed25519PrivateKey.generate()
        signing = root / "signer"
        signing.write_bytes(signer.private_bytes_raw())
        public = root / "public"
        public.write_bytes(signer.public_key().public_bytes_raw())
        (receipts / "db").write_text(
            json.dumps(
                {
                    "host": "127.0.0.1",
                    "user": "postgres",
                    "dbname": "postgres",
                    "port": 5432,
                    "connect_timeout": 4,
                }
            )
        )

        import custody

        store = root / "independent"
        store.mkdir()
        (store / "pin").write_text("0" * 64)
        approved = root / "attestation"
        approved.mkdir()
        independent = Ed25519PrivateKey.generate()
        (root / "private").write_bytes(independent.private_bytes_raw())
        (root / "authority").write_bytes(independent.public_key().public_bytes_raw())

        def client(action, source, pin=None, *, grant=None, late=False, reject=False):
            publishing = action == "publish"
            validation = ["--custody", "/independent"] if publishing else ["--pin", pin]
            if grant:
                validation += [
                    "--custody",
                    "/independent",
                    "--incident",
                    "/attestation",
                    "--authority",
                    "/independent.pub",
                    "--incident-pin",
                    grant,
                ]
            entry = ["/ops/pitr.py"]
            if late:
                entry = [
                    "-c",
                    (
                        "import time,runpy,sys;sys.path.insert(0,'/ops');"
                        "clock=time.time;time.time=lambda:clock()+600;"
                        "runpy.run_path('/ops/pitr.py',run_name='__main__')"
                    ),
                ]
            info = archive_command("info")
            result = docker(
                "run",
                "--rm",
                "--pull=never",
                "--network",
                "container:" + name,
                "--no-healthcheck",
                "--read-only",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "-i",
                "-v",
                f"{ops}:/ops:ro",
                "-v",
                f"{receipts}:/receipts" + ("" if publishing else ":ro"),
                "-v",
                f"{store}:/independent" + ("" if publishing else ":ro"),
                "-v",
                f"{approved}:/attestation:ro",
                "-v",
                f"{root / 'authority'}:/independent.pub:ro",
                "-v",
                f"{public}:/public:ro",
                *(["-v", f"{signing}:/signer:ro"] if publishing else []),
                image,
                "python",
                "-B",
                *entry,
                action,
                "--root",
                "/receipts",
                "--public",
                "/public",
                "--key",
                "/receipts/journal",
                "--source",
                source,
                *validation,
                *(["--db", "/receipts/db"] if action != "verify" else []),
                *(["--signing", "/signer"] if publishing else []),
                data=info,
                negative=reject,
            )
            if reject:
                if b"Recovery validation failed" not in result:
                    raise AssertionError("Wrong rejection")
                return None
            return json.loads(result)

        def new():
            docker(
                "run",
                "-d",
                "--pull=never",
                "--name",
                name,
                "--network",
                uid,
                "--read-only",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "--user",
                "999:999",
                "--tmpfs",
                "/tmp:rw,uid=999,gid=999,size=100m",
                "--tmpfs",
                "/lab:rw,uid=999,gid=999,size=580m",
                "--tmpfs",
                "/var/lib/postgresql/data:rw,size=1m",
                "-v",
                f"{client_certs}:/input:ro",
                "--tmpfs",
                "/secrets:rw,uid=999,gid=999,size=1m",
                "-v",
                f"{ops}:/ops:ro",
                "-e",
                "PGDATA=/lab/data",
                "-e",
                "PGBACKREST_CONFIG=/lab/br.conf",
                "--entrypoint",
                "sleep",
                archive,
                "1200",
            )
            script(SETUP)

        remote = uid + "vault"

        def vault(cmd, *args):
            return docker("exec", remote, "sh", "-ec", cmd, "sh", *args)

        docker("volume", "create", uid)
        try:
            docker(
                "run",
                "--rm",
                "--network=none",
                "--pull=never",
                "--user",
                "0",
                "--cap-drop=ALL",
                "--cap-add=CHOWN",
                "-v",
                uid + ":/vault",
                "--entrypoint",
                "chown",
                archive,
                "999:999",
                "/vault",
            )
            docker("network", "create", "--internal", uid)
            docker(
                "run",
                "-d",
                "--pull=never",
                "--name",
                remote,
                "--network",
                uid,
                "--network-alias",
                "fv-vault",
                "--read-only",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "--tmpfs",
                "/tmp:rw,uid=999,gid=999,size=40m",
                "--tmpfs",
                "/var/lib/postgresql/data:rw,size=1m",
                "-v",
                uid + ":/vault",
                "-v",
                f"{server_certs}:/input:ro",
                "--tmpfs",
                "/secrets:rw,uid=999,gid=999,size=1m",
                "-v",
                f"{HERE / 'archive-server.conf'}:/etc/pgbackrest/pgbackrest.conf:ro",
                "--entrypoint",
                "sh",
                archive,
                "-ec",
                'install -m600 /input/server.key /input/ca.crt /input/server.crt /secrets/; export PGBACKREST_REPO1_CIPHER_PASS="$(cat /input/pass)"; exec pgbackrest server',
            )
            new()
            script('initdb --auth=trust --data-checksums -D "$PGDATA"')
            script(BOOT, "on")
            query(
                "\n".join(
                    p.read_text(encoding="utf8")
                    for p in sorted((HERE.parent / "database/migrations").glob("*.sql"))
                )
            )
            archive_command("create")
            archive_command("backup")
            print("Full backup and WAL checks passed", flush=True)
            query("INSERT INTO fv.store(name) VALUES ('committed-before-point');")
            source = query(
                "SELECT system_identifier::text||'/'||current_database() FROM pg_control_system()"
            )
            first = client("publish", source)["pin"]
            visit, owner, op = (str(uuid4()) for _ in range(3))
            query(f"""INSERT INTO fv.customer_identity VALUES ('{owner}','fixture',gen_random_uuid());
                INSERT INTO fv.customer_visit(id,owner_id,branch,presentation,collection,category,pairing_epoch)
                SELECT '{visit}','{owner}',id,'{{}}','generated','fixture',1 FROM fv.store;""")
            pin = client("publish", source)["pin"]
            if first == pin or (store / "pin").read_text() != pin:
                raise AssertionError("External pin did not advance")
            custody.probe(receipts, store, signer.public_key(), source)
            removed = json.loads(
                query(f"""DELETE FROM fv.customer_visit WHERE id='{visit}';
                INSERT INTO fv.customer_deletion VALUES ('{visit}','{owner}','{op}',clock_timestamp());
                SELECT json_agg(json_build_array(id,owner_id,operation,removed_at)) FROM fv.customer_deletion;""")
            )
            d = client("verify", source, pin)
            query(
                "DELETE FROM fv.store WHERE name='committed-before-point'; INSERT INTO fv.store(name) VALUES ('after-point');"
            )
            if query("SELECT name FROM fv.store") != "after-point":
                raise AssertionError("Wrong source state")
            query("SELECT pg_switch_wal()")
            archive_command("create")
            print(
                "Receipt verified, later transaction committed and archived", flush=True
            )
            incident_at = int(time.time())
            window = round(time.time() - d["at"], 2)
            print(
                "Seconds from signed recovery point to simulated loss",
                window,
                flush=True,
            )
            docker("rm", "-fv", name)
            start = time.monotonic()
            report = root / "fenced"
            report.write_text(
                json.dumps(
                    {
                        "source": source,
                        "pin": pin,
                        "incident": incident_at,
                        "through": int(time.time()),
                        "removed": removed,
                        "writers_fenced": True,
                        "complete": True,
                    }
                )
            )
            grant = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    HERE / "attest_incident.py",
                    "--root",
                    receipts,
                    "--custody",
                    store,
                    "--source",
                    source,
                    "--public",
                    public,
                    "--key",
                    receipts / "journal",
                    "--signing",
                    root / "private",
                    "--fenced-report",
                    report,
                    "--out",
                    approved,
                ],
                check=True,
                capture_output=True,
                timeout=15,
                text=True,
            ).stdout.strip()
            new()
            client("verify", source, pin, late=True, reject=True)
            d = client("verify", source, pin, grant=grant, late=True)
            restore = ("restore", d["backup"], d["point"], d["wal"])
            # Interfere with the disposable repository only. Prove the exact segment matters.
            vault(
                'f=$(find /vault/archive -type f -name "$1-*" | head -1); test -n "$f"; echo "$f">/tmp/path; mv "$f" /vault/held',
                d["wal"],
            )
            for failure in ["absent", "damaged"]:
                if failure == "damaged":
                    vault('printf corrupted >"$(cat /tmp/path)"')
                error = archive_command(*restore, negative=True)
                if failure == "absent" and error.strip():
                    raise AssertionError("Unexpected archive-get failure")
                if failure == "damaged" and b"cipher" not in error:
                    raise AssertionError("Unexpected damage response")
                print(
                    "WAL check error categories",
                    re.findall(
                        rb"ERROR: \[[0-9]+\]|checksum|unable to find|invalid block|decrypt|cipher|wrong final|invalid format",
                        error,
                    )[:5],
                )
                script('mv "$PGDATA" "/lab/$1"; mkdir -m700 "$PGDATA"', failure)
                print("Restore rejected", failure, "WAL", flush=True)
            vault('mv /vault/held "$(cat /tmp/path)"')
            drill = time.monotonic()
            archive_command(*restore)
            script(BOOT, "off")
            for _ in range(80):
                if query("SELECT pg_get_wal_replay_pause_state()") == "paused":
                    break
                time.sleep(0.25)
            if query("SELECT name FROM fv.store") != "committed-before-point":
                raise AssertionError("Wrong restore point")
            (approved / "history").rename(approved / "held")
            client("reconcile", source, pin, grant=grant, late=True, reject=True)
            if query("SELECT pg_get_wal_replay_pause_state()") != "paused":
                raise AssertionError("Missing history resumed replay")
            (approved / "held").rename(approved / "history")
            result = client("reconcile", source, pin, grant=grant, late=True)
            if result["replayed"] != 1:
                raise AssertionError("Post-checkpoint deletion not replayed")
            print(
                "Clock +600s, missing history refused, one later deletion applied",
                flush=True,
            )
            if not result["sealed"] or result["lsn"] != d["lsn"]:
                raise AssertionError("Unsafe recovery")
            refusal = script("psql -X -h /tmp -d postgres -c 'select 1'", negative=True)
            if b"not currently accepting connections" not in refusal:
                raise AssertionError("Expected explicit database seal")
            print(
                "PITR exact ledger, 1 expected row, 0 later rows, database sealed",
                "restore_seconds",
                round(time.monotonic() - drill, 2),
                "including_faults_seconds",
                round(time.monotonic() - start, 2),
                flush=True,
            )
        except Exception:
            logs = subprocess.run(
                [*DOCKER, "logs", "--tail", "5", remote],
                capture_output=True,
                timeout=12,
                check=False,
            )
            print((logs.stdout + logs.stderr).decode(errors="replace")[-440:])
            diagnostic = script("tail -n 8 /lab/log || true", negative=False)
            print(diagnostic.decode(errors="replace")[-640:])
            raise
        finally:
            subprocess.run(
                [*DOCKER, "rm", "-fv", name],
                capture_output=True,
                timeout=30,
                check=False,
            )
            subprocess.run(
                [*DOCKER, "rm", "-fv", remote],
                capture_output=True,
                timeout=30,
                check=False,
            )
            docker("volume", "rm", uid)
            docker("network", "rm", uid)


if __name__ == "__main__":
    run(*sys.argv[1:])
