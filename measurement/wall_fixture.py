"""Export the deterministic empty-wall negative fixture walls.bin."""

import hashlib
import os
import sys

import numpy as np

from measurement.wall_study import synth_scene

WIDTH = 480
HEIGHT = 640
CHANNELS = 3
FRAME_BYTES = WIDTH * HEIGHT * CHANNELS
SEEDS = (1255, 1123, 1026, 1446, 1252)
SHADOWS = (True, False)
TEXTURE = "geometric"
FRAME_COUNT = len(SEEDS) * len(SHADOWS)
PAYLOAD_BYTES = FRAME_COUNT * FRAME_BYTES
FLAG = "--synthetic"
OUT_PATH = os.path.join("tmp", "fv230", "walls.bin")


class FixtureError(Exception):
    """Raised when a scene or an existing fixture fails validation."""


def frame_plan():
    """Seed order, each with shadow ON then OFF, normal light."""
    return tuple((seed, shadow) for seed in SEEDS for shadow in SHADOWS)


def to_rgb(bgr):
    """Validate an upright BGR uint8 scene and return a packed RGB copy."""
    array = np.asarray(bgr)
    if array.shape != (HEIGHT, WIDTH, CHANNELS):
        raise FixtureError("unexpected scene shape " + str(array.shape))
    if array.dtype != np.uint8:
        raise FixtureError("unexpected scene dtype " + str(array.dtype))
    return np.ascontiguousarray(array[:, :, ::-1])


def build_payload():
    """Concatenate the ten scenes with no header."""
    chunks = []
    for seed, shadow in frame_plan():
        raw = to_rgb(synth_scene(seed, TEXTURE, shadow, False)).tobytes()
        if len(raw) != FRAME_BYTES:
            raise FixtureError("unexpected frame length " + str(len(raw)))
        chunks.append(raw)
    payload = b"".join(chunks)
    if len(payload) != PAYLOAD_BYTES:
        raise FixtureError("unexpected payload length " + str(len(payload)))
    return payload


def clobber_ok(existing, payload):
    """Only an identical file may be left in place."""
    return existing == payload


def write_fixture(payload, path=OUT_PATH):
    if os.path.exists(path):
        with open(path, "rb") as handle:
            existing = handle.read()
        if not clobber_ok(existing, payload):
            raise FixtureError("refusing to overwrite differing walls.bin")
        return False
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "xb") as handle:
        handle.write(payload)
    return True


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args != [FLAG]:
        sys.stderr.write("usage: python -B -m measurement.wall_fixture " + FLAG + "\n")
        return 2
    payload = build_payload()
    write_fixture(payload)
    print("bytes " + str(len(payload)))
    print("sha256 " + hashlib.sha256(payload).hexdigest())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
