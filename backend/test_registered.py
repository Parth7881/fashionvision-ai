"""Independent synthetic rig fixtures. No hardware and no raw camera recordings."""

import copy
import json
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

import test_station as t
from fashion_api import registered as reg
from fashion_api.camera import DepthAnalysis
from fashion_api.instrument import Grid, Instrument

TIMES = [10**12 + n * 100_000_000 for n in range(4)]


def rig(v):
    return reg.Installation(
        store=v.store,
        device=v.device,
        profile=v.profile,
        lens="test-lens",
        build="test-build",
        forward=reg.Source(
            instrument="near",
            calibration=uuid4(),
            path="/private/near",
            range_bound_mm=1,
        ),
        reverse=reg.Source(
            instrument="far", calibration=uuid4(), path="/private/far", range_bound_mm=1
        ),
        baseline_mm=3400,
        baseline_error_mm=1,
        registration_error_mm=1,
        site_limit_mm=1,
        max_clock_delta_ns=100000,
    )


def packets(r, v, frames_in=None):
    utc = time.time_ns() - 300_000_000
    result = []
    for source in [r.forward, r.reverse]:
        frames = []
        for i, f in enumerate(t.samples() if frames_in is None else frames_in):
            item = {
                "pose": "front" if i < 2 else "side",
                "utc_ns": utc + i * 100_000_000,
            }
            for label, y in (("chest", 0), ("waist", 260)):
                mm = f[label][0] if source == r.forward else r.baseline_mm - f[label][1]
                item[label] = {"x": 0, "y": y, "pixels": [[mm, 240] for _ in range(25)]}
            if source == r.forward:
                item.update(spans=f["spans"], exposure_ns=TIMES[i])
            frames.append(item)
        result.append(
            {
                "visit": v.model_dump(mode="json"),
                "instrument": source.instrument,
                "calibration": str(source.calibration),
                "lens": "test-lens",
                "build": "test-build",
                "frames": frames,
            }
        )
    return result


def raw(p):
    return json.dumps(p, separators=(",", ":")).encode()


def grid(frame):
    # Independent, padded little-endian optical-z planes and confidence.
    z = bytearray(17 * 22)
    score = bytearray(17 * 12)
    for row in range(17):
        site = frame["chest" if row < 8 else "waist"]
        for col in range(9):
            index = 22 * row + col * 2
            z[index : index + 2] = site["pixels"][0][0].to_bytes(2, "little")
            score[12 * row + col] = 242
    return Grid(9, 17, 22, memoryview(z), 12, memoryview(score))


def header_for(data):
    return reg.Header.model_validate(
        {key: value for key, value in data.items() if key != "frames"}
    )


def submit(run, frame):
    ns = frame["utc_ns"]
    return run.add(
        grid(frame),
        pose=frame["pose"],
        utc_ns=ns,
        depth_ns=ns,
        confidence_ns=ns,
        chest=(4, 4, 0, 0),
        waist=(4, 12, 0, 260),
        spans=frame.get("spans"),
        exposure_ns=frame.get("exposure_ns"),
    )


def acquire(r, v, role, data):
    driver = Instrument(r, role)
    try:
        with driver.capture(header_for(data)) as run:
            for i, frame in enumerate(data["frames"]):
                finished = submit(run, frame)
                if finished != (i == 3):
                    raise AssertionError("Partial publication")
        a, b = t.station.socket.socketpair()
        with a, b:
            a.settimeout(1)
            a.sendall(v.model_dump_json().encode() + b"\n")
            driver.respond(b)
            b.shutdown(t.station.socket.SHUT_WR)
            return b"".join(iter(lambda: a.recv(2048), b""))
    finally:
        driver.close()


