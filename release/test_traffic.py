"""Real TLS NGINX, two disposable backends and a request held across worker replacement."""

import re
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from uuid import uuid4

import gateway
import traffic
from test_monitor import DOCKER, HERE

sys.path.insert(0, str(HERE.parent / "backend"))
from fixture_tls import local_certificate

SERVER = r"""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import sys,time,pathlib
slot=sys.argv[1].encode()
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):
    if self.path=='/health/ready':
        self.send_response(503 if pathlib.Path('/tmp/fail').exists() else 204)
    else:self.send_response(200)
    self.end_headers()
    if self.path!='/health/ready':self.wfile.write(slot)
 def do_POST(self):
    if self.path!='/v3/guest/reservations':
        size=int(self.headers.get('Content-Length',0))
        data=self.rfile.read(size)
        if self.headers.get("Cookie") or self.headers.get('Authorization')!="Bearer fixture" or len(data)!=size:
            self.send_error(400)
            return
        if '/upload/' in self.path and self.headers.get('X-Preview-Consent')!='shared':
            self.send_error(400)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(slot)
        return
    with open('/tmp/writes','ab') as f:f.write(b'1')
    for _ in range(200):
        if pathlib.Path('/tmp/release').exists():break
        time.sleep(.1)
    self.send_response(200)
    self.end_headers()
    self.wfile.write(slot)
ThreadingHTTPServer(('0.0.0.0',8080),Handler).serve_forever()
"""
PROBE = r"""
import ssl,urllib.request,sys
ctx=ssl.create_default_context(cafile='/cert')
post=sys.argv[1]=='write'
url='https://gateway:8443'+('/v3/guest/reservations' if post else '/claim')
with urllib.request.urlopen(url,b'{}' if post else None,context=ctx,timeout=24) as response:
 print(response.read().decode())
"""
SERVICES_PROBE = r"""
import http.client,ssl,sys
def ask(port,host,path,method="GET",body=None,status=200,authority=None):
    ctx=ssl.create_default_context(cafile="/"+host+".crt")
    h=http.client.HTTPSConnection(host,port,timeout=16,context=ctx)
    headers={"Host":authority or host,"Cookie":"must-be-stripped","Authorization":"Bearer fixture","X-Preview-Consent":"shared"}
    h.request(method,path,body,headers)
    r=h.getresponse()
    value=r.read()
    assert r.status==status,(path,r.status,status)
    if status==200:
        assert value.decode()==sys.argv[1] and r.getheader("Cache-Control")=="no-store",value
    h.close()
store=(8444,"api.retailfixture.dev")
preview=(8445,"photo.retailfixture.dev")
uid="12345678-1234-1234-1234-123456789abc"
ask(*store,"/v3/capabilities")
ask(*store,"/v2/fittings/"+uid+"/camera-recommendations","POST",b"{}")
ask(*store,"/try-on/review/next","POST",b"")
ask(*store,"/try-on",status=404)
ask(*store,"/v2/desk/../setup/inbox",status=404)
ask(*store,"/v3/capabilities",authority=preview[1],status=421)
ask(*preview,"/try-on")
ask(*preview,"/try-on/advance","POST",b"")
ask(*preview,"/try-on/review/next","POST",b"",404)
ask(*preview,"/v2/setup/inbox",status=404)
ask(*preview,"/internal/metrics",status=404)
if sys.argv[2]=="limits":
    ask(*preview,"/try-on/upload/"+uid,"POST",b"x"*7000000)
    h=http.client.HTTPSConnection(preview[1],preview[0],timeout=8,context=ssl.create_default_context(cafile="/"+preview[1]+".crt"))
    h.request("POST","/try-on/upload/"+uid,headers={"Host":preview[1],"Content-Length":"7000001"})
    assert h.getresponse().status==413
    h.close()
    ask(*preview,"/try-on/advance","POST",b"x"*100000,413)
    for path,cap in (("/v2/counter/action",196608),("/v2/imports/upload",5700000),("/v2/imports/action",16000)):
        ask(*store,path,"POST",b"x"*cap)
        h=http.client.HTTPSConnection(store[1],store[0],timeout=8,context=ssl.create_default_context(cafile="/"+store[1]+".crt"))
        h.request("POST",path,headers={"Host":store[1],"Content-Length":str(cap+1)})
        assert h.getresponse().status==413
        h.close()
"""
BASE = "python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2"


