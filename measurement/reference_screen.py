"""Offline reference planning only. No proof of instrument accuracy or camera scale."""

import math


def span_sensitivity(span_mm, baseline_mm, allowance_mm, px_per_mm, edge_px):
    """Worst absolute ratio error (mm) for two independent image intervals.

    Assume a common, constant pixel scale and a bound on the entire physical
    baseline. Both ends of each interval may move by edge_px. This excludes
    survey uncertainty, depth, distortion, tilt and floor-origin error.
    """
    values = (span_mm, baseline_mm, allowance_mm, px_per_mm, edge_px)
    if any(
        type(v) not in (float, int) or v < 0 or not math.isfinite(v) for v in values
    ):
        raise ValueError("Invalid measurement scenario")
    if not span_mm or not px_per_mm:
        raise ValueError("Expected a positive span and sampling density")
    delta = 2 * edge_px / px_per_mm
    loss = allowance_mm + delta
    if loss >= baseline_mm or delta >= span_mm:
        raise ValueError("Interval can collapse")
    # Positive extreme dominates because the denominator also shrinks.
    error = (baseline_mm * delta + span_mm * loss) / (baseline_mm - loss)
    if not math.isfinite(error):
        raise ValueError("Unbounded error")
    return error


def steel_ii_scenario(length_mm):
    """Conditional line-to-line inspection allowance, not a calibration report.

    Model twice (0.3 + 0.2 * ceil(metres)) mm for a conforming steel Class II
    tape. Add half a 1 mm division at each end for the station scenario.
    Placement, tension, temperature and actual tape condition remain unverified.
    """
    if type(length_mm) is not int or not 1 <= length_mm <= 3000:
        raise ValueError("Expected a station span in whole millimetres")
    tenths = 6 + 4 * ((length_mm + 999) // 1000)
    return {"tape_mm": tenths / 10, "endpoint_mm": (tenths + 10 + 9) // 10}


def screen_ruler(first_mm, second_mm, *, steel_ii):
    """Compare the ruler's 0–280 mm interval twice from the tape's 100 mm line.

    Inputs are raw scale marks, not lengths after subtracting the start.
    Neither a common scale bias nor errors at intermediate marks are excluded.
    """
    marks = (first_mm, second_mm)
    if any(type(m) is not int or not 350 <= m <= 410 for m in marks):
        raise ValueError("Check the 100 mm start, units and unadjusted end marks")
    offsets = [m - 380 for m in marks]
    result = {"offsets_mm": offsets, "calibrated": False}
    if abs(first_mm - second_mm) > 1:
        return dict(result, status="unstable")
    if steel_ii is not True:
        return dict(result, status="unverified")

    def classify(alignment):
        # Expand the full repeat envelope, without averaging away common error.
        allowance = steel_ii_scenario(280)["tape_mm"] + 2 * alignment
        low, high = min(offsets) - allowance, max(offsets) + allowance
        if low >= -2.8 and high <= 2.8:
            return "consistent"
        if high < -2.8 or low > 2.8:
            return "outside"
        return "inconclusive"

    return dict(
        result,
        status="conditional",
        half_division=classify(0.5),
        full_division=classify(1),
    )
