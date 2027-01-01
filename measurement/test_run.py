import csv
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

from measurement import __main__ as app
from measurement.station import Retry, Scale
from measurement.test_capture import projected_sample
from measurement.test_station import photo, put_tag

ROOT = Path(__file__).parent
ACK = "--public-or-synthetic"
POSE_JPG = ROOT / "models" / "pose.jpg"
POSE_SHA256 = "c8a830ed683c0276d713dd5aeda28f415f10cd6291972084a40d0d8b934ed62b"
# Real MediaPipe never runs on asset presence alone; it needs an explicit opt-in.
REAL_MP = os.environ.get("FV_RUN_MEDIAPIPE_TESTS") == "1"
MP_REASON = "set FV_RUN_MEDIAPIPE_TESTS=1 to run real MediaPipe inference"


def empty_pose(model, image, ms):
    """Stand-in for app.infer on a frame with no person: no poses, no mask."""
    return [], None


def public_image(path=POSE_JPG, digest=POSE_SHA256):
    """Hash-bind a fixture, then decode the exact bytes that were hashed."""
    blob = path.read_bytes()
    if hashlib.sha256(blob).hexdigest() != digest:
        raise ValueError(f"unexpected bytes for public fixture {path.name}")
    return cv2.imdecode(np.frombuffer(blob, dtype=np.uint8), cv2.IMREAD_COLOR)


