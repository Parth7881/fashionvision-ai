"""Run a Dart client against an ephemeral local HTTP API and disposable PostgreSQL."""

import asyncio
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import unittest
from pathlib import Path
from typing import ClassVar

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
import test_api
import uvicorn
from test_preview_service import Replay

LOCAL = ROOT / "tmp/flutter/bin/cache/dart-sdk/bin/dart.exe"


def generated_cases():
    if "--camera-replay" not in sys.argv:
        return []
    result = subprocess.run(
        [
            str(ROOT / "measurement/.venv/Scripts/python.exe"),
            "-B",
            "-m",
            "measurement.fit_replay",
            "--store",
        ],
        cwd=ROOT,
        timeout=60,
        check=True,
        stdout=subprocess.PIPE,
        env={
            **os.environ,
            "PYTHONPATH": str(ROOT / "tmp/fv214/site"),
            "PYTHONUTF8": "1",
        },
    )
    cases = json.loads(result.stdout)
    if len(cases) != 3 or any(len(case) != 8 for case in cases):
        raise ValueError("Expected three complete generated section pairs")
    return cases


class Phone(test_api.ApiChecks):
    shirt_colour = "teal"
    shirt_chart: ClassVar = dict(test_api.SHIRT_CHART, colour="teal")

    def test_two_view_waist_is_not_manual(self):
        """Identical front and side spans straddle the synthetic 80–83 cm chart."""
        self.receive("girth", self.pant)
        selection = dict(test_api.SELECT, requested_type="trousers")
        visit = self.phone_v2("/fittings", selection)
        path = "/fittings/" + visit["fitting_id"]
        # Synthetic 300 x 210 mm section. The ellipse is 807.355 mm around.
        # A stadium with the same projections is 180 + 210*pi = 839.734 mm.
        waist = {"dimension": "waist", "amount": 80.736, "unit": "cm"}
        for source in ("camera", "ellipse", "photoScan", "statsEstimations"):
            with self.subTest(source=source):
                self.phone_v2(
                    path + "/recommendations",
                    {"revision": 1, "observations": [dict(waist, source=source)]},
                    status=422,
                )
        # No silent conversion to manual. Skipping still permits browsing.
        self.phone_v2(path + "/recommendations", {"revision": 1, "observations": []})
        self.phone_v2(
            path + "/display-choice",
            {"revision": 1, "display_version": 0, "show_on_device": True},
        )
        details = self.phone_v2(path + "/shortlist?revision=1&display_version=1")
        (look,) = details["looks"]
        (item,) = look["items"]
        self.assertEqual(item["fit_status"], "fit_unconfirmed")
        self.assertIsNone(item["recommended_size"])
        self.phone_v2(path + "/finish", {"revision": 1}, 204)
        # Separate synthetic manual controls. Never route predictions as manual.
        (match,) = self.manual_items(dict(waist, source="manual"), "trousers")
        self.assertEqual(match["fit_status"], "chart_match")
        self.assertEqual(
            self.manual_items(dict(waist, source="manual", amount=83.973), "trousers"),
            [],
        )

    def test_manual_phone(self):
        self.receive("top", self.shirt)
        self.receive("bottom", self.pant)
        # Keep native diagnostics out of the manual contract even if the
        # supplied value would have matched the synthetic shirt chart.
        start = self.phone_v2("/fittings", test_api.SELECT)
        path = "/fittings/" + start["fitting_id"]
        for invalid in (
            dict(test_api.CHEST, source="camera"),
            dict(test_api.CHEST, source="depth_probe"),
            dict(test_api.CHEST, depth_confidence=1),
            dict(test_api.CHEST, dimension="height"),
            dict(test_api.WAIST, unit="in"),
        ):
            self.phone_v2(
                path + "/recommendations",
                {"revision": 1, "observations": [invalid]},
                status=422,
            )
        self.phone_v2(path + "/finish", {"revision": 1}, status=204)
        preview = Replay(self, outfits=True)
        self.call(
            "bstaff", "/stock/receipts", {"piece_tag": "top", "variant_id": self.foreign}
        )
        self.app = test_api.create_app(
            self.db,
            secrets.token_bytes(32),
            preview_engine=preview.engine,
            outfits=True,
            camera_station="2000,2000,1,1,500",
            staff_desktop=True,
            branch_desk=True,
            counter=True,
        )
        self.generated = generated_cases()
        asyncio.run(asyncio.wait_for(self.exercise(), timeout=90))
        self.assertEqual(preview.calls, ["POST", "GET"])

    def checkout(self, who, sale=None):
        def action(**data):
            return self.call(who, "/counter/action", data, version=2).json()

        draft = action(
            action="prepare",
            kind="sale" if sale is None else "return",
            tags=["top"],
            sale=sale,
            inspected=sale is not None,
            reason=None,
        )
        receipt = action(action="confirm", job=draft["id"])
        action(action="close", job=receipt["id"])
        return receipt["operation"]

    async def exercise(self):
        dart = str(LOCAL) if LOCAL.is_file() else shutil.which("dart")
        self.assertIsNotNone(dart, "Dart SDK required")
        config = uvicorn.Config(
            self.app,
            log_level="error",
            access_log=False,
            lifespan="off",
            ws="none",
            http="h11",
            proxy_headers=False,
            log_config=None,
        )
        server = uvicorn.Server(config)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            serving = asyncio.create_task(server.serve(sockets=[sock]))
            child = None
            try:
                while not server.started:
                    if serving.done():
                        await serving
                        self.fail("Loopback server unavailable")
                    await asyncio.sleep(0.02)
                child = await asyncio.create_subprocess_exec(
                    dart,
                    "tool/loopback.dart",
                    cwd=ROOT / "mobile",
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                )
                # Only the restricted synthetic phone token crosses the pipe.
                # No staff bearer in app code, process arguments, files or logs.
                payload = json.dumps(
                    {
                        "port": port,
                        "token": self.tokens["a0"],
                        "generated": self.generated,
                    }
                )
                child.stdin.write(payload.encode() + b"\n")
                await child.stdin.drain()
                # A matching tag at another branch must not affect this phone.
                async def exchange(prompt, answer, cashier, sale=None):
                    self.assertEqual((await child.stdout.readline()).strip(), prompt)
                    operation = await asyncio.to_thread(self.checkout, cashier, sale)
                    child.stdin.write(answer + b"\n")
                    await child.stdin.drain()
                    return operation

                await exchange(b"other", b"isolated", "bcash")
                sale = await exchange(b"sell", b"sold", "acash")
                await exchange(b"return", b"restored", "acash", sale)
                # Preserve the sold-out precondition for the cold start check.
                await exchange(b"resell", b"sold", "acash")
                child.stdin.close()
                self.assertEqual((await child.stdout.readline()).strip(), b"done")
                self.assertEqual(await child.wait(), 0)
                state = await asyncio.to_thread(
                    self.call, "a0", "/device/active-fitting", version=2
                )
                self.assertEqual(state.json(), {"active": None})
            finally:
                if child is not None and child.returncode is None:
                    child.kill()
                    await child.wait()
                server.should_exit = True
                await serving


if __name__ == "__main__":
    suite = unittest.TestSuite(
        [Phone("test_manual_phone"), Phone("test_two_view_waist_is_not_manual")]
    )
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
