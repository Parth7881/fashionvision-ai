"""Geometry, lifecycle, adverse inputs and optional full model regression."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

from measurement import __main__ as app
from measurement import torso
from measurement.capture import Session, inspect_pose
from measurement.station import Retry
from measurement.test_capture import SCALE, frame, sample
from measurement.torso_fixture import board, phantom

BENCH = ["bench-camera", "--device", "0", "--start-synthetic-display-only"]
MODEL = os.environ.get("FV_RUN_MEDIAPIPE_TESTS") == "1"


def profile(width, peak=5):
    return torso.Profile(
        1400, 900, 110, tuple(width - 5 * abs(i - peak) for i in range(11))
    )


class TorsoTest(unittest.TestCase):
    def test_board_video_needs_explicit_scope_and_a_file(self):
        with (
            patch.object(cv2, "VideoCapture") as reader,
            patch.object(app, "landmarker") as model,
        ):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                app.main(["bench-video", "test.mp4", "--synthetic"])
            with self.assertRaisesRegex(ValueError, "local MP4"):
                app.main(["bench-video", "0", "--synthetic-display-only"])
            reader.assert_not_called()
            model.assert_not_called()

    def test_board_recording_rejects_unknown_scene_before_inference(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(app, "landmarker"),
            patch.object(app, "infer") as infer,
            patch.object(cv2, "VideoCapture") as reader,
            redirect_stdout(io.StringIO()) as log,
        ):
            path = Path(folder) / "blank.mp4"
            path.touch()
            blank = np.full((720, 1280, 3), 255, np.uint8)
            reader.return_value.read.side_effect = [(True, blank), (True, blank)]
            reader.return_value.get.side_effect = [0, 30000]
            self.assertEqual(
                app.main(["bench-video", str(path), "--synthetic-display-only"]), 1
            )
            reader.assert_called_once_with(str(path))
            reader.return_value.release.assert_called_once()
            infer.assert_not_called()
            self.assertIn("bench_timeout", log.getvalue())
            self.assertIsNone(
                json.loads(log.getvalue().splitlines()[-1])["upper_torso_diagnostic"]
            )

    @unittest.skipUnless(MODEL, "explicit MediaPipe test switch required")
    def test_display_recording_real_codec(self):
        with tempfile.TemporaryDirectory() as folder:
            for codec, ext, size in (
                ("mp4v", "mp4", 800),
                ("MJPG", "avi", 740),
                ("mp4v", "mp4", 620),
            ):
                with self.subTest(codec=codec, size=size):
                    path = str(Path(folder) / f"board-{size}.{ext}")
                    writer = cv2.VideoWriter(
                        path, cv2.VideoWriter_fourcc(*codec), 5.0, (1280, 840)
                    )
                    try:
                        self.assertTrue(writer.isOpened())
                        for side, n in ((False, 21), (True, 8)):
                            frame = np.full((840, 1280, 3), 25, np.uint8)
                            x, y = (1280 - size) // 2, (840 - size) // 2
                            frame[y : y + size, x : x + size] = cv2.resize(
                                board(side), (size, size), interpolation=cv2.INTER_AREA
                            )
                            for _ in range(n):
                                writer.write(frame)
                    finally:
                        writer.release()
                    with redirect_stdout(io.StringIO()) as log:
                        self.assertEqual(
                            app.main(["bench-video", path, "--synthetic-display-only"]),
                            0,
                        )
                    result = json.loads(log.getvalue().splitlines()[-1])
                    self.assertEqual(result["source"], "synthetic_display_recording")
                    self.assertEqual(result["measurement_mode"], "virtual_display")
                    self.assertFalse(result["sizing_enabled"])
                    self.assertIsNone(result["usable_chest_mm"])
                    report = result["upper_torso_diagnostic"]
                    self.assertAlmostEqual(report["apparent_width_mm"], 380, delta=1)
                    self.assertAlmostEqual(report["apparent_depth_mm"], 260, delta=1)

    def test_mask_gap_requires_visible_pixel_continuity(self):
        pts, mask = sample()
        mask.fill(0)
        mask[40:85, 100:140] = 1
        mask[96:381, 70:171] = 1
        image = np.full((400, 240, 3), 240, np.uint8)
        image[mask > 0] = 90
        image[85:96, 110:130] = 90
        with self.assertRaisesRegex(Retry, "framing"):
            inspect_pose([pts], mask, SCALE)
        result = inspect_pose(
            [pts], mask, SCALE, diagnostic_torso=True, source_image=image
        )
        self.assertEqual(result.view, "front")
        self.assertFalse(mask[90, 120])
        for gap in (240, 220):
            image[90] = gap
            with self.assertRaisesRegex(Retry, "framing"):
                inspect_pose(
                    [pts], mask, SCALE, diagnostic_torso=True, source_image=image
                )

    @unittest.skipUnless(MODEL, "explicit MediaPipe test switch required")
    def test_synthetic_width_sweep(self):
        with app.landmarker() as model:
            for i, delta in enumerate((-10, -6, -2, 2, 6, 10)):
                profiles = []
                for j in range(2):
                    obs = app.analyze(
                        model,
                        phantom(j, delta=delta),
                        400 * i + 200 * j,
                        survey=app.Survey(90, 200, 200),
                        diagnostic_torso=True,
                    )
                    self.assertEqual(obs.view, ("front", "side")[j])
                    profiles.append(obs.profile)
                result = torso.compare(*profiles)
                self.assertEqual(result["level_above_line_mm"], 1200)
                self.assertAlmostEqual(
                    result["apparent_width_mm"], 360 + 5 * delta, delta=1
                )
                self.assertAlmostEqual(
                    result["apparent_depth_mm"], 240 + 5 * delta, delta=1
                )

    def test_section_agreement(self):
        result = torso.compare(profile(300), profile(300))
        self.assertAlmostEqual(result["ellipse_proxy_mm"], np.pi * 295, delta=0.1)
        self.assertEqual(result["level_above_line_mm"], 1150)
        self.assertEqual(result["ideal_convex_range_mm"], [834, 1180])

    def test_never_mix_independent_maxima(self):
        a, b = profile(400, 3), profile(275, 7)
        b = replace(b, widths_mm=tuple(275 - 2 * abs(i - 7) for i in range(11)))
        out = torso.compare(a, b)
        self.assertEqual(
            out["apparent_depth_mm"], b.at(out["level_above_line_mm"] // 10)
        )
        self.assertLess(out["apparent_depth_mm"], 275)

    def test_ambiguous_or_mismatched_level(self):
        a = profile(300)
        for p in [
            profile(300, 0),
            replace(a, widths_mm=(300,) * 11),
            replace(
                a, widths_mm=(270, 290, 300, 300, 300, 270, 300, 300, 300, 290, 270)
            ),
        ]:
            with self.assertRaisesRegex(Retry, "level_unclear"):
                torso.compare(p, p)
        for p in [replace(a, first_cm=135), replace(a, shoulder_mm=1500)]:
            with self.assertRaisesRegex(Retry, "torso_pair"):
                torso.compare(a, p)

    def test_edge_refusals(self):
        mask = np.zeros((5, 120), dtype=np.float32)
        mask[:, 30:90] = 1
        gray = (mask * 200).astype(np.uint8)
        self.assertEqual(torso._width(gray, mask, 2, 55, 4), 150)
        with self.assertRaisesRegex(Retry, "contrast"):
            torso._width(gray // 10, mask, 2, 55, 4)
        gray[:, 33] = 0
        with self.assertRaisesRegex(Retry, "ambiguous"):
            torso._width(gray, mask, 2, 55, 4)
        mask[:, 45:48] = 0
        with self.assertRaisesRegex(Retry, "obstructed"):
            torso._width(gray, mask, 2, 55, 4)

    def test_arm_or_unknown_depth(self):
        points, mask = sample()
        obs = frame()
        image = np.zeros((400, 240, 3), dtype=np.uint8)
        with self.assertRaisesRegex(Retry, "geometry"):
            torso.extract(image, points, mask, obs)
        obs = replace(
            obs, scale=replace(SCALE, px_cm=4), survey=app.Survey(90, 200, 200)
        )
        with self.assertRaisesRegex(Retry, "arms"):
            torso.extract(image, points, mask, obs)

    def test_feet_and_face_must_agree(self):
        points, mask = sample(side=True)
        for i in (31, 32):
            points[i].x = points[i - 2].x + 0.1
        obs = inspect_pose([points], mask, SCALE, diagnostic_torso=True)
        self.assertEqual(obs.view, "side")
        points[32].x = points[30].x - 0.1
        with self.assertRaisesRegex(Retry, "orientation"):
            inspect_pose([points], mask, SCALE, diagnostic_torso=True)

    def test_reset_and_pair_loss(self):
        session = Session()
        front = replace(frame(), profile=profile(390))
        for t in range(0, 3800, 200):
            session.advance(t, front)
        self.assertIsNotNone(session.front)
        self.assertEqual(session.advance(3800, None, "one_person"), "red_pair_lost")
        side = replace(frame(True), profile=profile(260))
        self.assertEqual(session.advance(4000, side), "red_face_front")
        self.assertIsNone(session.torso_result)
        for t in range(4200, 8200, 200):
            session.advance(t, replace(front, profile=profile(390 if t % 400 else 420)))
        self.assertIsNone(session.front)

    def test_display_marker_recovery_requires_a_real_decode(self):
        img = board(False)
        original = torso.detect(img)
        plane = torso.detect(img[80:880, 80:880])
        missing = {k: v for k, v in plane.items() if k != 11}
        with patch.object(torso, "detect", side_effect=[original, missing.copy()]):
            _, tags = torso.registered_display(img)
            np.testing.assert_allclose(tags[11], [40, 400])
        for bad in (
            {k: v for k, v in original.items() if k != 11},
            {**original, 11: original[11] + [4, 0]},
        ):
            with (
                patch.object(torso, "detect", side_effect=[bad, missing.copy()]),
                self.assertRaisesRegex(Retry, "registration"),
            ):
                torso.registered_display(img)

    def test_display_rejects_shifted_inner_marker_or_clipped_border(self):
        for shift in (3, 6):
            img = board(False)
            tile = img[456:505, 96:145].copy()
            img[456:505, 96:145] = 255
            img[456:505, 96 + shift : 145 + shift] = tile
            with self.assertRaisesRegex(Retry, "registration"):
                torso.registered_display(img)
        img = board(False)
        img[464:497, 104:111] = 255
        with self.assertRaisesRegex(Retry, "registration"):
            torso.registered_display(img)

    def test_unfiltered_board_never_redecodes_after_filtering(self):
        for smooth in (False, True):
            with (
                patch.object(app, "infer", return_value=([], None)) as infer,
                patch.object(
                    app,
                    "detect",
                    side_effect=AssertionError("unnecessary second detection"),
                ),
                self.assertRaisesRegex(Retry, "one_person"),
            ):
                img = board(False)
                app.analyze(None, img, 0, display=True, smooth=smooth)
            pixels = infer.call_args.args[1]
            self.assertEqual(np.array_equal(pixels, img[80:880, 80:880]), not smooth)

    def test_display_geometry(self):
        image = board(False)
        crop = torso.display_plane(image)
        np.testing.assert_array_equal(crop, image[80:880, 80:880])
        for bad in (image[:, ::-1], image[:800], cv2.resize(image, (320, 320))):
            with self.assertRaises(Retry):
                torso.display_plane(bad)
        image[690:750, 90:150] = 255
        with self.assertRaisesRegex(Retry, "registration"):
            torso.display_plane(image)

    def test_no_accidental_start(self):
        with (
            patch.object(app, "landmarker") as model,
            patch.object(cv2, "VideoCapture") as reader,
        ):
            for args in (BENCH[:-1], BENCH[:-1] + ["--start-synthetic"]):
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    app.main(args)
            with self.assertRaises(ValueError):
                app.main(
                    [
                        "replay",
                        "missing.avi",
                        "--public-or-synthetic",
                        "--diagnostic-torso",
                    ]
                )
            model.assert_not_called()
            reader.assert_not_called()

    def test_disconnect_cancel_and_timeout_release(self):
        for stop in ("cancel", "disconnect", "timeout", "unavailable", "resolution"):
            with (
                self.subTest(stop=stop),
                patch.object(app, "landmarker"),
                patch.object(cv2, "VideoCapture") as reader,
                patch.object(app, "infer") as infer,
                patch.object(
                    app.time,
                    "monotonic",
                    side_effect=[0, 0.1, 31 if stop == "timeout" else 0.2],
                ),
                redirect_stdout(io.StringIO()) as log,
            ):
                camera = reader.return_value
                camera.isOpened.return_value = stop != "unavailable"
                camera.read.side_effect = [
                    (
                        True,
                        np.zeros(
                            (480 if stop == "resolution" else 600, 640, 3), np.uint8
                        ),
                    ),
                    KeyboardInterrupt() if stop == "cancel" else (False, None),
                ]
                if stop == "timeout":
                    self.assertEqual(app.main(BENCH), 1)
                    self.assertIn("bench_timeout", log.getvalue())
                elif stop == "resolution":
                    with self.assertRaisesRegex(ValueError, "resolution too low"):
                        app.main(BENCH)
                else:
                    with self.assertRaises(
                        KeyboardInterrupt if stop == "cancel" else ValueError
                    ):
                        app.main(BENCH)
                camera.release.assert_called_once()
                infer.assert_not_called()

    @unittest.skipUnless(MODEL, "explicit MediaPipe test switch required")
    def test_display_to_spans(self):
        images = [board(False), board(True)]
        with (
            patch.object(cv2, "VideoCapture") as reader,
            patch.object(
                app.time, "monotonic", side_effect=[0] + [i / 5 for i in range(30)]
            ),
            redirect_stdout(io.StringIO()) as log,
        ):
            reader.return_value.read.side_effect = [
                (True, images[int(i >= 20)]) for i in range(29)
            ]
            self.assertEqual(app.main(BENCH), 0)
            reader.return_value.release.assert_called_once()
        result = json.loads(log.getvalue().splitlines()[-1])
        self.assertFalse(result["sizing_enabled"])
        self.assertIsNone(result["usable_chest_mm"])
        report = result["upper_torso_diagnostic"]
        self.assertEqual(report["level_above_line_mm"], 1200)
        self.assertAlmostEqual(report["apparent_width_mm"], 380, delta=1)
        self.assertAlmostEqual(report["apparent_depth_mm"], 260, delta=1)

    @unittest.skipUnless(MODEL, "explicit MediaPipe test switch required")
    def test_compressed_replay(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "fixture.avi")
            writer = cv2.VideoWriter(
                path, cv2.VideoWriter_fourcc(*"MJPG"), 5.0, (800, 800)
            )
            try:
                for side, count in [(False, 20), (True, 9)]:
                    image = phantom(side)
                    for _ in range(count):
                        writer.write(image)
            finally:
                writer.release()
            with redirect_stdout(io.StringIO()) as log:
                self.assertEqual(
                    app.main(
                        [
                            "replay",
                            path,
                            "--public-or-synthetic",
                            "--diagnostic-torso",
                            "--survey-cm",
                            "90",
                            "200",
                            "200",
                        ]
                    ),
                    0,
                )
            result = json.loads(log.getvalue().splitlines()[-1])
            self.assertIsNone(result["usable_chest_mm"])
            report = result["upper_torso_diagnostic"]
            self.assertAlmostEqual(report["apparent_width_mm"], 360, delta=1)
            self.assertAlmostEqual(report["apparent_depth_mm"], 240, delta=1)
