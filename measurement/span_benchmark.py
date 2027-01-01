"""Offline ANSUR II numeric challenge. No capture, training, row output or sizing."""

import csv
import hashlib
import io
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from statistics import fmean, median

from measurement.girth_study import ellipse_mm

# Public mirror commit da756f4cf2561eb049459232f5fe376f214f8c0a, original bytes.
FILES = {
    "FEMALE": (
        1986,
        "ed7e800aa97a4d42f8286b988be2fe1883a2e789588169db959864b707d1757a",
    ),
    "MALE": (4082, "0547aea0170e5293de519389981135e75803f02e6d40c77ace740decc0caac64"),
}
SITES = ("waist", "chest")
LIMIT_MM = 10


def _read(raw, expected_count):
    reader = csv.reader(io.StringIO(raw.decode("latin1"), newline=""), strict=True)
    header = next(reader, [])
    names = [
        s + suffix for s in SITES for suffix in ("breadth", "depth", "circumference")
    ]
    if any(header.count(name) != 1 for name in names):
        raise ValueError("Missing or ambiguous survey column")
    indices = [header.index(name) for name in names]
    rows = []
    for row in reader:
        if len(row) != len(header):
            raise ValueError("Ragged survey row")
        cells = [row[i] for i in indices]
        if not all(
            c.isascii() and c.isdigit() and len(c) <= 4 and int(c) > 0 for c in cells
        ):
            raise ValueError("Invalid survey measurement")
        rows.append(tuple(map(int, cells)))
    if len(rows) != expected_count:
        raise ValueError("Incomplete survey")
    return rows


def survey(directory):
    groups = {}
    for group, (count, digest) in FILES.items():
        with (directory / (group + ".csv")).open("rb") as stream:
            raw = stream.read(4_000_001)
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Unexpected survey version")
        groups[group] = _read(raw, count)
    return groups


def unavoidable_misses(rows):
    """Best possible hindsight error count for any point function of two integer spans."""
    groups = defaultdict(list)
    for w, d, reference in rows:
        groups[w, d].append(reference)
    misses = 0
    for values in groups.values():
        values.sort()
        left = best = 0
        for right, value in enumerate(values):
            while value - values[left] > 2 * LIMIT_MM:
                left += 1
            best = max(best, right - left + 1)
        misses += len(values) - best
    return misses


def _scores(errors):
    absolute = sorted(map(abs, errors))
    return {
        "n": len(errors),
        "raw_gap_le_10mm": sum(e <= LIMIT_MM for e in absolute),
        "bias_mm": round(fmean(errors), 3),
        "mae_mm": round(fmean(absolute), 3),
        "p95_mm": round(absolute[math.ceil(0.95 * len(errors)) - 1], 3),
    }


def evaluate(groups, chart=None):
    """Every fifth row from zero per file for one pooled offset per site.

    No cohort, reference or chart input to the point prediction. The optional
    offline audit callback sees only the site and a single integer mm value.
    """
    report = {}
    for index, site in enumerate(SITES):
        calibration, held = [], defaultdict(list)
        for group, records in groups.items():
            for i, row in enumerate(records):
                w, d, ref = row[3 * index : 3 * index + 3]
                if i % 5 == 0:
                    calibration.append(ref - ellipse_mm(w, d))
                else:
                    held[group].append((w, d, ref))
            if not held[group]:
                raise ValueError("Empty comparison group")
        offset = median(calibration)
        combined = [row for rows in held.values() for row in rows]
        result = {
            "calibration_n": len(calibration),
            "offset_mm": round(offset, 3),
            "min_misses_given_integer_spans": unavoidable_misses(combined),
        }
        predictions = {name: [] for name in ("ellipse", "shifted")}
        for group, rows in held.items():
            raw = [ellipse_mm(w, d) for w, d, _ in rows]
            result[group] = {}
            for name, points in (
                ("ellipse", raw),
                ("shifted", [p + offset for p in raw]),
            ):
                result[group][name] = _score_points(rows, points)
                predictions[name].extend(points)
        result["pooled"] = {
            k: _score_points(combined, v) for k, v in predictions.items()
        }
        if chart:
            targets = [chart(site, ref) for _, _, ref in combined]
            result["chart_reference_unique"] = sum(t is not None for t in targets)
            for name, points in predictions.items():
                counts = {"abstain": 0, "same": 0, "different": 0, "unsupported": 0}
                for point, target in zip(points, targets, strict=True):
                    candidate = chart(site, round(point))
                    if candidate is None:
                        counts["abstain"] += 1
                    elif target is None:
                        counts["unsupported"] += 1
                    elif candidate != target:
                        counts["different"] += 1
                    else:
                        counts["same"] += 1
                result["pooled"][name]["chart"] = counts
        report[site] = result
    return report


def _score_points(rows, points):
    return _scores([p - ref for p, (_, _, ref) in zip(points, rows, strict=True)])


if __name__ == "__main__":
    print(json.dumps(evaluate(survey(Path(sys.argv[1]))), indent=2))
