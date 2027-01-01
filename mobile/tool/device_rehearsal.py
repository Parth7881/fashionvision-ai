"""Run a no-camera fitting on one USB Android phone with synthetic stock only.

Use --prepare for an isolated SDK build workspace or --run for the supervised
trial. No cloud, production auth session, user inputs or real stock involved.
"""

import argparse
import base64
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend/.deps"))

import uvicorn
from signed_fixture import SignedPhone
from usb_pilot import _certificate

MOBILE = ROOT / "mobile"
PACKAGE = "ai.fashionvision.fittingcheck.debug"
SDK = ROOT / "tmp/flutter/bin/flutter.bat"
ADB = ROOT / "tmp/android-sdk/platform-tools/adb.exe"


def replace_once(path, old, new):
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise ValueError("Unexpected rehearsal source layout")
    path.write_text(text.replace(old, new), encoding="utf-8")


def prepare(folder):
    # Never target a real application ID, signing identity or store build tree.
    for part in ("lib", "assets", "android/app/src", "android/gradle"):
        shutil.copytree(MOBILE / part, folder / part)
    for part in (
        "pubspec.yaml",
        "pubspec.lock",
        "android/app/build.gradle.kts",
        "android/gradle.properties",
        "android/build.gradle.kts",
        "android/settings.gradle.kts",
        "android/gradlew",
        "android/gradlew.bat",
    ):
        shutil.copyfile(MOBILE / part, folder / part)
    replace_once(
        folder / "pubspec.yaml",
        "dev_dependencies:\n",
        "dev_dependencies:\n  integration_test:\n    sdk: flutter\n",
    )
    gradle = folder / "android/app/build.gradle.kts"
    replace_once(
        gradle,
        'applicationId = "ai.fashionvision.store"',
        'applicationId = "ai.fashionvision.fittingcheck"',
    )
    replace_once(gradle, '"FashionVision.AI"', '"FV Test Only"')
    # Fresh trial builds cannot benefit from Kotlin incremental caches. On
    # Windows the plugin can keep dirty-sources.txt locked across workers.
    properties = folder / "android/gradle.properties"
    with properties.open("a", encoding="utf-8") as out:
        out.write(
            "\nkotlin.incremental=false\nkotlin.compiler.execution.strategy=in-process\n"
        )
    manifest = folder / "android/app/src/main/AndroidManifest.xml"
    if "android.permission.CAMERA" in manifest.read_text():
        raise ValueError("This rehearsal cannot access a camera")
    (folder / "integration_test").mkdir()
    shutil.copyfile(
        MOBILE / "tool/device_rehearsal.dart.in",
        folder / "integration_test/fitting_test.dart",
    )
    print("Isolated Flutter workspace", folder.name, flush=True)
    flutter(folder, ["pub", "get", "--offline"])


