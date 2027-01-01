"""Isolated first-hop policy, then live loopback browser with synthetic fixtures."""

import asyncio
import http.client
import json
import socket
import ssl
import subprocess
import sys
import time
import unittest
from contextlib import closing, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from uuid import uuid4

import gateway
from test_monitor import DOCKER, HERE

ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "backend"))
import test_guest_browser as browser
import uvicorn


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@contextmanager
def edge(mode, upstream, external):
    with TemporaryDirectory(dir=ROOT / "tmp") as folder:
        root = Path(folder)
        tls = browser.local_certificate(folder)
        Path(tls["ssl_certfile"]).rename(root / "edge_chain")
        Path(tls["ssl_keyfile"]).rename(root / "edge_key")
        (root / "edge_config").write_text(
            gateway.render(f"https://localhost:{external}", mode, test_port=upstream),
            encoding="ascii",
            newline="\n",
        )
        ctx = ssl.create_default_context(cafile=str(root / "edge_chain"))
        name = "fvedge" + uuid4().hex
        command = [
            *DOCKER,
            "run",
            "--pull=never",
            "--rm",
            "--name",
            name,
            "-d",
            "--user",
            "101:101",
            "--cap-drop=ALL",
            "--read-only",
            "--security-opt=no-new-privileges",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=32m",
            "-v",
            folder + ":/run/secrets:ro",
            "-p",
            f"127.0.0.1:{external}:8443",
            "--entrypoint",
            "nginx",
            gateway.IMAGE,
            "-c",
            "/run/secrets/edge_config",
            "-g",
            "daemon off;",
        ]
        try:
            subprocess.run(command, stdout=subprocess.DEVNULL, timeout=30, check=True)
            for _ in range(80):
                try:
                    with socket.create_connection(
                        ("127.0.0.1", external), timeout=2
                    ) as s:
                        ctx.wrap_socket(s, server_hostname="localhost").close()
                    break
                except OSError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("Gateway TLS startup failed")
            yield ctx, name
        finally:
            subprocess.run(
                [*DOCKER, "rm", "-f", name], capture_output=True, timeout=30, check=True
            )


class LocalHTTPS(http.client.HTTPSConnection):
    """Use IPv4 only for the test port while verifying the localhost name."""

    def connect(self):
        raw = socket.create_connection(("127.0.0.1", self.port), timeout=self.timeout)
        self.sock = self._context.wrap_socket(raw, server_hostname=self.host)


