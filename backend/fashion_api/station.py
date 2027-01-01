"""Optional, trusted measurement channel. Never accept depth evidence over the app API."""

import math
import os
import socket
import stat
import time
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from itertools import pairwise, product
from pathlib import Path
from typing import Annotated
from uuid import UUID

from pydantic import Field, ValidationError

from .access import Failure
from .camera import DepthAnalysis, Exposure, Sample, _ellipse, survey
from .contracts import Model, Revision

VERSION = "camera-depth-v2"
Mm = Annotated[int, Field(strict=True, ge=1000, le=3500)]
Millis = Annotated[int, Field(strict=True, ge=1, le=10**14)]


class Frame(Model):
    # Opposed surface coordinates in the same rectified lens Z system, in mm.
    # Both are required. The visible surface alone is not a section centre.
    at_ms: Millis
    exposure_ns: Exposure | None = None
    spans: Sample
    chest: tuple[Mm, Mm]
    waist: tuple[Mm, Mm]


class Visit(Model):
    store: UUID
    device: UUID
    profile: UUID
    fitting: UUID
    revision: Revision


class Report(Model):
    visit: Visit
    lens: str = Field(min_length=1, max_length=96)
    build: str = Field(min_length=1, max_length=96)
    front: tuple[Frame, Frame]
    side: tuple[Frame, Frame]
    axis_bound_mm: Annotated[int, Field(strict=True, ge=1, le=300)] | None = None


def _diameter(span, surfaces, calibration, uncertainty):
    ref, line, dr, dz, ppm = calibration
    near, far = surfaces
    if not 80 <= far - near < 800:
        raise Failure(422, "surface_invalid")
    lo = (near + far) // 2 - uncertainty
    hi = (near + far + 1) // 2 + uncertainty
    if not (
        lo < hi
        and line - dz <= lo
        and hi <= line + dz
        and far + uncertainty <= ref - dr
        and 1500 <= lo < hi <= 3000
        and max(abs(lo - ref), abs(hi - ref)) <= 300
    ):
        raise Failure(422, "alignment_uncertain")
    # Keep the approved reference uncertainty and residual. The conservative
    # centre interval replaces the fixed-line assumption, separately per frame.
    centre = Fraction(lo + hi, 2 * ref)
    low = Fraction(lo, ref + dr) * (1 - Fraction(ppm, 10**6))
    high = Fraction(hi, ref - dr) * (1 + Fraction(ppm, 10**6))
    if max(1 - low / centre, high / centre - 1) > Fraction(1, 100):
        raise Failure(422, "scale_uncertain")
    a, b = (2 * span - 1) * low / 20, (2 * span + 1) * high / 20
    if b >= 800:
        raise Failure(422, "invalid_span")
    return a, span * centre / 10, b, far - near


def measured(body, approved, report, uncertainty):
    if type(uncertainty) is not int or uncertainty < 1:
        raise Failure(422, "station_invalid")
    calibration = survey(body, approved)
    values = {}
    for i, key in enumerate(("chest", "waist")):
        axes = []
        for frames, samples in ((report.front, body.front), (report.side, body.side)):
            if tuple(f.spans for f in frames) != samples:
                raise Failure(422, "capture_mismatch")
            axis = [
                _diameter(f.spans[i], getattr(f, key), calibration, uncertainty)
                for f in frames
            ]
            if abs(axis[0][1] - axis[1][1]) > 6:
                raise Failure(422, "alignment_unstable")
            axes.append(axis)
        lows, highs = [], []
        for w, d in product(*axes):
            # A 90 degree turn swaps transverse width and axial thickness.
            for axis, other in ((w, d), (d, w)):
                if (
                    not axis[0] - 2 * uncertainty
                    <= other[3]
                    <= axis[2] + 2 * uncertainty
                ):
                    raise Failure(422, "section_mismatch")
            a, m, b = (_ellipse(float(x), float(y)) for x, y in zip(w[:3], d[:3]))
            if max(m - a, b - m) > 10:
                raise Failure(422, "scale_uncertain")
            lows.append(a)
            highs.append(b)
        # Transport rounding is already in each axis. Keep the experimental
        # 10 mm model allowance separate and round outwards in 0.01 cm.
        values[key] = (
            Decimal(math.floor((min(lows) - 10) * 10)) / 100,
            Decimal(math.ceil((max(highs) + 10) * 10)) / 100,
        )
    return values


