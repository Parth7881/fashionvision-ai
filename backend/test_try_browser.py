"""Browser private preview. Loopback, no service worker or real camera."""

import asyncio
import base64
import json
import os
import socket
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / ".deps"))
import cv2
import numpy as np
import uvicorn
from test_try_on import Paired


class Browser(Paired):
    def test_dart(self):
        self.phone_v2(self.path + "/finish", {"revision": 1}, status=204)
        asyncio.run(asyncio.wait_for(self.exercise(dart=True), 90))
        self.assertEqual(self.replay.calls, ["POST", "GET"])

    async def store(self, child, port):
        async def send(value):
            child.stdin.write((value + "\n").encode())
            await child.stdin.drain()

        await send(json.dumps({"port": port, "token": self.tokens["a0"]}))
        info = json.loads(await child.stdout.readline())
        self.look = info["look"]
        url = cv2.QRCodeDetector().detectAndDecode(
            cv2.imdecode(np.frombuffer(base64.b64decode(info["qr"]), dtype=np.uint8), 0)
        )[0]
        reply = await asyncio.to_thread(self.web, "claim", {"code": url.split("#")[1]})
        self.viewer = reply["token"]
        await send(reply["match"])
        self.assertEqual((await child.stdout.readline()).strip(), b"connected")
        await asyncio.to_thread(self.web, "upload/" + self.look, self.replay.person)
        await asyncio.to_thread(self.review)
        await asyncio.to_thread(self.web, "advance")
        self.due()
        await asyncio.to_thread(self.web, "advance")
        await asyncio.to_thread(self.review)
        await send("reviewed")
        raw = base64.b64decode(await child.stdout.readline())
        self.assertTrue(raw == self.replay.worn)
        self.assertEqual(await child.wait(), 0)

    def test_claim(self):
        self.scan(False)
        asyncio.run(asyncio.wait_for(self.exercise(), 90))
        self.assertEqual(self.replay.calls, ["POST", "GET"])
        self.assertEqual(self.web("review/next", actor="astaff")["stage"], "idle")

    async def exercise(self, dart=False):
        server = uvicorn.Server(
            uvicorn.Config(
                self.app,
                access_log=False,
                lifespan="off",
                ws="none",
                http="h11",
                proxy_headers=False,
                log_config=None,
            )
        )
        browser = next(
            (
                Path(os.environ["LOCALAPPDATA"])
                / "ms-playwright"
                / "chromium_headless_shell-1248"
            ).rglob("chrome-headless-shell.exe")
        )
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            task = asyncio.create_task(server.serve(sockets=[sock]))
            child = None
            try:
                while not server.started:
                    if task.done():
                        await task
                    await asyncio.sleep(0.02)
                if dart:
                    root = Path(__file__).resolve().parents[1]
                    child = await asyncio.create_subprocess_exec(
                        str(root / "tmp/flutter/bin/cache/dart-sdk/bin/dart.exe"),
                        "mobile/tool/paired_loopback.dart",
                        cwd=root,
                        stdin=asyncio.subprocess.PIPE,
                        stdout=asyncio.subprocess.PIPE,
                        limit=7_000_000,
                    )
                    return await self.store(child, sock.getsockname()[1])
                child = await asyncio.create_subprocess_exec(
                    "node",
                    "test/try_on.mjs",
                    cwd=Path(__file__).resolve().parents[1] / "staff",
                    stdin=asyncio.subprocess.PIPE,
                )
                await child.communicate(
                    json.dumps(
                        {
                            "port": sock.getsockname()[1],
                            "browser": str(browser),
                            "code": self.code,
                            "device": self.tokens["a0"],
                            "reviewer": self.tokens["astaff"],
                            "path": "/v2" + self.path + "/pair",
                            "key": self.k,
                        }
                    ).encode()
                )
                self.assertEqual(child.returncode, 0)
            finally:
                if child and child.returncode is None:
                    child.kill()
                server.should_exit = True
                await task


if __name__ == "__main__":
    sys.exit(
        not unittest.TextTestRunner()
        .run(unittest.TestSuite([Browser("test_claim"), Browser("test_dart")]))
        .wasSuccessful()
    )