def flutter(folder, args):
    try:
        result = subprocess.run(
            [SDK, "--no-version-check", *args], cwd=folder, timeout=420, check=False
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("Flutter rehearsal timed out") from None
    if result.returncode:
        raise RuntimeError("Flutter step failed")


def adb(*args, timeout=15):
    return subprocess.run(
        [ADB, "-d", *args], capture_output=True, text=True, check=True, timeout=timeout
    ).stdout.strip()


def on_device(folder):
    manifests = list(
        (folder / "build/app/intermediates/merged_manifests/debug").rglob(
            "AndroidManifest.xml"
        )
    )
    if len(manifests) != 1:
        raise RuntimeError("Missing unique merged manifest")
    content = manifests[0].read_text(encoding="utf-8")
    if f'package="{PACKAGE}"' not in content or "android.permission.CAMERA" in content:
        raise RuntimeError("Unexpected app or camera permission")
    apk = folder / "build/app/outputs/flutter-apk/app-debug.apk"
    if adb("shell", "pm", "list", "packages", "--user", "0", PACKAGE):
        raise RuntimeError("Will not replace existing fitting check")
    if "Success" not in adb("install", "--user", "0", str(apk), timeout=90):
        raise RuntimeError("Isolated install failed")
    try:
        print("Starting isolated device test", flush=True)
        adb(
            "shell",
            "am",
            "start",
            "--user",
            "0",
            "-n",
            PACKAGE + "/ai.fashionvision.store.MainActivity",
        )
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            time.sleep(2)
            try:
                verdict = adb("shell", "run-as", PACKAGE, "cat", "cache/fit-result")
            except subprocess.CalledProcessError:
                continue
            if verdict == "pass":
                return
            if re.fullmatch(
                r"fail-(fixture|manual|skip|boundary|complete)-[0-9]{1,2}(-[a-zA-Z]{1,20}){3}",
                verdict,
            ):
                raise RuntimeError(verdict)
        raise RuntimeError("No device verdict")
    finally:
        if "Success" not in adb("shell", "pm", "uninstall", "--user", "0", PACKAGE):
            raise RuntimeError("Temporary app cleanup failed")


class Trial:
    """One ephemeral test-device grant, accessible only inside this local fixture.
    The server supplies a synthetic phone session, never a staff credential.
    """

    def __init__(self, case):
        self.case = case
        self.used = False
        self.reads = 0
        self.finishes = 0

    async def __call__(self, scope, receive, send):
        path = scope["path"]
        if path == "/fixture" and scope["method"] == "GET" and not self.used:
            self.used = True
            await send(
                {
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [(b"cache-control", b"no-store")],
                }
            )
            await send(
                {
                    "type": "http.response.body",
                    "body": self.case.tokens["a0"].encode("ascii"),
                }
            )
            return
        # The store loads its catalogue through v1 even for v2 fittings.
        catalogue = path == "/v1/catalogue" and scope["method"] == "GET"
        if not catalogue and not path.startswith("/v2/"):
            await send({"type": "http.response.start", "status": 404, "headers": []})
            await send({"type": "http.response.body", "body": b""})
            return

        async def count(event):
            if event["type"] == "http.response.start":
                print("Test API", scope["method"], event["status"], flush=True)
            if event["type"] == "http.response.start" and 200 <= event["status"] < 300:
                if path.endswith("/shortlist"):
                    self.reads += 1
                if path.endswith("/finish"):
                    self.finishes += 1
            await send(event)

        await self.case.app(scope, receive, count)


def run(folder):
    if adb("get-state") != "device":
        raise RuntimeError("Connect one USB Android device")
    if adb("shell", "am", "get-current-user") != "0":
        raise RuntimeError("Use the primary profile for the supervised rehearsal")
    if adb("shell", "pm", "list", "packages", "--user", "0", PACKAGE):
        raise RuntimeError("Existing rehearsal package found, will not replace it")
    with (
        tempfile.TemporaryDirectory(dir=ROOT / "tmp") as private,
        socket.socket() as sock,
    ):
        cert, key, public = _certificate(Path(private))
        case = SignedPhone("setUp")
        case.setUp()
        case.receive("rehearsal-top", case.shirt)
        case.receive("rehearsal-bottom", case.pant)
        case.adjacent_shirt()
        trial = Trial(case)
        config = uvicorn.Config(
            trial,
            host="127.0.0.1",
            access_log=False,
            log_level="error",
            log_config=None,
            lifespan="off",
            http="h11",
            ws="none",
            proxy_headers=False,
            ssl_certfile=str(cert),
            ssl_keyfile=str(key),
        )
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(config)
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        tunnel = f"tcp:{port}"
        mapped = False
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("Fixture server failed")
                time.sleep(0.05)
            # Only the public trust anchor and loopback port go to the test APK.
            flutter(
                folder,
                [
                    "build",
                    "apk",
                    "--debug",
                    "--target-platform=android-arm64",
                    "--no-pub",
                    "--dart-define=INTEGRATION_TEST_SHOULD_REPORT_RESULTS_TO_NATIVE=false",
                    "--dart-define=FV_PORT=" + str(port),
                    "--dart-define=FV_CERT=" + base64.b64encode(public).decode("ascii"),
                    "--target=integration_test/fitting_test.dart",
                ],
            )
            adb("reverse", "--no-rebind", tunnel, tunnel)
            mapped = True
            on_device(folder)
            state = case.fitting_state()
            if (
                not trial.used
                or trial.finishes != 3
                or trial.reads < 3
                or state["ended"] != 3
                or any(value for name, value in state.items() if name != "ended")
            ):
                raise RuntimeError("Missing visits or failed cleanup")
            print(
                "Phone visits",
                trial.finishes,
                "shortlist reads",
                trial.reads,
                "cleanup",
                state,
            )
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            if mapped and any(
                line.split()[-2:] == [tunnel, tunnel]
                for line in adb("reverse", "--list").splitlines()
            ):
                adb("reverse", "--remove", tunnel)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--run", action="store_true")
    args = cli.parse_args()
    if args.prepare:
        prepare(Path(tempfile.mkdtemp(prefix="fit45-", dir=ROOT / "tmp")))
    else:
        with tempfile.TemporaryDirectory(prefix="fit45-", dir=ROOT / "tmp") as tmp:
            work = Path(tmp)
            prepare(work)
            SignedPhone.setUpClass()
            try:
                run(work)
            finally:
                SignedPhone.doClassCleanups()
