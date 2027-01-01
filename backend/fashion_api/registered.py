"""Read two independently registered depth instruments on a commissioned local host.

Only Visit is sent to the devices. The primary independently records CameraX exposure
identifiers and spans. Neither driver sees the phone request, the other reply or an
expected range. The hardware must supply a common trigger, rectification and calibration.
"""

import hashlib
import os
import stat
import time
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from . import station
from .camera import EXPOSURE_GAPS_NS, Exposure, Sample
from .contracts import Model
from .opposed import Registered, Rig

Name = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_.:-]{1,96}$")]
Bound = Annotated[int, Field(strict=True, ge=1, le=300)]
Coordinate = Annotated[int, Field(strict=True, ge=-5000, le=5000)]
Pixel = tuple[
    Annotated[int, Field(strict=True, ge=0, le=65535)],
    Annotated[int, Field(strict=True, ge=0, le=255)],
]


class Patch(Model):
    # Optical X,Y at the patch centre, rectified to the primary frame in mm.
    x: Coordinate
    y: Coordinate
    pixels: list[Pixel] = Field(min_length=25, max_length=25)

    def depth(self) -> int:
        if self.pixels[12][1] < 192 or not self.pixels[12][0]:
            raise ValueError("Missing centre")
        z = sorted(mm for mm, score in self.pixels if mm and score >= 192)
        if len(z) < 18 or z[0] < 1000 or z[-1] > 3500 or z[-1] - z[0] > 8:
            raise ValueError("Unsupported range")
        return (z[(len(z) - 1) // 2] + z[len(z) // 2] + 1) // 2


class Slice(Model):
    pose: Literal["front", "side"]
    utc_ns: Exposure
    chest: Patch
    waist: Patch


class Primary(Slice):
    exposure_ns: Exposure
    spans: Sample


class Header(Model):
    visit: station.Visit
    instrument: Name
    calibration: UUID
    lens: Name
    build: Name


class Forward(Header):
    frames: tuple[Primary, Primary, Primary, Primary]

    @model_validator(mode="after")
    def distinct_exposures(self):
        for i, limit in enumerate(EXPOSURE_GAPS_NS):
            gap = self.frames[i + 1].exposure_ns - self.frames[i].exposure_ns
            if not 0 < gap <= limit:
                raise ValueError("Invalid primary exposure sequence")
        return self


class Reverse(Header):
    frames: tuple[Slice, Slice, Slice, Slice]


class Source(Model):
    instrument: Name
    calibration: UUID
    path: str
    range_bound_mm: Bound


class Installation(Model):
    store: UUID
    device: UUID
    profile: UUID
    lens: Name
    build: Name
    forward: Source
    reverse: Source
    baseline_mm: Annotated[int, Field(strict=True, ge=2000, le=7000)]
    baseline_error_mm: Bound
    # Must include skew, site matching, orientation, motion and quantisation.
    registration_error_mm: Bound
    site_limit_mm: Bound
    max_clock_delta_ns: Annotated[int, Field(strict=True, ge=1, le=2_000_000)]

    def bound(self):
        a, b = self.forward, self.reverse
        if (
            a.instrument == b.instrument
            or a.calibration == b.calibration
            or a.path == b.path
            or self.site_limit_mm > self.registration_error_mm
        ):
            raise ValueError("Distinct registered sources required")
        # The same bound guards both endpoints, their midpoint and the far-wall test.
        return (
            max(a.range_bound_mm, b.range_bound_mm + self.baseline_error_mm)
            + self.registration_error_mm
        )

    def matches(self, v):
        return (v.store, v.device, v.profile) == (self.store, self.device, self.profile)

    def assemble(self, v: station.Visit, primary: bytes, opposite: bytes) -> bytes:
        bound = self.bound()
        if (
            not self.matches(v)
            or max(len(primary), len(opposite)) > 16384
            or bound > 300
        ):
            raise ValueError("Wrong installation")
        a = Forward.model_validate_json(primary, strict=True)
        b = Reverse.model_validate_json(opposite, strict=True)
        for stream, source in ((a, self.forward), (b, self.reverse)):
            if (
                stream.visit != v
                or stream.instrument != source.instrument
                or stream.calibration != source.calibration
                or stream.lens != self.lens
                or stream.build != self.build
            ):
                raise ValueError("Unregistered source")
        records = []
        for left, right in zip(a.frames, b.frames, strict=True):
            # Compare elapsed times only. Different epochs are intentional.
            if (
                abs(
                    (left.utc_ns - a.frames[0].utc_ns)
                    - (left.exposure_ns - a.frames[0].exposure_ns)
                )
                > self.max_clock_delta_ns
            ):
                raise ValueError("Clock mismatch")
            for item in (left, right):
                if not 50 <= item.waist.y - item.chest.y <= 650:
                    raise ValueError("Unregistered section order")
            for site, other in ((left.chest, right.chest), (left.waist, right.waist)):
                if (site.x - other.x) ** 2 + (
                    site.y - other.y
                ) ** 2 > self.site_limit_mm**2:
                    raise ValueError("Site mismatch")
            records.append(
                (
                    Registered(
                        a.instrument,
                        v,
                        left.pose,
                        left.utc_ns,
                        left.chest.depth(),
                        left.waist.depth(),
                    ),
                    Registered(
                        b.instrument,
                        v,
                        right.pose,
                        right.utc_ns,
                        right.chest.depth(),
                        right.waist.depth(),
                    ),
                    left.spans,
                )
            )
        report = Rig(
            self.profile,
            a.instrument,
            b.instrument,
            self.baseline_mm,
            self.lens,
            self.build,
        ).report(v, records)
        report.axis_bound_mm = bound
        for item, src in zip((*report.front, *report.side), a.frames, strict=True):
            item.exposure_ns = src.exposure_ns
        return report.model_dump_json().encode()


def _endpoint(path):
    entry = station.private_path(path).lstat()
    if not stat.S_ISSOCK(entry.st_mode) or entry.st_uid != os.geteuid():
        raise ValueError("Untrusted endpoint")
    return entry.st_dev, entry.st_ino


def installed(config, *, expected=None):
    name = station.private_path(config)
    meta = name.lstat()
    if (
        not stat.S_ISREG(meta.st_mode)
        or meta.st_uid != os.geteuid()
        or meta.st_mode & 0o077
        or meta.st_size > 65536
    ):
        raise ValueError("Private rig file required")
    raw = name.read_bytes()
    if expected is not None and hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Unapproved rig file")
    profiles = {}
    from pydantic import TypeAdapter

    for item in TypeAdapter(list[Installation]).validate_json(raw, strict=True):
        if expected is not None and (item.forward.path, item.reverse.path) != (
            "/run/fv-station/front.sock",
            "/run/fv-station/back.sock",
        ):
            raise ValueError("Unexpected managed sensor path")
        if item.bound() > 300 or item.profile in profiles:
            raise ValueError("Invalid installation")
        for s in (item.forward, item.reverse):
            station.private_path(s.path)
        profiles[item.profile] = item
    if not profiles:
        raise ValueError("No installation")

    def read(v):
        item = profiles.get(v.profile)
        if item is None or not item.matches(v):
            raise ValueError("Unknown installation")
        a, b = item.forward.path, item.reverse.path
        deadline = time.monotonic() + 1
        if _endpoint(a) == _endpoint(b):
            raise ValueError("Same instrument")
        first = station._read_socket(a, v, limit=16384, deadline=deadline)
        second = station._read_socket(b, v, limit=16384, deadline=deadline)
        return item.assemble(v, first, second)

    return read
