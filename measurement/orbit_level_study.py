"""Blind-to-reference level selection on simulated, rigid, aligned silhouettes."""

import json
from collections import defaultdict

import cv2
import numpy as np

from measurement.angular_girth import Bounds
from measurement.orbit_levels import Bar, axis_radius, locate
from measurement.orbit_section import mask_rays, visible_core
from measurement.orbit_study import FOCAL, RADIUS, project, reference, score, split
from measurement.section_fixture import PLANES, loops_at, models

ORIGIN = 1200
ANGLES = tuple(range(0, 360, 15))


def render(vertices, faces, axis):
    # Orthographic virtual station, 1 pixel/mm. Draw triangles separately
    # because a single even-odd contour fill cancels overlapping surfaces.
    raster = np.zeros((2400, 1600), np.uint8)
    coords = np.column_stack((800 + vertices[:, axis], ORIGIN - vertices[:, 1]))
    for triangle in np.rint(coords).astype(np.int32)[faces]:
        cv2.fillConvexPoly(raster, triangle, 1)
    return raster.view(bool)


def synthetic_radius():
    # Two distinct bars at different known depths. Only the renderer knows
    # the true orbit radius. Non-integer projections test endpoint rounding.
    def bar(length, offset):
        span = round(FOCAL * length / (RADIUS + offset))
        return Bar(length, span, offset, 1)

    return axis_radius(FOCAL, bar(1480, 95), bar(1190, -35))


def _observe(vertices, faces, y):
    if y is None:
        return None
    try:
        rings = loops_at(vertices, faces, y)
    except ValueError:
        return None
    return mask_rays(project(rings, ANGLES), FOCAL)


def _estimate(rays, radius):
    if radius is None or rays is None:
        return None
    return visible_core(rays, radius, Bounds(0.5 * radius / FOCAL, 0, 0))


def stable_prediction(central, neighbors, scale):
    """Stress check only. Neither a certified interval nor a site detector."""
    if central is None or scale is None or len(neighbors) != 3:
        return None
    for rays in neighbors:
        for radius in (scale.low_mm, scale.high_mm):
            value = _estimate(rays, radius)
            if value is None or abs(value - central) > 10:
                return None
    return central


def predict(vertices, faces, scale):
    front, side = render(vertices, faces, 0), render(vertices, faces, 2)
    outcomes = {}
    for method in ("shape", "proportion", "hidden_feet"):
        if method == "hidden_feet":
            # Simulated segmentation loss, still with background padding.
            foot = np.flatnonzero(front.any(axis=1))[-1]
            front[foot - 19 :] = False
            side[foot - 19 :] = False
        rows = locate(front, side, proportional=method != "shape")
        for site in ("waist", "chest"):
            row = rows[site] if rows else None
            y = None if row is None else ORIGIN - row + 0.000123
            rays = _observe(vertices, faces, y)
            # Same rays in both arms. No radius from the fixture or a
            # reference section is supplied as a fallback.
            corrected = _estimate(rays, scale.midpoint_mm if scale else None)
            outcomes[method, site] = (y, _estimate(rays, 2060), corrected)
            if method == "proportion":
                stable = None
                if corrected is not None:
                    neighbors = (
                        _observe(vertices, faces, y - 5),
                        rays,
                        _observe(vertices, faces, y + 5),
                    )
                    stable = stable_prediction(corrected, neighbors, scale)
                outcomes["stable", site] = (y, None, stable)
    return outcomes


def study(directory):
    results = defaultdict(list)
    pairs = defaultdict(list)
    joint = defaultdict(list)
    scale = synthetic_radius()
    for _, v, f in models(directory):
        outputs = predict(v, f, scale)
        passes = defaultdict(list)
        # Score only after committing both predictions. No label-dependent
        # re-selection of views, rows, scale or successful templates.
        for site, idx in PLANES.items():
            y = v[idx, 1] + 0.000123
            body = split(loops_at(v, f, y))
            ref = reference(body)[0] if body is not None else None
            for method in ("shape", "proportion", "hidden_feet", "stable"):
                level, wrong, corrected = outputs[method, site]
                for tag in (method, method + "_" + site):
                    if method != "stable":
                        results[tag + "_level"].append((level, y))
                    if method in ("shape", "proportion"):
                        results[tag + "_biased"].append((wrong, ref))
                    results[tag + "_corrected"].append((corrected, ref))
                within = (
                    corrected is not None
                    and ref is not None
                    and abs(corrected - ref) <= 10
                )
                passes[method].append(within)
                joint[method].append(
                    within and level is not None and abs(level - y) <= 10
                )
        for method, success in passes.items():
            pairs[method].append(len(success) == 2 and all(success))
    summary = {key: score(entries) for key, entries in sorted(results.items())}
    for method, success in pairs.items():
        summary[method + "_paired"] = {
            "templates": len(success),
            "both_within": sum(success),
            "sections": len(joint[method]),
            "level_and_girth_within": sum(joint[method]),
        }
    return summary


def sensitivity(directory):
    """Separate oracle control only. No predictions selected from this sweep.

    Require a match at every integer offset in the symmetric range, including
    zero, at the two scale endpoints and midpoint. No interpolation guarantee.
    """
    scale = synthetic_radius()
    totals = defaultdict(list)
    for _, v, f in models(directory):
        paired = defaultdict(list)
        for site, idx in PLANES.items():
            y = v[idx, 1] + 0.000123
            body = split(loops_at(v, f, y))
            ref = reference(body)[0] if body is not None else None
            matches = []
            for shift in range(6):
                for delta in (-shift, shift) if shift else (0,):
                    rays = _observe(v, f, y + delta)
                    for r in (scale.low_mm, scale.midpoint_mm, scale.high_mm):
                        value = _estimate(rays, r)
                        matches.append(
                            value is not None
                            and ref is not None
                            and abs(value - ref) <= 10
                        )
                totals[(shift, site)].append(all(matches))
                paired[shift].append(all(matches))
        for shift, pair in paired.items():
            totals[(shift, "pair")].append(len(pair) == 2 and all(pair))
    return {
        f"{shift}mm_{name}": {"attempts": len(group), "within": sum(group)}
        for (shift, name), group in totals.items()
    }


if __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory")
    cli.add_argument("--oracle-sweep", action="store_true")
    args = cli.parse_args()
    run = sensitivity if args.oracle_sweep else study
    print(json.dumps(run(args.directory), indent=2))
