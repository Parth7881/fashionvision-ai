"""Focused checks for the supervised trial aid: the ASGI wrap and the revoke helper."""

import asyncio
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [
    str(Path(__file__).resolve().parent),
    str(ROOT / "backend"),
    str(ROOT / "backend" / ".deps"),
]

import psycopg
import test_api  # the module, so discovery never collects the imported fixture
import usb_trial


class Echo:
    """Minimal ASGI application standing in for the pilot."""

    def __init__(self, status=200, log=None):
        self.status = status
        self.calls = 0
        self.log = log if log is not None else []

    async def __call__(self, scope, receive, send):
        self.calls += 1
        self.log.append("app")
        await send({"type": "http.response.start", "status": self.status, "headers": []})
        await send({"type": "http.response.body", "body": b"{}"})


class TrialCase(unittest.TestCase):
    def setUp(self):
        folder = Path(tempfile.mkdtemp(prefix="fv-trial-"))
        self.addCleanup(shutil.rmtree, folder, True)
        for name, value in [
            ("TMP", folder),
            ("ARM", folder / "arm"),
            ("UNAVAILABLE", folder / "unavailable"),
            ("EVENTS", folder / "events"),
        ]:
            patch = mock.patch.object(usb_trial, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.app = Echo()
        self.trial = usb_trial.Trial(self.app, None, uuid4(), uuid4())
        self.trial.reset()

    def arm(self, word):
        usb_trial.ARM.write_text(word, encoding="ascii")

    def events(self):
        text = usb_trial.EVENTS.read_text(encoding="ascii")
        return [line.split(" ", 1)[1] for line in text.splitlines()]

    def call(self, method, path):
        pending = [{"type": "http.request", "body": b"", "more_body": False}]
        sent = []

        async def receive():
            return pending.pop(0) if pending else {"type": "http.disconnect"}

        async def send(message):
            sent.append(message)

        scope = {"type": "http", "method": method, "path": path, "headers": []}
        asyncio.run(self.trial(scope, receive, send))
        return sent

    def no_database(self):
        for name in ("devices", "device_row", "revoke_device"):
            patch = mock.patch.object(usb_trial, name, mock.DEFAULT)
            patch.start()
            self.addCleanup(patch.stop)
        usb_trial.devices.return_value = set()
        usb_trial.device_row.return_value = None

    def test_unknown_path_is_untouched(self):
        self.assertEqual(self.call("GET", "/v2/health")[0]["status"], 200)
        self.assertEqual(self.events(), ["trial ready"])

    def test_endpoint_vocabulary(self):
        cases = {
            ("POST", "/v2/devices/enrol"): "enrol",
            ("POST", f"/v2/devices/{uuid4()}/owner-logout"): "logout",
            ("GET", "/v2/device/active-fitting"): "active",
            ("POST", "/v2/fittings"): "fitting",
            ("GET", "/v2/devices/enrol"): None,
        }
        for (method, path), name in cases.items():
            scope = {"type": "http", "method": method, "path": path}
            self.assertEqual(usb_trial._endpoint(scope), name, path)

    def test_quiet_run_records_status_only(self):
        self.no_database()
        self.call("POST", "/v2/fittings")
        self.assertEqual(self.app.calls, 1)
        self.assertEqual(self.events()[-1], "fitting 200")

    def test_abandon_delays_the_committed_response(self):
        self.no_database()
        device = uuid4()
        usb_trial.devices.side_effect = [set(), {device}]
        self.arm("abandon")
        with mock.patch.object(usb_trial, "ABANDON_DELAY", 0.05):
            sent = self.call("POST", "/v2/devices/enrol")
        self.assertEqual(sent[0]["status"], 200)
        self.assertFalse(usb_trial.ARM.exists())
        self.assertEqual(self.trial.latest, device)
        events = self.events()
        self.assertLess(events.index("enrol delay start"), events.index("enrol 200"))
        self.assertIn("device tracked", events)

    def test_abandon_is_one_shot(self):
        self.no_database()
        self.arm("abandon")
        with mock.patch.object(usb_trial, "ABANDON_DELAY", 0.01):
            self.call("POST", "/v2/devices/enrol")
            self.call("POST", "/v2/devices/enrol")
        self.assertEqual(self.events().count("enrol delay start"), 1)

    def test_failed_response_is_not_delayed(self):
        self.no_database()
        self.trial.app = Echo(status=401)
        self.arm("abandon")
        with mock.patch.object(usb_trial, "ABANDON_DELAY", 5.0):
            self.call("POST", "/v2/devices/enrol")
        self.assertNotIn("enrol delay start", self.events())

    def test_expire_delays_only_the_first_active(self):
        self.no_database()
        self.arm("expire")
        with mock.patch.object(usb_trial.Trial, "_shorten", lambda self: True):
            self.call("POST", "/v2/devices/enrol")
            with mock.patch.object(usb_trial, "ACTIVE_DELAY", 0.05):
                self.call("GET", "/v2/device/active-fitting")
                self.call("GET", "/v2/device/active-fitting")
        self.assertEqual(self.events().count("active delay start"), 1)
        self.assertIsNone(self.trial.busy)

    def test_expire_falls_back_when_the_window_cannot_move(self):
        self.no_database()
        self.arm("expire")
        with mock.patch.object(usb_trial.Trial, "_shorten", lambda self: False):
            self.call("POST", "/v2/devices/enrol")
            with mock.patch.object(usb_trial, "ACTIVE_DELAY", 5.0):
                self.call("GET", "/v2/device/active-fitting")
        self.assertNotIn("active delay start", self.events())
        self.assertIsNone(self.trial.busy)

    def test_revoke_commits_before_the_request_is_served(self):
        self.no_database()
        order = []
        self.trial.app = Echo(status=401, log=order)
        self.trial.latest = uuid4()
        usb_trial.revoke_device.side_effect = lambda *a: order.append("revoke")
        self.arm("revoke")
        sent = self.call("POST", "/v2/fittings")
        self.assertEqual(order, ["revoke", "app"])
        self.assertEqual(sent[0]["status"], 401)
        self.assertEqual(self.events()[-1], "fitting 401")

    def test_outage_answers_503_without_the_application(self):
        self.no_database()
        self.arm("retry")
        sent = self.call("POST", "/v2/fittings")
        self.assertEqual(sent[0]["status"], 503)
        self.assertEqual(self.app.calls, 0)
        self.assertEqual(self.call("GET", "/v2/device/active-fitting")[0]["status"], 503)
        usb_trial.UNAVAILABLE.unlink()
        self.assertEqual(self.call("POST", "/v2/fittings")[0]["status"], 200)
        self.assertEqual(self.app.calls, 1)

    def test_evidence_stays_sanitised(self):
        usb_trial._record("fitting 401 Bearer ey.J0/x?id=" + str(uuid4()))
        line = self.events()[-1]
        self.assertIsNone(usb_trial.WORD.search(line))
        self.assertLessEqual(len(line), 64)

    def test_startup_clears_stale_control_files(self):
        self.arm("revoke")
        usb_trial.UNAVAILABLE.touch()
        self.trial.reset()
        self.assertFalse(usb_trial.ARM.exists())
        self.assertFalse(usb_trial.UNAVAILABLE.exists())
        self.assertEqual(self.events(), ["trial ready"])

    def test_wrap_requires_the_opt_in(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            self.assertIs(usb_trial.wrap(self.app, None, uuid4(), uuid4()), self.app)
        with mock.patch.dict("os.environ", {"FV_USB_TRIAL": "1"}):
            self.assertIsInstance(
                usb_trial.wrap(self.app, None, uuid4(), uuid4()), usb_trial.Trial
            )


class RevokeChecks(unittest.TestCase):
    """The revoke helper against a real cluster, not a stub."""

    @classmethod
    def setUpClass(cls):
        test_api.ApiChecks.setUpClass()
        cls.addClassCleanup(test_api.ApiChecks.doClassCleanups)

    def setUp(self):
        self.case = test_api.ApiChecks("setUp")
        self.case.setUp()
        self.owner = uuid4()
        with psycopg.connect(**self.case.admin, autocommit=True) as c:
            c.execute(
                "INSERT INTO fv.membership(store_id,account_id,staff_role) VALUES (%s,%s,'owner')",
                (self.case.shop, self.owner),
            )

    def test_seeded_devices_are_never_tracked(self):
        found = usb_trial.devices(self.case.admin, self.case.shop)
        self.assertEqual(found, set(), "only a real enrolment sets renew_until")

    def test_owner_transaction_revokes_one_device(self):
        with psycopg.connect(**self.case.admin) as c:
            row = c.execute(
                "SELECT id FROM fv.device WHERE store_id=%s LIMIT 1", (self.case.shop,)
            ).fetchone()
        self.assertIsNotNone(row, "the fixture seeds at least one device")
        usb_trial.revoke_device(self.case.db, self.case.shop, self.owner, row[0])
        after = usb_trial.device_row(self.case.admin, self.case.shop, row[0])
        self.assertIsNotNone(after, "the owner can read the device back")
        state = usb_trial._column(after, usb_trial.REVOKED_COLUMNS)
        self.assertIsNot(
            state, usb_trial._ABSENT, "pin the real revocation column of fv.device"
        )
        self.assertTrue(usb_trial._marked(state), "fv.revoke_device left the row live")


if __name__ == "__main__":
    unittest.main()
