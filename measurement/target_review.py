"""Offline, non-human axial target comparison for one complete Depth Probe v11 run."""

import argparse
import json
import re
import sys

from measurement.depth_counters import review_comparison

SLOTS = 40
BAND_MM = 20
GROUP = r"([0-9]{1,2}),([0-9]{1,2}),(-?[0-9]{1,7}),([0-9]{1,7}),([0-9]{1,5})"
LINE = re.compile(
    rf"FV_TARGET mm=(1500|2000) attempts=([0-9]{{1,2}}) old=([0-9]{{1,2}}) "
    rf"exact={GROUP} delayed={GROUP}"
)


def _check(valid):
    if not valid:
        raise ValueError("Inconsistent target comparison or unverified setup")


def _feasible(total, inside, outside, limit, worst):
    """Can this sign's error magnitudes sum to total and reach the reported peak?"""
    cap = min(limit, worst)
    if outside and cap <= BAND_MM:
        return False, False
    low = outside * (BAND_MM + 1)
    high = inside * min(BAND_MM, cap) + outside * cap
    possible = low <= total <= high
    # Zero magnitudes may be assigned to either sign.
    if outside:
        peak = worst <= limit and total >= low - (BAND_MM + 1) + worst
    else:
        peak = inside > 0 and worst <= min(BAND_MM, limit) and total >= worst
    return possible, peak


def _errors(group, ref):
    used, within, signed, absolute, worst = group
    _check(within <= used <= SLOTS)
    _check(abs(signed) <= absolute and (absolute + signed) % 2 == 0)
    positive = (absolute + signed) // 2
    negative = absolute - positive
    outside = used - within
    consistent = used == 0 and absolute == worst == 0
    for i in range(within + 1):
        for j in range(outside + 1):
            pos, pmax = _feasible(positive, i, j, 65535 - ref, worst)
            neg, nmax = _feasible(negative, within - i, outside - j, ref - 1, worst)
            consistent |= pos and neg and (pmax or nmax)
    _check(consistent)
    return {
        "used": used,
        "within": within,
        "mean_absolute_error_mm": absolute / used if used else None,
        "mean_signed_error_mm": signed / used if used else None,
        "worst_mm": worst if used else None,
    }


def review_target(data, *, before_mm, after_mm, setup):
    """Verify operator-supplied marks and keep processed delays separate from raw."""
    _check(isinstance(data, str) and len(data) <= 2560)
    raw, control, target = data.splitlines()
    match = LINE.fullmatch(target.strip())
    _check(match and setup in ("fixed", "assisted"))
    ref, attempts, old, *groups = map(int, match.groups())
    _check(
        type(before_mm) is int
        and type(after_mm) is int
        and before_mm == ref == after_mm
    )
    base = review_comparison(raw + "\n" + control)["after_5s"]["processed"]
    exact, delayed = groups[:5], groups[5:]
    # The 5–7 s settling interval accounts for at most ten extra control slots.
    _check(attempts <= SLOTS and 0 <= base["attempts"] - attempts <= 10)
    _check(exact[0] <= base["exact_hits"] and delayed[0] + old <= base["delayed_hits"])
    used = exact[0] + delayed[0]
    within = exact[1] + delayed[1]
    nonhits = base["attempts"] - base["exact_hits"] - base["delayed_hits"]
    _check(0 <= attempts - used - old <= nonhits)
    return {
        "setup": setup,
        "reference_mm": ref,
        "planned": SLOTS,
        "unobserved_slots": SLOTS - attempts,
        "over_100ms": old,
        "exact": _errors(exact, ref),
        "delayed": _errors(delayed, ref),
        "used": used,
        "within": within,
        "band_mm": BAND_MM,
        "coverage_pct": 100 * used / SLOTS,
        "within_planned_pct": 100 * within / SLOTS,
        "within_used_pct": 100 * within / used if used else None,
        "mean_absolute_error_mm": (exact[3] + delayed[3]) / used if used else None,
        "mean_signed_error_mm": (exact[2] + delayed[2]) / used if used else None,
        "worst_mm": max(exact[4], delayed[4]) if used else None,
        "sizing_enabled": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before-mm", type=int, required=True)
    parser.add_argument("--after-mm", type=int, required=True)
    parser.add_argument("--setup", choices=["fixed", "assisted"], required=True)
    args = parser.parse_args()
    try:
        result = review_target(sys.stdin.read(2561), **vars(args))
    except ValueError:
        sys.exit(
            "Unverified target or inconsistent counters. Keep this trial unscored."
        )
    print(json.dumps(result, indent=2, allow_nan=False))
