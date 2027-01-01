"""Five-view screen comparison only. No camera, fit or body scale authority."""

import math
import re
from fractions import Fraction

_RATIO_SCALE = 100_000


def _validate_bounds(wb, gb):
    if any(type(b) not in (int, float) or not 0 < b <= 5 for b in (wb, gb)):
        raise ValueError("Missing or invalid reading allowance")


def _reading(value):
    if type(value) not in (int, float) or not 20 <= value <= 1000:
        raise ValueError("Expected a screen length in millimetres")
    return value


def freeze(width_mm, ratios):
    """Use only the tape reading and accepted uncorrected grid ratios."""
    width = _reading(width_mm)
    if len(ratios) != 5 or any(
        type(r) not in (int, float) or not 0 < r <= math.sqrt(2) for r in ratios
    ):
        raise ValueError("Need all five valid ratios")
    return tuple(width * r for r in ratios)


def panel_estimate(native_px, panel_mm, cell_px):
    """Nominal layout on a native display. Metadata never supplies a pass."""
    x, y = native_px
    width, height = panel_mm
    if any(
        type(n) is not int or not 1 <= n <= 65535
        for n in (x, y, width, height, cell_px)
    ) or 11 * cell_px > min(x, y):
        raise ValueError("Invalid display dimensions or grid pitch")
    sx, sy = cell_px * width / x, cell_px * height / y
    return {"nominal_width_mm": 9 * sx, "nominal_gap_mm": math.hypot(6 * sx, 7.8 * sy)}


def plan_reference(
    *, width_mm, gap_mm, width_bound_mm, gap_bound_mm, separate_reference
):
    """Screen a proposed setup at zero drift. Never score an actual run.

    Return only feasibility so the operator cannot tune a capture to a
    suggested ratio. A feasible setup can still fail all five views.
    """
    if separate_reference is not True or width_bound_mm is None or gap_bound_mm is None:
        return "unverified"
    _validate_bounds(width_bound_mm, gap_bound_mm)
    w, g, wb, gb = (
        Fraction(str(n))
        for n in (_reading(width_mm), _reading(gap_mm), width_bound_mm, gap_bound_mm)
    )
    # Invert both worst-case endpoint inequalities in integer display units.
    # Exact decimal arithmetic avoids accepting a fraction of a display step.
    lower = Fraction(99, 100) * (g + gb) / (w - wb) * _RATIO_SCALE + Fraction(1, 2)
    upper = Fraction(101, 100) * (g - gb) / (w + wb) * _RATIO_SCALE - Fraction(1, 2)
    largest = min(math.floor(upper), math.isqrt(2 * _RATIO_SCALE**2))
    return "trial_possible" if math.ceil(lower) <= largest else "insufficient_precision"


def _same_run(codes, count):
    return (
        isinstance(codes, (list, tuple))
        and len(codes) == count
        and all(
            isinstance(c, str) and re.fullmatch(r"[1-9][0-9]{0,3}-[0-9A-F]{6}", c)
            for c in codes
        )
        and len(set(codes)) == 1
    )


def ruler_geometry(codes, width_mm, height_mm, gap_mm):
    """W,H,D on the same 30 cm ruler. Common scale bias cancels in the ratio."""
    if not _same_run(codes, 3):
        return {"outcome": "invalid_run"}
    if any(_reading(v) > 300 for v in (width_mm, height_mm, gap_mm)):
        raise ValueError("Outside the 30 cm ruler span")
    # Target dots differ by 6 horizontal pitches and 7.8 vertical pitches.
    expected = math.hypot(width_mm * 2 / 3, height_mm * 13 / 15)
    return {
        "outcome": "relative_only",
        "height_width_ratio": height_mm / width_mm,
        "expected_gap_mm": expected,
        "gap_residual_mm": gap_mm - expected,
    }


def review_run(
    *,
    codes,
    separate_reference,
    width_bound_mm,
    gap_bound_mm,
    width_mm,
    ratios,
    width_after,
    gap_before,
    gap_after,
):
    """Operator records codes in W,D,W,D order around one accepted capture."""
    if not _same_run(codes, 4):
        return {"outcome": "invalid_run"}
    if separate_reference is not True or width_bound_mm is None or gap_bound_mm is None:
        return {"outcome": "unverified"}
    # GridActivity displays exactly five decimals. Never accept invented
    # precision in a paired record. Historical sensitivity stays separate.
    if (
        not isinstance(ratios, (list, tuple))
        or len(ratios) != 5
        or any(
            type(r) not in (int, float)
            or not 0 < r <= math.sqrt(2)
            or (Fraction(str(r)) * _RATIO_SCALE).denominator != 1
            for r in ratios
        )
    ):
        return {"outcome": "invalid_run"}
    return _compare(
        width_mm,
        ratios,
        width_after,
        gap_before,
        gap_after,
        width_bound_mm,
        gap_bound_mm,
    )


def compare(width_mm, ratios, *, width_after, gap_before, gap_after, bound_mm):
    """Conditional sensitivity only. No run or instrument verification."""
    return _compare(
        width_mm, ratios, width_after, gap_before, gap_after, bound_mm, bound_mm
    )


def _compare(width_mm, ratios, width_after, gap_before, gap_after, wb, gb):
    predictions = freeze(width_mm, ratios)
    _validate_bounds(wb, gb)
    # Compare the operator's decimal readings exactly at inclusive endpoints.
    w = sorted(Fraction(str(_reading(v))) for v in (width_mm, width_after))
    g = sorted(Fraction(str(_reading(v))) for v in (gap_before, gap_after))
    wb, gb = Fraction(str(wb)), Fraction(str(gb))
    if w[1] - w[0] > 2 * wb or g[1] - g[0] > 2 * gb:
        return {"outcome": "unstable"}
    bands = []
    half_step = Fraction(1, 2 * _RATIO_SCALE)
    for ratio in ratios:
        r = Fraction(str(ratio))
        # Include half a unit of five-decimal display rounding.
        low = (w[0] - wb) * (r - half_step) / (g[1] + gb)
        high = (w[1] + wb) * (r + half_step) / (g[0] - gb)
        bands.append((low, high))
    outcome = "uncertain"
    if all(lo * 100 >= 99 and hi * 100 <= 101 for lo, hi in bands):
        outcome = "within"
    elif any(hi * 100 < 99 or lo * 100 > 101 for lo, hi in bands):
        outcome = "outside"
    return {
        "outcome": outcome,
        "predictions_mm": predictions,
        "worst_nominal_mm": max(abs(p - float(sum(g) / 2)) for p in predictions),
        "worst_bound_pct": float(100 * max(abs(v - 1) for b in bands for v in b)),
    }
