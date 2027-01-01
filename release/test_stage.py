"""Boot the staging topology with a disposable DB, isolated networks and no published ports."""

import json
import os
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import gateway
import notification_profile as notifications
import test_delivery as delivery
import traffic
from test_monitor import DOCKER, HERE

sys.path.insert(0, str(HERE.parent / "backend"))
sys.path.insert(0, str(HERE.parent / "backend/.deps"))
from fixture_tls import local_certificate
from test_linux_release import POSTGRES

HTTPS = """import httpx,ssl,sys,time
ctx=ssl.create_default_context(cadata=sys.stdin.read())
with httpx.Client(base_url="https://gateway:8443",verify=ctx,trust_env=False,timeout=4) as c:
 for _ in range(20):
  try:
   if c.get('/claim').status_code==200: break
  except httpx.TransportError: pass
  time.sleep(1)
 else: raise SystemExit(1)
 for page in ('/claim','/guest.js','/guest.css'):
  r=c.get(page)
  assert r.status_code==200 and r.headers['cache-control']=='no-store'
  assert 'strict-transport-security' in r.headers
  assert "frame-ancestors 'none'" in r.headers['content-security-policy']
  assert r.headers['referrer-policy']=='no-referrer'
 for page in ('/account','/v3/capabilities','/internal/metrics','/health/ready'):
  assert c.get(page).status_code==404
 assert c.get('/v3/guest/status',headers={'X-FV-Guest':'1'}).status_code==401
 print('Trusted HTTPS to real API, guest-only assets and private route checks passed')
"""

QUERY = """import json,time,urllib.request,urllib.parse,sys
expected=dict(fv_expiry_stale='0',fv_stock_watch_stale='0',fv_preview_watch_stale='0',
              fv_stock_audit_overdue='0',fv_preview_unhealthy='0',fv_preview_wrong_build='0',
              fv_stock_checked='1',fv_stock_held='0')
if 'catchup' in sys.argv:
 expected.update(fv_stock_held='1')
for _ in range(90):
 try:
  query=urllib.parse.urlencode(dict(query='{job="fv",__name__=~"fv_.*"}'))
  data=json.load(urllib.request.urlopen("http://monitor:9090/api/v1/query?"+query,timeout=2))
  observed={r['metric']['__name__']:r['value'][1] for r in data['data']['result']}
  if expected.items() <= observed.items():
   if 'catchup' in sys.argv:
    alarm=urllib.parse.urlencode(dict(query='ALERTS{alertname="StockQuarantined",alertstate="firing",job="fv"}'))
    fired=json.load(urllib.request.urlopen("http://monitor:9090/api/v1/query?"+alarm,timeout=2))
    if not fired['data']['result']:
     time.sleep(1)
     continue
    print('Quarantine page firing in isolated Prometheus')
   print('API, assigned expiry, preview and stock checks verified through Prometheus',sys.argv[1:])
   break
 except (OSError,IndexError,KeyError):
  pass
 time.sleep(1)
else: raise SystemExit(1)
"""


STORE_PROBE = """
import httpx,ssl,sys,json
pem,token = json.load(sys.stdin)
ctx=ssl.create_default_context(cadata=pem)
with httpx.Client(base_url="https://api.retailfixture.dev:8444",verify=ctx,trust_env=False,timeout=6) as c:
 h={"Host":"api.retailfixture.dev","Origin":"https://tauri.localhost"}
 url="/v2/memberships"
 pre={"Access-Control-Request-Method":"GET","Access-Control-Request-Headers":"authorization, idempotency-key, content-type"}
 r=c.options(url,headers=h|pre)
 assert r.status_code==200 and r.headers["access-control-allow-origin"]==h["Origin"]
 assert c.options(url,headers=h|pre|{"Origin":"https://other.invalid"}).status_code==400
 assert c.options("/v2/fittings",headers=h|pre).status_code==404
 assert c.get(url,headers=h).status_code==401
 r=c.get(url,headers=h|{"Authorization":"Bearer "+token})
 assert r.status_code==200
 branch,=r.json()["branches"]
 assert branch["name"]=="Generated test" and branch["staff_role"]=="cashier"
 grant=c.post("/v2/sessions/select-store",headers=h|{"Authorization":"Bearer "+token,"Idempotency-Key":"3f18dd30-9626-4b23-9e40-ec44638bbce7"},json={"store_id":branch["store_id"]})
 assert grant.status_code==200 and grant.json()["staff_role"]=="cashier"
 assert r.headers["access-control-allow-origin"]==h["Origin"]
 assert c.get("/claim",headers=h).status_code==404
 print("Verified private HTTPS, allowed and denied desktop preflight, anonymous refusal and signed staff directory")
"""


