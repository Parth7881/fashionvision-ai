"""Local synthetic cross-check against the compiled debug Kotlin plane reader."""

import os
import struct
import subprocess
from pathlib import Path

import numpy as np

from .station_audit import fixture_frames, fixture_references, observe_frames, review


def round_trip(process, image, turns, stride):
    # Independent inverse rotation. The reader must exclude the surrounding
    # border, pixel/row padding and the seven bytes before the buffer position.
    sensor = np.rot90(image, turns)
    height, width = sensor.shape
    row = (width + 11) * stride + 19
    raw = np.full((height + 15, row), 37, np.uint8)
    raw[6 : height + 6, 3 * stride : (width + 3) * stride : stride] = sensor
    process.stdin.write(struct.pack(">5i", width, height, stride, row, turns * 90))
    process.stdin.write(b"x" * 7 + raw.tobytes())
    process.stdin.flush()
    w, h = struct.unpack(">2i", process.stdout.read(8))
    if (h, w) != image.shape:
        raise ValueError("Wrong upright shape")
    restored = np.frombuffer(process.stdout.read(w * h), np.uint8).reshape(h, w)
    if not np.array_equal(image, restored):
        raise ValueError("Incorrect crop, stride or orientation")
    return restored


def run():
    root = Path(__file__).resolve().parents[1]
    probe = root / "mobile/android/stationprobe/gridprobe"
    classes = (
        probe / "build/intermediates/built_in_kotlinc/debug/compileDebugKotlin/classes"
    )
    cache = Path(os.environ["GRADLE_USER_HOME"])
    library = (
        cache / "caches/modules-2/files-2.1/org.jetbrains.kotlin/kotlin-stdlib/2.4.20"
    )
    (jar,) = library.glob("*/kotlin-stdlib-2.4.20.jar")
    cmd = [
        "java",
        "-cp",
        os.pathsep.join(map(str, (classes, jar))),
        str(probe / "tools/PlaneReplay.java"),
    ]
    with subprocess.Popen(
        cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as process:
        for height, focal in ((1440, 1003), (640, 446)):
            for turns in range(4):
                frames = fixture_frames(shape=(height, height * 3 // 4), focal_px=focal)
                obs, failures = observe_frames(
                    (key, round_trip(process, image, turns, 1 + i % 2))
                    for i, (key, image) in enumerate(frames)
                )
                result = review(
                    {"observations": obs, "references": fixture_references()}
                )
                if height == 1440:
                    if failures or result["within"] != 6:
                        raise ValueError("Clear station failed")
                elif len(failures) != 6 or set(failures.values()) != {
                    "marker_distorted_or_small"
                }:
                    raise ValueError(
                        "Undersampled markers were not consistently refused"
                    )
            print(f"{height} px, 24/24 exact frames and expected outcomes")
        if process.wait(timeout=10) != 0:
            raise RuntimeError("JVM replay failed")


if __name__ == "__main__":
    run()
