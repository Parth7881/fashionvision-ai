"""G3 host for the Android probe's PoseCheck, driven over ephemeral pipes.

Starts one compiled ai.fashionvision.inferenceprobe.PoseHost process and answers
its raw tensor requests from the verified Windows interpreters already held by
measurement.pose_link.PoseLink. The Java child owns the fixture, its digest, the
independent reference and the pass/fail decision; this module supplies inference
and reports what the child said.

Diagnostic XY link check only: no sizing, no height, no depth, no pose
readiness, no capture, no persistence, no network. Nothing is written to disk;
tensors exist only in memory and in the pipes. MediaPipe Tasks is never
imported here, so no TasksStatsLogger is constructed by this path.

Must be run from the repository root: the classpath and the fixture path the
child reads are both fixed and relative.
"""

from __future__ import annotations

import argparse
import json
import struct
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np

CLASSES_DIR = Path("tmp") / "fv215" / "classes"
FIXTURE_PATH = Path("tmp") / "fv215" / "pose.bin"
MAIN_CLASS = "ai.fashionvision.inferenceprobe.PoseHost"
LITERT_PIN = "2.3.0"  # keep equal to measurement.pose_compare.LITERT_PIN
DET_SIZE, LMK_SIZE = 224, 256
TAG_DETECTOR, TAG_LANDMARK, TAG_DONE = b"D", b"L", b"X"
EXPECTED_CALLS = {"detector": 5, "landmark": 4}
AGG_PREFIX, ERR_PREFIX = "FV-AGG ", "FV-ERR "
JAVA_TIMEOUT_S = 900
KILL_TIMEOUT_S = 30

# tag -> (kind, tensor side, input elements, ((output name, elements), ...))
REQUESTS = {
    TAG_DETECTOR: (
        "detector",
        DET_SIZE,
        DET_SIZE * DET_SIZE * 3,
        (("boxes", 2254 * 12), ("scores", 2254)),
    ),
    TAG_LANDMARK: (
        "landmark",
        LMK_SIZE,
        LMK_SIZE * LMK_SIZE * 3,
        (("landmarks", 39 * 5), ("presence", 1), ("heatmap", 64 * 64 * 39)),
    ),
}

NOTICE = (
    "NOTICE: diagnostic XY link check only. No sizing, height, depth or "
    "readiness claim; a pass means the probe reproduced reference XY on one "
    "approved public fixture, nothing more. One local Java child process on a "
    "fixed classpath, fixed fixture path, no network, no file writes, no "
    "customer data and no tensor dumps."
)


def _litert_version():
    """Report the installed ai-edge-litert distribution, failing closed off pin.

    Reads distribution metadata only; it does not import the LiteRT module.
    """
    from importlib.metadata import PackageNotFoundError, version

    try:
        got = version("ai-edge-litert")
    except PackageNotFoundError as exc:
        raise RuntimeError(
            f"ai-edge-litert {LITERT_PIN} is required; none installed"
        ) from exc
    if got != LITERT_PIN:
        raise RuntimeError(f"ai-edge-litert {LITERT_PIN} is required, found {got}")
    return got


def _read_exact(stream, count):
    """Read exactly count bytes; a short read is an early-EOF protocol error."""
    chunks = []
    remaining = count
    while remaining > 0:
        chunk = stream.read(remaining)
        if not chunk:
            raise EOFError(
                f"child closed stdout after {count - remaining} of {count} bytes"
            )
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _send(stream, tag, arrays):
    """Write one big-endian response frame: tag, array count, lengths, values."""
    parts = [tag, struct.pack(">i", len(arrays))]
    for array in arrays:
        flat = np.ascontiguousarray(array, dtype=">f4").reshape(-1)
        parts.append(struct.pack(">i", int(flat.size)))
        parts.append(flat.tobytes())
    stream.write(b"".join(parts))
    stream.flush()


def _drain(stream, sink):
    """Collect child stderr lines so a full pipe can never deadlock the loop."""
    try:
        for raw in stream:
            sink.append(raw.decode("ascii", "replace").rstrip("\r\n"))
    finally:
        stream.close()


