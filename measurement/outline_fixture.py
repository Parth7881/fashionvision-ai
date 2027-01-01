"""Export the pinned public control and two synthetic torso pairs for Android."""

import argparse
import hashlib
import struct
from pathlib import Path

import cv2
import numpy as np

from measurement.__main__ import pose_engine
from measurement.pose_compare import load_fixture
from measurement.torso_fixture import phantom


def encode(engine, image):
    poses, mask = engine.observe(image)
    h, w = image.shape[:2]
    if len(poses) != 1 or len(poses[0]) != 33 or mask.shape != (h, w):
        raise ValueError("Expected one full resolution outline")
    points = np.asarray(
        [(p.x * w, p.y * h, p.visibility, p.presence) for p in poses[0]], dtype=">f4"
    )
    if not np.isfinite(points).all() or not np.isfinite(mask).all():
        raise ValueError("Non-finite reference")
    if mask.min() < 0 or mask.max() > 1 or not (mask >= 0.5).any():
        raise ValueError("Invalid foreground")
    return b"".join(
        (
            struct.pack(">II", w, h),
            cv2.cvtColor(image, cv2.COLOR_BGR2RGB).tobytes(),
            points.tobytes(),
            np.rint(mask * 255).astype(np.uint8).tobytes(),
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--public-or-synthetic", action="store_true", required=True)
    parser.parse_args()
    with pose_engine(True) as engine:
        frames = [
            load_fixture(),
            phantom(False, delta=4),
            phantom(True, delta=4),
            phantom(False, chest_y=284, waist_y=356),
            phantom(True, chest_y=284, waist_y=356),
        ]
        data = b"".join(encode(engine, frame) for frame in frames)
    path = Path(__file__).resolve().parents[1] / "tmp/fv501/outlines.bin"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    print(
        [frame.shape for frame in frames], len(data), hashlib.sha256(data).hexdigest()
    )


if __name__ == "__main__":
    main()
