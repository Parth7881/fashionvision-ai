"""Private TLS loopback, generated inventory and ephemeral account credentials."""

import asyncio
import json
import os
import socket
import subprocess
import tempfile
import unittest
from pathlib import Path

import test_guest
import uvicorn
from fixture_tls import local_certificate


class Browser(test_guest.Guest):
    def setUp(self):
        if getattr(self, "accounts", False):
            from test_customer import Mail

            self.provider = Mail().provider
        self.sock = socket.socket()
        self.addCleanup(self.sock.close)
        self.sock.bind(("127.0.0.1", 0))
        self.device_origin = "https://127.0.0.1:" + str(self.sock.getsockname()[1])
        self.origin = getattr(self, "edge_origin", self.device_origin)
        super().setUp()

    def test_browser(self):
        with tempfile.TemporaryDirectory() as folder:
            # A selector loop handles abrupt Chromium TLS closes on Windows.
            loop = asyncio.SelectorEventLoop()
            try:
                loop.run_until_complete(
                    asyncio.wait_for(self.run_browser(local_certificate(folder)), 80)
                )
            finally:
                loop.run_until_complete(loop.shutdown_asyncgens())
                loop.run_until_complete(loop.shutdown_default_executor())
                loop.close()

    async def run_browser(self, ssl):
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
                **ssl,
            )
        )
        serving = asyncio.create_task(server.serve(sockets=[self.sock]))
        try:
            while not server.started:
                if serving.done():
                    await serving
                await asyncio.sleep(0.03)
            browser = next(
                (
                    Path(os.environ["LOCALAPPDATA"])
                    / "ms-playwright"
                    / "chromium_headless_shell-1248"
                ).rglob("chrome-headless-shell.exe")
            )
            child = await asyncio.to_thread(
                subprocess.run,
                ["node", "guest/browser.mjs"],
                cwd=Path(__file__).resolve().parents[1] / "staff",
                timeout=70,
                check=False,
                input=json.dumps(
                    {
                        "browser": str(browser),
                        "accounts": getattr(self, "accounts", False),
                        "cert": ssl["ssl_certfile"],
                        "issue": self.issue_key,
                        "origin": self.origin,
                        "deviceOrigin": self.device_origin,
                        "url": self.url,
                        "path": self.path,
                        "pid": self.pid,
                        "fid": self.fid,
                        "device": self.tokens["a0"],
                        "cashier": self.tokens["acash"],
                    }
                ).encode(),
            )
            self.assertEqual(child.returncode, 0)
        finally:
            server.should_exit = True
            await serving


class CustomerBrowser(Browser):
    accounts = True


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(
        [Browser("test_browser"), CustomerBrowser("test_browser")]
    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
