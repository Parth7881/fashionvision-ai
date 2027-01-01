"""G3 empty-scene false alarm study: synthetic wall negatives against the pinned detector.

Offline diagnostic only. It renders deterministic synthetic empty-wall scenes plus
the pinned public positive and a black control, scores every case through the
pinned LiteRT pose detector on CPU, and cross-checks each one against the real
Android preprocessing (FrameRgb.pack and the PosePipeline letterbox) executed by a
short-lived JVM worker.

Nothing is written to disk, but frames do leave this process: every case is piped
to a short-lived local JVM worker over an ephemeral stdin/stdout pipe, and only
synthetic scenes and the pinned public fixture are ever sent that way. Stdout
carries exactly one aggregate JSON report built from case identifiers, counts,
scores and timings; no pixel, landmark or tensor appears in it.

Limits, stated so the report is not over-read: there is no field frame, no second
detector provider and no device here, so this cannot reproduce the operator's
triggering frame and cannot speak to the Android runtime. A synthetic hit shows
that an empty textured wall can cross the shipped 0.5 threshold, nothing more. No
physical scale, height or size conclusion follows from any number below.
"""

from __future__ import annotations

import hashlib
import json
import math
import struct
import subprocess
import sys
import time

import numpy as np

FLAG = "--public-or-synthetic"

WIDTH = 480
HEIGHT = 640
HIT_THRESHOLD = 0.5
SCORE_TOL = 0.05
DET_SIZE = 224
DET_TENSOR = DET_SIZE * DET_SIZE * 3
ROTATIONS = (0, 90, 180, 270)
SEEDS = (9, 11, 12, 20, 22, 31, 37, 42)
TEXTURES = ("plain", "mottled", "geometric")
SHADOW_MAX_ROW = 320
SENTINEL_SEED = 37
SENTINEL_TEXTURE = "geometric"

WORKER_CMD = [
    "java",
    "-cp",
    "tmp/fv228/classes",
    "ai.fashionvision.inferenceprobe.WallInput",
]
WORKER_TIMEOUT = 20.0


class StudyError(Exception):
    """Fatal diagnostic condition; the run fails closed."""


class WorkerError(StudyError):
    """The Java preprocessing worker failed or returned unusable data."""


def _rng(*parts):
    """Deterministic generator keyed by the given label parts, independent of order of use."""
    key = "|".join(str(part) for part in parts).encode("utf-8")
    return np.random.default_rng(int.from_bytes(hashlib.sha256(key).digest()[:8], "big"))


def _base_illumination(seed):
    """Smooth illumination field shared by every case of one seed."""
    rng = _rng("illumination", seed)
    yy = np.linspace(0.0, 1.0, HEIGHT)[:, None]
    xx = np.linspace(0.0, 1.0, WIDTH)[None, :]
    level = rng.uniform(140.0, 200.0)
    gy = rng.uniform(-0.25, 0.25)
    gx = rng.uniform(-0.18, 0.18)
    return level * (1.0 + gy * (yy - 0.5) + gx * (xx - 0.5))


