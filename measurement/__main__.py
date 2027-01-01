"""G3 public/synthetic experiments. Read measurement/README.md before use."""

import argparse
import csv
import hashlib
import inspect
import json
import math
import os
import sys
import time
from contextlib import nullcontext
from dataclasses import replace
from functools import partial
from pathlib import Path

import cv2
import numpy as np

from .capture import Session, inspect_pose
from .depth import Survey
from .floor_pixels import FloorReference
from .pose_link import PoseLink, UncertainPose
from .station import Retry, detect, read_scale, trial
from .torso import extract, registered_display

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "models" / "pose_landmarker_lite.task"
SHA256 = "59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a"
FIELDS = [
    "attempt",
    "lens",
    "zoom",
    "lighting",
    "position",
    "actual_width_cm",
    "actual_height_cm",
    "status",
    "px_cm",
    "width_cm",
    "height_cm",
    "width_error_cm",
    "height_error_cm",
    "width_abs_cm",
    "height_abs_cm",
    "elapsed_ms",
]


def positive(s):
    v = float(s)
    if not math.isfinite(v) or v <= 0:
        raise argparse.ArgumentTypeError("Use a finite positive number")
    return v


def batch(args):
    images = sorted(
        p
        for p in args.folder.iterdir()
        if p.is_file() and p.suffix.lower() in {".jpeg", ".jpg", ".png"}
    )
    if not images:
        raise ValueError("No JPEG or PNG input")
    errors = {"width": [], "height": []}
    invalid_controls = 0
    with args.out.open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        for index, path in enumerate(images, start=1):
            start = time.perf_counter()
            row = trial(path, args.width_cm, args.height_cm)
            elapsed = round(1000 * (time.perf_counter() - start), 2)
            writer.writerow(
                dict(
                    attempt=index,
                    lens=args.lens,
                    zoom=args.zoom,
                    lighting=args.lighting,
                    position=args.position,
                    actual_width_cm=args.width_cm,
                    actual_height_cm=args.height_cm,
                    elapsed_ms=elapsed,
                    **row,
                )
            )
            if row["status"] == "measured":
                for axis, values in errors.items():
                    values.append(row[axis + "_error_cm"])
            elif args.position == "covered" and row["status"] != "tape_missing":
                invalid_controls += 1
            elif args.position == "off-line":
                # There is no independent depth detector. A missing tag or
                # corrupt image cannot count as proof of depth rejection.
                invalid_controls += 1
    n = len(errors["width"])
    control = args.position != "on-line"
    summary = {
        "measured": n,
        "rejected": len(images) - n,
        "control_accepted": n if control else 0,
        "invalid_controls": invalid_controls,
        "rejection_rate": round((len(images) - n) / len(images), 4),
        "sizing_enabled": False,
    }
    if n and not control:
        for axis, values in errors.items():
            absolute = np.abs(values)
            summary[axis + "_bias_cm"] = round(float(np.mean(values)), 3)
            summary[axis + "_mae_cm"] = round(float(absolute.mean()), 3)
            summary[axis + "_p90_cm"] = round(float(np.percentile(absolute, 90)), 3)
            summary[axis + "_range_cm"] = (
                round(float(np.ptp(values)), 3) if n > 1 else None
            )
    print(json.dumps(summary))
    return int(n > 0 or invalid_controls > 0) if control else int(n == 0)


def verified_model_bytes():
    """Read and hash the Lite model. Deliberately runs before MediaPipe is imported,
    so an absent or altered asset never loads the SDK."""
    if not MODEL.is_file():
        raise ValueError("Missing Lite model. See measurement/README.md.")
    blob = MODEL.read_bytes()
    if hashlib.sha256(blob).hexdigest() != SHA256:
        raise ValueError("Unverified Lite model. See measurement/README.md.")
    return blob


def landmarker():
    os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".venv" / "mpl-cache"))
    blob = verified_model_bytes()
    import mediapipe as mp

    vision = mp.tasks.vision
    # Prefer the verified bytes; fall back to the path we just hashed on wheels
    # whose BaseOptions predates model_asset_buffer.
    if "model_asset_buffer" in inspect.signature(mp.tasks.BaseOptions).parameters:
        base = mp.tasks.BaseOptions(model_asset_buffer=blob)
    else:
        base = mp.tasks.BaseOptions(model_asset_path=str(MODEL))
    options = vision.PoseLandmarkerOptions(
        base_options=base,
        running_mode=vision.RunningMode.VIDEO,
        num_poses=2,
        output_segmentation_masks=True,
    )
    return vision.PoseLandmarker.create_from_options(options)