def run(image):
    if not re.fullmatch("sha256:[0-9a-f]{64}", image):
        raise ValueError("Immutable image needed")

    def docker(*args):
        return subprocess.run(
            [*DOCKER, *args], capture_output=True, text=True, check=True, timeout=36
        ).stdout.strip()

    net = "fvroute" + uuid4().hex
    ids = []

    def start(alias, *args):
        value = docker(
            "run",
            "-d",
            "--pull=never",
            "--network",
            net,
            "--network-alias",
            alias,
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=16m",
            *args,
        )
        ids.append(value)
        return value

    with TemporaryDirectory(dir=HERE.parent / "tmp") as tmp:
        root = Path(tmp)
        routes = root / "routes"
        routes.mkdir()
        cert = local_certificate(root, "gateway")
        chain = cert["ssl_certfile"]
        key = cert["ssl_keyfile"]
        origin = "https://gateway:8443"

        def render(r):
            return traffic.config(origin, "guest", r, plan)

        plan = {
            "api": "https://api.retailfixture.dev",
            "identity": "https://id.retailfixture.dev",
            "paired": True,
            "outfits": True,
            "station": {},
            "services": {"preview": "https://photo.retailfixture.dev"},
        }
        aliases = []
        certs = []
        trusted = []
        for name, domain in [
            ("store", "api.retailfixture.dev"),
            ("preview", "photo.retailfixture.dev"),
        ]:
            folder = root / name
            folder.mkdir()
            files = local_certificate(folder, domain)
            aliases.extend(["--network-alias", domain])
            for suffix, k in [("chain", "ssl_certfile"), ("key", "ssl_keyfile")]:
                certs.extend(["-v", f"{files[k]}:/run/secrets/{name}_{suffix}:ro"])
            trusted.extend(["-v", f"{files['ssl_certfile']}:/{domain}.crt:ro"])

        first = {
            "image": image[7:],
            "generation": 1,
            "environment": "drill",
            "native": "1" * 64,
            "compatibility": "e" * 64,
        }
        second = dict(
            first,
            image=docker("image", "inspect", "--format", "{{.Id}}", BASE)[7:],
            generation=2,
            priorImage=first["image"],
        )
        a = traffic.Route("blue", first)
        b = traffic.Route("green", second)
        rollback = traffic.Route(
            "blue", dict(first, generation=3, priorImage=second["image"])
        )
        traffic.install(routes, render(a))
        docker("network", "create", "--internal", net)
        try:
            for slot, ref in (("blue", image), ("green", BASE)):
                start(
                    traffic.SLOTS[slot],
                    "--user",
                    "65532:65532",
                    "--health-cmd",
                    "python -c \"import urllib.request;urllib.request.urlopen('http://127.0.0.1:8080/health/ready')\"",
                    "--health-interval=1s",
                    "--health-timeout=2s",
                    "--health-retries=3",
                    "-v",
                    f"{chain}:/cert:ro",
                    *trusted,
                    ref,
                    "python",
                    "-B",
                    "-c",
                    SERVER,
                    slot,
                )
            blue, green = ids
            edge = start(
                "gateway",
                *aliases,
                *certs,
                "--user",
                "101:101",
                "-v",
                f"{chain}:/run/secrets/edge_chain:ro",
                "-v",
                f"{key}:/run/secrets/edge_key:ro",
                "-v",
                f"{routes}:/routes:ro",
                "--entrypoint",
                "nginx",
                gateway.IMAGE,
                "-c",
                "/routes/active.conf",
                "-g",
                "daemon off;",
            )
            driver = traffic.DockerEdge(DOCKER[-1], edge, blue, green)

            def ask(mode="read"):
                return docker("exec", green, "python", "-B", "-c", PROBE, mode)

            def wait(fn):
                end = time.monotonic() + 17
                while time.monotonic() < end:
                    try:
                        if fn():
                            return
                    except subprocess.CalledProcessError:
                        pass
                    time.sleep(0.15)
                raise ValueError("Probe deadline")

            wait(
                lambda: all(
                    docker("inspect", "--format", "{{.State.Health.Status}}", c)
                    == "healthy"
                    for c in [blue, green]
                )
            )
            if ask() != "blue":
                raise AssertionError("Initial route")
            driver.probe(a)

            def check_services(slot, mode="basic"):
                try:
                    docker(
                        "exec", green, "python", "-B", "-c", SERVICES_PROBE, slot, mode
                    )
                except subprocess.CalledProcessError as exc:
                    raise AssertionError(exc.stderr[-500:]) from exc

            check_services("blue", "limits")
            print("Initial TLS path through blue verified", flush=True)
            history = []

            def authorize(action):
                history.append(action)

            docker("exec", green, "touch", "/tmp/fail")
            try:
                traffic.switch(routes, render, a, b, authorize, driver)
            except (ValueError, RuntimeError):
                pass
            else:
                raise AssertionError("Accepted unhealthy target")
            if ask() != "blue" or "commit" in history:
                raise AssertionError("Moved unhealthy route")
            docker("exec", green, "rm", "/tmp/fail")
            wait(
                lambda: (
                    docker("inspect", "--format", "{{.State.Health.Status}}", green)
                    == "healthy"
                )
            )
            print("Unready candidate rejected, old path retained", flush=True)
            result = []

            def hold():
                result.append(ask("write"))

            active = Thread(target=hold)
            active.start()
            wait(lambda: docker("exec", blue, "cat", "/tmp/writes") == "1")

            def observe():
                wait(lambda: ask() == "green")
                if not active.is_alive() or "commit" in history:
                    return
                result.append("concurrent")
                docker("exec", blue, "touch", "/tmp/release")

            observer = Thread(target=observe)
            observer.start()
            traffic.switch(routes, render, a, b, authorize, driver)
            active.join(25)
            observer.join(25)
            if (
                result != ["concurrent", "blue"]
                or ask() != "green"
                or history.count("commit") != 1
            ):
                raise AssertionError("Unsafe drain")
            docker("exec", green, "test", "!", "-e", "/tmp/writes")
            if docker("exec", blue, "cat", "/tmp/writes") != "1":
                raise AssertionError("Write replay")
            if driver.get("127.0.0.1:8092/internal/metrics") != "green":
                raise AssertionError("Stale metrics")
            print(
                "Concurrent green TLS read, original blue POST finished exactly once, old workers drained",
                flush=True,
            )
            check_services("green")
            traffic.switch(routes, render, b, rollback, authorize, driver)
            check_services("blue")
            if ask() != "blue" or history.count("commit") != 2:
                raise AssertionError("Rollback failed")
            print("Rollback route blue and generation 3 verified", flush=True)
        finally:
            if ids:
                docker("rm", "-fv", *ids)
            docker("network", "rm", net)


if __name__ == "__main__":
    run(sys.argv[1])
