"""Cross-language synthetic replay. No camera access, real readings or hardware credentials."""

import os
import subprocess
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import test_station as t
from fashion_api.opposed import Registered, Rig


def java_samples():
    java = Path(os.environ["JAVA_HOME"]) / "bin"
    src = (
        Path(__file__).resolve().parents[1]
        / "mobile/android/stationprobe/depthprobe/src"
    )
    package = Path("ai/fashionvision/depthprobe")
    sources = [
        src / "main/java" / package / (name + ".java")
        for name in (
            "DepthRun",
            "DepthGrid",
            "DepthPatch",
            "SectionSurface",
            "SingleLensStudy",
        )
    ]
    sources.append(src / "test/java" / package / "SectionReplay.java")
    with tempfile.TemporaryDirectory() as out:
        subprocess.run(
            [str(java / "javac"), "-d", out, *map(str, sources)], check=True, timeout=30
        )
        log = subprocess.check_output(
            [
                str(java / "java"),
                "-cp",
                out,
                "ai.fashionvision.depthprobe.SectionReplay",
            ],
            timeout=20,
            text=True,
        )
    return [tuple(map(int, x.split())) for x in log.splitlines()]


def setup(v, samples):
    now = time.time_ns()
    base = now - samples[-1][0]
    data = []
    for i, (ns, ac, aw, bc, bw, x, y) in enumerate(samples):
        pose = "front" if i < 2 else "side"
        data.append(
            (
                Registered("one", v, pose, base + ns, ac, aw),
                Registered("two", v, pose, base + ns, bc, bw),
                (x, y),
            )
        )
    return Rig(v.profile, "one", "two", 3400, "test-lens", "test-build"), data


class BadStreams(unittest.TestCase):
    def test_invalid_pairs_never_publish(self):
        v = t.visit()
        feed = t.station_feed.Feed()
        self.addCleanup(feed.close)
        rig, data = setup(
            v, [(n * 10**8, 1683, 1717, 1457, 1467, 4051, 3353) for n in range(4)]
        )
        a, b, s = data[0]
        for bad in (
            None,
            a,
            replace(b, visit=t.visit()),
            replace(b, pose="side"),
            replace(b, utc_ns=b.utc_ns - 1),
            replace(b, chest_mm=0),
            replace(b, waist_mm=1800),
        ):
            with self.assertRaises(ValueError):
                rig.publish(feed, v, [(a, bad, s), *data[1:]])
            with self.assertRaises(TimeoutError):
                feed.read(v)
        for rows in (data[:3], data[::-1], [data[0], *data[:3]]):
            with self.assertRaises(ValueError):
                rig.publish(feed, v, rows)
        with self.assertRaises(ValueError):
            replace(rig, profile=uuid4()).publish(feed, v, data)
        with self.assertRaises(TimeoutError):
            feed.read(v)


class Integration(t.Installed):
    def test_java_feed_to_display(self):
        v = t.station.Visit(
            store=self.shop,
            device=self.phone,
            profile=self.profile,
            fitting=self.fid,
            revision=1,
        )
        rig, rows = setup(v, java_samples())
        channel = t.station_feed.Feed()
        self.addCleanup(channel.close)
        rig.publish(channel, v, rows)
        report = t.station.Report.model_validate_json(channel.read(v), strict=True)
        self.assertEqual(report.front[0].chest, (1683, 1943))
        self.assertEqual(report.side[1].waist, (1665, 1965))
        self.app = t.create_app(
            self.db,
            t.secrets.token_bytes(32),
            camera_station=t.station.Station(channel.read),
        )
        body = t.body_for([{"spans": s} for _, _, s in rows])
        result = self.published(body)
        self.assertEqual({p[-1] for p in result[0]}, {"M", "32"})
        channel.cancel(v)
        with self.assertRaises(TimeoutError):
            channel.read(v)


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(
        [
            loader.loadTestsFromTestCase(BadStreams),
            Integration("test_java_feed_to_display"),
        ]
    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