def _texture_field(seed, texture):
    """Multiplicative wall texture: plain, fine mottled or repeating geometric."""
    rng = _rng("texture", seed, texture)
    if texture == "plain":
        return 1.0 + rng.normal(0.0, 0.004, (HEIGHT, WIDTH))
    if texture == "mottled":
        coarse = rng.normal(0.0, 1.0, (HEIGHT // 16 + 1, WIDTH // 16 + 1))
        blobs = np.repeat(np.repeat(coarse, 16, axis=0), 16, axis=1)[:HEIGHT, :WIDTH]
        return 1.0 + 0.045 * blobs + rng.normal(0.0, 0.012, (HEIGHT, WIDTH))
    if texture == "geometric":
        period = int(rng.integers(18, 34))
        phase = rng.uniform(0.0, math.pi)
        yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH]
        waves = np.sin(2.0 * math.pi * xx / period + phase) * np.sin(
            2.0 * math.pi * yy / period + 0.5 * phase
        )
        tiles = (((xx // period) + (yy // period)) % 2).astype(np.float64)
        return 1.0 + 0.055 * waves + 0.05 * tiles
    raise StudyError("unknown texture " + str(texture))


def _shadow_mask(seed):
    """Strong top band with lit cutouts.

    Geometry and strength vary by seed but never reach SHADOW_MAX_ROW, so the two
    members of a shadow on/off pair are provably identical below that row.
    """
    rng = _rng("shadow", seed)
    mask = np.ones((HEIGHT, WIDTH))
    band = int(rng.integers(150, 300))
    mask[:band] = rng.uniform(0.22, 0.42)
    for _ in range(int(rng.integers(2, 5))):
        x0 = int(rng.integers(0, WIDTH - 60))
        x1 = x0 + int(rng.integers(24, 60))
        y0 = int(rng.integers(0, max(1, band - 40)))
        y1 = min(band, y0 + int(rng.integers(30, 140)))
        mask[y0:y1, x0:x1] = rng.uniform(0.75, 1.0)
    feather = np.linspace(0.0, 1.0, 16)[:, None]
    mask[band - 16:band] = mask[band - 16:band] * (1.0 - feather) + feather
    return mask


def synth_scene(seed, texture, shadow, dim):
    """Deterministic 480 wide by 640 tall BGR uint8 empty-wall negative."""
    if texture not in TEXTURES:
        raise StudyError("unknown texture " + str(texture))
    field = _base_illumination(seed) * _texture_field(seed, texture)
    if dim:
        field = field * 0.34
    if shadow:
        field = field * _shadow_mask(seed)
    cast = _rng("cast", seed).uniform(0.97, 1.03, 3)
    grain = _rng("grain", seed, texture, bool(dim)).normal(0.0, 1.1, (HEIGHT, WIDTH, 3))
    image = field[:, :, None] * cast[None, None, :] + grain
    return np.clip(image, 0.0, 255.0).astype(np.uint8)


def _syn_id(seed, texture, shadow, dim, angle):
    light = "dim" if dim else "norm"
    return f"syn-s{seed}-{texture}-sh{int(shadow)}-{light}-a{angle}"


def build_cases():
    """Full factorial synthetic cases plus controls and the rotation sentinel.

    Each synthetic case runs once at its seed's correction angle. Cases sharing a
    'group' key differ only by the shadow layer, so they are correlated copies and
    must not be counted as independent samples.
    """
    cases = []
    for angle in ROTATIONS:
        cases.append(
            {
                "id": f"ctrl-public-a{angle}",
                "kind": "public",
                "angle": angle,
                "group": "ctrl-public",
            }
        )
        cases.append(
            {
                "id": f"ctrl-black-a{angle}",
                "kind": "black",
                "angle": angle,
                "group": "ctrl-black",
            }
        )
    for seed in SEEDS:
        angle = (seed % 4) * 90
        for texture in TEXTURES:
            for shadow in (False, True):
                for dim in (False, True):
                    light = "dim" if dim else "normal"
                    cases.append(
                        {
                            "id": _syn_id(seed, texture, shadow, dim, angle),
                            "kind": "synthetic",
                            "seed": seed,
                            "texture": texture,
                            "shadow": shadow,
                            "dim": dim,
                            "angle": angle,
                            "condition": f"{texture}|shadow={int(shadow)}|{light}",
                            "group": f"base-s{seed}-{texture}-{light}",
                        }
                    )
    for angle in ROTATIONS:
        cases.append(
            {
                "id": f"sent-s{SENTINEL_SEED}-{SENTINEL_TEXTURE}-sh1-norm-a{angle}",
                "kind": "sentinel",
                "seed": SENTINEL_SEED,
                "texture": SENTINEL_TEXTURE,
                "shadow": True,
                "dim": False,
                "angle": angle,
                "group": "sentinel-rotations",
            }
        )
    return cases


def case_frame(case, fixture):
    """Upright BGR frame for one case; the fixture is reused, never copied to disk."""
    kind = case["kind"]
    if kind == "public":
        return fixture
    if kind == "black":
        return np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    return synth_scene(case["seed"], case["texture"], case["shadow"], case["dim"])


def sensor_frame(upright_bgr, angle):
    """Frame in sensor orientation, such that `angle` clockwise correction restores upright.

    This is the load-bearing assumption of the study: pose_link applies a clockwise
    rotation, so the sensor frame is the upright frame turned counter-clockwise by
    the same angle. The public positive control at all four rotations exercises it.
    A control failure at 90 and 270 is consistent with an inverted convention but
    does not establish the reason: an orientation sensitive detector, a weak
    fixture or a preprocessing bug produce the same pattern. The per-case
    link._upright equality check below is the direct test of the convention.
    """
    if angle not in ROTATIONS:
        raise StudyError("unsupported correction angle " + str(angle))
    return np.ascontiguousarray(np.rot90(upright_bgr, angle // 90))


def pack_worker_payload(sensor_bgr, angle):
    """Fixed binary protocol: width, height, angle big-endian int32, then packed RGB."""
    image = np.asarray(sensor_bgr)
    if image.dtype != np.uint8 or image.ndim != 3 or image.shape[2] != 3:
        raise StudyError("worker payload must be a 3 channel uint8 BGR frame")
    if angle not in ROTATIONS:
        raise StudyError("unsupported correction angle " + str(angle))
    height, width = image.shape[:2]
    if width <= 0 or height <= 0:
        raise StudyError("worker payload has an empty frame")
    rgb = np.ascontiguousarray(image[:, :, ::-1])
    return struct.pack(">iii", width, height, angle) + rgb.tobytes()


def parse_worker_tensor(raw):
    """Validate the worker's normalized detector input: exact shape, finite, in [-1, 1]."""
    if not isinstance(raw, (bytes, bytearray, memoryview)):
        raise WorkerError("worker output is not bytes-like")
    data = bytes(raw)
    if len(data) != DET_TENSOR * 4:
        raise WorkerError(
            f"worker output is {len(data)} bytes, expected {DET_TENSOR * 4}"
        )
    values = np.frombuffer(data, dtype=">f4").astype(np.float32)
    if not np.all(np.isfinite(values)):
        raise WorkerError("worker output contains non-finite values")
    low = float(values.min())
    high = float(values.max())
    if low < -1.0 - 1e-6 or high > 1.0 + 1e-6:
        raise WorkerError(f"worker output leaves [-1, 1]: min {low!r} max {high!r}")
    return values.reshape(DET_SIZE, DET_SIZE, 3)


def run_worker(sensor_bgr, angle):
    """Run one JVM per case and return (tensor, elapsed_ms). Any fault fails closed."""
    payload = pack_worker_payload(sensor_bgr, angle)
    start = time.perf_counter()
    try:
        proc = subprocess.run(
            WORKER_CMD,
            input=payload,
            capture_output=True,
            timeout=WORKER_TIMEOUT,
            shell=False,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise WorkerError(f"worker timed out after {WORKER_TIMEOUT:.1f}s") from exc
    except OSError as exc:
        raise WorkerError("worker could not be started: " + str(exc)) from exc
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", "replace").strip()[:200]
        raise WorkerError(f"worker exit {proc.returncode}: {detail}")
    return parse_worker_tensor(proc.stdout), elapsed_ms


def classify_hit(score):
    """Shipped threshold comparison. The 0.5 gate is read, never tuned."""
    value = float(score)
    if not math.isfinite(value):
        raise StudyError("non-finite detector score")
    return value >= HIT_THRESHOLD


def _java_score(link, pose_link, tensor):
    """Max sigmoid detector score for a tensor produced by the Android preprocessing."""
    try:
        out = pose_link._invoke(link._det, link._det_in, tensor, link._det_out)
    except AttributeError as exc:
        raise StudyError("pinned PoseLink detector internals unavailable: " + str(exc)) from exc
    if "scores" not in out:
        raise StudyError("detector output map has no 'scores' entry")
    values = np.asarray(pose_link._sigmoid(out["scores"]), dtype=np.float64).reshape(-1)
    if values.size == 0 or not np.all(np.isfinite(values)):
        raise StudyError("java path produced no finite detector score")
    return float(np.max(values))


def _evaluate_case(link, pose_link, case, upright):
    """Score one case on both paths. Returns aggregates only, never pixels or coordinates."""
    angle = case["angle"]
    sensor = sensor_frame(upright, angle)

    rgb = link._upright(sensor, angle)[0]
    expected_rgb = np.ascontiguousarray(np.asarray(upright)[:, :, ::-1])
    if not np.array_equal(np.asarray(rgb), expected_rgb):
        raise StudyError(
            "link._upright output is not the upright frame with reversed channels for "
            + case["id"]
        )

    start = time.perf_counter()
    scores = link._detector(rgb)[2]
    python_ms = (time.perf_counter() - start) * 1000.0
    scores = np.asarray(scores, dtype=np.float64).reshape(-1)
    if scores.size == 0 or not np.all(np.isfinite(scores)):
        raise StudyError("python detector returned no finite score for " + case["id"])
    python_score = float(np.max(scores))

    tensor, worker_ms = run_worker(sensor, angle)
    java_score = _java_score(link, pose_link, tensor)

    hit = classify_hit(python_score)
    java_hit = classify_hit(java_score)
    delta = abs(python_score - java_score)

    pose_survived = None
    if case["kind"] == "public" or hit:
        pose_survived = link.detect(sensor, angle) is not None

    return {
        "id": case["id"],
        "angle": angle,
        "python_score": round(python_score, 6),
        "java_score": round(java_score, 6),
        "delta": round(delta, 6),
        "hit": hit,
        "java_hit": java_hit,
        "pose_survived": pose_survived,
        "either_hit": bool(hit or java_hit),
        "disagreement": bool(hit != java_hit or delta > SCORE_TOL),
        "python_ms": python_ms,
        "worker_ms": worker_ms,
    }


def _slim(record):
    """Per-case line kept in the report: identifiers and scalars only."""
    return {
        "id": record["id"],
        "angle": record["angle"],
        "python_score": record["python_score"],
        "java_score": record["java_score"],
        "hit": record["hit"],
        "java_hit": record["java_hit"],
        "either_hit": record["either_hit"],
        "pose_survived": record["pose_survived"],
    }


def _stats(values):
    if not values:
        return {"n": 0, "mean_ms": None, "max_ms": None}
    return {
        "n": len(values),
        "mean_ms": round(sum(values) / len(values), 3),
        "max_ms": round(max(values), 3),
    }


EXPECTED_CASES = 108


def _rotation_angles_ok(rows):
    """True only when rows cover each correction angle exactly once."""
    angles = [row.get("angle") for row in rows]
    return len(angles) == len(ROTATIONS) and sorted(angles) == sorted(ROTATIONS)


def evaluate_gates(report):
    """Fail-closed gates. Negative hits are findings and deliberately do not gate."""
    failures = []
    controls = report.get("controls", {})
    public = controls.get("public", {}).get("rotations", [])
    if len(public) != len(ROTATIONS) or not all(
        bool(row.get("hit")) and bool(row.get("pose_survived")) for row in public
    ):
        failures.append("public_positive_control")
    black = controls.get("black", {}).get("rotations", [])
    if len(black) != len(ROTATIONS):
        failures.append("black_control_incomplete")
    elif any(bool(row.get("hit")) for row in black):
        failures.append("black_control")
    sentinel = report.get("sentinel", {}).get("rotations", [])
    if not _rotation_angles_ok(public) or not _rotation_angles_ok(black):
        failures.append("control_angles_incomplete_or_duplicated")
    if not _rotation_angles_ok(sentinel):
        failures.append("sentinel_angles_incomplete_or_duplicated")
    counts = report.get("counts", {})
    if counts.get("planned") != EXPECTED_CASES or counts.get("evaluated") != EXPECTED_CASES:
        failures.append("incomplete_case_matrix")
    findings = report.get("findings", {})
    if findings.get("sentinel_hits") != sum(1 for row in sentinel if bool(row.get("hit"))):
        failures.append("sentinel_hit_inconsistency")
    if report.get("disagreements"):
        failures.append("detector_disagreement")
    if report.get("worker_failures"):
        failures.append("worker_failure")
    return failures


def _run_study():
    """Execute the study. SDK imports happen here, after the flag has been accepted."""
    from measurement import pose_compare as helper

    litert = str(helper._litert_version())
    fixture = np.asarray(helper.load_fixture())
    if fixture.dtype != np.uint8 or fixture.ndim != 3 or fixture.shape[2] != 3:
        raise StudyError("pinned fixture is not a 3 channel uint8 BGR image")

    from measurement import pose_link
    from measurement.__main__ import verified_model_bytes

    if float(pose_link.MIN_SCORE) != HIT_THRESHOLD:
        raise StudyError("pose_link.MIN_SCORE is not the shipped 0.5 gate; refusing to study it")

    link = pose_link.PoseLink(verified_model_bytes())

    report = {
        "study": "g3-empty-scene-false-alarm",
        "status": "complete",
        "mode": FLAG,
        "litert": litert,
        "threshold": HIT_THRESHOLD,
        "score_tolerance": SCORE_TOL,
        "frame": {"width": WIDTH, "height": HEIGHT, "format": "BGR uint8"},
        "counts": {},
        "conditions": {},
        "controls": {"public": {"rotations": []}, "black": {"rotations": []}},
        "sentinel": {
            "case": f"s{SENTINEL_SEED}-{SENTINEL_TEXTURE}-shadow-normal",
            "rotations": [],
        },
        "disagreements": [],
        "worker_failures": [],
        "max_abs_delta": {"value": None, "id": None},
        "synthetic_cases": [],
        "findings": {
            "label": "empty-scene negatives at or above the shipped threshold",
            "negative_hits": [],
            "either_path_hits": [],
            "sentinel_hits": 0,
        },
        "correlated_groups": {
            "paired_shadow": "synthetic cases sharing a group key differ only by the shadow layer",
            "rotation_copies": "ctrl-public, ctrl-black and sent-* repeat one scene over four rotations",
            "sentinel_duplicate_of": _syn_id(
                SENTINEL_SEED, SENTINEL_TEXTURE, True, False, (SENTINEL_SEED % 4) * 90
            ),
        },
        "timing": {},
        "limits": [
            "no field frame, no device, no second provider: the triggering frame is not reproduced",
            "synthetic scenes only; no claim about the Android runtime or physical scale",
        ],
    }

    python_ms = []
    worker_ms = []
    evaluated = 0
    cases = build_cases()
    started = time.perf_counter()

    for case in cases:
        frame = case_frame(case, fixture)
        try:
            record = _evaluate_case(link, pose_link, case, frame)
        except WorkerError as exc:
            report["worker_failures"].append({"id": case["id"], "error": str(exc)[:200]})
            report["status"] = "aborted-worker-failure"
            break
        evaluated += 1
        python_ms.append(record["python_ms"])
        worker_ms.append(record["worker_ms"])
        kind = case["kind"]

        worst = report["max_abs_delta"]
        if worst["value"] is None or record["delta"] > worst["value"]:
            worst["value"] = record["delta"]
            worst["id"] = record["id"]

        if record["disagreement"]:
            report["disagreements"].append(
                {
                    "id": record["id"],
                    "python_score": record["python_score"],
                    "java_score": record["java_score"],
                    "delta": record["delta"],
                    "threshold_agreement": record["hit"] == record["java_hit"],
                }
            )

        if kind == "public":
            report["controls"]["public"]["rotations"].append(_slim(record))
        elif kind == "black":
            report["controls"]["black"]["rotations"].append(_slim(record))
        elif kind == "sentinel":
            report["sentinel"]["rotations"].append(_slim(record))
        else:
            bucket = report["conditions"].setdefault(
                case["condition"],
                {"cases": 0, "hits": 0, "max_score": None, "worst_id": None},
            )
            bucket["cases"] += 1
            bucket["hits"] += int(record["hit"])
            if bucket["max_score"] is None or record["python_score"] > bucket["max_score"]:
                bucket["max_score"] = record["python_score"]
                bucket["worst_id"] = record["id"]

        if kind == "synthetic":
            report["synthetic_cases"].append(_slim(record))
        if kind in ("synthetic", "sentinel"):
            if record["hit"]:
                if kind == "sentinel":
                    report["findings"]["sentinel_hits"] += 1
                else:
                    report["findings"]["negative_hits"].append(_slim(record))
            if record["either_hit"]:
                report["findings"]["either_path_hits"].append(_slim(record))

    sentinel_scores = [row["python_score"] for row in report["sentinel"]["rotations"]]
    if sentinel_scores:
        report["sentinel"]["rotation_spread"] = round(
            max(sentinel_scores) - min(sentinel_scores), 6
        )
    report["findings"]["count"] = len(report["findings"]["negative_hits"])
    report["counts"] = {
        "planned": len(cases),
        "evaluated": evaluated,
        "synthetic": sum(1 for c in cases if c["kind"] == "synthetic"),
        "paired_shadow_groups": len({c["group"] for c in cases if c["kind"] == "synthetic"}),
        "controls": sum(1 for c in cases if c["kind"] in ("public", "black")),
        "sentinel": sum(1 for c in cases if c["kind"] == "sentinel"),
    }
    report["timing"] = {
        "python_detector": _stats(python_ms),
        "java_worker": _stats(worker_ms),
        "wall_s": round(time.perf_counter() - started, 3),
    }
    return report


def main(argv=None):
    """Entry point. The exact flag is required before any SDK import or model load."""
    args = list(sys.argv[1:] if argv is None else argv)
    if args != [FLAG]:
        print("wall_study: refused.", file=sys.stderr)
        print("wall_study: this study runs only on the pinned public fixture and", file=sys.stderr)
        print("wall_study: synthetic scenes. Pass exactly: " + FLAG, file=sys.stderr)
        print("wall_study: no abbreviations, no input paths, no other arguments.", file=sys.stderr)
        return 2
    try:
        report = _run_study()
    except (StudyError, OSError, ValueError, RuntimeError, TypeError, ImportError, AttributeError) as exc:
        failed = {
            "study": "g3-empty-scene-false-alarm",
            "status": "error",
            "error": f"{type(exc).__name__}: {exc}",
            "gates": {"passed": False, "failures": ["study_error"]},
        }
        print(json.dumps(failed, indent=2, sort_keys=True))
        return 2
    failures = evaluate_gates(report)
    report["gates"] = {"passed": not failures, "failures": failures}
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if not failures else 2


if __name__ == "__main__":
    sys.exit(main())
