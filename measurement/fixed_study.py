"""Fixed-camera counterexamples. Generated marker images, no camera or file inputs."""

import json
from collections import Counter
from itertools import product
from time import perf_counter

import cv2
import numpy as np

from .fixed_station import (
    HEIGHT,
    LAYOUT,
    WIDTH,
    K,
    calibrate,
    measure,
    pair_interval,
    span_interval,
)
from .station import VOCAB, Retry

# camera pitch, roll in degrees, side displacement in cm
POSES = ((0, 0, 0), (3, 0, -5), (-3, 1, 5), (1, -2, 0))
DEPTHS = (-10, -5, 0, 5, 10)
HEIGHTS = (140, 170, 190)
BAND_CM = 2.0


def project(points, pose):
    # Independent forward pinhole projection with explicit Euler angles.
    pitch, roll, shift = pose
    a, b = np.deg2rad([pitch, roll])
    x, y, z = (np.asarray(points) - [shift, -90, -204]).T
    v, d = y * np.cos(a) - z * np.sin(a), y * np.sin(a) + z * np.cos(a)
    u, v = x * np.cos(b) - v * np.sin(b), x * np.sin(b) + v * np.cos(b)
    return np.stack((K[0, 0] * u / d + K[0, 2], K[1, 1] * v / d + K[1, 2]), axis=-1)


def image_controls(pose):
    """Rasterize 6 cm tags under perspective, then detect actual pixel corners."""
    image = np.full((HEIGHT, WIDTH), 255, np.uint8)
    corners = np.array([[-3, -3, 0], [3, -3, 0], [3, 3, 0], [-3, 3, 0]])
    src = np.float32([[0, 0], [95, 0], [95, 95], [0, 95]])
    for i, centre in enumerate(LAYOUT):
        dst = project(centre + corners, pose).astype(np.float32)
        x, y, w, h = cv2.boundingRect(dst)
        if x < 0 or y < 0 or x + w > WIDTH or y + h > HEIGHT:
            raise Retry("reference_clipped")
        warp = cv2.getPerspectiveTransform(src, dst - np.float32([x, y]))
        tag = cv2.aruco.generateImageMarker(VOCAB, i, 96)
        image[y : y + h, x : x + w] = cv2.warpPerspective(
            tag, warp, (w, h), borderValue=255
        )
    params = cv2.aruco.DetectorParameters()
    params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    quads, ids, _ = cv2.aruco.ArucoDetector(VOCAB, params).detectMarkers(image)
    if ids is None or len(set(ids.ravel())) != len(ids):
        raise Retry("missing_or_duplicate")
    return {
        int(i): quad.reshape(4, 2).mean(axis=0)
        for i, quad in zip(ids.ravel(), quads, strict=True)
    }


def _score_bound(row, pose, obs, tip, height, radius):
    row["planned"] += 1
    if obs is None:
        row["blocked"] += 1
        return
    lo, hi = span_interval(pose, tip, depth_radius_cm=radius)
    keep = max(abs(lo - obs.span_cm), abs(hi - obs.span_cm)) <= BAND_CM
    # Only the evaluator below sees the true height.
    row["interval_misses"] += int(not lo <= height <= hi)
    row["kept" if keep else "blocked"] += 1
    row["wrong_kept"] += int(keep and abs(obs.span_cm - height) > BAND_CM)


def pair_study():
    results = {}
    for separation in (12, 24):
        rows = {
            key: Counter(
                planned=0,
                refused=0,
                too_wide=0,
                kept=0,
                wrong_kept=0,
                interval_misses=0,
            )
            for key in ("clean", "wrong_tip")
        }
        for pitch, roll, _ in POSES:
            cameras = []
            for side in (-1, 1):
                setup = (pitch, roll, side * separation / 2)
                tags = image_controls(setup)
                cameras.append((setup, calibrate(tags), tags))
            for x, z, height in product((-15, 0, 15), DEPTHS, HEIGHTS):
                for label, bias in (("clean", 0), ("wrong_tip", 5)):
                    row = rows[label]
                    row["planned"] += 1
                    views = [
                        (pose, tags, np.rint(project((x, -height + bias, z), setup)))
                        for setup, pose, tags in cameras
                    ]
                    try:
                        lo, hi = pair_interval(*views)
                    except Retry:
                        row["refused"] += 1
                        continue
                    row["interval_misses"] += int(not lo <= height <= hi)
                    if hi - lo > 2 * BAND_CM:
                        row["too_wide"] += 1
                        continue
                    row["kept"] += 1
                    row["wrong_kept"] += int(abs((lo + hi) / 2 - height) > BAND_CM)
        results[str(separation)] = rows
    return results


