"""One fixed AI-generated example only. No user files, face analytics or network."""

import json
from hashlib import sha256
from pathlib import Path

import cv2
import numpy as np
from colour import delta_e, lab
from comparison import request_shapes
from garment import Asset, Key, admit, decode, flat_screen

ROOT = Path(__file__).resolve().parents[1] / "output" / "imagegen" / "part3-04"
ASSET = Asset(
    Key("lab", "sun-tee", "teal", "1"),
    "a315b1f6733e4d02b8815dee0717da5c46e60dacf396beaa8fb7c9c8c7fafef9",
    "short_sleeve_tee",
    "flat_front",
    listed=True,
    stock=True,
    rights=True,
    reviewed=True,
    unobstructed=True,
)
PERSON = "d71f132e682ee703985c64a68d928158563d02231ef29a76e620a2e09bea84e9"
WORN = "7f9ffb8ac90dba8c34132235b0fd127ec15b2962285e03b9a00b1fc48ce50aa6"


def build(person, shirt):
    if (
        sha256(person).hexdigest() != PERSON
        or admit(ASSET.key, ASSET, shirt) != "eligible"
    ):
        return {}
    return request_shapes(person, shirt)


def motif(rgb):
    # Only this SKU's expected yellow disc above white strokes on viewer's right.
    h, w = rgb.shape[:2]
    region = rgb[int(0.18 * h) : int(0.49 * h), w // 2 : int(0.78 * w)]
    r, g, b = cv2.split(region)
    gold = ((r > 195) & (g > 125) & (b < 100)).astype(np.uint8)
    stats = cv2.connectedComponentsWithStats(gold)[2][1:]
    circles = [
        (x, y, width, height)
        for x, y, width, height, area in stats
        if 0.012 * w < width < 0.06 * w
        and 0.78 < width / height < 1.22
        and area > 0.55 * width * height
    ]
    if len(circles) != 1:
        return None
    x, y, d, height = map(int, circles[0])
    patch = region[y + height : y + height + d, max(0, x - d // 2) : x + d + d // 2]
    if not patch.size:
        return None
    white = (patch.min(axis=2) > 165).astype(np.uint8)
    spans = cv2.connectedComponentsWithStats(white)[2][1:]
    lines = sum(1 for a in spans if a[2] > 0.8 * d and a[3] < 0.4 * d)
    # A visual proportion on these two images only. It cannot establish
    # physical print size because of pose, perspective and drape.
    band = rgb[int(0.57 * h) : int(0.61 * h)].astype(np.int16)
    teal = np.minimum(band[:, :, 1], band[:, :, 2]) - band[:, :, 0] > 20
    widths = np.sum(teal, axis=1)
    span = int(np.median(widths))
    return {
        "white_lines": lines,
        "disc_width_px": d,
        "fabric_band_px": span,
        "disc_pct_of_band": round(100 * d / span, 2) if span > 0.25 * w else None,
    }


def inspect_pair(reference, preview):
    left, right = decode(reference), decode(preview)
    if left is None or right is None:
        raise ValueError("Unsupported media")

    def swatch(im, vertical):
        h, w = im.shape[:2]
        area = im[
            int(vertical * h) : int((vertical + 0.05) * h),
            int(0.44 * w) : int(0.55 * w),
        ]
        return tuple(map(int, np.median(area, axis=(0, 1))))

    a, b = swatch(left, 0.58), swatch(right, 0.56)
    return {
        "reference_motif": motif(left),
        "preview_motif": motif(right),
        "reference_rgb": a,
        "preview_rgb": b,
        "fabric_delta_e00": round(delta_e(lab(a), lab(b)), 2),
        "quality_verdict": "unmeasured",
    }


def run():
    shirt, person, worn, folded, plain = [
        (ROOT / (name + ".png")).read_bytes()
        for name in ("shirt", "person", "worn", "folded", "plain")
    ]
    if sha256(worn).hexdigest() != WORN:
        raise ValueError("Unexpected demonstration output")
    return {
        "scope": "ImageGen example and local checks only",
        "admission": admit(ASSET.key, ASSET, shirt),
        "folded_screen": flat_screen(decode(folded)),
        "wrong_print_screen": flat_screen(decode(plain)),
        "wrong_print_admission": admit(ASSET.key, ASSET, plain),
        "offline_requests": list(build(person, shirt)),
        "provider_calls": 0,
        "visual_diagnostics": inspect_pair(shirt, worn),
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