@dataclass(frozen=True)
class Station:
    read: Callable[[Visit], bytes]
    require_registered: bool = False
    approved_survey: str | None = None

    def bind(self, c, fitting, body):
        if self.require_registered and not isinstance(body, DepthAnalysis):
            raise Failure(403, "depth_required")
        row = c.execute(
            """SELECT id,station,lens,build,valid_from,valid_until,axis_error_mm
                          FROM fv.station_profile WHERE store_id=%s AND device_id=%s
                          AND revoked_at IS NULL AND valid_from<=clock_timestamp()
                          AND valid_until>clock_timestamp()""",
            (fitting["store_id"], fitting["device_id"]),
        ).fetchone()
        if not row:
            raise Failure(403, "station_unavailable")
        if self.approved_survey is not None and row["station"] != self.approved_survey:
            raise Failure(403, "station_unavailable")
        survey(body, row["station"])
        return row

    def capture(self, c, fitting, body, row):
        visit = Visit(
            store=fitting["store_id"],
            device=fitting["device_id"],
            fitting=fitting["id"],
            profile=row["id"],
            revision=body.revision,
        )
        try:
            raw = self.read(visit)
            if not isinstance(raw, bytes) or len(raw) > 4096:
                raise ValueError
            report = Report.model_validate_json(raw, strict=True)
        except (OSError, ValidationError, ValueError):
            raise Failure(503, "depth_unavailable", True) from None
        if (
            report.visit != visit
            or report.lens != row["lens"]
            or report.build != row["build"]
        ):
            raise Failure(422, "capture_mismatch")
        observed = tuple(f.exposure_ns for f in (*report.front, *report.side))
        if isinstance(body, DepthAnalysis):
            if (
                observed != body.exposures_ns
                or report.axis_bound_mm is None
                or report.axis_bound_mm > row["axis_error_mm"]
            ):
                raise Failure(422, "capture_mismatch")
        elif report.axis_bound_mm is not None or any(v is not None for v in observed):
            raise Failure(422, "depth_required")
        now = c.execute("SELECT clock_timestamp() AS t").fetchone()["t"]
        times = [f.at_ms for f in (*report.front, *report.side)]
        if (
            not all(a < b for a, b in pairwise(times))
            or times[0]
            < math.ceil(
                max(fitting["started_at"], row["valid_from"]).timestamp() * 1000
            )
            or times[-1] - times[0] > 60000
            or not 0 <= int(now.timestamp() * 1000) - times[-1] <= 5000
            or now >= row["valid_until"]
        ):
            raise Failure(422, "capture_expired")
        return measured(body, row["station"], report, row["axis_error_mm"])


def _read_socket(path, visit, *, limit=4096, deadline=None):
    # The caller provides a shared deadline when reading multiple sources.
    if deadline is None:
        deadline = time.monotonic() + 1
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        left = deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError
        client.settimeout(left)
        client.connect(path)
        left = deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError
        client.settimeout(left)
        client.sendall(visit.model_dump_json().encode() + b"\n")
        data = bytearray()
        while len(data) <= limit:
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError
            client.settimeout(left)
            chunk = client.recv(limit + 1 - len(data))
            if not chunk:
                return bytes(data)
            data.extend(chunk)
    raise ValueError


def private_path(path):
    name = Path(path)
    if not hasattr(socket, "AF_UNIX") or not name.is_absolute():
        raise ValueError("Absolute Unix path required")
    directory = name.parent.lstat()
    if (
        not stat.S_ISDIR(directory.st_mode)
        or directory.st_uid != os.geteuid()
        or directory.st_mode & 0o077
    ):
        raise ValueError("Private station directory required")
    return name


def configure(env):
    path = env.get("FV_DEPTH_SOCKET")
    if ("FV_RIG_SHA256" in env or "FV_STATION_SURVEY" in env) and (
        env.get("FV_DEPTH_RIG") != "/run/fv-station/rig.json"
        or not env.get("FV_RIG_SHA256")
        or not env.get("FV_STATION_SURVEY")
    ):
        raise ValueError("Incomplete managed station")
    if "FV_DEPTH_RIG" in env:
        if path is not None or "FV_TRIAL_STATION" in env:
            raise ValueError("Depth providers cannot be combined")
        from .registered import installed

        if "FV_RIG_SHA256" in env:
            return Station(
                installed(env["FV_DEPTH_RIG"], expected=env["FV_RIG_SHA256"]),
                require_registered=True,
                approved_survey=env["FV_STATION_SURVEY"],
            )
        return Station(installed(env["FV_DEPTH_RIG"]), require_registered=True)
    trial = env.get("FV_TRIAL_STATION")
    if path is None:
        return trial
    if trial is not None or not path.startswith("/") or not hasattr(socket, "AF_UNIX"):
        raise ValueError(
            "Depth mode requires a private absolute Unix socket and no trial override"
        )
    private_path(path)

    def read(visit):
        entry = private_path(path).lstat()
        if not stat.S_ISSOCK(entry.st_mode) or entry.st_uid != os.geteuid():
            raise ValueError("Untrusted endpoint")
        return _read_socket(path, visit)

    return Station(read)