class Policy(unittest.TestCase):
    def test_contract(self):
        for mode, routes in (
            ("guest", gateway.GUEST),
            ("customer", gateway.GUEST | gateway.ACCOUNT),
        ):
            paths = json.loads((ROOT / f"backend/openapi-{mode}.json").read_bytes())[
                "paths"
            ]
            actual = {
                m.upper() + " " + p
                for p, methods in paths.items()
                for m in methods
                if p.startswith(("/v3/guest/", "/v3/account/")) or p.endswith("/save")
            }
            self.assertEqual({key for key in routes if " /v3/" in key}, actual)
        for bad in (
            "http://example.test",
            "https://example.test:443",
            "https://.test",
            "https://a..test",
            "https://a.test/path",
            "https://a.test:65536",
            "https://127.0.0.1",
        ):
            with self.assertRaises(ValueError):
                gateway.render(bad, "account")
        with self.assertRaises(ValueError):
            gateway.render("https://example.test", "auto")

    def test_timeout_does_not_replay_writes(self):
        writes = []

        class Delayed(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                writes.append(self.rfile.read(int(self.headers["content-length"])))
                time.sleep(31)

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Length", "0")
                self.end_headers()

        with ThreadingHTTPServer(("127.0.0.1", 0), Delayed) as server:
            t = Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                external = port()
                with edge("guest", server.server_port, external) as (ctx, _):
                    start = time.monotonic()
                    with closing(
                        LocalHTTPS("localhost", external, context=ctx, timeout=34)
                    ) as c:
                        c.request("POST", "/v3/guest/reservations", body=b"{}")
                        response = c.getresponse()
                        response.read()
                        self.assertEqual(response.status, 504)
                        self.assertEqual(
                            response.getheader("Cache-Control"), "no-store"
                        )
                    self.assertGreaterEqual(time.monotonic() - start, 24)
                    with closing(
                        LocalHTTPS("localhost", external, context=ctx, timeout=5)
                    ) as c:
                        c.request("GET", "/claim")
                        self.assertEqual(c.getresponse().status, 200)
                    self.assertEqual(writes, [b"{}"])
            finally:
                server.shutdown()
                t.join(5)

    def test_policy(self):
        seen = []

        class Echo(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                body = self.rfile.read(int(self.headers.get("content-length", 0)))
                seen.append((self.path, self.headers, body))
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.send_header("Cache-Control", "public")
                self.end_headers()
                self.wfile.write(b"ok")

            do_POST = do_GET

        with ThreadingHTTPServer(("127.0.0.1", 0), Echo) as server:
            t = Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                for mode in ("guest", "account"):
                    external = port()
                    with edge(mode, server.server_port, external) as (ctx, name):

                        def send(
                            method,
                            path,
                            body=None,
                            headers=None,
                            *,
                            external=external,
                            ctx=ctx,
                        ):
                            c = LocalHTTPS(
                                "localhost", external, context=ctx, timeout=6
                            )
                            try:
                                c.request(
                                    method, path, body=body, headers=headers or {}
                                )
                                response = c.getresponse()
                                response.read()
                                return response
                            finally:
                                c.close()

                        marker = uuid4().hex
                        r = send(
                            "GET",
                            "/claim",
                            headers={
                                "X-Forwarded-For": "192.0.2.11",
                                "Forwarded": "for=test",
                                "X-Forwarded-Host": "bogus.invalid",
                                "X-Real-IP": "192.0.2.5",
                                "X-Private": marker,
                                "Cookie": "probe=" + marker,
                            },
                        )
                        self.assertEqual(r.status, 200)
                        self.assertEqual(r.getheader("Cache-Control"), "no-store")
                        self.assertIn(
                            "max-age", r.getheader("Strict-Transport-Security")
                        )
                        headers = seen[-1][1]
                        self.assertEqual(headers["Cookie"], "probe=" + marker)
                        self.assertEqual(headers["Host"], f"localhost:{external}")
                        for k in (
                            "X-Forwarded-For",
                            "Forwarded",
                            "X-Forwarded-Host",
                            "X-Real-IP",
                            "X-Private",
                        ):
                            self.assertNotIn(k, headers)
                        with (
                            socket.create_connection(
                                ("127.0.0.1", external), timeout=3
                            ) as s,
                            self.assertRaises(ssl.SSLError),
                        ):
                            ctx.wrap_socket(s, server_hostname="wrong.invalid")
                        accepted = len(seen)
                        for path in (
                            "/",
                            "/internal/metrics",
                            "/health/ready",
                            "/v3/capabilities",
                            "/docs",
                            "/openapi.json",
                            "/try-on",
                            "/v3/fittings/" + str(uuid4()) + "/handoffs",
                            "/v3/reservations/" + str(uuid4()) + "/decision",
                            "/v2/counter",
                            "/claim/",
                            "/Claim",
                            "/%63laim",
                            "/guestXjs",
                            "/x/../claim",
                            "/claim?x=" + marker,
                            "/account/visits/bad",
                            "/v3/account/unknown",
                        ):
                            self.assertEqual(send("GET", path).status, 404, path)
                        self.assertEqual(
                            send(
                                "POST",
                                "/v3/reservations/" + str(uuid4()) + "/decision",
                                b"{}",
                            ).status,
                            404,
                        )
                        self.assertEqual(send("HEAD", "/claim").status, 404)
                        self.assertEqual(
                            send(
                                "GET", "/claim", headers={"Host": "wrong.invalid"}
                            ).status,
                            421,
                        )
                        self.assertEqual(
                            send(
                                "GET",
                                "/claim",
                                headers={"Authorization": "Bearer " + marker},
                            ).status,
                            403,
                        )
                        res = "/v3/guest/reservations"
                        self.assertEqual(send("POST", res, b"x" * 2049).status, 413)
                        self.assertEqual(send("POST", res, b"").status, 413)
                        self.assertEqual(
                            send(
                                "POST", res, b"{}", {"Content-Encoding": "gzip"}
                            ).status,
                            413,
                        )
                        self.assertEqual(send("POST", res, iter([b"{}"])).status, 413)
                        self.assertEqual(len(seen), accepted)
                        for entry in gateway.GUEST | gateway.ACCOUNT:
                            method, path = entry.split()
                            for key in ("visit_id", "operation", "reservation_id"):
                                path = path.replace("{" + key + "}", str(uuid4()))
                            body = b"x" * 2048 if method == "POST" else None
                            ok = mode == "account" or entry in gateway.GUEST
                            self.assertEqual(
                                send(method, path, body).status,
                                200 if ok else 404,
                                entry,
                            )
                            if ok:
                                self.assertEqual(seen[-1][0], path)
                                self.assertEqual(seen[-1][2], body or b"")
                        self.assertEqual(
                            send("GET", "/v3/guest/visit?id=" + marker).status, 200
                        )
                        self.assertEqual(seen[-1][0], "/v3/guest/visit?id=" + marker)
                        if mode == "account":
                            statuses = [
                                send(
                                    "POST",
                                    "/v3/account/code",
                                    b"{}",
                                    {"X-Forwarded-For": f"192.0.2.{i}"},
                                ).status
                                for i in range(4)
                            ]
                            self.assertIn(429, statuses)
                        logs = subprocess.run(
                            [*DOCKER, "logs", name],
                            capture_output=True,
                            check=True,
                            timeout=10,
                        )
                        self.assertNotIn(marker.encode(), logs.stdout + logs.stderr)
            finally:
                server.shutdown()
                t.join(5)


class Browse(browser.Browser):
    def setUp(self):
        self.external = port()
        self.edge_origin = f"https://localhost:{self.external}"
        super().setUp()

    async def run_browser(self, ssl):
        with socket.socket() as private:
            private.bind(("127.0.0.1", 0))
            server = uvicorn.Server(
                uvicorn.Config(
                    self.app,
                    log_level="error",
                    access_log=False,
                    lifespan="off",
                    ws="none",
                    http="h11",
                    proxy_headers=False,
                    log_config=None,
                )
            )
            serving = asyncio.create_task(server.serve(sockets=[private]))
            try:
                while not server.started:
                    if serving.done():
                        await serving
                    await asyncio.sleep(0.03)
                mode = "account" if getattr(self, "accounts", False) else "guest"
                with edge(mode, private.getsockname()[1], self.external):
                    await super().run_browser(ssl)
            finally:
                server.should_exit = True
                await serving


class AccountBrowse(Browse):
    accounts = True


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(
        [
            loader.loadTestsFromTestCase(Policy),
            Browse("test_browser"),
            AccountBrowse("test_browser"),
        ]
    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
