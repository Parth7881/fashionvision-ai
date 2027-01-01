"""Synthetic cross sections only. No scan client, customer data or size decision."""

import json
import math
from dataclasses import dataclass
from fractions import Fraction
from statistics import fmean

SITES = ("waistGirth", "hipGirth", "bustGirth")
METHODS = {"local": "local_mm", "statsEstimations": "stats_mm", "photoScan": "photo_mm"}


def _positive(value):
    # A finite arithmetic guard, not an anthropometric inclusion criterion.
    return type(value) in (int, float) and 0 < value <= 1_000_000


@dataclass(frozen=True)
class Section:
    """One synthetic binary scanline at an already matched anatomical level.

    verified and clear are externally supplied test conditions. The estimator
    cannot establish scale, correspondence, clothing or occlusion itself.
    """

    pair: int
    side: str
    site: str
    mask: bytes
    pitch_mm: float
    verified: bool
    clear: bool


def _span(section, side):
    if (
        not isinstance(section, Section)
        or section.side != side
        or section.site not in SITES
        or type(section.pair) is not int
        or section.pair <= 0
        or section.verified is not True
        or section.clear is not True
        or not _positive(section.pitch_mm)
    ):
        return None
    mask = section.mask
    if type(mask) is not bytes or not mask or mask[0] or mask[-1]:
        return None
    width = mask.count(1)
    if (
        width < 2
        or width + mask.count(0) != len(mask)
        or mask.rfind(b"\x01") - mask.find(b"\x01") + 1 != width
    ):
        return None
    return width * section.pitch_mm


def estimate(front, right):
    """Ellipse arc via midpoint integration. No reference or height input."""
    w, d = _span(front, "front"), _span(right, "right")
    if w is None or d is None or front.pair != right.pair or front.site != right.site:
        return None
    return ellipse_mm(w, d)


def ellipse_mm(w, d):
    """Full orthogonal diameters in mm. No assumption of a validated body site."""
    if not _positive(w) or not _positive(d):
        return None
    steps = 256
    delta = math.pi / (2 * steps)
    angles = ((i + 0.5) * delta for i in range(steps))
    perimeter = (
        2
        * delta
        * math.fsum(math.hypot(w * math.sin(t), d * math.cos(t)) for t in angles)
    )
    return perimeter if _positive(perimeter) else None


def provider_mm(measurements, site):
    """Read only selected synthetic measurement entries. Reject ambiguous input."""
    if site not in SITES or type(measurements) is not list:
        raise ValueError("Invalid site or measurements")
    values = {}
    for item in measurements:
        if (
            type(item) is not dict
            or item.keys() != {"name", "unit", "value"}
            or item["name"] not in SITES
            or item["unit"] != "mm"
            or not _positive(item["value"])
            or item["name"] in values
        ):
            raise ValueError("Invalid girth entry")
        values[item["name"]] = item["value"]
    return values.get(site)


@dataclass(frozen=True)
class Attempt:
    """Synthetic attempt with a separate reference and explicit missing results."""

    subject: int
    attempt: int
    split: str
    site: str
    reference_mm: float
    local_mm: float | None
    stats_mm: float | None
    photo_mm: float | None


def _within(row, field, allowance):
    value = getattr(row, field)
    return (
        value is not None
        and allowance is not None
        and abs(Fraction(str(value)) - Fraction(str(row.reference_mm))) <= allowance
    )


def _metrics(rows, field, allowance):
    errors = []
    subjects = {}
    passes = 0
    failed = set()
    for row in rows:
        value = getattr(row, field)
        if value is None:
            failed.add(row.subject)
            continue
        # Compare decimal readings without floating-point boundary drift.
        error = Fraction(str(value)) - Fraction(str(row.reference_mm))
        errors.append(float(error))
        subjects.setdefault(row.subject, []).append(abs(float(error)))
        if _within(row, field, allowance):
            passes += 1
        else:
            failed.add(row.subject)
    return {
        "within_10mm": passes if allowance is not None else None,
        "within_per_attempt": passes / len(rows)
        if rows and allowance is not None
        else None,
        "subjects_all_within": len(subjects.keys() - failed)
        if allowance is not None
        else None,
        "accepted": len(errors),
        "refused": len(rows) - len(errors),
        "subjects_without_result": len({r.subject for r in rows}) - len(subjects),
        "coverage": len(errors) / len(rows) if rows else None,
        "bias_mm": fmean(errors) if errors else None,
        "mae_mm": fmean(map(abs, errors)) if errors else None,
        "max_abs_mm": max(map(abs, errors), default=None),
        "subject_mae_mm": fmean(map(fmean, subjects.values())) if subjects else None,
    }