def serve(proc, link, invoke):
    """Answer child requests until the done frame.

    Strict on tags, declared lengths, output element counts and per-kind call
    budgets. Uses the interpreters and output index maps of the already
    verified PoseLink object rather than building new ones.
    """
    counts = {"detector": 0, "landmark": 0}
    endpoints = {
        "detector": (link._det, link._det_in, link._det_out),
        "landmark": (link._lmk, link._lmk_in, link._lmk_out),
    }
    while True:
        tag = _read_exact(proc.stdout, 1)
        declared = struct.unpack(">i", _read_exact(proc.stdout, 4))[0]
        if tag == TAG_DONE:
            if declared != 0:
                raise ValueError("done frame must declare zero floats")
            return counts
        if tag not in REQUESTS:
            raise ValueError(f"unknown request tag {tag!r}")
        kind, side, expected, outputs = REQUESTS[tag]
        if declared != expected:
            raise ValueError(
                f"{kind} request declares {declared} floats, expected {expected}"
            )
        payload = _read_exact(proc.stdout, expected * 4)
        counts[kind] += 1
        if counts[kind] > EXPECTED_CALLS[kind]:
            raise ValueError(f"{kind} call budget of {EXPECTED_CALLS[kind]} exceeded")
        flat = np.frombuffer(payload, dtype=">f4").astype(np.float32)
        if not np.isfinite(flat).all():
            raise ValueError(f"{kind} request carries a non-finite input value")
        interpreter, index, out_map = endpoints[kind]
        out = invoke(interpreter, index, flat.reshape(side, side, 3), out_map)
        arrays = []
        for name, length in outputs:
            values = np.asarray(out[name], dtype=np.float64).reshape(-1)
            if values.size != length:
                raise ValueError(
                    f"{kind} output '{name}' has {values.size} elements, "
                    f"expected {length}"
                )
            arrays.append(values)
        _send(proc.stdin, tag, arrays)


def run():
    """Run the child once and return an aggregate report. Never raises on fail."""
    if not CLASSES_DIR.is_dir():
        raise FileNotFoundError(f"compiled classes not found at {CLASSES_DIR}")
    if not FIXTURE_PATH.is_file():
        raise FileNotFoundError(f"local fixture not found at {FIXTURE_PATH}")
    litert = _litert_version()

    from measurement import pose_link
    from measurement.__main__ import verified_model_bytes

    if (pose_link.DET_SIZE, pose_link.LMK_SIZE) != (DET_SIZE, LMK_SIZE):
        raise RuntimeError("pose_link tensor sizes do not match this host")
    link = pose_link.PoseLink(verified_model_bytes())

    command = ["java", "-cp", str(CLASSES_DIR), MAIN_CLASS]
    lines = []
    counts = {"detector": 0, "landmark": 0}
    status = None
    failure = None
    proc = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    reader = threading.Thread(target=_drain, args=(proc.stderr, lines), daemon=True)
    reader.start()
    try:
        counts = serve(proc, link, pose_link._invoke)
        proc.stdin.close()
        status = proc.wait(timeout=JAVA_TIMEOUT_S)
    except Exception as exc:  # noqa: BLE001 - aggregate failure, no coordinates
        failure = f"{type(exc).__name__}: {exc}"
    finally:
        if proc.poll() is None:
            proc.kill()
            status = proc.wait(timeout=KILL_TIMEOUT_S)
    reader.join(timeout=KILL_TIMEOUT_S)

    aggregate = {}
    child_errors = []
    other = []
    for line in lines:
        if line.startswith(AGG_PREFIX):
            key, _, value = line.removeprefix(AGG_PREFIX).partition("=")
            aggregate[key] = value
        elif line.startswith(ERR_PREFIX):
            child_errors.append(line.removeprefix(ERR_PREFIX))
        elif line.strip():
            other.append(line)

    report = {
        "scope": (
            "host/probe link check over pipes; PoseCheck in the child decides "
            "XY parity on one approved public fixture, no sizing, height, "
            "depth or readiness claim"
        ),
        "notice": NOTICE,
        "command": command,
        "calls": counts,
        "expected_calls": EXPECTED_CALLS,
        "java_exit": status,
        "aggregate": aggregate,
        "child_errors": child_errors,
        "child_stderr_other": other[:20],
        "error": failure,
        "versions": {
            "ai_edge_litert": litert,
            "numpy": np.__version__,
            "python": f"{sys.version_info[0]}.{sys.version_info[1]}",
        },
    }
    report["pass"] = bool(
        failure is None
        and status == 0
        and counts == EXPECTED_CALLS
        and aggregate
        and not child_errors
    )
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m measurement.pose_host",
        description=(
            "G3 host for the probe's PoseCheck on the fixed local fixture. "
            "Run from the repository root."
        ),
        allow_abbrev=False,
    )
    parser.add_argument(
        "--public-or-synthetic",
        dest="opt_in",
        action="store_true",
        required=True,
        help="required exact opt-in; no image, path or other arguments accepted",
    )
    parser.parse_args(argv)  # exits 2 on any wrong argument, before any model load
    print(NOTICE, file=sys.stderr)
    try:
        report = run()
    except Exception as exc:  # noqa: BLE001 - aggregate failure, no coordinates
        json.dump(
            {"pass": False, "error": f"{type(exc).__name__}: {exc}"},
            sys.stdout,
            indent=2,
        )
        print()
        return 1
    json.dump(report, sys.stdout, indent=2, sort_keys=True)
    print()
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