def pose_engine(litert):
    if not litert:
        return landmarker()
    # Verify the task and member digests before loading the optional runtime.
    # A missing dependency must never implicitly select MediaPipe Tasks.
    try:
        return nullcontext(PoseLink(verified_model_bytes()))
    except (ImportError, OSError, RuntimeError) as error:
        raise ValueError(
            "Direct LiteRT unavailable. Check the local runtime and model."
        ) from error


def infer(model, image, ms):
    if isinstance(model, PoseLink):
        try:
            return model.observe(image)
        except UncertainPose as error:
            raise Retry(str(error)) from error
        except RuntimeError as error:
            raise ValueError("Direct LiteRT inference failed") from error
    import mediapipe as mp

    frame = mp.Image(
        image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    )
    result = model.detect_for_video(frame, ms)
    masks = result.segmentation_masks
    mask = masks[0].numpy_view() if masks and len(masks) == 1 else None
    if mask is not None and mask.ndim == 3 and mask.shape[-1] == 1:
        mask = mask[:, :, 0]
    return result.pose_landmarks, mask.copy() if mask is not None else None


def analyze(
    model,
    image,
    ms,
    *,
    survey=None,
    reference=None,
    diagnostic_torso=False,
    display=False,
    smooth=False,
):
    if display:
        image, tags = registered_display(image)
        if smooth:
            # Marker identity and scale always come from the original pixels.
            image = cv2.GaussianBlur(image, (5, 5), 1.15)
    else:
        tags = detect(image)
    scale = read_scale(tags)
    if not image.shape[0] * 0.55 < scale.floor_y < image.shape[0]:
        raise Retry("floor")
    poses, mask = infer(model, image, ms)
    check = None
    if reference is not None:
        if mask is not None and mask.shape != image.shape[:2]:
            raise Retry("floor_reference")
        check = partial(reference.check, image, tags, ms)
    obs = inspect_pose(
        poses,
        mask,
        scale,
        survey=survey,
        floor_check=check,
        diagnostic_torso=diagnostic_torso,
        source_image=image,
    )
    if diagnostic_torso:
        obs = replace(obs, profile=extract(image, poses[0], mask, obs))
    return obs


def station_blocked(ms, reason):
    print(
        json.dumps(
            {
                "ms": ms,
                "event": "station_blocked",
                "reason": reason,
                "frames_analyzed": 0,
                "apparent_height_cm": None,
                "standing_line_apparent_cm": None,
                "usable_height_cm": None,
                "manual_height_required": True,
                "height_unavailable_reason": "station_blocked_before_capture",
                "floor_pixels_checked": False,
                "depth_verified": False,
                "sizing_enabled": False,
            }
        )
    )
    return 1


def height_unavailable_reason(complete, survey):
    """Machine-readable reason a replay cannot supply a usable height.

    No sensor in this experiment can establish that the person occupies the
    surveyed standing line, so the answer is never "available".
    """
    if not complete:
        return "session_incomplete"
    if survey is not None:
        return "operator_survey_not_sensor_verified"
    return "no_depth_evidence"


