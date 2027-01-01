"""Registered synthetic relief ablations. No physical calibration or fitting authority."""

import argparse
import json
from collections import defaultdict

import numpy as np

from measurement import orbit_level_study
from measurement.orbit_level_study import (
    ORIGIN,
    _estimate,
    _observe,
    render,
    synthetic_radius,
)
from measurement.orbit_study import reference, score, split
from measurement.section_fixture import PLANES, loops_at, models
from measurement.surface_cues import levels, rasterize

ZERO = 650


def observations(depth):
    # Hold the registration fixed apart from the final explicit shift.
    yield "contrast", depth, False
    yield "apex", depth, True
    yield "rounded", np.rint(depth), True

    # Sample at the middle of the grid and every fifth pixel away from
    # it. Keep uncovered edges missing and the original principal axis.
    def indices(n):
        return n // 2 + ((np.arange(n) - n // 2 + 2) // 5) * 5

    y, x = map(indices, depth.shape)
    coarse = np.rint(depth[np.ix_(y.clip(0, len(y) - 1), x.clip(0, len(x) - 1))])
    coarse[(y < 0) | (y >= len(y)), :] = np.nan
    coarse[:, (x < 0) | (x >= len(x))] = np.nan
    yield "coarse", coarse, True
    holes = depth.copy()
    holes[::8, ::8] = np.nan
    yield "gaps", holes, True
    shifted = np.full_like(depth, np.nan)
    shifted[:, 10:] = depth[:, :-10]
    yield "offset", shifted, True


def predict(v, f, scale):
    front = render(v, f, 0)
    top, foot = np.flatnonzero(front.any(axis=1))[[0, -1]].tolist()
    depth = rasterize(v, f, ZERO, 750, 190)
    points = {}
    predictions = {}
    for mode, grid, apex in observations(depth):
        sites = levels(grid, top - ORIGIN + ZERO, foot - ORIGIN + ZERO, apex=apex)
        predictions[mode] = {}
        for name in ("waist", "chest"):
            row = None if sites is None else sites[name]
            y = None if row is None else ZERO - row + 0.000123
            if y not in points:
                points[y] = (
                    None
                    if scale is None or y is None
                    else _estimate(_observe(v, f, y), scale.midpoint_mm)
                )
            predictions[mode][name] = y, points[y]
    return predictions


def summarize(entries):
    """Keep all attempts. A match requires both the site and value for both sections."""
    if not entries:
        raise ValueError("No fixtures")
    full = []
    out = {}
    for site in ("waist", "chest"):
        rows = [entry[site] for entry in entries]
        height = score([(y, target) for y, _, target, _ in rows])
        girth = score([(value, ref) for _, value, _, ref in rows])
        hits = [
            y is not None
            and value is not None
            and ref is not None
            and abs(y - target) <= 10
            and abs(value - ref) <= 10
            for y, value, target, ref in rows
        ]
        full.append(hits)
        out[site] = {"height": height, "girth": girth, "joint": sum(hits)}
    out["templates"] = len(entries)
    out["both"] = sum(a and b for a, b in zip(*full, strict=True))
    return out


def switching_ceiling(batches):
    """Oracle only. A perfect chooser may use different methods per site,
    but must use the level and value from the same observation on one body.
    """
    if not batches or not all(batches.values()):
        raise ValueError("Empty comparison")
    totals = {"waist": 0, "chest": 0, "both": 0, "templates": 0}
    for candidates in zip(*batches.values(), strict=True):
        hits = []
        for site in ("waist", "chest"):
            rows = [item[site] for item in candidates]
            if any(row[2:] != rows[0][2:] for row in rows):
                raise ValueError("Different reference sections")
            hit = any(
                y is not None
                and val is not None
                and ref is not None
                and abs(y - target) <= 10
                and abs(val - ref) <= 10
                for y, val, target, ref in rows
            )
            hits.append(hit)
            totals[site] += int(hit)
        totals["both"] += int(all(hits))
        totals["templates"] += 1
    return totals


def study(directory, *, oracle=False):
    batches = defaultdict(list)
    scale = synthetic_radius()
    for _, v, f in models(directory):
        outputs = predict(v, f, scale)
        if oracle:
            prior = orbit_level_study.predict(v, f, scale)
            # Only nominal conditions. Neither degraded data nor deliberately
            # biased radii nor ground-truth slices are candidate methods.
            outputs = {name: outputs[name] for name in ("contrast", "apex")}
            for method in ("shape", "proportion"):
                outputs[method] = {
                    site: (prior[method, site][0], prior[method, site][2])
                    for site in ("chest", "waist")
                }
        # Reference access only after every variant has committed predictions.
        targets = {}
        for site, idx in PLANES.items():
            y = float(v[idx, 1]) + 0.000123
            body = split(loops_at(v, f, y))
            targets[site] = (y, None if body is None else reference(body)[0])
        for mode, pair in outputs.items():
            batches[mode].append(
                {site: (*pair[site], *ref) for site, ref in targets.items()}
            )
    if oracle:
        return switching_ceiling(batches)
    return {mode: summarize(batch) for mode, batch in batches.items()}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory")
    cli.add_argument("--oracle-switch", action="store_true")
    args = cli.parse_args()
    print(
        json.dumps(
            study(args.directory, oracle=args.oracle_switch), indent=2, allow_nan=False
        )
    )
