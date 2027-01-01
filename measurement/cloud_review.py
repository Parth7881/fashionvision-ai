"""Read the two pinned public SINTEF artifacts only. No archive extraction or model training."""

import argparse
import csv
import hashlib
import io
import json
import math
import re
import tarfile
import time
from decimal import Decimal
from pathlib import Path

import numpy as np

from measurement.cloud_girth import locate

SITES = ("Waist", "Bust")
ARCHIVE = "59adb3769b574950fdead33e5d348e9f1dcb0222dfb6f3a2fd63d372dfebe3f5"
TABLE = "bd156589a006f89afa66af688950c5139f26f024d3a7fae3efa493307678527e"
NAME = re.compile(r"\d{4}-\d\d-\d\dT\d\d-\d\d-\d\d_(p\d\d)_cactus-narrow")
HEADER = re.compile(
    rb"ply\nformat binary_little_endian 1.0\ncomment Created by Open3D\n"
    rb"element vertex ([1-9][0-9]{3,5})\nproperty double x\nproperty double y\n"
    rb"property double z\nproperty uchar red\nproperty uchar green\n"
    rb"property uchar blue\nend_header\n"
)


def _pinned(path, size, digest):
    with path.open("rb") as f:
        data = f.read(size + 1)
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Unexpected public artifact")
    return data


def _points(blob):
    prefix = HEADER.match(blob)
    if not prefix:
        raise ValueError("Unexpected PLY header")
    size = int(prefix[1])
    if size > 500000 or len(blob) != prefix.end() + size * 27:
        raise ValueError("Invalid vertex buffer length")
    # Skip colour bytes. No mesh, image or identifiable result is exported.
    return (
        np.ndarray(
            (size, 3), dtype="<f8", buffer=blob, offset=prefix.end(), strides=(27, 8)
        )
        * 1000
    )


def observations(directory):
    payload = _pinned(Path(directory) / "point-clouds.tar.gz", 36463431, ARCHIVE)
    out = {}
    spacing = {}
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as src:
        for member in src:
            if not member.isfile() or not member.name.endswith("_cactus-narrow.ply"):
                continue
            key = Path(member.name).stem
            if not NAME.fullmatch(key) or key in out or member.size > 14_000_000:
                raise ValueError("Unexpected recording")
            with src.extractfile(member) as stream:
                cloud = _points(stream.read())
            sections = locate(cloud)
            if all(s in sections for s in SITES):
                spacing[key] = sections["Bust"][0] - sections["Waist"][0]
            out[key] = {
                site: {
                    "primary": result.perimeter,
                    "raw": result.raw,
                    "ellipse": result.ellipse,
                    "offset5": result.perimeter - 2 * math.pi * 5,
                }
                for site, (_, result) in sections.items()
            }
    if len(out) != 13:
        raise ValueError("Unexpected scan count")
    return out, spacing


def freeze(rows):
    return hashlib.sha256(
        json.dumps(rows, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def references(rows):
    """Use exact recording names and both target sites, never the closest repeat."""
    ref = {}
    for row in rows:
        site = row["Measurement location"]
        if site not in SITES:
            continue
        name = row["Point cloud"]
        if not NAME.fullmatch(name) or site in ref.setdefault(name, {}):
            raise ValueError("Duplicate or unexpected recording")
        height = Decimal(row["Location height"]) * 1000
        if not height.is_finite() or not 0 < height <= 2500:
            raise ValueError("Invalid reference height")
        labels = {"level": float(height)}
        for field in ("Tailor", "Average perimeter", "Alpha middle length"):
            amount = Decimal(row[field]) * 1000
            if not amount.is_finite() or not 250 <= amount <= 3000:
                raise ValueError("Invalid circumference")
            labels[field] = float(amount)
        ref[name][site] = labels
    subjects = {NAME.fullmatch(n)[1] for n in ref}
    if (
        len(ref) != 12
        or len(subjects) != 12
        or any(set(r) != set(SITES) for r in ref.values())
    ):
        raise ValueError("Incomplete or repeated participant")
    return ref


def summarize(errors):
    """Descriptive differences only. Reference uncertainty is unavailable."""
    result = {
        "pairs": len(errors),
        "complete": sum(None not in row for row in errors),
        "both_raw_10": sum(
            all(v is not None and abs(v) <= 10 for v in row) for row in errors
        ),
        "within_total_budget": None,
    }
    for site, col in zip(SITES, zip(*errors, strict=True), strict=True):
        issued = [x for x in col if x is not None]
        if not all(math.isfinite(x) for x in issued):
            raise ValueError("Nonfinite error")
        distances = sorted(map(abs, issued))
        n = len(issued)
        result[site] = {
            "refused": len(col) - n,
            "raw_10": sum(d <= 10 for d in distances),
            "bias": round(sum(issued) / n, 3) if n else None,
            "mae": round(sum(distances) / n, 3) if n else None,
            "p90": round(distances[math.ceil(0.9 * n) - 1], 3) if n else None,
            "max": round(max(distances), 3) if n else None,
        }
    return result


def review(directory):
    start = time.perf_counter()
    scans, spacing = observations(directory)
    duration = time.perf_counter() - start
    digest = freeze(scans)
    # Read labels only after all outputs exist. Use Location height only
    # for a retrospective comparison of differences, never for estimation.
    raw = _pinned(Path(directory) / "measurements.csv", 3549, TABLE)
    target = references(
        csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";")
    )
    if not target.keys() <= scans.keys():
        raise ValueError("Unmatched reference")
    report = {
        "frozen_sha256": digest,
        "additional_recordings": len(scans) - len(target),
        "inference_and_io_seconds": round(duration, 3),
    }
    for method in (
        "primary",
        "ellipse",
        "raw",
        "offset5",
        "Average perimeter",
        "Alpha middle length",
    ):
        pairs = []
        for key, sites in target.items():
            errors = []
            for site in SITES:
                row = sites[site]
                p = (
                    row[method]
                    if method in row
                    else scans[key].get(site, {}).get(method)
                )
                errors.append(None if p is None else p - row["Tailor"])
            pairs.append(tuple(errors))
        report[method] = summarize(pairs)
    gaps = []
    for key, sites in target.items():
        if key in spacing:
            gap = sites["Bust"]["level"] - sites["Waist"]["level"]
            gaps.append(abs(spacing[key] - gap))
    report["spacing_diagnostic"] = {
        "scored": len(gaps),
        "gap_within_20_mm": sum(x <= 20 for x in gaps),
        "mean_absolute_mm": round(sum(gaps) / len(gaps), 3) if gaps else None,
        "max_absolute_mm": max(gaps, default=None),
    }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory")
    print(json.dumps(review(parser.parse_args().directory), allow_nan=False))