class RunTest(unittest.TestCase):
    def test_missing_direct_engine_never_starts_camera_or_uses_tasks(self):
        with (
            patch.dict(sys.modules, {"ai_edge_litert.interpreter": None}),
            patch.object(app, "landmarker") as tasks,
            patch.object(cv2, "VideoCapture") as reader,
            patch.object(app, "verified_model_bytes", return_value=b"test"),
            patch("measurement.pose_link.unpack_models", return_value=(b"a", b"b")),
            self.assertRaisesRegex(ValueError, "Direct LiteRT unavailable"),
        ):
            app.main(
                [
                    "bench-camera",
                    "--device",
                    "0",
                    "--start-synthetic-display-only",
                    "--litert",
                ]
            )
        reader.assert_not_called()
        tasks.assert_not_called()

    def test_ambiguous_detection_cannot_count_as_empty_background(self):
        link = app.PoseLink.__new__(app.PoseLink)
        with (
            patch.object(link, "observe", side_effect=app.UncertainPose("one_person")),
            self.assertRaisesRegex(Retry, "one_person"),
        ):
            app.infer(link, None, 0)
        with (
            patch.object(link, "observe", side_effect=RuntimeError("model error")),
            self.assertRaisesRegex(ValueError, "inference failed"),
        ):
            app.infer(link, None, 0)

    @unittest.skipUnless(
        os.environ.get("FV_RUN_LITERT_TESTS") == "1", "requires explicit LiteRT switch"
    )
    def test_litert_replay_without_tasks(self):
        from measurement.torso_fixture import board

        with (
            tempfile.TemporaryDirectory() as folder,
            patch.dict(sys.modules, {"mediapipe": None}),
            patch.object(
                app, "landmarker", side_effect=AssertionError("unexpected fallback")
            ),
            redirect_stdout(io.StringIO()) as log,
        ):
            path = str(Path(folder) / "display.avi")
            writer = cv2.VideoWriter(
                path, cv2.VideoWriter_fourcc(*"FFV1"), 5.0, (960, 960)
            )
            try:
                self.assertTrue(writer.isOpened())
                for side, count in ((False, 20), (True, 9)):
                    frame = board(side)
                    for _ in range(count):
                        writer.write(frame)
            finally:
                writer.release()
            self.assertEqual(
                app.main(
                    [
                        "bench-video",
                        path,
                        "--synthetic-display-only",
                        "--unfiltered",
                        "--litert",
                    ]
                ),
                0,
            )
            report = json.loads(log.getvalue().splitlines()[-1])
            self.assertEqual(report["pose_engine"], "litert_direct")
            self.assertIsNone(report["usable_chest_mm"])
            self.assertFalse(report["sizing_enabled"])
            spans = report["upper_torso_diagnostic"]
            self.assertAlmostEqual(spans["apparent_width_mm"], 380, delta=1)
            self.assertAlmostEqual(spans["apparent_depth_mm"], 260, delta=1)

    @unittest.skipUnless(
        REAL_MP and os.environ.get("FV_RUN_LITERT_TESTS") == "1",
        "both runtime switches required",
    )
    def test_litert_mask_alignment_on_public_and_synthetic_frames(self):
        from measurement.torso_fixture import phantom

        with app.pose_engine(True) as direct, app.landmarker() as reference:
            blank = np.zeros((400, 400, 3), np.uint8)
            self.assertEqual(app.infer(direct, blank, 0), ([], None))
            for i, frame in enumerate(
                [public_image(), phantom(False, delta=4), phantom(True, delta=4)]
            ):
                poses, mask = app.infer(direct, frame, i * 200)
                target, expected = app.infer(reference, frame, i * 200)
                self.assertEqual((len(poses), len(target)), (1, 1))
                self.assertEqual(mask.shape, frame.shape[:2])
                self.assertTrue(np.isfinite(mask).all())
                a, b = mask >= 0.5, expected >= 0.5
                self.assertGreater(
                    np.count_nonzero(a & b) / np.count_nonzero(a | b), 0.95
                )
                self.assertLess(np.mean(np.abs(mask - expected)), 0.05)
                for k in ("visibility", "presence"):
                    errors = [
                        abs(getattr(p, k) - getattr(q, k))
                        for p, q in zip(poses[0], target[0], strict=True)
                    ]
                    self.assertLess(np.mean(errors), 0.05)

    def test_batch_keeps_all_attempts(self):
        self.assertTrue(hasattr(app, "main"))
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            cv2.imwrite(str(p / "a.jpg"), photo())
            cv2.imwrite(str(p / "b.jpg"), photo(target=False))
            report = p / "run.csv"
            args = [
                "scale",
                str(p),
                "--width-cm",
                "14",
                "--height-cm",
                "21",
                "--lens",
                "rear",
                "--zoom",
                "1",
                "--lighting",
                "daylight",
                "--position",
                "on-line",
                "--out",
                str(report),
            ]
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(app.main(args), 0)
            stats = json.loads(buf.getvalue())
            self.assertEqual(stats["rejected"], 1)
            self.assertEqual(stats["measured"], 1)
            self.assertAlmostEqual(stats["width_mae_cm"], 0, delta=0.08)
            self.assertNotIn(str(p), buf.getvalue())
            with report.open(encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(
                [r["status"] for r in rows], ["measured", "target_missing"]
            )
            self.assertEqual(rows[1]["width_error_cm"], "")
            with self.assertRaises(FileExistsError):
                app.main(args)

    def test_off_plane_negative_control_cannot_pass(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            cv2.imwrite(str(p / "a.png"), photo())
            buf = io.StringIO()
            with redirect_stdout(buf):
                result = app.main(
                    [
                        "scale",
                        str(p),
                        "--width-cm",
                        "14",
                        "--height-cm",
                        "21",
                        "--lens",
                        "rear",
                        "--zoom",
                        "1",
                        "--lighting",
                        "indoor",
                        "--position",
                        "off-line",
                        "--out",
                        str(p / "trial.csv"),
                    ]
                )
            self.assertNotEqual(result, 0)
            self.assertEqual(json.loads(buf.getvalue())["control_accepted"], 1)

    def test_repeatability_reports_spread_without_dropping_retries(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            for i, img in enumerate((photo(), photo(width=80), photo(target=False))):
                cv2.imwrite(str(p / f"{i}.png"), img)
            buf = io.StringIO()
            with redirect_stdout(buf):
                result = app.main(
                    [
                        "scale",
                        str(p),
                        "--width-cm",
                        "14",
                        "--height-cm",
                        "21",
                        "--lens",
                        "rear",
                        "--zoom",
                        "1",
                        "--lighting",
                        "daylight",
                        "--position",
                        "on-line",
                        "--out",
                        str(p / "run.csv"),
                    ]
                )
            stats = json.loads(buf.getvalue())
            self.assertEqual(result, 0)
            self.assertAlmostEqual(stats["width_range_cm"], 2, delta=0.05)
            self.assertAlmostEqual(stats["width_bias_cm"], 1, delta=0.05)
            self.assertAlmostEqual(stats["width_p90_cm"], 1.8, delta=0.05)
            self.assertAlmostEqual(stats["rejection_rate"], 1 / 3, delta=0.001)
            self.assertFalse(stats["sizing_enabled"])

    def no_person_replay(self, *, mocked):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "no_person.avi"
            writer = cv2.VideoWriter(
                str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10, (680, 1100)
            )
            self.assertTrue(writer.isOpened())
            for _ in range(4):
                writer.write(cv2.cvtColor(photo(target=False), cv2.COLOR_GRAY2BGR))
            writer.release()
            buf = io.StringIO()
            with ExitStack() as stack:
                if mocked:
                    stack.enter_context(patch.object(app, "landmarker"))
                    stack.enter_context(patch.object(app, "infer", empty_pose))
                stack.enter_context(redirect_stdout(buf))
                self.assertNotEqual(app.main(["replay", str(path), ACK]), 0)
            events = [json.loads(l) for l in buf.getvalue().splitlines()]
            self.assertEqual(events[0]["event"], "red_one_person")
            self.assertIsNone(events[-1]["apparent_height_cm"])
            self.assertEqual(events[-1]["frames_analyzed"], 4)

    def test_video_without_person_cannot_complete(self):
        self.no_person_replay(mocked=True)

    @unittest.skipUnless(REAL_MP, MP_REASON)
    def test_video_without_person_cannot_complete_real_mediapipe(self):
        # Same assertions, same synthetic video, real SDK. Opt-in only.
        self.no_person_replay(mocked=False)

    def test_replay_without_acknowledgement_stops_before_open_and_model(self):
        err = io.StringIO()
        with (
            patch.object(cv2, "VideoCapture") as reader,
            patch.object(app, "landmarker") as model,
            patch.object(app, "verified_model_bytes") as blob,
            redirect_stderr(err),
            self.assertRaises(SystemExit),
        ):
            app.main(["replay", "sample.avi"])
        self.assertIn(ACK, err.getvalue())
        reader.assert_not_called()
        model.assert_not_called()
        blob.assert_not_called()

    def test_wrong_public_image_hash_fails_before_decode_and_model(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "pose.jpg"
            path.write_bytes(b"not the public fixture")
            with (
                patch.object(cv2, "imdecode") as decode,
                patch.object(app, "landmarker") as model,
                self.assertRaisesRegex(ValueError, "pose.jpg"),
            ):
                public_image(path)
            decode.assert_not_called()
            model.assert_not_called()

    def test_public_image_decodes_the_bytes_it_verified(self):
        # Positive half of the gate, with no real asset and no MediaPipe.
        frame = np.zeros((8, 8, 3), dtype=np.uint8)
        blob = cv2.imencode(".jpg", frame)[1].tobytes()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "synthetic.jpg"
            path.write_bytes(blob)
            image = public_image(path, hashlib.sha256(blob).hexdigest())
        self.assertEqual(image.shape, frame.shape)

    def test_synthetic_replay_uses_real_video_and_tape_with_mock_poses(self):
        lines = self._replay_fixture(0, [], 0, diagnostics=True)
        self.assertEqual(
            [line["event"] for line in lines[:-1]],
            [
                "red_hold",
                "green_3",
                "green_2",
                "green_1",
                "capture_front",
                "turn_side",
                "red_hold",
                "green_hold_side",
                "capture_side",
            ],
        )
        self.assertAlmostEqual(lines[-1]["apparent_height_cm"], 170, delta=0.3)
        self.assertIsNone(lines[-1]["standing_line_apparent_cm"])
        self.assertEqual(lines[-1]["depth_source"], "none")
        self.assertIsNone(lines[-1]["usable_height_cm"])
        self.assertTrue(lines[-1]["manual_height_required"])
        self.assertEqual(lines[-1]["height_unavailable_reason"], "no_depth_evidence")

    def test_surveyed_replay_reports_a_separate_diagnostic(self):
        options = ["--survey-cm", "74", "204", "194"]
        lines = self._replay_fixture(10, options, 0, diagnostics=True)
        self.assertEqual(lines[-2]["event"], "capture_side")
        self.assertIsNone(lines[-1]["apparent_height_cm"])
        self.assertAlmostEqual(lines[-1]["standing_line_apparent_cm"], 170, delta=0.5)
        self.assertEqual(lines[-1]["depth_source"], "operator_distances")
        self.assertIsNone(lines[-1]["usable_height_cm"])
        self.assertTrue(lines[-1]["manual_height_required"])
        self.assertEqual(
            lines[-1]["height_unavailable_reason"],
            "operator_survey_not_sensor_verified",
        )
        default = self._replay_fixture(10, options, 0)[-1]
        self.assertIsNone(default["standing_line_apparent_cm"])
        self.assertIsNone(default["apparent_height_cm"])
        self.assertIsNone(default["usable_height_cm"])

    def test_replay_with_unmatched_plane_has_no_height(self):
        for options in ([], ["--survey-cm", "74", "204", "204"]):
            with self.subTest(options=options):
                lines = self._replay_fixture(5, options, 1, diagnostics=True)
                self.assertEqual(lines[0]["event"], "red_floor_tight")
                self.assertIsNone(lines[-1]["apparent_height_cm"])
                self.assertIsNone(lines[-1]["standing_line_apparent_cm"])
                self.assertIsNone(lines[-1]["usable_height_cm"])
                self.assertTrue(lines[-1]["manual_height_required"])
                self.assertEqual(
                    lines[-1]["height_unavailable_reason"], "session_incomplete"
                )

    def test_visible_foot_index_contradiction_stops_replay(self):
        lines = self._replay_fixture(5, [], 1, truncate=True)
        self.assertEqual(lines[0]["event"], "red_foot_contact")
        self.assertIsNone(lines[-1]["apparent_height_cm"])
        self.assertIsNone(lines[-1]["standing_line_apparent_cm"])

    def test_correlated_mask_error_never_becomes_verified_depth(self):
        # Both views can be biased in the same direction. The mask ends at
        # the reference floor despite a 5 cm offset. Only a retry or an
        # explicitly unverified diagnostic is allowed.
        lines = self._replay_fixture(5, [], None, truncate=True, toe_bias_px=-3)
        self.assertEqual(lines[-1]["measurement_mode"], "unsurveyed_apparent")
        self.assertIsNone(lines[-1]["standing_line_apparent_cm"])
        self.assertEqual(lines[-1]["depth_source"], "none")

    def test_incomplete_or_invalid_survey_stops_before_video_open(self):
        for args in (["74", "204"], ["74", "204", "nan"], ["74", "0", "194"]):
            with self.subTest(args=args), patch.object(cv2, "VideoCapture") as reader:
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    # Acknowledgement supplied so the survey rejection is what fails.
                    app.main(["replay", "sample.avi", ACK, "--survey-cm", *args])
                reader.assert_not_called()

    def test_fixed_camera_replay(self):
        option = ["--empty-first-frame"]
        lines = self._replay_fixture(0, option, 0, pixel_bottom=380, diagnostics=True)
        self.assertEqual(lines[0]["event"], "floor_reference_ready")
        self.assertTrue(lines[-1]["floor_pixels_checked"])
        self.assertAlmostEqual(lines[-1]["apparent_height_cm"], 170, delta=0.3)
        self.assertIsNone(lines[-1]["usable_height_cm"])
        self.assertTrue(lines[-1]["manual_height_required"])
        bad = self._replay_fixture(
            5, option, 1, truncate=True, toe_bias_px=-3, pixel_bottom=384
        )
        self.assertEqual(bad[1]["event"], "red_floor_extension")
        self.assertIsNone(bad[-1]["apparent_height_cm"])
        self.assertIsNone(bad[-1]["standing_line_apparent_cm"])
        with self.assertRaisesRegex(ValueError, "empty first frame"):
            self._replay_fixture(0, option, 1)

    def test_foot_extension_matching_background_never_verifies_depth(self):
        # The real contact row is unknowable when pixels below 380 exactly
        # match the floor and model cues err together. Preserve this control.
        lines = self._replay_fixture(
            5,
            ["--empty-first-frame"],
            None,
            truncate=True,
            toe_bias_px=-3,
            pixel_bottom=380,
        )
        self.assertTrue(lines[-1]["floor_pixels_checked"])
        self.assertFalse(lines[-1]["depth_verified"])
        self.assertFalse(lines[-1]["sizing_enabled"])

    def test_possible_shadow_replay_abstains(self):
        lines = self._replay_fixture(
            0, ["--empty-first-frame"], 1, pixel_bottom=380, shadow=True
        )
        self.assertEqual(lines[1]["event"], "red_floor_shadow_possible")
        self.assertIsNone(lines[-1]["apparent_height_cm"])
        self.assertIsNone(lines[-1]["standing_line_apparent_cm"])

    def test_strict_patterned_replay_is_explicit_and_not_verified(self):
        flags = ["--patterned-floor"]
        plain = self._replay_fixture(0, flags, 1, pixel_bottom=380)
        self.assertEqual(plain[1]["event"], "red_floor_texture")
        self.assertIsNone(plain[-1]["apparent_height_cm"])
        result = self._replay_fixture(
            0, flags, 0, pixel_bottom=380, pattern=True, diagnostics=True
        )
        self.assertEqual(result[0]["event"], "floor_reference_ready")
        self.assertTrue(result[-1]["patterned_floor"])
        self.assertTrue(result[-1]["floor_pixels_checked"])
        self.assertAlmostEqual(result[-1]["apparent_height_cm"], 170, delta=0.3)
        self.assertIsNone(result[-1]["usable_height_cm"])
        self.assertTrue(result[-1]["manual_height_required"])

    def test_station_failure_precedes_any_shopper_countdown(self):
        flags = ["--patterned-floor", "--station-window", "210", "513"]
        for pattern, frames, reason in [
            (False, 2, "floor_texture"),
            (True, 1, "empty_scene_required"),
            (True, 0, "empty_scene_required"),
        ]:
            lines = self._replay_fixture(
                0, flags, 1, pixel_bottom=380, pattern=pattern, empty_frames=frames
            )
            self.assertEqual(len(lines), 1)
            self.assertEqual(lines[0]["event"], "station_blocked")
            self.assertEqual(lines[0]["reason"], reason)
            self.assertEqual(lines[0]["frames_analyzed"], 0)
            self.assertIsNone(lines[0]["apparent_height_cm"])

    def test_station_pass_preserves_independent_person_checks(self):
        flags = ["--patterned-floor", "--station-window", "210", "513"]
        for gap, code in [(0, 0), (5, 1)]:
            lines = self._replay_fixture(
                gap,
                flags,
                code,
                pixel_bottom=380,
                pattern=True,
                empty_frames=2,
                diagnostics=True,
            )
            self.assertEqual(lines[0], {"ms": 100, "event": "station_check_passed"})
            if gap:
                self.assertEqual(lines[1]["event"], "red_floor_tight")
                self.assertIsNone(lines[-1]["apparent_height_cm"])
            else:
                self.assertEqual(lines[-2]["event"], "capture_side")
                self.assertAlmostEqual(lines[-1]["apparent_height_cm"], 170, delta=0.3)

    def test_default_replay_publishes_no_numeric_height(self):
        # Best case, clean geometry, surveyed or not. Nothing in a monocular
        # replay shows the person occupies the line, so there is no number.
        for gap, options in [(0, []), (10, ["--survey-cm", "74", "204", "194"])]:
            with self.subTest(options=options):
                summary = self._replay_fixture(gap, options, 0)[-1]
                self.assertIsNone(summary["apparent_height_cm"])
                self.assertIsNone(summary["standing_line_apparent_cm"])
                self.assertIsNone(summary["usable_height_cm"])
                self.assertTrue(summary["manual_height_required"])
                self.assertFalse(summary["diagnostic_heights"])
                self.assertFalse(summary["depth_verified"])
                self.assertFalse(summary["sizing_enabled"])

    def test_wrong_height_is_hidden_by_default_and_never_usable(self):
        # 5 cm forward, truncated foot mask and -3 px toes agree on a false
        # contact row, so the replay reads 172.5 cm for a 170 cm person.
        hidden = self._replay_fixture(5, [], 0, truncate=True, toe_bias_px=-3)[-1]
        self.assertIsNone(hidden["apparent_height_cm"])
        self.assertIsNone(hidden["usable_height_cm"])
        self.assertTrue(hidden["manual_height_required"])
        shown = self._replay_fixture(
            5, [], None, truncate=True, toe_bias_px=-3, diagnostics=True
        )[-1]
        self.assertAlmostEqual(shown["apparent_height_cm"], 172.5, delta=0.3)
        self.assertIsNone(shown["usable_height_cm"])
        self.assertTrue(shown["manual_height_required"])
        self.assertFalse(shown["depth_verified"])
        self.assertFalse(shown["sizing_enabled"])

    def test_wrong_survey_is_blocked_exactly_like_the_unsurveyed_case(self):
        # The operator measures 204 cm to a person standing at 199 cm. The
        # survey is an operator input, not evidence, so it unlocks nothing.
        wrong = ["--survey-cm", "74", "204", "204"]
        hidden = self._replay_fixture(5, wrong, 0, truncate=True, toe_bias_px=-3)[-1]
        self.assertIsNone(hidden["standing_line_apparent_cm"])
        self.assertIsNone(hidden["apparent_height_cm"])
        self.assertIsNone(hidden["usable_height_cm"])
        self.assertTrue(hidden["manual_height_required"])
        shown = self._replay_fixture(
            5, wrong, 0, truncate=True, toe_bias_px=-3, diagnostics=True
        )[-1]
        self.assertIsNone(shown["apparent_height_cm"])
        self.assertIsNone(shown["usable_height_cm"])
        self.assertTrue(shown["manual_height_required"])
        self.assertFalse(shown["depth_verified"])
        self.assertFalse(shown["sizing_enabled"])
        self.assertAlmostEqual(shown["standing_line_apparent_cm"], 172.5, delta=0.3)

    def test_station_blocked_summary_requires_a_manual_height(self):
        flags = ["--patterned-floor", "--station-window", "210", "513"]
        for diagnostics in (False, True):
            with self.subTest(diagnostics=diagnostics):
                lines = self._replay_fixture(
                    0,
                    flags,
                    1,
                    pixel_bottom=380,
                    empty_frames=2,
                    diagnostics=diagnostics,
                )
                self.assertEqual(len(lines), 1)
                self.assertEqual(lines[0]["event"], "station_blocked")
                self.assertEqual(lines[0]["reason"], "floor_texture")
                self.assertEqual(lines[0]["frames_analyzed"], 0)
                self.assertIsNone(lines[0]["apparent_height_cm"])
                self.assertIsNone(lines[0]["standing_line_apparent_cm"])
                self.assertIsNone(lines[0]["usable_height_cm"])
                self.assertTrue(lines[0]["manual_height_required"])
                self.assertEqual(
                    lines[0]["height_unavailable_reason"],
                    "station_blocked_before_capture",
                )
                self.assertFalse(lines[0]["depth_verified"])
                self.assertFalse(lines[0]["sizing_enabled"])

    def test_diagnostic_flag_cannot_be_abbreviated(self):
        # allow_abbrev=False on the replay subparser. A near miss is rejected
        # before any file is opened or any model is loaded.
        for flag in ("--diagnostic", "--diagnostic-height", "--diagnostic_heights"):
            with self.subTest(flag=flag):
                err = io.StringIO()
                with (
                    patch.object(cv2, "VideoCapture") as reader,
                    patch.object(app, "landmarker") as model,
                    redirect_stderr(err),
                    self.assertRaises(SystemExit),
                ):
                    app.main(["replay", "sample.avi", ACK, flag])
                self.assertIn("unrecognized arguments", err.getvalue())
                reader.assert_not_called()
                model.assert_not_called()

    def test_diagnostic_flag_does_not_bypass_the_acknowledgement(self):
        err = io.StringIO()
        with (
            patch.object(cv2, "VideoCapture") as reader,
            patch.object(app, "landmarker") as model,
            redirect_stderr(err),
            self.assertRaises(SystemExit),
        ):
            app.main(["replay", "sample.avi", "--diagnostic-heights"])
        self.assertIn(ACK, err.getvalue())
        reader.assert_not_called()
        model.assert_not_called()

    def _replay_fixture(
        self,
        gap_cm,
        options,
        exit_code,
        *,
        truncate=False,
        toe_bias_px=0,
        pixel_bottom=None,
        shadow=False,
        pattern=False,
        empty_frames=1,
        diagnostics=False,
    ):
        if diagnostics:
            options = [*options, "--diagnostic-heights"]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sequence.avi"
            frame = np.full((1200, 720), 255, np.uint8)
            if pattern:
                frame[1000:, :] = np.tile([90] * 4 + [230] * 4, 90)
            if shadow:
                for x in range(240, 304, 8):
                    frame[1143:1167, x : x + 8] = 136 if x % 16 else 232
            for code, height in [(10, 30), (11, 90), (12, 150)]:
                put_tag(frame, code, 75, 1140 - 6 * height)
            writer = cv2.VideoWriter(
                str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10, (720, 1200)
            )
            self.assertTrue(writer.isOpened())
            for index in range(56):
                if pixel_bottom is not None and index == empty_frames:
                    frame[900:1143, 245:300] = 10
                    frame[900 : 3 * (pixel_bottom + 1), 430:470] = 30
                    if shadow:
                        frame[1143:1167, 240:304] //= 2
                writer.write(cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR))
            writer.release()

            def mock_pose(_model, _image, ms):
                if pixel_bottom is not None and ms < empty_frames * 100:
                    return [], None
                pts, mask = projected_sample(gap_cm, side=ms >= 4000)
                if truncate:
                    mask[381:] = 0
                for idx in (31, 32):
                    pts[idx].y += toe_bias_px / mask.shape[0]
                return [pts], cv2.resize(
                    mask, (720, 1200), interpolation=cv2.INTER_NEAREST
                )

            buf = io.StringIO()
            with (
                patch.object(app, "landmarker"),
                patch.object(app, "infer", mock_pose),
                redirect_stdout(buf),
            ):
                result = app.main(["replay", str(path), ACK, *options])
                if exit_code is not None:
                    self.assertEqual(result, exit_code)
                else:
                    self.assertIn(result, (0, 1))
            lines = [json.loads(line) for line in buf.getvalue().splitlines()]
            self.assertFalse(lines[-1]["sizing_enabled"])
            self.assertFalse(lines[-1]["depth_verified"])
            return lines

    def test_unreadable_input_is_never_a_successful_control(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            (p / "a.png").write_bytes(b"broken input")
            with redirect_stdout(io.StringIO()):
                result = app.main(
                    [
                        "scale",
                        str(p),
                        "--width-cm",
                        "14",
                        "--height-cm",
                        "21",
                        "--lens",
                        "rear",
                        "--zoom",
                        "1",
                        "--lighting",
                        "indoor",
                        "--position",
                        "covered",
                        "--out",
                        str(p / "trial.csv"),
                    ]
                )
            self.assertNotEqual(result, 0)

    @unittest.skipUnless(REAL_MP and POSE_JPG.is_file(), MP_REASON + " with pose.jpg")
    def test_real_mediapipe_inference(self):
        image = public_image()
        with app.landmarker() as model:
            poses, mask = app.infer(model, image, 0)
            self.assertEqual(len(poses), 1)
            self.assertEqual(len(poses[0]), 33)
            self.assertEqual(mask.shape, image.shape[:2])
            self.assertGreater(mask.max(), 0.8)
            self.assertLess(mask.min(), 0.2)
            # Fake floor for a posture-only check. This is a yoga stance.
            with self.assertRaisesRegex(Retry, "stand_upright"):
                app.inspect_pose(poses, mask, Scale(2.5, 637, 55))
