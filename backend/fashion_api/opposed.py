"""Private, optional source adapter for independently registered opposing instruments.

Only parallel, counter-facing optical axes with a surveyed baseline are supported.
Coordinates must already be matched to the two anatomical sites. This is not an
HTTP handler. Single-camera estimates cannot be used as a second input.
"""

from dataclasses import dataclass
from uuid import UUID

from .station import Frame, Report, Visit
from .station_feed import Feed


@dataclass(frozen=True)
class Registered:
    instrument: str
    visit: Visit
    pose: str
    # Common exposure clock only, never two devices' independent boot times.
    utc_ns: int
    chest_mm: int
    waist_mm: int


@dataclass(frozen=True)
class Rig:
    profile: UUID
    primary: str
    opposite: str
    baseline_mm: int
    lens: str
    build: str

    def publish(self, feed: Feed, visit: Visit, records):
        packet = self.report(visit, records)
        feed.publish(packet.model_dump_json().encode())

    def report(self, visit: Visit, records):
        if (
            self.profile != visit.profile
            or type(self.baseline_mm) is not int
            or not 2000 <= self.baseline_mm <= 7000
            or not self.primary.strip()
            or not self.opposite.strip()
            or self.primary.strip() == self.opposite.strip()
            or len(records) != 4
        ):
            raise ValueError("Unregistered instrument pair")
        frames = []
        previous = 0
        for pose, (a, b, spans) in zip(
            ("front", "front", "side", "side"), records, strict=True
        ):
            if (
                not isinstance(a, Registered)
                or not isinstance(b, Registered)
                or (a.instrument, b.instrument) != (self.primary, self.opposite)
                or a.visit != visit
                or b.visit != visit
                or a.pose != pose
                or b.pose != pose
                or type(a.utc_ns) is not int
                or type(b.utc_ns) is not int
                or a.utc_ns != b.utc_ns
                or a.utc_ns // 1000000 <= previous
            ):
                raise ValueError("Unmatched surface pair")
            previous = a.utc_ns // 1000000

            def pair(near, reverse):
                if any(
                    type(v) is not int or not 1000 <= v <= 3500 for v in (near, reverse)
                ):
                    raise ValueError("Invalid surface range")
                far = self.baseline_mm - reverse
                if not 80 <= far - near < 800:
                    raise ValueError("Inconsistent opposing ranges")
                return near, far

            frames.append(
                Frame(
                    at_ms=previous,
                    spans=spans,
                    chest=pair(a.chest_mm, b.chest_mm),
                    waist=pair(a.waist_mm, b.waist_mm),
                )
            )
        if frames[-1].at_ms - frames[0].at_ms > 60000:
            raise ValueError("Capture too long")
        packet = Report(
            visit=visit,
            lens=self.lens,
            build=self.build,
            front=tuple(frames[:2]),
            side=tuple(frames[2:]),
        )
        return packet
