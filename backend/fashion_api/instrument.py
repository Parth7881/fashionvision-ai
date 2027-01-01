"""Private bridge for rectified, common-trigger sensors. No USB, HTTP or media files.

Hardware-specific drivers supply borrowed optical-Z and confidence planes plus
calibrated site correspondences. Never retain an image or infer a hidden surface.
"""

import threading
import time
from dataclasses import dataclass
from typing import Literal

from . import registered as reg
from .station_feed import Feed, _key


@dataclass(frozen=True)
class Grid:
    width: int
    height: int
    stride: int
    z16: memoryview
    score_stride: int
    score: memoryview

    def patch(self, site):
        u, v, x, y = site
        if (
            any(
                type(n) is not int
                for n in (
                    self.width,
                    self.height,
                    self.stride,
                    self.score_stride,
                    u,
                    v,
                    x,
                    y,
                )
            )
            or not 5 <= self.width <= 8192
            or not 5 <= self.height <= 8192
            or not (2 <= u < self.width - 2 and 2 <= v < self.height - 2)
        ):
            raise ValueError("Unregistered patch")
        for plane, step, pixel in (
            (self.z16, self.stride, 2),
            (self.score, self.score_stride, 1),
        ):
            if (
                plane.ndim != 1
                or plane.format != "B"
                or not plane.c_contiguous
                or step < self.width * pixel
                or len(plane) < step * (self.height - 1) + self.width * pixel
            ):
                raise ValueError("Invalid sensor layout")
        samples = []
        for j in range(v - 2, v + 3):
            for i in range(u - 2, u + 3):
                k = j * self.stride + i * 2
                samples.append(
                    (
                        self.z16[k] | self.z16[k + 1] << 8,
                        self.score[j * self.score_stride + i],
                    )
                )
        result = reg.Patch(x=x, y=y, pixels=samples)
        result.depth()
        return result


class Instrument(Feed):
    """One driver per independently commissioned socket, with the same expiry as Feed."""

    def __init__(
        self, installation: reg.Installation, role: Literal["forward", "reverse"]
    ):
        if role not in ("forward", "reverse") or installation.bound() > 300:
            raise ValueError("Invalid station")
        super().__init__()
        self.installation = installation.model_copy(deep=True)
        self.role = role
        self._active = {}

    def _registered(self, record):
        source = getattr(self.installation, self.role)
        if (
            not self.installation.matches(record.visit)
            or record.instrument != source.instrument
            or record.calibration != source.calibration
            or record.lens != self.installation.lens
            or record.build != self.installation.build
        ):
            raise ValueError("Unregistered stream")

    def publish(self, packet: bytes):
        # Never allow a completed packet to bypass the cancellable acquisition.
        raise ValueError("Use an active registered capture")

    def _finish(self, run, record):
        # Called while holding the feed lock. A retry gets a new owner even
        # when the immutable visit key has not changed.
        if self._active.get(_key(record.visit)) is not run or run.closed:
            raise ValueError("Expired capture")
        self._registered(record)
        packet = record.model_dump_json().encode()
        if len(packet) > 16384:
            raise ValueError("Invalid packet")
        last = 0
        for pose, frame in zip(
            ("front", "front", "side", "side"), record.frames, strict=True
        ):
            if frame.pose != pose or frame.utc_ns <= last:
                raise ValueError("Invalid trigger")
            last = frame.utc_ns
            frame.chest.depth()
            frame.waist.depth()
        if (
            last - record.frames[0].utc_ns > 60_000_000_000
            or last > time.time_ns()
            or time.monotonic() >= run.deadline
        ):
            raise ValueError("Invalid acquisition interval")
        self._store(record.visit, last // 1_000_000, packet)

    def capture(self, header: reg.Header):
        self._registered(header)
        with self._lock:
            key = _key(header.visit)
            if (
                self._closed
                or key in self._active
                or key in self._items
                or len(self._active) + len(self._items) >= 32
            ):
                raise ValueError("Capture unavailable")
            run = Capture(self, header)
            self._active[key] = run
            try:
                run.timer.start()
            except RuntimeError:
                run.close()
                raise
            return run

    def cancel(self, visit):
        with self._lock:
            run = self._active.get(_key(visit))
            if run is not None:
                run.close()
            super().cancel(visit)

    def close(self):
        with self._lock:
            for run in tuple(self._active.values()):
                run.close()
            super().close()


class Capture:
    """Short-lived worker-local assembly. Always use as a context manager."""

    def __init__(self, driver, header):
        self.driver = driver
        self.header = header.model_copy(deep=True)
        self.key = _key(self.header.visit)
        self.frames = []
        self.deadline = time.monotonic() + 60
        self.closed = False
        # Bound partial observations even if the last sensor callback is lost.
        self.timer = threading.Timer(60, self.close)
        self.timer.daemon = True

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        with self.driver._lock:
            if self.driver._active.get(self.key) is self:
                del self.driver._active[self.key]
            self.timer.cancel()
            self.frames.clear()
            self.closed = True

    def add(self, grid: Grid, **sample):
        """Accept a callback only for this specific active capture handle."""
        with self.driver._lock:
            if self.driver._active.get(self.key) is not self:
                raise ValueError("Inactive capture")
            try:
                return self._add(grid, **sample)
            except Exception:
                self.close()
                raise

    def _add(
        self,
        grid: Grid,
        *,
        pose,
        utc_ns,
        depth_ns,
        confidence_ns,
        chest,
        waist,
        exposure_ns=None,
        spans=None,
    ):
        """Each site is (grid column, grid row, primary optical X mm, Y mm).

        Times are hardware-normalized exposure instants, never arrival times.
        Only the forward driver supplies independent CameraX frame keys and spans.
        """
        if self.closed or time.monotonic() >= self.deadline:
            raise ValueError("Expired")
        if (
            type(utc_ns) is not int
            or type(depth_ns) is not int
            or type(confidence_ns) is not int
            or not depth_ns == utc_ns == confidence_ns
            or utc_ns > time.time_ns()
            or (self.frames and utc_ns <= self.frames[-1].utc_ns)
            or pose != ("front" if len(self.frames) < 2 else "side")
        ):
            raise ValueError("Trigger mismatch")
        top = grid.patch(chest)
        lower = grid.patch(waist)
        if (
            abs(chest[0] - waist[0]) < 5 and abs(chest[1] - waist[1]) < 5
        ) or not 50 <= lower.y - top.y <= 650:
            raise ValueError("Invalid sites")
        fields = {"pose": pose, "utc_ns": utc_ns, "chest": top, "waist": lower}
        if self.driver.role == "forward":
            frame = reg.Primary(**fields, spans=spans, exposure_ns=exposure_ns)
            if self.frames and frame.exposure_ns <= self.frames[-1].exposure_ns:
                raise ValueError("Repeated exposure")
            model = reg.Forward
        else:
            if spans is not None or exposure_ns is not None:
                raise ValueError("Unexpected primary data")
            frame = reg.Slice(**fields)
            model = reg.Reverse
        self.frames.append(frame)
        if len(self.frames) < 4:
            return False
        record = model(**self.header.model_dump(), frames=tuple(self.frames))
        self.driver._finish(self, record)
        self.close()
        return True
