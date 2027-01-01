"""Stand-alone exploratory wall sweep. Separate from the predeclared matrix; nothing here
changes the model, the 0.5 threshold, or any primary result.
"""

from __future__ import annotations

import json
import math
import sys
import time

SEED_START = 1000
SEED_COUNT = 512
THRESHOLD = 0.5
TOP_N = 5
REPLAY_CAP = 16


class SweepError(RuntimeError):
    """Invalid input, contract drift, or worker failure."""


def screen_hit(peak):
    """Screening-side classification. Mirrors the shipped threshold, never tunes it."""
    return validate_peak(-1, peak) >= THRESHOLD


def validate_peak(seed, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SweepError(f"screening peak for seed {seed} is not numeric: {value!r}")
    peak = float(value)
    if not math.isfinite(peak):
        raise SweepError(f"non-finite screening peak for seed {seed}: {value!r}")
    if not 0.0 <= peak <= 1.0:
        raise SweepError(f"screening peak for seed {seed} outside [0, 1]: {value!r}")
    return peak


def select_candidates(peaks, top_n=TOP_N, threshold=THRESHOLD, cap=REPLAY_CAP):
    """Top-N by peak plus every peak >= threshold, capped. Returns (chosen, truncated, wanted)."""
    if not peaks:
        raise SweepError("no screening peaks to rank")
    seeds = [seed for seed, _ in peaks]
    if len(set(seeds)) != len(seeds):
        raise SweepError("duplicate seeds in screening peaks")
    ordered = sorted(
        ((seed, validate_peak(seed, peak)) for seed, peak in peaks),
        key=lambda row: (-row[1], row[0]),
    )
    chosen = list(ordered[:top_n])
    taken = {seed for seed, _ in chosen}
    chosen.extend(row for row in ordered if row[1] >= threshold and row[0] not in taken)
    chosen.sort(key=lambda row: (-row[1], row[0]))
    return chosen[:cap], len(chosen) > cap, len(chosen)


def rank_replay_mismatches(screened, shadow_hits):
    """Seeds where the screening call and the shadow replay disagree on the Python hit."""
    if set(screened) != set(shadow_hits):
        raise SweepError("replay coverage does not match the ranked candidate set")
    return sorted(
        seed for seed in screened if screen_hit(screened[seed]) != bool(shadow_hits[seed])
    )


def require_flag(flag, argv):
    """Gate on the declared flag only; the provided arguments are never echoed back."""
    if argv != [flag]:
        raise SweepError(
            f"expected exactly one argument, {flag!r}; "
            f"got {len(argv)} argument(s) (withheld, arguments are not echoed)"
        )


def run(argv):
    """Flag gate plus worker gate: study/worker failures fail closed as a neutral SweepError."""
    import measurement.wall_study as ws

    require_flag(ws.FLAG, argv)
    try:
        return _sweep(ws)
    except ws.StudyError as exc:
        raise SweepError(
            f"worker gate: {type(exc).__name__} during sweep (detail withheld)"
        ) from exc


def _sweep(ws):
    import numpy as np

    from measurement import pose_compare as helper
    from measurement import pose_link
    from measurement.__main__ import verified_model_bytes

    litert = helper._litert_version()
    if not litert:
        raise SweepError("helper._litert_version() returned no version")
    for owner, name in ((ws, "HIT_THRESHOLD"), (pose_link, "MIN_SCORE")):
        try:
            found = getattr(owner, name)
        except AttributeError as exc:
            raise SweepError(
                f"{owner.__name__}.{name} is missing; refusing to sweep"
            ) from exc
        if isinstance(found, bool) or not isinstance(found, (int, float)):
            raise SweepError(f"{owner.__name__}.{name} is not numeric: {found!r}")
        if float(found) != THRESHOLD:
            raise SweepError(f"{owner.__name__}.{name} is {found!r}, expected {THRESHOLD}")

    fixture = np.asarray(helper.load_fixture())
    if fixture.ndim != 3 or fixture.shape[2] != 3:
        raise SweepError(f"public fixture is not a BGR frame: shape {fixture.shape}")
    link = pose_link.PoseLink(verified_model_bytes())

    started = time.perf_counter()
    failures = []
    public = ws._evaluate_case(
        link, pose_link, {"id": "sweep-public", "angle": 0, "kind": "public"}, fixture
    )
    black = ws._evaluate_case(
        link,
        pose_link,
        {"id": "sweep-black", "angle": 0, "kind": "synthetic"},
        np.zeros_like(fixture),
    )
    if not (public["hit"] and public["pose_survived"]):
        failures.append("public_positive_control")
    if black["either_hit"]:
        failures.append("black_negative_control")
    if public["disagreement"] or black["disagreement"]:
        failures.append("control_cross_path_disagreement")

    peaks = []
    for seed in range(SEED_START, SEED_START + SEED_COUNT):
        bgr = ws.synth_scene(seed, "geometric", True, False)
        scores = np.asarray(
            link._detector(link._upright(bgr, 0)[0])[2], dtype=np.float64
        ).reshape(-1)
        if scores.size == 0 or not np.all(np.isfinite(scores)):
            raise SweepError(f"python detector returned no finite score for seed {seed}")
        peaks.append((seed, validate_peak(seed, float(scores.max()))))

    candidates, truncated, wanted = select_candidates(peaks)
    screened = {seed: peak for seed, peak in candidates}
    shadow_hits = {}
    replays = []
    for seed, _ in candidates:
        for shadow in (True, False):
            tag = "shadow" if shadow else "plain"
            upright = ws.synth_scene(seed, "geometric", shadow, False)
            case = {
                "id": f"sweep-s{seed}-{tag}",
                "angle": (seed % 4) * 90,
                "kind": "synthetic",
            }
            record = ws._evaluate_case(link, pose_link, case, upright)
            if shadow:
                shadow_hits[seed] = bool(record["hit"])
            replays.append(
                {
                    "id": record["id"],
                    "seed": seed,
                    "shadow": shadow,
                    "angle": record["angle"],
                    "python_score": record["python_score"],
                    "java_score": record["java_score"],
                    "hit": record["hit"],
                    "java_hit": record["java_hit"],
                    "disagreement": record["disagreement"],
                    "pose_survived": record["pose_survived"] if record["either_hit"] else None,
                }
            )

    mismatches = rank_replay_mismatches(screened, shadow_hits)
    if mismatches:
        failures.append("rank_replay_hit_mismatch")
    if any(row["disagreement"] for row in replays):
        failures.append("replay_cross_path_disagreement")

    findings = [row for row in replays if row["hit"] or row["java_hit"]]
    report = {
        "study": "wall_sweep_exploratory",
        "note": "separate from the predeclared matrix; synthetic negatives only, no population rate implied",
        "litert": str(litert),
        "threshold": THRESHOLD,
        "screened": {
            "seeds": SEED_COUNT,
            "first_seed": SEED_START,
            "last_seed": SEED_START + SEED_COUNT - 1,
            "at_or_above_threshold": sum(1 for _, peak in peaks if peak >= THRESHOLD),
            "max_peak": max(peak for _, peak in peaks),
            "argmax_seed": min(peaks, key=lambda row: (-row[1], row[0]))[0],
        },
        "candidates": {
            "selected": [{"seed": seed, "peak": peak} for seed, peak in candidates],
            "wanted": wanted,
            "cap": REPLAY_CAP,
            "truncated": truncated,
        },
        "replays": replays,
        "findings": {
            "count": len(findings),
            "ids": [row["id"] for row in findings],
            "pose_survived": {row["id"]: row["pose_survived"] for row in findings},
        },
        "rank_replay_mismatch_seeds": mismatches,
        "controls": {
            "public": {k: public[k] for k in ("hit", "java_hit", "pose_survived", "disagreement")},
            "black": {k: black[k] for k in ("hit", "java_hit", "pose_survived", "disagreement")},
        },
        "gate_failures": failures,
        "elapsed_ms": round((time.perf_counter() - started) * 1000.0, 3),
    }
    return report, 1 if failures else 0


def main(argv):
    try:
        report, code = run(argv)
    except SweepError as exc:
        print(json.dumps({"study": "wall_sweep_exploratory", "error": f"{exc}"}))
        return 2
    print(json.dumps(report))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