def run(image, routed=False, production=False):
    if production and not routed:
        raise ValueError("Production rehearsal requires routed topology")
    label = "production" if production else "staging"
    if not re.fullmatch("sha256:[0-9a-f]{64}", image):
        raise ValueError("Expected immutable local image")
    uid = "fvcheck" + uuid4().hex
    with TemporaryDirectory(dir=HERE.parent / "tmp") as tmp:
        root = Path(tmp)
        service, worker, token = [secrets.token_hex(32) for _ in range(3)]
        (root / "credentials").write_text(
            "[expiry]\nhost=db\ndbname=postgres\nuser=cleanup\npassword="
            + worker
            + "\n"
        )
        (root / "token").write_text(token)
        jobs = {job: secrets.token_hex(32) for job in ("preview", "stock")}
        for job, password in jobs.items():
            (root / job).write_text(
                f"[{job}_watch]\nhost=db\ndbname=postgres\nuser={job}_job\npassword={password}\n"
            )
        (root / "api.env").write_text(
            "FV_GUEST_ORIGIN=https://gateway:8443\n"
            f"FV_DATABASE_URL=postgresql://svc:{service}@db/postgres\n"
            f"FV_METRICS_TOKEN={token}\nFV_HANDOFF_KEY={secrets.token_hex(32)}\n"
        )
        cert = local_certificate(root, "gateway")
        (root / "gateway.conf").write_text(
            gateway.render("https://gateway:8443", "guest"),
            encoding="ascii",
            newline="\n",
        )
        env = dict(
            os.environ,
            FV_EDGE_CHAIN=cert["ssl_certfile"],
            FV_EDGE_KEY=cert["ssl_keyfile"],
            FV_EDGE_CONFIG=str(root / "gateway.conf"),
            FV_IMAGE=image,
            FV_API_ENV=str(root / "api.env"),
            FV_WORKER_FILE=str(root / "credentials"),
            FV_PREVIEW_WATCH_FILE=str(root / "preview"),
            FV_STOCK_WATCH_FILE=str(root / "stock"),
            FV_SCRAPE_FILE=str(root / "token"),
            FV_DB_NET=uid,
            FV_PAGE_NET=uid + "page",
            **delivery.settings(root, local_certificate, label),
        )

        if production:
            env.update(
                FV_PROD_PAGE_NET=uid + "prod",
                FV_PROD_DELIVERY_CA=env.pop("FV_DELIVERY_CA"),
                FV_PROD_DELIVERY_TOKEN=env.pop("FV_DELIVERY_TOKEN"),
            )
        if routed:
            import jwt
            from cryptography.hazmat.primitives import serialization
            from cryptography.hazmat.primitives.asymmetric import ec

            key = ec.generate_private_key(ec.SECP256R1())
            api_host = "api.retailfixture.dev"
            plan = {
                "api": "https://" + api_host,
                "identity": "https://staff.retailfixture.dev",
                "services": {},
                "paired": False,
                "outfits": False,
            }
            issuer = plan["identity"] + "/auth/v1"
            public = (
                key.public_key()
                .public_bytes(
                    serialization.Encoding.PEM,
                    serialization.PublicFormat.SubjectPublicKeyInfo,
                )
                .decode()
                .strip()
                .replace("\n", "\\n")
            )
            with (root / "api.env").open("a") as flags:
                flags.write(
                    f"FV_STAFF_DESKTOP=1\nFV_STAFF_ISSUER={issuer}\nFV_STAFF_JWT_PUBLIC_KEY={public}\nFV_STAFF_JWT_KID=temporary\nFV_STAFF_TOKEN_KEY={secrets.token_hex(32)}\n"
                )
            (root / "staff").mkdir()
            staff_cert = local_certificate(root / "staff", api_host)
            env.update(
                FV_STORE_CHAIN=staff_cert["ssl_certfile"],
                FV_STORE_KEY=staff_cert["ssl_keyfile"],
            )
            routes = root / "routes"
            routes.mkdir()
            active = traffic.Route(
                "blue", {"generation": 1, "image": image[7:], "environment": label}
            )
            traffic.install(
                routes, traffic.config("https://gateway:8443", "guest", active, plan)
            )
            for name, content in notifications.files(label).items():
                (routes / name).write_bytes(content)
            env.update(
                FV_GREEN_IMAGE=image,
                FV_GREEN_ENV=str(root / "api.env"),
                FV_ROUTES=str(routes),
                FV_ROUTE_MONITOR=str(routes / "monitor.yml"),
            )

        def compose(path, *args, data=None):
            # Never log expanded config, credentials, input or server errors.
            p = subprocess.run(
                [
                    *DOCKER,
                    "compose",
                    "--env-file",
                    root / "api.env",
                    "-p",
                    uid,
                    "-f",
                    path,
                    *args,
                ],
                env=env,
                input=data,
                capture_output=True,
                timeout=150,
                check=False,
            )
            if p.returncode:
                if args[0] == "exec" and args[2] in (
                    "fv-alert-sink",
                    "delivery-probe",
                    "api",
                ):
                    errors = (
                        b"AssertionError",
                        b"SyntaxError",
                        b"FileNotFoundError",
                        b"not running",
                        b"HTTPError",
                        b"SystemExit",
                    )
                    print(
                        "Fixture check failed",
                        args[2],
                        p.returncode,
                        [k for k in errors if k in p.stderr],
                        re.findall(rb'File "<string>", line (\d+)', p.stderr),
                    )
                    logs = subprocess.run(
                        [
                            *DOCKER,
                            "compose",
                            "--env-file",
                            root / "api.env",
                            "-p",
                            uid,
                            "-f",
                            path,
                            "logs",
                            "alertmanager",
                            "fv-alert-sink",
                        ],
                        env=env,
                        capture_output=True,
                        timeout=12,
                        check=False,
                    )
                    known = (
                        b"x509",
                        b"permission denied",
                        b"no such host",
                        b"connection refused",
                        b"failed to render",
                        b"TLS",
                        b"400 Bad",
                        b"503 Service",
                        b"AssertionError",
                        b"NameError",
                        b"Traceback",
                        b"error",
                        b"warn",
                    )
                    print(
                        "Router diagnostics",
                        [k for k in known if k in logs.stdout + logs.stderr],
                        re.findall(rb"Rejected at line [0-9]+ [a-zA-Z]+", logs.stdout),
                    )
                raise RuntimeError(
                    f"Isolated staging step failed: {args[0]} {args[-1] if args[0] == 'up' else args[2] if args[0] == 'exec' else ''}"
                )
            return p.stdout

        config = json.loads(
            compose(
                HERE / "compose.yaml",
                "-f",
                HERE / "compose.gateway.yaml",
                "-f",
                HERE
                / ("compose.production.yaml" if production else "compose.alerts.yaml"),
                *(
                    [
                        "-f",
                        HERE / "compose.routes.yaml",
                        "-f",
                        HERE / "compose.store.yaml",
                    ]
                    if routed
                    else []
                ),
                "config",
                "--format",
                "json",
            )
        )
        if production and (
            config["networks"]["paging"]["name"] != uid + "prod"
            or "production_notifications" not in config["volumes"]
        ):
            raise ValueError("Production isolation missing")
        config["networks"] = {
            k: {"internal": True}
            for k in ("probes", "private", "paging", "edge", "listener", "dispatch")
        }
        config["volumes"] = {
            "metrics": {},
            ("production_notifications" if production else "notifications"): {},
        }
        delivery.fixtures(config, root, image, label)
        services = config["services"]
        edge = services["gateway"]
        if (
            edge["image"] != gateway.IMAGE
            or set(edge["networks"])
            != ({"edge", "listener", "probes"} if routed else {"edge", "listener"})
            or len(edge["ports"]) != 1 + int(routed)
            or any(
                p["host_ip"] != "127.0.0.1"
                or int(p["published"]) != 10000 + p["target"]
                for p in edge["ports"]
            )
            or {p["target"] for p in edge["ports"]}
            != ({8443, 8444} if routed else {8443})
        ):
            raise ValueError("Unexpected gateway exposure or image")
        if routed:
            if any(
                set(services[api]["networks"]) != {"private", "edge"}
                for api in ("api", "api-green")
            ):
                raise ValueError("Unexpected service networks")
            # Only the isolated probe driver needs direct test access to the monitor.
            services["api"]["networks"]["probes"] = {}
            edge["networks"]["edge"] = {"aliases": [api_host]}
            print(
                "Routed profile: two identical API replicas, active blue, private monitor",
                flush=True,
            )
        del edge["ports"]
        services["db"] = {
            "image": POSTGRES,
            "pull_policy": "never",
            "environment": {"POSTGRES_PASSWORD": secrets.token_hex(30)},
            "tmpfs": ["/var/lib/postgresql/data:rw,size=384m"],
            "networks": ["private"],
            "healthcheck": {
                "test": ["CMD", "pg_isready", "-h", "127.0.0.1", "-U", "postgres"],
                "interval": "2s",
                "retries": 30,
            },
        }
        watches = ("preview-watch", "stock-watch")
        routing = ("alertmanager", "fv-alert-sink", "delivery-probe")
        if routed:
            routing = (*routing, "api-green")
        if set(services) != {
            "api",
            "gateway",
            "expiry",
            *watches,
            *routing,
            "monitor",
            "db",
        } or any(s.get("ports") for s in services.values()):
            raise ValueError("Unsafe staging surface")
        for name in ("api", "gateway", "expiry", *watches, *routing, "monitor"):
            services[name]["restart"] = "no"
        path = root / "isolated.json"
        path.write_text(json.dumps(config).replace("$", "$$"))
        try:
            compose(path, "up", "-d", "--wait", "db")
            sql = b"\n".join(
                p.read_bytes()
                for p in sorted((HERE.parent / "database/migrations").glob("*.sql"))
            )
            sql += f"""
CREATE ROLE svc LOGIN NOINHERIT PASSWORD '{service}' IN ROLE fv_backend;
CREATE ROLE cleanup LOGIN NOINHERIT PASSWORD '{worker}' IN ROLE fv_expiry;
CREATE ROLE preview_job LOGIN NOINHERIT PASSWORD '{jobs["preview"]}' IN ROLE fv_preview_watch;
CREATE ROLE stock_job LOGIN NOINHERIT PASSWORD '{jobs["stock"]}' IN ROLE fv_stock_watch;
INSERT INTO fv.store(name) VALUES ('Generated test');
INSERT INTO fv.expiry_assignment SELECT 'cleanup'::regrole,id FROM fv.store;
""".encode()
            if routed:
                subject, account = uuid4(), uuid4()
                sql += f"""
INSERT INTO fv.membership(store_id,account_id,staff_role) SELECT id,'{account}','cashier' FROM fv.store;
INSERT INTO fv.staff_link(issuer,subject,account_id) VALUES ('{issuer}','{subject}','{account}');
""".encode()
            compose(
                path,
                "exec",
                "-T",
                "db",
                "psql",
                "-qX",
                "-v",
                "ON_ERROR_STOP=1",
                "-U",
                "postgres",
                data=sql,
            )
            compose(
                path,
                "up",
                "-d",
                "--wait",
                "--wait-timeout",
                "90",
                "api",
                "gateway",
                "expiry",
                *watches,
                *routing,
                "monitor",
            )
            if routed:

                def container_id(service):
                    return compose(path, "ps", "-q", service).decode().strip()

                driver = traffic.DockerEdge(
                    DOCKER[-1],
                    container_id("gateway"),
                    container_id("api"),
                    container_id("api-green"),
                )
                notifications.runtime(
                    driver, label, container_id("monitor"), container_id("alertmanager")
                )
                print("Verified mounted alert profile", label, flush=True)
                traffic.preflight(
                    routes, "https://gateway:8443", "guest", active, plan, driver
                )
                driver.verify_service(traffic.Route("green", active.state), plan)
                now = int(time.time())
                issued = jwt.encode(
                    {
                        "iss": issuer,
                        "sub": str(subject),
                        "iat": now - 1,
                        "exp": now + 120,
                        "aud": "authenticated",
                        "role": "authenticated",
                        "is_anonymous": False,
                        "session_id": str(uuid4()),
                    },
                    key,
                    algorithm="ES256",
                    headers={"kid": "temporary"},
                )
                packet = json.dumps(
                    [Path(staff_cert["ssl_certfile"]).read_text(), issued]
                ).encode()
                print(
                    compose(
                        path,
                        "exec",
                        "-T",
                        "api",
                        "python",
                        "-c",
                        STORE_PROBE,
                        data=packet,
                    ).decode(),
                    flush=True,
                )
                print(
                    "Real API launch, readiness and route marker verified", flush=True
                )
            print(
                compose(
                    path,
                    "exec",
                    "-T",
                    "api",
                    "python",
                    "-c",
                    HTTPS,
                    data=Path(cert["ssl_certfile"]).read_bytes(),
                ).decode()
            )
            print(compose(path, "exec", "-T", "api", "python", "-c", QUERY).decode())
            delivery.simulate(compose, path, label)
            compose(path, "stop", *watches)
            compose(
                path,
                "exec",
                "-T",
                "db",
                "psql",
                "-qX",
                "-v",
                "ON_ERROR_STOP=1",
                "-U",
                "postgres",
                data=b"""
UPDATE fv.stock_watch_state SET slot=slot-2,polled_at=now()-interval '2 days';
UPDATE fv.preview_watch_state SET checked_at=now()-interval '2 days';
UPDATE fv.store SET stock_revision=stock_revision+1;
""",
            )
            compose(path, "start", *watches)
            print(
                compose(
                    path, "exec", "-T", "api", "python", "-c", QUERY, "catchup"
                ).decode()
            )
            delivery.check_stock(compose, path)
            delivery.check_outage(compose, path)
            compose(path, "stop", "db")
            compose(
                path,
                "exec",
                "-T",
                "api",
                "python",
                "-c",
                """import httpx
with httpx.Client(base_url="http://127.0.0.1:8080",trust_env=False) as c:
 assert c.get('/health/live').status_code==204
 assert c.get('/health/ready').status_code==503
""",
            )
            print("Database unavailable: live 204, ready 503")
        finally:
            compose(path, "down", "--volumes", "--timeout", "6")


if __name__ == "__main__":
    run(sys.argv[1], "--routed" in sys.argv, "--production-alerts" in sys.argv)