def _summary(rows, allowance):
    return {
        "attempts": len(rows),
        "subjects": len({row.subject for row in rows}),
        **{k: _metrics(rows, v, allowance) for k, v in METHODS.items()},
    }


def _allowance(reference_bound_mm):
    allowance = None
    if reference_bound_mm is not None:
        if (
            type(reference_bound_mm) not in (int, float)
            or not 0 <= reference_bound_mm <= 1_000_000
        ):
            raise ValueError("Invalid reference bound")
        allowance = 10 - Fraction(str(reference_bound_mm))
    return allowance


def compare(attempts, *, reference_bound_mm=None):
    """Reserve part of the 10 mm budget for a common reference error bound.

    Unknown reference quality leaves tolerance metrics unset. Zero is for
    exact synthetic references. The input must include each scheduled attempt.
    """
    allowance = _allowance(reference_bound_mm)
    seen, splits, references, groups = set(), {}, {}, {}
    for row in attempts:
        if (
            not isinstance(row, Attempt)
            or row.site not in SITES
            or row.split not in ("calibration", "heldout")
            or any(type(n) is not int or n <= 0 for n in (row.subject, row.attempt))
            or not _positive(row.reference_mm)
            or any(
                v is not None and not _positive(v)
                for v in (row.local_mm, row.stats_mm, row.photo_mm)
            )
        ):
            raise ValueError("Invalid trial record")
        key = (row.subject, row.site)
        if (
            (key, row.attempt) in seen
            or splits.setdefault(row.subject, row.split) != row.split
            or references.setdefault(key, row.reference_mm) != row.reference_mm
        ):
            raise ValueError("Inconsistent trial records")
        seen.add((key, row.attempt))
        if row.split == "heldout":
            groups.setdefault(row.site, []).append(row)
    if not groups:
        raise ValueError("Missing held-out attempts")
    report = {}
    for site, rows in groups.items():
        common = [
            r for r in rows if all(getattr(r, f) is not None for f in METHODS.values())
        ]
        report[site] = {
            "reference_bound_mm": reference_bound_mm,
            **_summary(rows, allowance),
            "matched": _summary(common, allowance),
        }
    return report


def _references(w, d):
    # Independent polygon chord sum for the ellipse. The two other contours
    # use exact straight sides and circular arcs within the same bounding box.
    n = 8192
    points = [
        (w / 2 * math.cos(i * math.tau / n), d / 2 * math.sin(i * math.tau / n))
        for i in range(n)
    ]
    radius = d / 4
    return {
        "ellipse": math.fsum(math.dist(points[i - 1], points[i]) for i in range(n)),
        "stadium": 2 * (w - d) + math.pi * d,
        "rounded_rectangle": 2 * (w + d - 4 * radius) + math.tau * radius,
    }


def _section(pair, side, pixels, *, verified=True, clear=True):
    mask = b"\x00" + b"\x01" * pixels + b"\x00"
    return Section(pair, side, "waistGirth", mask, 1, verified, clear)


def study():
    """Replay three shapes per orthographic span pair, plus refusal controls."""
    errors = {}
    attempts, margins = [], []
    ambiguous = blocked = 0
    spans = [(260, 180), (300, 200), (340, 220), (380, 240)]
    for pair, (w, d) in enumerate(spans, start=1):
        front = _section(pair, "front", w)
        prediction = estimate(front, _section(pair, "right", d))
        if prediction is None:
            raise ValueError("Missing synthetic prediction")
        truth = _references(w, d)
        ambiguous += len(set(truth.values())) > 1
        # Every point estimator given only these two spans must miss at
        # least one of the extreme contours by half their separation or more.
        margins.append((max(truth.values()) - min(truth.values())) / 2)
        for name, reference in truth.items():
            errors.setdefault(name, []).append(prediction - reference)
            attempts.append(
                Attempt(
                    len(attempts) + 1,
                    1,
                    "heldout",
                    front.site,
                    reference,
                    prediction,
                    None,
                    None,
                )
            )
        for refused in (
            _section(pair, "right", d, verified=False),
            _section(pair, "right", d, clear=False),
        ):
            blocked += estimate(front, refused) is not None
    return {
        "groups": len(spans),
        "min_required_margin_mm": min(margins),
        # Allow 0.001 mm for the polygon approximation in this fixture only.
        "tolerance": compare(attempts, reference_bound_mm=0.001)["waistGirth"]["local"],
        "ambiguous_groups": ambiguous,
        "blocked_predictions": blocked,
        "blocked_attempts": len(spans) * 2,
        **{
            name: {
                "mae_mm": fmean(map(abs, values)),
                "bias_mm": fmean(values),
                "max_abs_mm": max(map(abs, values)),
            }
            for name, values in errors.items()
        },
    }


if __name__ == "__main__":
    print(json.dumps(study(), allow_nan=False, sort_keys=True))