def run():
    started = perf_counter()
    clean = Counter(planned=0, within=0, line_within=0, refused=0)
    hidden = Counter(planned=0, outside=0, refused=0)
    drift = Counter(planned=0, blocked=0)
    failures = Counter()
    sensitivity = {
        key: Counter(planned=0, kept=0, blocked=0, wrong_kept=0, interval_misses=0)
        for key in (
            "wide_clean",
            "wide_hidden",
            "fixture_clean",
            "false_fixture_hidden",
        )
    }
    errors, baseline, position, cropped = [], [], [], []
    for setup in POSES:
        tags = image_controls(setup)
        pose = calibrate(tags)
        for x, z, height in product((-15, 0, 15), DEPTHS, HEIGHTS):
            clean["planned"] += 1
            base, tip = np.rint(project([(x, 0, z), (x, -height, z)], setup))
            try:
                obs = measure(pose, tags, base, tip)
            except Retry as exc:
                clean["refused"] += 1
                failures[str(exc)] += 1
                obs = None
            _score_bound(sensitivity["wide_clean"], pose, obs, tip, height, 10)
            if obs is None:
                continue
            errors.append(abs(obs.span_cm - height))
            position.append(abs(obs.z_cm - z))
            baseline.append(abs(obs.line_span_cm - height))
            clean["within"] += int(errors[-1] <= BAND_CM)
            clean["line_within"] += int(baseline[-1] <= BAND_CM)

        # Hypothetical independent rigid fixture constrains depth to +/-2 cm.
        for x, z, height in product((-15, 0, 15), (-2, 0, 2), HEIGHTS):
            base, tip = np.rint(project([(x, 0, z), (x, -height, z)], setup))
            try:
                obs = measure(pose, tags, base, tip)
            except Retry:
                obs = None
            _score_bound(sensitivity["fixture_clean"], pose, obs, tip, height, 2)

        # Partial occlusion on the optical centreline can mimic the line's floor row.
        for gap, height in product((5, 10), HEIGHTS):
            hidden["planned"] += 1
            base, tip = np.rint(
                project([(setup[2], 0, 0), (setup[2], -height, -gap)], setup)
            )
            try:
                obs = measure(pose, tags, base, tip)
            except Retry:
                hidden["refused"] += 1
                obs = None
            _score_bound(sensitivity["wide_hidden"], pose, obs, tip, height, 10)
            # Negative control: assume a physical constraint that does not exist.
            _score_bound(sensitivity["false_fixture_hidden"], pose, obs, tip, height, 2)
            if obs is None:
                continue
            cropped.append(abs(obs.span_cm - height))
            hidden["outside"] += int(cropped[-1] > BAND_CM)
        for delta in ((1, 0, 0), (0, 1, 0), (0, 0, 2)):
            drift["planned"] += 1
            moved = tuple(a + b for a, b in zip(setup, delta, strict=True))
            changed = image_controls(moved)
            base, tip = project([(0, 0, 0), (0, -170, 0)], moved)
            try:
                measure(pose, changed, base, tip)
            except Retry as exc:
                if str(exc) != "station_moved":
                    raise
                drift["blocked"] += 1

    def stats(values):
        if not values:
            return None
        return {
            "mae_cm": round(float(np.mean(values)), 4),
            "max_cm": round(max(values), 4),
        }

    return {
        "scope": "synthetic rigid segment only",
        "band_cm": BAND_CM,
        "clean": dict(clean),
        "refusals": dict(failures),
        "floor_span": stats(errors),
        "floor_z": stats(position),
        "forced_line_span": stats(baseline),
        "hidden_base": dict(hidden),
        "hidden_span": stats(cropped),
        "drift": dict(drift),
        "sensitivity": sensitivity,
        "paired_views_by_separation_cm": pair_study(),
        "usable_height_cm": None,
        "sizing_enabled": False,
        "elapsed_ms": round((perf_counter() - started) * 1000, 2),
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
