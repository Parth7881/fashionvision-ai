"""G3 linked-path XY parity check (Windows only). No run results are recorded here.

Compares measurement.pose_link.PoseLink against pinned MediaPipe 0.10.35
PoseLandmarker (IMAGE mode, same verified model bytes) on one approved public
fixture and one synthetic all-black frame. Engineering parity only: this says
nothing about pose quality, readiness, depth, height or any measurement.

Known systematic: reference landmarks are de-normalised with x*W / y*H
(MediaPipe's own convention) while the quarter-turn map flips with W-1 indexing,
so a sub-pixel bias is expected and is NOT a measured result.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

FIXTURE = Path(__file__).resolve().parent / "models" / "pose.jpg"
FIXTURE_SHA256 = "c8a830ed683c0276d713dd5aeda28f415f10cd6291972084a40d0d8b934ed62b"
MEDIAPIPE_PIN = "0.10.35"
LITERT_PIN = "2.3.0"  # ai-edge-litert distribution used by the linked path
MEAN_TOL = 0.005
MAX_TOL = 0.015
ROTATIONS = {
    90: cv2.ROTATE_90_COUNTERCLOCKWISE,
    180: cv2.ROTATE_180,
    270: cv2.ROTATE_90_CLOCKWISE,
}
SDK_NOTICE = (
    "NOTICE: MediaPipe Tasks constructs a TasksStatsLogger, so running this may send "
    "usage and performance metrics to Google. What else the runtime can send is not "
    "verified here. Fixtures only: the approved public image and synthetic frames; no "
    "customer data, no private input, no file arguments accepted."
)


def load_fixture():
    """Read the pinned approved fixture, failing closed on digest mismatch."""
    raw = FIXTURE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != FIXTURE_SHA256:
        raise ValueError("pose.jpg digest does not match the approved fixture")
    bgr = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if bgr is None or bgr.ndim != 3 or bgr.shape[2] != 3:
        raise ValueError("pose.jpg did not decode to a 3-channel BGR image")
    return bgr


def forward_map(xy, upright_w, upright_h, clockwise):
    """Map upright pixel centres into the rotated frame.

    Independent of pose_link.to_source: parameterised by UPRIGHT size, not by
    the original frame size, so the two implementations cross-check.
    """
    xy = np.asarray(xy, dtype=np.float64)
    if xy.ndim != 2 or xy.shape[1] != 2:
        raise ValueError("xy must be an Nx2 array")
    x, y = xy[:, 0], xy[:, 1]
    if clockwise == 0:
        return np.stack([x, y], axis=1)
    if clockwise == 90:
        return np.stack([y, (upright_w - 1) - x], axis=1)
    if clockwise == 180:
        return np.stack([(upright_w - 1) - x, (upright_h - 1) - y], axis=1)
    if clockwise == 270:
        return np.stack([(upright_h - 1) - y, x], axis=1)
    raise ValueError("clockwise must be 0, 90, 180 or 270")


def metrics(a, b):
    """Per-point Euclidean mean / p95 / max in source pixels."""
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    if a.shape != (33, 2) or b.shape != (33, 2):
        raise ValueError("expected two 33x2 landmark arrays")
    if not (np.isfinite(a).all() and np.isfinite(b).all()):
        raise ValueError("non-finite landmark coordinates")
    d = np.linalg.norm(a - b, axis=1)
    return {
        "mean": float(d.mean()),
        "p95": float(np.percentile(d, 95)),
        "max": float(d.max()),
    }


def passed(m, width, height):
    """Preregistered engineering-parity thresholds, scaled by the long side."""
    side = float(max(width, height))
    return m["mean"] <= MEAN_TOL * side and m["max"] <= MAX_TOL * side


def _litert_version():
    """Report the installed ai-edge-litert distribution, failing closed off pin.

    Reads distribution metadata only; it does not import the LiteRT module.
    """
    from importlib.metadata import PackageNotFoundError, version

    try:
        got = version("ai-edge-litert")
    except PackageNotFoundError as exc:
        raise RuntimeError(
            f"ai-edge-litert {LITERT_PIN} is required; none installed"
        ) from exc
    if got != LITERT_PIN:
        raise RuntimeError(f"ai-edge-litert {LITERT_PIN} is required, found {got}")
    return got


def reference_poses(bgr, blob):
    """Lazy pinned MediaPipe reference, detached from the store app."""
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision

    if getattr(mp, "__version__", "") != MEDIAPIPE_PIN:
        raise RuntimeError(f"mediapipe {MEDIAPIPE_PIN} is required")
    options = vision.PoseLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_buffer=blob),
        running_mode=vision.RunningMode.IMAGE,
        num_poses=2,
    )
    rgb = np.ascontiguousarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    h, w = bgr.shape[:2]
    with vision.PoseLandmarker.create_from_options(options) as detector:
        result = detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    poses = []
    for pose in result.pose_landmarks or []:
        if len(pose) != 33:  # fail closed; never slice an unexpected landmark count
            raise ValueError(f"reference pose has {len(pose)} landmarks, expected 33")
        poses.append(np.array([[p.x * w, p.y * h] for p in pose], dtype=np.float64))
    return poses


def run():
    upright = load_fixture()  # digest gate first: no SDK import or model load before it
    h, w = upright.shape[:2]

    from measurement.__main__ import verified_model_bytes
    from measurement.pose_link import PoseLink

    litert = _litert_version()
    blob = verified_model_bytes()
    link = PoseLink(blob)
    refs = reference_poses(upright, blob)
    if len(refs) != 1:
        raise ValueError(
            f"fixture must yield exactly one reference pose, got {len(refs)}"
        )
    ref = refs[0]

    checks = []
    timings = {}
    frames = [(0, upright)] + [
        (c, cv2.rotate(upright, ROTATIONS[c])) for c in (90, 180, 270)
    ]
    for clockwise, frame in frames:
        fh, fw = frame.shape[:2]
        start = time.perf_counter()
        got = link.detect(frame, clockwise=clockwise)
        timings[f"detect_{clockwise}_ms"] = round(
            (time.perf_counter() - start) * 1000, 2
        )
        if got is None:
            raise ValueError(f"linked path returned no pose at clockwise={clockwise}")
        m = metrics(
            np.asarray(got, dtype=np.float64), forward_map(ref, w, h, clockwise)
        )
        checks.append(
            {
                "case": f"clockwise_{clockwise}",
                "long_side_px": int(max(fw, fh)),
                "pass": passed(m, fw, fh),
                **{k: round(v, 4) for k, v in m.items()},
            }
        )

    black = np.zeros((480, 640, 3), dtype=np.uint8)
    start = time.perf_counter()
    if link.has_detection(black):
        raise RuntimeError("detector reported a positive on the black reference frame")
    link_black = link.detect(black, clockwise=0)
    timings["detect_black_ms"] = round((time.perf_counter() - start) * 1000, 2)
    ref_black = reference_poses(black, blob)
    checks.append(
        {
            "case": "black_rejected_by_both",
            "pass": link_black is None and not ref_black,
        }
    )

    import mediapipe as mp

    report = {
        "scope": "XY parity of the linked path only; no sizing, height or depth claim",
        "notice": SDK_NOTICE,
        "versions": {
            "ai_edge_litert": litert,
            "mediapipe": mp.__version__,
            "cv2": cv2.__version__,
            "numpy": np.__version__,
            "python": f"{sys.version_info[0]}.{sys.version_info[1]}",
        },
        "tolerance_fraction_of_long_side": {"mean": MEAN_TOL, "max": MAX_TOL},
        "timings_ms": timings,
        "checks": checks,
    }
    report["pass"] = all(c["pass"] for c in checks)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m measurement.pose_compare",
        description="G3 linked-path XY parity on fixed approved/synthetic fixtures.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--public-or-synthetic",
        dest="opt_in",
        action="store_true",
        required=True,
        help="required exact opt-in; no image, path or other arguments are accepted",
    )
    parser.parse_args(argv)  # exits 2 on any wrong argument, before any SDK import
    print(SDK_NOTICE, file=sys.stderr)
    try:
        report = run()
    except Exception as exc:  # noqa: BLE001 - aggregate failure, no coordinates emitted
        json.dump(
            {"pass": False, "error": f"{type(exc).__name__}: {exc}"},
            sys.stdout,
            indent=2,
        )
        print()
        return 1
    json.dump(report, sys.stdout, indent=2, sort_keys=True)
    print()
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
