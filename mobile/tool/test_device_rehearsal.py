"""Offline checks for the temporary USB test host, no device needed."""

import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import call, patch

from device_rehearsal import PACKAGE, Trial, on_device


class DeviceBoundary(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.folder = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.manifest = (
            self.folder
            / "build/app/intermediates/merged_manifests/debug/AndroidManifest.xml"
        )
        self.manifest.parent.mkdir(parents=True)
        self.content = f'<manifest package="{PACKAGE}"/>'
        self.manifest.write_text(self.content)
        self.adb = stack.enter_context(patch("device_rehearsal.adb"))
        stack.enter_context(patch("device_rehearsal.time.sleep"))

    def test_reject_camera_or_wrong_app_before_adb(self):
        for content in (
            self.content.replace(PACKAGE, "ai.fashionvision.store.debug"),
            self.content.replace(
                "/>", '><uses-permission name="android.permission.CAMERA"/></manifest>'
            ),
        ):
            self.manifest.write_text(content)
            with self.assertRaisesRegex(RuntimeError, "Unexpected app"):
                on_device(self.folder)
        self.adb.assert_not_called()

    def test_existing_package_stays_untouched(self):
        self.adb.return_value = "package:" + PACKAGE
        with self.assertRaisesRegex(RuntimeError, "replace existing"):
            on_device(self.folder)
        self.adb.assert_called_once_with(
            "shell", "pm", "list", "packages", "--user", "0", PACKAGE
        )

    def test_failure_still_removes_only_new_trial(self):
        self.adb.side_effect = [
            "",
            "Success",
            "",
            "fail-boundary-29-hit-input-null",
            "Success",
        ]
        with self.assertRaisesRegex(RuntimeError, "fail-boundary"):
            on_device(self.folder)
        self.assertEqual(
            self.adb.call_args, call("shell", "pm", "uninstall", "--user", "0", PACKAGE)
        )


class Rehearsal(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        async def app(scope, receive, send):
            await send({"type": "http.response.start", "status": self.status})
            await send({"type": "http.response.body", "body": b""})

        self.status = 200
        self.host = Trial(SimpleNamespace(tokens={"a0": "dummy"}, app=app))

    async def visit(self, path, method="GET"):
        replies = []

        async def send(event):
            replies.append(event)

        await self.host({"type": "http", "method": method, "path": path}, None, send)
        return replies

    async def test_only_one_dummy_grant(self):
        for path, method in (
            ("/fixture", "POST"),
            ("/v1/catalogue", "POST"),
            ("/v1/catalogue/", "GET"),
            ("/fixture/", "GET"),
        ):
            self.assertEqual((await self.visit(path, method))[0]["status"], 404)
        first = await self.visit("/fixture")
        self.assertEqual(first[1]["body"], b"dummy")
        self.assertIn((b"cache-control", b"no-store"), first[0]["headers"])
        second = await self.visit("/fixture")
        self.assertEqual(second[0]["status"], 404)
        self.assertFalse(second[1]["body"])

    async def test_stores_still_load_catalogue_through_v1(self):
        self.assertEqual((await self.visit("/v1/catalogue"))[0]["status"], 200)
        self.assertEqual((self.host.reads, self.host.finishes), (0, 0))

    async def test_failed_requests_cannot_pass_visit_counts(self):
        for self.status in (401, 404, 409, 503):
            await self.visit("/v2/fittings/a/shortlist")
            await self.visit("/v2/fittings/a/finish", "POST")
        self.assertEqual((self.host.reads, self.host.finishes), (0, 0))
        self.status = 200
        await self.visit("/v2/fittings/a/shortlist")
        self.status = 204
        await self.visit("/v2/fittings/a/finish", "POST")
        self.assertEqual((self.host.reads, self.host.finishes), (1, 1))


if __name__ == "__main__":
    unittest.main()