class Contract(unittest.TestCase):
    def setUp(self):
        self.v = t.visit()
        self.r = rig(self.v)
        self.a, self.b = packets(self.r, self.v)

    def test_abort_before_last_callback(self):
        for role, data in (("forward", self.a), ("reverse", self.b)):
            with self.subTest(role=role):
                driver = Instrument(self.r, role)
                self.addCleanup(driver.close)
                with driver.capture(header_for(data)) as pending:
                    for frame in data["frames"][:3]:
                        self.assertFalse(submit(pending, frame))
                    driver.cancel(self.v)
                    with self.assertRaises(ValueError):
                        submit(pending, data["frames"][3])
                    self.assertTrue(pending.closed)
                    self.assertFalse(pending.frames)
                with self.assertRaises(TimeoutError):
                    driver.read(self.v)

    def test_abort_is_scoped_and_old_callback_cannot_kill_retry(self):
        driver = Instrument(self.r, "forward")
        self.addCleanup(driver.close)
        header = header_for(self.a)
        with driver.capture(header) as old:
            submit(old, self.a["frames"][0])
            driver.cancel(t.visit())
            self.assertFalse(old.closed)
            driver.cancel(self.v)
            self.assertFalse(old.frames)
            with driver.capture(header) as new:
                with self.assertRaises(ValueError):
                    submit(old, self.a["frames"][1])
                for i, frame in enumerate(self.a["frames"]):
                    self.assertEqual(submit(new, frame), i == 3)
            self.assertTrue(driver.read(self.v))
            driver.cancel(self.v)
            with self.assertRaises(TimeoutError):
                driver.read(self.v)

    def test_registration_before_capture_and_shutdown(self):
        driver = Instrument(self.r, "forward")
        self.addCleanup(driver.close)
        with self.assertRaises(ValueError):
            driver.capture(header_for(self.b))
        header = header_for(self.a)
        with driver.capture(header) as run:
            submit(run, self.a["frames"][0])
            with self.assertRaises(ValueError):
                driver.capture(header)
            driver.close()
            self.assertTrue(run.closed)
            self.assertFalse(run.frames)
            with self.assertRaises(ValueError):
                driver.capture(header)

    def test_replayed_primary_clock_inside_utc_tolerance(self):
        # Different triggers one millisecond apart cannot share an exposure,
        # even if the permitted clock disagreement is greater than 1 ms.
        self.r.max_clock_delta_ns = 2_000_000
        for stream in (self.a, self.b):
            frames = stream["frames"]
            frames[1]["utc_ns"] = frames[0]["utc_ns"] + 1_000_000
        self.a["frames"][1]["exposure_ns"] = TIMES[0]
        with self.assertRaises(ValueError):
            self.r.assemble(self.v, raw(self.a), raw(self.b))

    def test_lost_callback_timeout_and_rearm(self):
        driver = Instrument(self.r, "forward")
        self.addCleanup(driver.close)
        header = header_for(self.a)
        with driver.capture(header) as stale:
            submit(stale, self.a["frames"][0])
            # Simulate the timer callback without sleeping one minute.
            stale.timer.function()
            self.assertTrue(stale.closed)
            self.assertFalse(stale.frames)
            with driver.capture(header) as current:
                stale.close()
                self.assertFalse(submit(current, self.a["frames"][0]))
                with (
                    patch("time.monotonic", return_value=current.deadline),
                    self.assertRaises(ValueError),
                ):
                    submit(current, self.a["frames"][1])
                self.assertFalse(current.frames)
        with self.assertRaises(TimeoutError):
            driver.read(self.v)

    def test_cancel_during_last_grid_read_clears_result_before_return(self):
        driver = Instrument(self.r, "forward")
        self.addCleanup(driver.close)
        entered, resume, cancelling = (threading.Event() for _ in range(3))
        original = Grid.patch

        def slow_read(g, site):
            entered.set()
            if not resume.wait(5):
                raise TimeoutError("stalled test")
            return original(g, site)

        def cancel():
            cancelling.set()
            driver.cancel(self.v)

        with driver.capture(header_for(self.a)) as run:
            for frame in self.a["frames"][:3]:
                submit(run, frame)
            with (
                patch.object(Grid, "patch", slow_read),
                ThreadPoolExecutor(2) as workers,
            ):
                final = workers.submit(submit, run, self.a["frames"][3])
                try:
                    self.assertTrue(entered.wait(5))
                    stop = workers.submit(cancel)
                    self.assertTrue(cancelling.wait(5))
                finally:
                    resume.set()
                self.assertTrue(final.result(timeout=5))
                stop.result(timeout=5)
            self.assertTrue(run.closed)
            self.assertFalse(run.frames)
        with self.assertRaises(TimeoutError):
            driver.read(self.v)

    def test_partial_queue_capacity_and_failed_timer(self):
        driver = Instrument(self.r, "reverse")
        self.addCleanup(driver.close)
        header = header_for(self.b)
        with (
            patch("threading.Timer.start", side_effect=RuntimeError("resource limit")),
            self.assertRaises(RuntimeError),
        ):
            driver.capture(header)
        # Avoid spawning real timer threads for this deterministic admission check.
        with patch("threading.Timer.start"):
            runs = []
            for _ in range(32):
                header.visit.fitting = uuid4()
                runs.append(driver.capture(header))
            header.visit.fitting = uuid4()
            with self.assertRaises(ValueError):
                driver.capture(header)
            runs[0].close()
            driver.capture(header)
        driver.close()
        self.assertTrue(all(run.closed for run in runs))

    def test_raw_packet_cannot_bypass_cancel(self):
        driver = Instrument(self.r, "forward")
        self.addCleanup(driver.close)
        driver.cancel(self.v)
        with self.assertRaises(ValueError):
            driver.publish(raw(self.a))
        with self.assertRaises(TimeoutError):
            driver.read(self.v)

    def test_exposure_gap_limits_match_camera(self):
        for slot, limit in enumerate((2500, 25000, 2500)):
            for delta in (0, 1):
                with self.subTest(slot=slot, delta=delta):
                    rec = copy.deepcopy(self.a)
                    for f in rec["frames"][slot + 1 :]:
                        f["exposure_ns"] += (limit - 100) * 1_000_000 + delta
                    if delta:
                        with self.assertRaises(ValueError):
                            reg.Forward.model_validate_json(raw(rec), strict=True)
                    else:
                        reg.Forward.model_validate_json(raw(rec), strict=True)

    def test_exact_recovery_and_error_budget(self):
        self.a["frames"][0]["chest"]["pixels"][0] = [0, 0]
        payload = self.r.assemble(self.v, raw(self.a), raw(self.b))
        actual = t.station.Report.model_validate_json(payload, strict=True)
        self.assertEqual(actual.axis_bound_mm, 3)
        for i, f in enumerate((*actual.front, *actual.side)):
            self.assertEqual(f.exposure_ns, TIMES[i])
            for key in ("chest", "waist"):
                self.assertEqual(list(getattr(f, key)), t.samples()[i][key])

    def test_sensor_failure_destroys_partial_capture(self):
        driver = Instrument(self.r, "forward")
        self.addCleanup(driver.close)
        header = reg.Header.model_validate(
            {key: value for key, value in self.a.items() if key != "frames"}
        )
        f = self.a["frames"][0]
        g = grid(f)
        with driver.capture(header) as run:
            ns = f["utc_ns"]
            args = {
                "pose": "front",
                "utc_ns": ns,
                "depth_ns": ns,
                "confidence_ns": ns,
                "chest": (4, 4, 0, 0),
                "waist": (4, 12, 0, 260),
                "exposure_ns": TIMES[0],
                "spans": f["spans"],
            }
            self.assertFalse(run.add(g, **args))
            with self.assertRaises(ValueError):
                run.add(g, **(args | {"utc_ns": ns + 100, "depth_ns": ns + 100}))
            self.assertTrue(run.closed)
            self.assertFalse(run.frames)
        with self.assertRaises(TimeoutError):
            driver.read(self.v)
        with self.assertRaises(ValueError):
            g.patch((1, 1, 0, 0))
        g.score[12 * 4 + 4] = 0
        with self.assertRaises(ValueError):
            g.patch((4, 4, 0, 0))

    def test_most_uncertain_surface_controls_wall_check(self):
        self.r.reverse.range_bound_mm = 7
        self.assertEqual(self.r.bound(), 9)

    def test_bad_sources_do_not_cross_boundary(self):
        for path, value in [
            (["lens"], "different"),
            (["visit", "revision"], 2),
            (["instrument"], "near"),
            (["calibration"], str(self.r.forward.calibration)),
            (["frames", 0, "utc_ns"], self.b["frames"][0]["utc_ns"] - 1),
            (["frames", 2, "pose"], "front"),
            (["frames", 0, "waist", "x"], 2),
            (["frames", 3, "chest", "pixels", 12], [1520, 191]),
            (["frames", 0, "waist", "pixels", 3], [1801, 255]),
            (["frames", 0, "waist", "pixels"], [[1720, 255]] * 17 + [[0, 0]] * 8),
            (["frames", 1, "exposure_ns"], 42),
            (["extra"], "test"),
        ]:
            with self.subTest(path=path):
                b = copy.deepcopy(self.b)
                obj = b
                for key in path[:-1]:
                    obj = obj[key]
                obj[path[-1]] = value
                with self.assertRaises(ValueError):
                    self.r.assemble(self.v, raw(self.a), raw(b))
        self.a["frames"][3]["exposure_ns"] += 100001
        with self.assertRaises(ValueError):
            self.r.assemble(self.v, raw(self.a), raw(self.b))

    def test_no_mode_mix_or_duplicate_sensor(self):
        for option in ("FV_TRIAL_STATION", "FV_DEPTH_SOCKET"):
            with self.assertRaises(ValueError):
                t.station.configure({option: "other", "FV_DEPTH_RIG": "/config"})
        self.r.reverse.path = self.r.forward.path
        with self.assertRaises(ValueError):
            self.r.bound()

    def test_private_config_endpoint_and_common_deadline(self):
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rig.json"
            path.write_bytes(raw([self.r.model_dump(mode="json")]))

            class Local:
                def lstat(self):
                    return SimpleNamespace(
                        st_mode=0o100600, st_uid=55, st_size=path.stat().st_size
                    )

                def read_bytes(self):
                    return path.read_bytes()

            with (
                patch.object(t.station, "private_path", return_value=Local()),
                patch.object(reg.os, "geteuid", return_value=55, create=True),
            ):
                station = t.station.configure({"FV_DEPTH_RIG": str(path)})
            self.assertTrue(station.require_registered)
            with (
                patch.object(reg, "_endpoint", return_value=(42, 1)),
                self.assertRaises(ValueError),
            ):
                station.read(self.v)
            with (
                patch.object(reg, "_endpoint", side_effect=[(1, 2), (1, 3)]),
                patch.object(
                    t.station, "_read_socket", side_effect=[raw(self.a), raw(self.b)]
                ) as reader,
            ):
                self.assertEqual(
                    station.read(self.v),
                    self.r.assemble(self.v, raw(self.a), raw(self.b)),
                )
                first, second = reader.call_args_list
                self.assertEqual(first.kwargs["deadline"], second.kwargs["deadline"])
                self.assertEqual(first.args, (self.r.forward.path, self.v))
                self.assertEqual(second.args, (self.r.reverse.path, self.v))


