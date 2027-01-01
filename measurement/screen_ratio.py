"""Relative check of the seven-marker SVG. No physical units or size output."""

from .station import Retry, measure_target, read_scale
from .station_audit import IDS


def compare(raw):
    if not isinstance(raw, dict) or set(raw) != set(map(str, IDS)):
        raise Retry("marker_missing")
    tags = {i: raw[str(i)] for i in IDS}
    for point in tags.values():
        if (not isinstance(point, (list, tuple)) or len(point) != 2 or
                any(type(v) not in (int, float) or not 0 <= v < bound
                    for v, bound in zip(point, (1440, 1920), strict=True))):
            raise Retry("pixel_geometry")
    scale = read_scale(tags)
    measure_target(tags, scale)
    reference = tags[10][1] - tags[12][1]
    if reference < 240:
        raise Retry("resolution")
    # The board has an 800-unit target span and a 1200-unit baseline.
    # Use both deviations independently before rounding or displaying a mean.
    spans = [tags[lower][1] - tags[upper][1] for lower, upper in ((23, 20), (22, 21))]
    residual = max(abs(3 * value - 2 * reference) for value in spans)
    return {
        "ratios": [value / reference for value in spans],
        "worst_percent": 100 * residual / (2 * reference),
        "within": 100 * residual <= 2 * reference,
    }
