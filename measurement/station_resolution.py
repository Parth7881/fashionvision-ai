"""Synthetic-only station sensitivity at three sampling densities. No media I/O."""

import json
from time import perf_counter

import cv2

from .station_audit import (
    PLAN,
    fixture_frames,
    fixture_references,
    observe_frames,
    review,
)


def _frames(shape, focal_px, sigma):
    for key, image in fixture_frames(shape=shape, focal_px=focal_px):
        if sigma:
            blurred = cv2.GaussianBlur(image, (0, 0), sigma)
            ok, encoded = cv2.imencode(".jpg", blurred, [cv2.IMWRITE_JPEG_QUALITY, 75])
            if not ok:
                raise RuntimeError("Synthetic encoding failed")
            image = cv2.imdecode(encoded, cv2.IMREAD_GRAYSCALE)
        yield key, image


def evaluate(shape, focal_px, sigma):
    start = perf_counter()
    observations, failures = observe_frames(_frames(shape, focal_px, sigma))
    result = review({"observations": observations, "references": fixture_references()})
    attempts = result["attempts"]
    return {
        "synthetic": True,
        "shape": shape,
        "focal_px": focal_px,
        "blur_sigma_px": sigma,
        "planned": len(PLAN),
        "within": result["within"],
        "outcomes": {
            k: failures.get(k, row.get("reason", row["outcome"]))
            for k, row in attempts.items()
        },
        "worst_scored_mm": max(
            (
                row["worst_mm"]
                for row in attempts.values()
                if row["worst_mm"] is not None
            ),
            default=None,
        ),
        "total_ms_per_slot": round((perf_counter() - start) * 1000 / len(PLAN), 1),
    }


if __name__ == "__main__":
    cv2.setNumThreads(2)
    for shape, focal_px in (
        ((720, 540), 501),
        ((1440, 1080), 1003),
        ((2559, 1920), 1786),
    ):
        for sigma in (0, 1, 2):
            print(json.dumps(evaluate(shape, focal_px, sigma), allow_nan=False))