class Integration(t.Installed):
    def mode(self, bound=3):
        self.retire()
        self.profile = uuid4()
        with t.psycopg.connect(**self.admin) as c:
            c.execute(
                """INSERT INTO fv.station_profile(store_id,device_id,id,station,lens,build,axis_error_mm,valid_from,valid_until)
            VALUES (%s,%s,%s,%s,'test-lens','test-build',%s,now()-interval '1 minute',now()+interval '10 minutes')""",
                (self.shop, self.phone, self.profile, t.PROFILE, bound),
            )

        def read(v):
            self.calls += 1
            r = rig(v)
            a, b = packets(r, v, self.frames)
            return r.assemble(
                v, acquire(r, v, "forward", a), acquire(r, v, "reverse", b)
            )

        self.app = t.create_app(
            self.db,
            t.secrets.token_bytes(32),
            camera_station=t.station.Station(read, require_registered=True),
            outfits=True,
        )
        self.payload.update(source="two_view_depth_v2", exposures_ns=TIMES.copy())
        time.sleep(0.35)

    def test_verified_to_display(self):
        self.mode()
        looks = self.published(DepthAnalysis(**self.payload))
        self.assertEqual({i[-1] for i in looks[0]}, {"M", "32"})
        self.assertEqual(
            self.phone_v2(self.endpoint, self.payload)["rules_version"],
            "camera-depth-v2",
        )
        self.assertEqual(self.calls, 1)

    def test_verified_outfit(self):
        self.mode()
        response = self.phone_v2(
            self.base + "/camera-outfit-recommendations",
            self.payload
            | {"preferences": {"preferred": [], "colours": [], "colour_opt_in": False}},
        )
        self.assertEqual(response["rules_version"], "camera-depth-v2")
        self.assertGreater(response["look_count"], 0)

    def test_wrong_exposure_or_downgrade(self):
        old = self.payload.copy()
        self.mode()
        self.phone_v2(self.endpoint, old, 403)
        self.assertEqual(self.calls, 0)
        for times in (
            TIMES[::-1],
            TIMES[:3],
            [True, *TIMES[1:]],
            [stamp + 1 for stamp in TIMES],
        ):
            self.phone_v2(self.endpoint, self.payload | {"exposures_ns": times}, 422)
        self.assertEqual(self.calls, 1)
        self.app = t.create_app(
            self.db, t.secrets.token_bytes(32), camera_station=t.PROFILE
        )
        self.phone_v2(self.endpoint, self.payload, 403)

    def test_excess_uncertainty(self):
        self.mode(bound=2)
        self.phone_v2(self.endpoint, self.payload, 422)


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(
        [
            loader.loadTestsFromTestCase(Contract),
            *(
                Integration(name)
                for name in vars(Integration)
                if name.startswith("test_")
            ),
        ]
    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
