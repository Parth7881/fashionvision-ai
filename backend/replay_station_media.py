"""Generated range-chart fixture. Run with measurement venv and ffmpeg, no personal data."""

import subprocess
import unittest
from pathlib import Path

import cv2
import numpy as np
import test_registered as registered
import test_station as t

OUT = Path(__file__).resolve().parents[1] / "output" / "station-716"
FPS = 10
WIDTH = 1600
HEIGHT = 900


def chart(n, step):
    canvas = np.full((HEIGHT, WIDTH, 3), (34, 26, 15), np.uint8)
    ivory = (239, 245, 244)
    green = (195, 226, 87)
    muted = (182, 169, 144)
    gold = (96, 189, 250)

    def label(x, y, s, size=0.8, color=ivory):
        cv2.putText(
            canvas, s, (x, y), cv2.FONT_HERSHEY_SIMPLEX, size, color, 2, cv2.LINE_AA
        )

    label(80, 76, "FASHION VISION     /     CALIBRATION LAB", 0.8, green)
    label(1210, 76, "SYNTHETIC    0" + str(n + 1) + " / 04", 0.78, muted)
    label(
        80,
        166,
        ("Front" if n < 2 else "Side") + "   /   sample " + str(n % 2 + 1),
        1.65,
    )
    label(80, 226, "Apparent span", 0.83, green)
    label(927, 226, "Registered near and far surfaces", 0.83, gold)
    for i, z in enumerate(t.PLAN[n]):
        y = 358 + 260 * i
        width = t.DIM[n // 2][i]
        thickness = t.DIM[1 - n // 2][i]
        span = round(2 * 2040 * width / z)
        label(80, y - 54, ("CHEST", "WAIST")[i], 0.73, muted)
        label(927, y - 54, "Lens axis   /   mm", 0.67, muted)
        canvas[y - 23 : y + 23, 80 : 80 + span] = green
        label(80, y + 76, f"{span / 2:.1f} mm  at reference plane")
        canvas[y - 2 : y + 2, 927:1528] = (80, 73, 56)
        for sign in (-1, 1):
            edge = round(z + sign * thickness / 2)
            x = 927 + edge - 1500
            canvas[y - 31 : y + 31, x - 3 : x + 4] = gold
            label(x - 33, y + 76, str(edge))
    canvas[775:779, 80:1520] = (80, 73, 56)
    canvas[775:779, 80 : 80 + int(1440 * (n * FPS + step + 1) / (4 * FPS))] = green
    label(
        80,
        842,
        "Test signals only   /   2 px per mm span   /   1 px per mm depth   /   No human accuracy claim",
        0.79,
        muted,
    )
    return canvas


def decode(frame):
    spans = []
    edges = []
    for y in (358, 618):
        line = frame[y, 80:900, 1] > 160
        count = int(line.sum())
        if not 150 < count < 820 or not line[:count].all():
            raise ValueError("invalid span")
        spans.append(count * 5)
        marker = frame[y, 927:1528, 2] > 180
        groups = np.flatnonzero(np.diff(np.r_[False, marker, False])).reshape(-1, 2)
        if len(groups) != 2 or any(b - a != 7 for a, b in groups):
            raise ValueError("missing edge")
        edges.append([int(1500 + (a + b - 1) // 2) for a, b in groups])
    return {"spans": spans, "chest": edges[0], "waist": edges[1]}


def run_media():
    OUT.mkdir(parents=True, exist_ok=True)
    clip = OUT / "sections.mp4"
    still = OUT / "front.png"
    command = [
        "ffmpeg",
        "-loglevel",
        "error",
        "-nostdin",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        "1600x900",
        "-r",
        str(FPS),
        "-i",
        "pipe:0",
        "-an",
        "-c:v",
        "libx264",
        "-crf",
        "24",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(clip),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as proc:
        for n in range(4):
            for j in range(FPS):
                frame = chart(n, j)
                if not n and not j and not cv2.imwrite(str(still), frame):
                    raise OSError("PNG write failed")
                proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        if proc.wait(timeout=25):
            raise RuntimeError("H264 encoding failed")
    return decode_media(clip, still)


def decode_media(clip, still):
    capture = cv2.VideoCapture(str(clip))
    rows = []
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            rows.append(decode(frame))
    finally:
        capture.release()
    if len(rows) != 4 * FPS or decode(cv2.imread(str(still))) != rows[0]:
        raise ValueError("incomplete media")
    for n, row in enumerate(rows):
        if row != rows[n // FPS * FPS]:
            raise ValueError("codec changed sample")
    return rows[::FPS]


class Media(t.Installed):
    def test_codec_to_reviewed_chart(self):
        self.frames = run_media()
        body = t.body_for(self.frames)
        channel = t.station_feed.Feed()
        self.addCleanup(channel.close)
        visit = t.station.Visit(
            store=self.shop,
            device=self.phone,
            profile=self.profile,
            fitting=self.fid,
            revision=1,
        )
        channel.publish(self.read(visit))
        self.app = t.create_app(
            self.db,
            t.secrets.token_bytes(32),
            camera_station=t.station.Station(channel.read),
        )
        ranges = t.station.measured(
            body, t.PROFILE, t.station.Report(**t.proof(t.visit(), self.frames)), 2
        )
        print("PNG and 40 H.264 frames decoded", ranges)
        result = self.published(body)
        self.assertEqual({item[-1] for item in result[0]}, {"M", "32"})
        broken = chart(0, 0)
        broken[310:400, 927:1528] = 0
        with self.assertRaisesRegex(ValueError, "missing edge"):
            decode(broken)


class RegisteredMedia(registered.Integration):
    def test_registered_media(self):
        # Explicit replay of the saved chart. The synthetic clocks and scores
        # belong only to this test, never to consumer photos or videos.
        self.frames = decode_media(OUT / "sections.mp4", OUT / "front.png")
        body = t.body_for(self.frames)
        self.payload = body.model_dump(mode="json")
        self.mode()
        primary = registered.DepthAnalysis(**self.payload)
        for i, row in enumerate(self.frames):
            for j, site in enumerate(("chest", "waist")):
                centre = sum(row[site]) / 2
                self.assertAlmostEqual(centre, t.PLAN[i][j], delta=0.5)
                self.assertAlmostEqual(
                    row["spans"][j] * centre / 20400, t.DIM[i // 2][j], delta=0.5
                )
        # Same spans but different source exposures cannot publish looks.
        wrong = [ts + 1 for ts in registered.TIMES]
        self.phone_v2(self.endpoint, self.payload | {"exposures_ns": wrong}, 422)
        looks = self.published(primary)
        self.assertEqual({item[-1] for item in looks[0]}, {"M", "32"})
        self.assertEqual(self.calls, 2)


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(
        [
            Media("test_codec_to_reviewed_chart"),
            RegisteredMedia("test_registered_media"),
        ]
    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
