"""Offline diagnostic on three pinned Middlebury pairs. No customer input."""

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np

ROOT = Path(__file__).parent
SCENES = ("Recycle-perfect", "Playtable-perfect", "Recycle-imperfect")
BAND_MM = 20


@dataclass(frozen=True)
class Camera:
    width: int
    height: int
    focal: float
    cx: float
    cy: float
    offset: float
    baseline_mm: float
    disparities: int


def asset(scene, name):
    key = f"{scene}/{name}"
    hashes = dict(
        line.split()[::-1]
        for line in (ROOT / "middlebury.sha256").read_text("ascii").splitlines()
    )
    expected = hashes[key]
    data = (ROOT / "models" / "fv302" / key).read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("fixture mismatch")
    return data


def calibration(raw):
    fields = dict(line.split("=") for line in raw.decode("ascii").splitlines())
    left = np.fromstring(fields["cam0"][1:-1].replace(";", " "), sep=" ")
    right = np.fromstring(fields["cam1"][1:-1].replace(";", " "), sep=" ")
    offset = float(fields["doffs"])
    if not np.allclose(right - left, [0, 0, offset, 0, 0, 0, 0, 0, 0], atol=0.001):
        raise ValueError("incompatible camera matrices")
    return Camera(
        int(fields["width"]),
        int(fields["height"]),
        float(left[0]),
        float(left[2]),
        float(left[5]),
        offset,
        float(fields["baseline"]),
        int(fields["ndisp"]),
    )


def read_pfm(raw, width, height):
    # Middlebury stores pixel disparities, not display-normalized intensities.
    kind, size, scale, payload = raw.split(b"\n", 3)
    if (
        kind != b"Pf"
        or size.split() != [str(width).encode(), str(height).encode()]
        or scale != b"-0.003922"
        or len(payload) != width * height * 4
    ):
        raise ValueError("unexpected reference layout")
    return np.frombuffer(payload, "<f4").reshape(height, width)[::-1]


def rays(cam):
    return [
        (
            (round(x * (cam.width - 1)), round(y * (cam.height - 1))),
            (round(x * (cam.width - 1)), round((y + 0.5) * (cam.height - 1))),
        )
        for x in np.linspace(0.2, 0.8, 9)
        for y in np.linspace(0.15, 0.35, 5)
    ]


def location(cam, y, disparity, multiplier=1.0):
    if disparity is None or not math.isfinite(disparity) or disparity < 0:
        return None
    if disparity + cam.offset <= 0:
        return None
    z = cam.focal * cam.baseline_mm * multiplier / (disparity + cam.offset)
    return z, (y - cam.cy) * z / cam.focal


def reference(cam, x, y, disparity):
    # Independent reconstruction path using the published correspondence.
    if disparity is None or not math.isfinite(disparity) or disparity < 0:
        return None
    f = cam.focal
    left = np.array([[f, 0, cam.cx, 0], [0, f, cam.cy, 0], [0, 0, 1, 0]], float)
    right = left.copy()
    right[0, 2] += cam.offset
    right[0, 3] = -f * cam.baseline_mm
    point = cv2.triangulatePoints(
        left,
        right,
        np.array([[x], [y]], float),
        np.array([[x - disparity], [y]], float),
    ).ravel()
    if not np.isfinite(point).all() or abs(point[3]) < 1e-12:
        return None
    z = point[2] / point[3]
    return (z, point[1] / point[3]) if z > 0 else None


def span(first, second):
    if first is None or second is None:
        return None
    return abs(second[1] - first[1])