def replay(args):
    live = args.command == "bench-camera"
    display = live or args.command == "bench-video"
    smooth = args.command == "bench-video" and not args.unfiltered
    if live and not 0 <= args.device <= 15:
        raise ValueError("Select a local camera index from 0 to 15")
    if args.diagnostic_torso and args.survey_cm is None:
        raise ValueError("--diagnostic-torso requires --survey-cm")
    pending = args.station_window
    if pending and not args.patterned_floor:
        raise ValueError("--station-window requires --patterned-floor")
    survey = Survey(*args.survey_cm) if args.survey_cm is not None else None
    if not live and (
        args.video.suffix.lower() not in {".mp4", ".mov", ".avi"}
        or not args.video.is_file()
    ):
        raise ValueError("Choose a local MP4, MOV or AVI")
    session = Session()
    reference = None
    latencies = []
    last_ms = None
    previous = None
    shape = None

    def event(ms, state):
        print(json.dumps({"ms": ms, "event": state}), flush=True)

    with pose_engine(args.litert) as model:
        if live:
            event(0, "opening_synthetic_board_camera")
        reader = cv2.VideoCapture(args.device if live else str(args.video))
        try:
            if not reader.isOpened():
                raise ValueError("Camera unavailable" if live else "Unreadable video")
            if live:
                reader.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
                reader.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
            start = time.monotonic()
            while True:
                ok, frame = reader.read()
                if live:
                    stamp = (time.monotonic() - start) * 1000
                    if stamp >= 30000:
                        event(round(stamp), "bench_timeout")
                        break
                    if not ok:
                        raise ValueError("Camera stream interrupted")
                    if min(frame.shape[:2]) < 550:
                        raise ValueError("Camera resolution too low for the test board")
                if not ok:
                    if pending:
                        return station_blocked(last_ms, "missing_empty_frame")
                    break
                if not live:
                    stamp = reader.get(cv2.CAP_PROP_POS_MSEC)
                    if display and stamp >= 30000:
                        event(30000, "bench_timeout")
                        break
                if not math.isfinite(stamp) or stamp < 0:
                    raise ValueError("Invalid video timestamps")
                ms = round(stamp)
                if last_ms is not None:
                    if live and ms == last_ms:
                        continue
                    if ms <= last_ms:
                        raise ValueError("Non-increasing video timestamps")
                    if ms - last_ms < 80:
                        continue
                last_ms = ms
                if shape and frame.shape != shape:
                    raise ValueError("Frame dimensions changed. Restart the trial.")
                shape = frame.shape
                if pending:
                    try:
                        poses, _ = infer(model, frame, ms)
                        if poses:
                            return station_blocked(ms, "empty_scene_required")
                        tags = detect(frame)
                        if reference is None:
                            reference = FloorReference(frame, tags, ms, patterned=True)
                            continue
                        reference.check_station(
                            frame, tags, ms, *pending, survey=survey
                        )
                    except Retry as exc:
                        return station_blocked(ms, str(exc))
                    pending = None
                    print(json.dumps({"ms": ms, "event": "station_check_passed"}))
                    continue
                if (
                    args.empty_first_frame or args.patterned_floor
                ) and reference is None:
                    poses, _ = infer(model, frame, ms)
                    if poses:
                        raise ValueError("Experiment requires an empty first frame")
                    reference = FloorReference(
                        frame, detect(frame), ms, patterned=args.patterned_floor
                    )
                    print(json.dumps({"ms": ms, "event": "floor_reference_ready"}))
                    continue
                t = time.perf_counter()
                try:
                    observation = analyze(
                        model,
                        frame,
                        ms,
                        survey=survey,
                        reference=reference,
                        diagnostic_torso=args.diagnostic_torso,
                        display=display,
                        smooth=smooth,
                    )
                except Retry as exc:
                    state = session.advance(ms, None, str(exc))
                else:
                    state = session.advance(ms, observation)
                latencies.append((time.perf_counter() - t) * 1000)
                if state != previous:
                    event(ms, state)
                previous = state
                if state == "capture_side":
                    break
        finally:
            reader.release()
            if live:
                event(last_ms, "camera_released")
    if not latencies:
        raise ValueError("No readable frames")
    complete = session.height_cm is not None
    diagnostic = session.height_cm if complete and args.diagnostic_heights else None
    print(
        json.dumps(
            {
                "frames_analyzed": len(latencies),
                "pose_engine": "litert_direct" if args.litert else "mediapipe_tasks",
                **(
                    {"display_filter": "gaussian" if smooth else "none"}
                    if display
                    else {}
                ),
                **(
                    {
                        "source": "synthetic_display_camera"
                        if live
                        else "synthetic_display_recording"
                    }
                    if display
                    else {}
                ),
                "apparent_height_cm": diagnostic if survey is None else None,
                "standing_line_apparent_cm": diagnostic if survey is not None else None,
                "measurement_mode": "virtual_display"
                if display
                else "surveyed_standing_line"
                if survey is not None
                else "unsurveyed_apparent",
                "depth_source": "none"
                if display or survey is None
                else "operator_distances",
                "depth_verified": False,
                "floor_pixels_checked": bool(reference and reference.checks),
                "patterned_floor": args.patterned_floor,
                "p50_processing_ms": round(float(np.percentile(latencies, 50)), 2),
                "p95_processing_ms": round(float(np.percentile(latencies, 95)), 2),
                "usable_height_cm": None,
                "manual_height_required": True,
                "height_unavailable_reason": "synthetic_display"
                if display
                else height_unavailable_reason(complete, survey),
                "diagnostic_heights": bool(args.diagnostic_heights),
                **(
                    {
                        "upper_torso_diagnostic": session.torso_result,
                        "usable_chest_mm": None,
                        "manual_chest_required": True,
                    }
                    if args.diagnostic_torso
                    else {}
                ),
                "sizing_enabled": False,
            }
        )
    )
    return int(session.height_cm is None)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    scale = commands.add_parser(
        "scale", help="Score a folder of independent target photos"
    )
    scale.add_argument("folder", type=Path)
    for arg in ("width-cm", "height-cm", "zoom"):
        scale.add_argument("--" + arg, required=True, type=positive)
    scale.add_argument(
        "--lighting", choices=["daylight", "indoor", "dim"], required=True
    )
    scale.add_argument(
        "--position", choices=["on-line", "off-line", "covered"], required=True
    )
    scale.add_argument("--lens", choices=["front", "rear"], required=True)
    scale.add_argument("--out", type=Path, required=True)
    scale.set_defaults(run=batch)
    video = commands.add_parser(
        "replay",
        help="Analyze a local recording without saving images",
        allow_abbrev=False,
    )
    video.add_argument("video", type=Path)
    video.add_argument(
        "--public-or-synthetic",
        action="store_true",
        required=True,
        help="Required acknowledgement that this recording is synthetic or public, "
        "not private media. Inference runs locally, but Google documents that "
        "MediaPipe sends utilization/performance metrics and this build exposes "
        "no switch to disable them. argparse rejects the command before any file "
        "is opened or any model is loaded.",
    )
    video.add_argument(
        "--patterned-floor",
        action="store_true",
        help="Experimental. Includes --empty-first-frame and requires floor texture "
        "plus matching background on both sides. Does not verify depth.",
    )
    video.add_argument(
        "--station-window",
        nargs=2,
        type=int,
        metavar=("LEFT", "RIGHT"),
        help="With --patterned-floor, check two empty sampled frames before "
        "pose capture. Supply the test strip [LEFT, RIGHT) in frame pixels.",
    )
    video.add_argument(
        "--empty-first-frame",
        action="store_true",
        help="Fixed-camera experiment only. First frame must show an empty station "
        "with all tape markers. Compare floor pixels for up to 30 seconds.",
    )
    video.add_argument(
        "--survey-cm",
        type=positive,
        nargs=3,
        metavar=("LENS_HEIGHT", "TAPE_DEPTH", "LINE_DEPTH"),
        help="Experiment only. For level rectified video, supply the measured optical "
        "centre height and axial depths to reference and standing line, all in cm.",
    )
    video.add_argument(
        "--diagnostic-heights",
        action="store_true",
        help="Experiment only. Print the replayed apparent height, or the surveyed "
        "standing-line figure in surveyed mode, as an unverified diagnostic. Off "
        "by default: no sensor here can show that the person occupies the "
        "surveyed line, a wrong survey reproduces the same number, and every "
        "replay still reports usable_height_cm null and manual_height_required "
        "true. This subparser disables prefix matching, so the whole flag is "
        "required and it never substitutes for the acknowledgement.",
    )
    video.add_argument(
        "--diagnostic-torso",
        action="store_true",
        help="Public or synthetic surveyed replay only. Report upper-torso "
        "silhouette spans and shape ambiguity. No verified body or size result.",
    )
    video.set_defaults(run=replay)
    bench = commands.add_parser(
        "bench-camera",
        allow_abbrev=False,
        help="Explicit local camera bench for a synthetic display only. No people.",
    )
    bench.add_argument("--device", type=int, required=True)
    bench.add_argument(
        "--start-synthetic-display-only",
        action="store_true",
        required=True,
        help="Open this camera only for an empty test area with a synthetic display. "
        "No people, reflections or private content. MediaPipe may send usage metrics. "
        "Ctrl+C cancels. No image files are written.",
    )
    recording = commands.add_parser(
        "bench-video",
        allow_abbrev=False,
        help="Local recording of the synthetic display only. Never opens a camera.",
    )
    recording.add_argument("video", type=Path)
    recording.add_argument(
        "--unfiltered",
        action="store_true",
        help="Use original rectified pixels for pose and edge extraction on "
        "an optically captured board. No extra smoothing or automatic retry.",
    )
    recording.add_argument(
        "--synthetic-display-only",
        action="store_true",
        required=True,
        help="Confirm only the synthetic display is recorded, without people, "
        "private content or reflections. MediaPipe may send usage metrics.",
    )
    # Display plane and virtual tape are coplanar. Distance cancels in
    # project(). These are virtual centimetres, never a physical survey.
    bench_defaults = {
        "run": replay,
        "diagnostic_torso": True,
        "diagnostic_heights": False,
        "survey_cm": (90, 200, 200),
        "station_window": None,
        "empty_first_frame": False,
        "patterned_floor": False,
    }
    bench.set_defaults(**bench_defaults)
    recording.set_defaults(**bench_defaults)
    for source in (recording, video, bench):
        source.add_argument(
            "--litert",
            action="store_true",
            help="Use the locally installed direct LiteRT interpreter without "
            "MediaPipe Tasks. No fallback. All existing input restrictions apply.",
        )
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except FileExistsError:
        sys.exit("Report already exists. Choose a new output file.")
    except (ValueError, OSError, cv2.error) as error:
        sys.exit(str(error))
