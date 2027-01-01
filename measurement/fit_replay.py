"""Desktop synthetic regression only. No camera, user files, tape readings or network."""

import os
import struct
import subprocess
from pathlib import Path
from time import perf_counter

import numpy as np

from .pose_link import PoseLink, _invoke
from .torso_fixture import board


def generated(angle, index, store=False, paired=False):
    side = index >= 3
    rgb = np.full((960, 800, 3), 238, np.uint8)
    rgb[80:880, 80:] = board(side)[80:880, 160:880, ::-1]
    for y in range(408, 453):
        cut = max(0, 6 - round((y - 430) ** 2 / 81))
        left = 420 - (44 if side else 68)
        right = 840 - left
        rgb[y, left : left + cut] = 238
        rgb[y, right - cut : right] = 238
    half = 200 if angle == 270 else (207 if store else 220)
    for y in (400 - half, 400, 400 + half):
        if index or y >= 400:
            rgb[y - 6 : y + 7, 44:57] = (230, 10, 230)
    if paired:
        rail = half + (30 if side else 20)
        for y in (400 - rail, 400, 400 + rail):
            rgb[y - 6 : y + 7, 744:757] = (10, 230, 10)
    return np.rot90(rgb, angle // 90).tobytes()


def replay(alternate=False, store=False, paired=False):
    if paired and (store or alternate):
        raise ValueError("Two-reference replay is lab-only")
    root = Path(__file__).resolve().parents[1]
    link = PoseLink(
        (root / "measurement/models/pose_landmarker_lite.task").read_bytes()
    )
    build = root / "mobile/android/stationprobe/linkprobe/build/intermediates/javac"
    paths = [
        build / variant / f"compileDebug{suffix}JavaWithJavac/classes"
        for variant, suffix in (("debug", ""), ("debugUnitTest", "UnitTest"))
    ]
    command = [
        str(Path(os.environ["JAVA_HOME"]) / "bin/java"),
        "-cp",
        os.pathsep.join(map(str, paths)),
        "ai.fashionvision.inferenceprobe.FitReplay",
    ]
    if paired:
        command.append("--paired")
    nets = {
        224: (link._det, link._det_in, link._det_out),
        256: (link._lmk, link._lmk_in, {**link._lmk_out, "mask": link._mask_index}),
    }
    results = []
    calls = 0
    start = perf_counter()
    with subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as child:

        def integer():
            return struct.unpack(">i", child.stdout.read(4))[0]

        try:
            while (count := integer()) != 0:
                if count == -1:
                    angle, index = integer(), integer()
                    child.stdin.write(generated(angle, index, store, paired))
                elif count == -2:
                    result = child.stdout.read(integer()).decode("utf8")
                    print(angle, result)
                    results.append(result)
                else:
                    size = {224 * 224 * 3: 224, 256 * 256 * 3: 256}[count]
                    x = np.frombuffer(child.stdout.read(4 * count), dtype=">f4")
                    net, idx, mapping = nets[size]
                    values = _invoke(net, idx, x.reshape(size, size, 3), mapping)
                    child.stdin.write(struct.pack(">i", len(values)))
                    for tensor in values.values():
                        child.stdin.write(struct.pack(">i", tensor.size))
                        child.stdin.write(tensor.astype(">f4").tobytes())
                    calls += 1
                child.stdin.flush()
            if child.wait(timeout=10):
                raise RuntimeError("JVM replay failed")
        finally:
            if child.poll() is None:
                child.kill()
    expected = ["IM33 shirt M · IM26 trousers S"] * 2 + [
        "IM33 shirt L · IM26 trousers —"
    ]
    if alternate:
        expected = ["DEMO40 shirt 40 · trousers —"] * 2 + [
            "DEMO40 shirt 42 · trousers —"
        ]
    if calls != 24 or len(results) != len(expected):
        raise RuntimeError("Unexpected number of inferences or completed trials")
    if paired:
        for result, factors in zip(
            results, ["F ×0.9167 S ×0.8800"] * 2 + ["F ×0.9091 S ×0.8696"], strict=True
        ):
            if factors not in result or "Sections " in result or "IM33" in result:
                raise RuntimeError("Unexpected reference correction or export")
        return
    if store:
        import json

        payloads = []
        for result in results:
            if not result.startswith("Station-Auto"):
                raise RuntimeError("Missing automatic pair")
            payloads.append(json.loads(result.split("Sections ")[1]))
        return payloads
    for result, decision in zip(results, expected, strict=True):
        if not (result.startswith("Station-Auto") and decision in result):
            raise RuntimeError("Unexpected size decision")
    print(
        f"3 generated pairs passed in {perf_counter() - start:.3f}s including startup and IPC"
    )


if __name__ == "__main__":
    import sys

    if sys.argv[1:] == ["--paired"]:
        replay(paired=True)
    elif sys.argv[1:] == ["--store"]:
        import contextlib
        import json

        with contextlib.redirect_stdout(sys.stderr):
            cases = replay(store=True)
        print(json.dumps(cases))
    else:
        replay()