def matches(left, right, cam):
    if any(im is None or im.shape != (cam.height, cam.width) for im in (left, right)):
        raise ValueError("image geometry")
    matcher = cv2.StereoSGBM_create(
        minDisparity=0,
        numDisparities=16 * math.ceil(cam.disparities / 16),
        blockSize=5,
        P1=8 * 25,
        P2=32 * 25,
        disp12MaxDiff=1,
        preFilterCap=31,
        uniquenessRatio=10,
        speckleWindowSize=50,
        speckleRange=2,
    )
    forward = matcher.compute(left, right).astype(np.float32) / 16
    # Mirror both images for positive disparity in the reverse direction.
    reverse = matcher.compute(cv2.flip(right, 1), cv2.flip(left, 1))
    return forward, reverse[:, ::-1].astype(np.float32) / 16


def checked(left, right, x, y):
    h, w = left.shape
    if not (2 <= x < w - 2 and 2 <= y < h - 2):
        return None
    d = float(left[y, x])
    if not math.isfinite(d) or d < 0 or x - d < 0:
        return None
    reverse = float(right[y, round(x - d)])
    if not math.isfinite(reverse) or reverse < 0 or abs(reverse - d) > 1:
        return None
    patch = left[y - 2 : y + 3, x - 2 : x + 3]
    if np.count_nonzero((patch >= 0) & (np.abs(patch - d) <= 2)) < 21:
        return None
    return d


def score(truth, estimates):
    errors = []
    missing = refused = 0
    for expected, observed in zip(truth, estimates, strict=True):
        if expected is None:
            missing += 1
        elif observed is None:
            refused += 1
        else:
            errors.append(abs(float(expected - observed)))
    within = sum(error <= BAND_MM for error in errors)
    return {
        "planned": missing + refused + len(errors),
        "no_reference": missing,
        "refused": refused,
        "within": within,
        "outside": len(errors) - within,
        "mae_mm": round(sum(errors) / len(errors), 2) if errors else None,
        "max_mm": round(max(errors), 2) if errors else None,
    }


def scene_report(scene):
    cam = calibration(asset(scene, "calib.txt"))
    images = [
        cv2.imdecode(np.frombuffer(asset(scene, name), np.uint8), cv2.IMREAD_GRAYSCALE)
        for name in ("im0.png", "im1.png")
    ]
    start = perf_counter()
    left, right = matches(*images, cam)
    match_ms = round(1000 * (perf_counter() - start))
    points = [pixel for pair in rays(cam) for pixel in pair]
    estimated = {"plane_2m": [], "forward": [], "checked": [], "baseline_plus_3pct": []}
    for x, y in points:
        d = checked(left, right, x, y)
        estimated["plane_2m"].append((2000, (y - cam.cy) * 2000 / cam.focal))
        estimated["forward"].append(location(cam, y, float(left[y, x])))
        estimated["checked"].append(location(cam, y, d))
        estimated["baseline_plus_3pct"].append(location(cam, y, d, 1.03))

    # Open the evaluator's answer key only after every estimate is frozen.
    field = read_pfm(asset(scene, "disp0.pfm"), cam.width, cam.height)
    truth = [reference(cam, x, y, float(field[y, x])) for x, y in points]
    near = [i for i, p in enumerate(truth) if p and 1500 <= p[0] <= 2000]

    def depths(group):
        return [p[0] if p else None for p in group]

    def spans(group):
        return [span(a, b) for a, b in zip(group[::2], group[1::2], strict=True)]

    results = {}
    for method, values in estimated.items():
        results[method] = {
            "depth": score(depths(truth), depths(values)),
            "depth_1500_2000": score(
                [truth[i][0] for i in near], depths([values[i] for i in near])
            ),
            "vertical_span": score(spans(truth), spans(values)),
        }
    return {"scene": scene, "match_ms": match_ms, "methods": results}


def main():
    cv2.setNumThreads(1)
    try:
        reports = [scene_report(scene) for scene in SCENES]
    except (OSError, ValueError, KeyError, cv2.error):
        raise SystemExit("Public fixtures unavailable or invalid. No score.") from None
    print(
        json.dumps(
            {
                "opencv": cv2.__version__,
                "band_mm": BAND_MM,
                "scenes": reports,
                "usable_height_cm": None,
                "sizing_enabled": False,
            },
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
