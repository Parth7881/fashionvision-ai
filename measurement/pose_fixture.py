"""Opt-in exporter writing the local-only PoseCheck fixture to tmp/fv215/pose.bin."""

from __future__ import annotations

import argparse
import hashlib
import os
import struct
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

from measurement.pose_compare import (
    SDK_NOTICE,
    load_fixture,
    reference_poses,
)

DEST = Path(__file__).resolve().parent.parent / "tmp" / "fv215" / "pose.bin"


def _atomic_write(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".part")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--public-or-synthetic", action="store_true", required=True)
    parser.parse_args()
    print(SDK_NOTICE, file=sys.stderr)

    bgr = load_fixture()

    from measurement.__main__ import verified_model_bytes

    h, w, _ = bgr.shape
    if max(w, h) != 1000:
        raise SystemExit("fixture long edge must be exactly 1000 px")

    poses = reference_poses(bgr, verified_model_bytes())
    if len(poses) != 1:
        raise SystemExit("expected exactly one reference pose")
    xy = np.asarray(poses[0], dtype=np.float64)
    if xy.shape != (33, 2) or not np.isfinite(xy).all():
        raise SystemExit("reference pose must be a finite (33, 2) array")

    payload = (
        struct.pack(">ii", w, h)
        + cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).tobytes()
        + xy.astype(">f8").tobytes(order="C")
    )
    _atomic_write(DEST, payload)
    print(
        f"sha256={hashlib.sha256(payload).hexdigest()} "
        f"width={w} height={h} bytes={len(payload)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
