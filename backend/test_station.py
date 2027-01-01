"""Independent synthetic observations, HTTP and isolated PostgreSQL roles."""

import json
import math
import secrets
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent / ".deps"))
import psycopg
import test_ranking_store as base
from fashion_api import manual, station, station_feed
from fashion_api.access import Failure
from fashion_api.camera import CameraAnalysis
from fashion_api.main import create_app

PROFILE = "2040,1820,1,12,500"
PLAN = ((1813, 1825), (1814, 1826), (1827, 1816), (1826, 1815))
DIM = ((360, 300), (260, 215))


def samples():
    frames = []
    for n, z in enumerate(PLAN):
        spans = [round(20400 * w / d) for w, d in zip(DIM[n // 2], z)]
        ends = [
            [round(d - t / 2), round(d + t / 2)] for d, t in zip(z, DIM[1 - n // 2])
        ]
        frames.append({"spans": spans, "chest": ends[0], "waist": ends[1]})
    return frames


def body_for(frames):
    return CameraAnalysis(
        station=PROFILE,
        source="two_view_v1",
        revision=1,
        front=[f["spans"] for f in frames[:2]],
        side=[f["spans"] for f in frames[2:]],
    )


def proof(visit, frames):
    end = time.time_ns() // 1000000
    data = [dict(f, at_ms=end - 3 + n) for n, f in enumerate(frames)]
    return {
        "visit": visit.model_dump(mode="json"),
        "lens": "test-lens",
        "build": "test-build",
        "front": data[:2],
        "side": data[2:],
    }


def visit():
    return station.Visit(
        store=uuid4(), device=uuid4(), profile=uuid4(), fitting=uuid4(), revision=1
    )


class Geometry(unittest.TestCase):
    def test_feed_scope_expiry_and_shutdown(self):
        v = visit()
        packet = json.dumps(proof(v, samples())).encode()
        feed = station_feed.Feed()
        self.addCleanup(feed.close)
        feed.publish(packet)
        with self.assertRaises(ValueError):
            feed.publish(packet)
        with self.assertRaises(TimeoutError):
            feed.read(visit())
        with (
            patch.object(
                station_feed.time, "monotonic", return_value=time.monotonic() + 6
            ),
            self.assertRaises(TimeoutError),
        ):
            feed.read(v)
        feed.cancel(v)
        with self.assertRaises(TimeoutError):
            feed.read(v)
        feed.publish(packet)
        feed.close()
        with self.assertRaises(TimeoutError):
            feed.read(v)
        with self.assertRaises(ValueError):
            feed.publish(packet)

    def test_feed_socket_pair(self):
        v = visit()
        packet = json.dumps(proof(v, samples())).encode()
        feed = station_feed.Feed()
        self.addCleanup(feed.close)
        feed.publish(packet)
        a, b = station.socket.socketpair()
        with a, b:
            a.settimeout(1)
            a.sendall(v.model_dump_json().encode() + b"\n")
            feed.respond(b)
            b.shutdown(station.socket.SHUT_WR)
            self.assertEqual(b"".join(iter(lambda: a.recv(512), b"")), packet)

    def test_analytic_and_different_ranges(self):
        data = samples()
        result = station.measured(
            body_for(data), PROFILE, station.Report(**proof(visit(), data)), 2
        )
        for key, w, d in [("chest", 360, 260), ("waist", 300, 215)]:
            # Ramanujan II independent of production integration.
            h = ((w - d) / (w + d)) ** 2
            expected = (
                math.pi * (w + d) / 20 * (1 + 3 * h / (10 + math.sqrt(4 - 3 * h)))
            )
            lo, hi = map(float, result[key])
            self.assertLess(lo, expected - 1)
            self.assertGreater(hi, expected + 1)
            self.assertLess(abs((lo + hi) / 2 - expected), 0.04)

    def test_invalid_geometry(self):
        for edges, code in [
            ([1850, 1850], "surface_invalid"),
            ([1800, 2070], "alignment_uncertain"),
            ([1650, 1976], "section_mismatch"),
        ]:
            data = samples()
            data[0]["chest"] = edges
            with self.assertRaises(Failure) as raised:
                station.measured(
                    body_for(data), PROFILE, station.Report(**proof(visit(), data)), 2
                )
            self.assertEqual(raised.exception.code, code)

    def test_config_cannot_mix(self):
        with self.assertRaises(ValueError):
            station.configure(
                {"FV_TRIAL_STATION": PROFILE, "FV_DEPTH_SOCKET": "/depth"}
            )
        with self.assertRaises(ValueError):
            station.configure({"FV_DEPTH_SOCKET": "relative"})
        self.assertIsNone(station.configure({}))

    def test_private_channel(self):
        v = visit()
        with (
            patch.object(station.socket, "AF_UNIX", 1, create=True),
            patch.object(station.socket, "socket") as factory,
        ):
            client = factory.return_value.__enter__.return_value
            client.recv.side_effect = [b"ab", b"cd", b""]
            self.assertEqual(station._read_socket("/test", v), b"abcd")
            self.assertEqual(
                json.loads(client.sendall.call_args[0][0]), v.model_dump(mode="json")
            )
            client.recv.side_effect = [b"x" * 4097]
            with self.assertRaises(ValueError):
                station._read_socket("/test", v)


class Installed(base.Store):
    def setUp(self):
        super().setUp()
        self.calls = 0
        self.alter = lambda x: None
        self.frames = samples()
        self.app = create_app(
            self.db,
            secrets.token_bytes(32),
            camera_station=station.Station(self.read),
            outfits=True,
        )
        self.start("full_set")
        self.endpoint = self.base + "/camera-recommendations"
        self.result_path = self.base + "/shortlist?revision=1&display_version=1"
        self.payload = body_for(self.frames).model_dump(mode="json")
        self.profile = uuid4()
        self.install_profile()

    def read(self, v):
        self.calls += 1
        p = proof(v, self.frames)
        self.alter(p)
        return json.dumps(p).encode()

    def install_profile(self):
        with psycopg.connect(**self.admin) as c:
            c.execute(
                """INSERT INTO fv.station_profile(store_id,device_id,id,station,lens,build,axis_error_mm,valid_from,valid_until)
                         VALUES (%s,%s,%s,%s,'test-lens','test-build',2,now()-interval '1 minute',now()+interval '10 minutes')""",
                (self.shop, self.phone, self.profile, PROFILE),
            )

    def retire(self):
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.station_profile SET revoked_at=now() WHERE id=%s",
                (self.profile,),
            )

    def test_depth_round_trip(self):
        actual = self.published(body_for(self.frames))
        self.assertTrue(actual)
        self.assertEqual({i[-1] for i in actual[0]}, {"M", "32"})
        rank = self.phone_v2(self.endpoint, self.payload)
        self.assertEqual(rank["rules_version"], station.VERSION)
        self.assertEqual(self.calls, 1)
        with manual.device(self.db, self.auth) as c:
            self.assertFalse(c.execute("SELECT * FROM fv.observation").fetchall())
        self.retire()
        self.phone_v2(self.endpoint, self.payload, 403)
        self.profile = uuid4()
        self.install_profile()
        self.phone_v2(self.endpoint, self.payload, 409)
        result = self.phone_v2(self.result_path)
        for i in result["looks"][0]["items"]:
            self.assertIsNone(i["recommended_size"])
            self.assertEqual(i["fit_status"], "fit_unconfirmed")
        self.phone_v2(self.base + "/finish", {"revision": 1}, 204)
        self.phone_v2(self.result_path, status=404)

    def test_depth_invalid_sources(self):
        self.phone_v2(self.endpoint, self.payload | {"depth": 1820}, 422)
        for edit, status, code in [
            (lambda p: p.update(build="wrong"), 422, "capture_mismatch"),
            (lambda p: p.update(lens="wrong"), 422, "capture_mismatch"),
            (lambda p: p["visit"].update(device=str(uuid4())), 422, "capture_mismatch"),
            (
                lambda p: p["visit"].update(fitting=str(uuid4())),
                422,
                "capture_mismatch",
            ),
            (lambda p: p["visit"].update(revision=2), 422, "capture_mismatch"),
            (lambda p: p["front"][0].update(at_ms=1), 422, "capture_expired"),
            (lambda p: p["side"][1].update(at_ms=10**13), 422, "capture_expired"),
            (
                lambda p: p["front"][0].update(spans=[2000, 2000]),
                422,
                "capture_mismatch",
            ),
            (lambda p: p["front"][0].update(chest=[1750]), 503, "depth_unavailable"),
            (lambda p: p.update(extra=1), 503, "depth_unavailable"),
        ]:
            self.alter = edit
            self.assertEqual(
                self.phone_v2(self.endpoint, self.payload, status)["code"], code
            )

        def offline(_):
            raise TimeoutError

        self.alter = offline
        self.phone_v2(self.endpoint, self.payload, 503)
        self.phone_v2(self.result_path, status=409)
        self.phone_v2(self.base + "/shortlist?revision=1&display_version=0", status=403)
        with manual.device(self.db, self.auth) as c:
            self.assertFalse(c.execute("SELECT * FROM fv.shortlist").fetchall())

    def test_depth_privileges(self):
        with (
            self.assertRaises(Failure) as denied,
            manual.device(self.db, self.auth) as c,
        ):
            c.execute("UPDATE fv.station_profile SET revoked_at=now()")
        self.assertEqual(denied.exception.code, "access_denied")
        with self.assertRaises(psycopg.Error), psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.station_profile SET build='x' WHERE id=%s", (self.profile,)
            )
        self.retire()
        self.phone_v2(self.endpoint, self.payload, 403)
        self.assertEqual(self.calls, 0)

    def test_depth_peer_review(self):
        self.published(body_for(self.frames))
        self.adjacent_shirt(chart=False)
        self.call("acash", "/sales", {"piece_tags": ["adjacent-shirt"]})
        items = self.phone_v2(self.result_path)["looks"][0]["items"]
        self.assertEqual({i["recommended_size"] for i in items}, {None, "32"})

    def test_depth_no_legacy_downgrade(self):
        self.app = create_app(self.db, secrets.token_bytes(32), camera_station=PROFILE)
        self.phone_v2(self.endpoint, self.payload, 403)
        self.retire()
        self.phone_v2(self.endpoint, self.payload, 403)

    def test_depth_expiry(self):
        self.retire()
        with psycopg.connect(**self.admin) as c:
            c.execute(
                """INSERT INTO fv.station_profile(store_id,device_id,station,lens,build,axis_error_mm,valid_from,valid_until)
                         VALUES (%s,%s,%s,'test-lens','test-build',2,now()-interval '2 minutes',now()-interval '1 minute')""",
                (self.shop, self.phone, PROFILE),
            )
        self.phone_v2(self.endpoint, self.payload, 403)
        self.assertEqual(self.calls, 0)

    def test_depth_outfit(self):
        payload = self.payload | {
            "preferences": {"preferred": [], "colours": [], "colour_opt_in": False}
        }
        result = self.phone_v2(self.base + "/camera-outfit-recommendations", payload)
        self.assertGreater(result["look_count"], 0)
        self.assertEqual(result["rules_version"], station.VERSION)


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(
        [
            loader.loadTestsFromTestCase(Geometry),
            *(Installed(n) for n in vars(Installed) if n.startswith("test_depth_")),
        ]
    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
