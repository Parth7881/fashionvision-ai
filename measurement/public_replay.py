"""Offline, fixed public inputs only. A network observation is not a scale or fit."""

import csv
import hashlib
import json
import os
import statistics
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from time import perf_counter

import cv2

from .__main__ import analyze, verified_model_bytes
from .capture import Session
from .pose_link import PoseLink, UncertainPose
from .station import Retry

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "output/data/vision-test-760"
REPORT = ROOT / "output/data/detection-761"
MANIFEST = "66f0a0ae752555595ae76ac38deb28e69891ca4128ce5113f330db993de2ad72"


class CountingLink(PoseLink):
    """Observe the pre-filter result without invoking inference twice."""

    def raw_observation(self, bgr):
        people, mask = super().raw_observation(bgr)
        self.raw = bool(people)
        return people, mask


def check_controls(rows, results):
    """Refuse both new false accepts and a silent all-negative regression."""
    refs = {"P2/ref-front.jpeg", "P2/ref-left.jpeg"}
    photos = {r["file"]: r for r in rows if r["file"] in refs}
    if photos.keys() != refs:
        raise ValueError("Missing positive controls")
    engine = PoseLink(verified_model_bytes())
    for name, row in photos.items():
        path = PACK / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["local_sha256"]:
            raise ValueError(f"Fixture changed: {name}")
        people, mask = engine.observe(cv2.imread(str(path)))
        if len(people) != 1 or mask is None:
            raise RuntimeError(f"Lost standing reference: {name}")
    desk = next(r for r in results if r["file"] == "P1/pose.mp4")
    baseline = json.loads((PACK / "desk-check.json").read_text(encoding="utf-8-sig"))
    if desk["desk_hits"] != baseline["zero_based_pose_hits"] or desk["raw"] != 45:
        raise RuntimeError("Raw desk baseline changed. Review before comparing rates.")
    for r in results:
        if r["standing"] + r["rejected"] + r["uncertain"] + r["no_pose"] != r["frames"]:
            raise RuntimeError(f"Missing outcomes: {r['file']}")
        if (
            r["measurement_frames"]
            or r["capture_front"]
            or r["capture_side"]
            or (r["file"].startswith("P1/") and r["standing"])
        ):
            raise RuntimeError(f"Unexpected acceptance: {r['file']}")


def replay(row):
    cv2.setNumThreads(1)
    name = row["file"]
    path = PACK / name
    if hashlib.sha256(path.read_bytes()).hexdigest() != row["local_sha256"]:
        raise ValueError(f"Fixture changed: {name}")
    link = CountingLink(verified_model_bytes())
    session = Session()
    totals = Counter()
    errors = Counter()
    times = []
    raw_frames = []
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(name)
    try:
        while True:
            ok, image = cap.read()
            if not ok:
                break
            ms = cap.get(cv2.CAP_PROP_POS_MSEC)
            start = perf_counter()
            # Drive the real reference-first path, including the failure state.
            try:
                observation = analyze(link, image, ms, diagnostic_torso=True)
            except Retry as exc:
                errors[str(exc)] += 1
                event = session.advance(ms, None, str(exc))
            else:
                totals["measurement_frames"] += 1
                event = session.advance(ms, observation)
            if event in ("capture_front", "capture_side"):
                totals[event] += 1
            # Also check posture independently when there is no station marker.
            link.raw = False
            try:
                people, _ = link.observe(image)
            except UncertainPose:
                totals["rejected" if link.raw else "uncertain"] += 1
            else:
                totals["standing" if people else "no_pose"] += 1
            if link.raw:
                raw_frames.append(len(times))
            times.append(1000 * (perf_counter() - start))
    finally:
        cap.release()
    if (
        len(times) != int(row["frames"])
        or len(raw_frames) != totals["standing"] + totals["rejected"]
    ):
        raise RuntimeError(f"Frame count mismatch: {name} {len(times)}")
    result = dict(
        file=name,
        frames=len(times),
        raw=len(raw_frames),
        **{
            k: totals[k]
            for k in (
                "standing",
                "rejected",
                "uncertain",
                "no_pose",
                "measurement_frames",
                "capture_front",
                "capture_side",
            )
        },
        median_ms=round(statistics.median(times), 2),
        reasons=json.dumps(errors, sort_keys=True),
    )
    if name == "P1/pose.mp4":
        result["desk_hits"] = raw_frames
    print(name, len(times), len(raw_frames), totals["standing"], errors, flush=True)
    (REPORT / (path.stem + ".json")).write_text(json.dumps(result), encoding="utf8")
    return result


def main():
    manifest = PACK / "manifest.csv"
    if hashlib.sha256(manifest.read_bytes()).hexdigest() != MANIFEST:
        raise ValueError("Use the frozen public replay pack")
    with manifest.open(encoding="utf-8-sig") as f:
        fixtures = list(csv.DictReader(f))
        rows = [r for r in fixtures if r["media"] == "video"]
    REPORT.mkdir(exist_ok=True, parents=True)
    rows.sort(key=lambda r: -int(r["frames"]))
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
        results = list(pool.map(replay, rows))
    check_controls(fixtures, results)
    for r in results:
        r.pop("desk_hits", None)
    with (REPORT / "all-videos.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(sorted(results, key=lambda r: r["file"]))


if __name__ == "__main__":
    main()
