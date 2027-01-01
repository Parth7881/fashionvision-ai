"""Offline numerical views of rigid synthetic sections. Never consumes phone data."""

import json
import math
import sys
from collections import defaultdict
from statistics import fmean

import cv2
import numpy as np

from measurement.angular_girth import Bounds, perspective
from measurement.girth_study import ellipse_mm
from measurement.orbit_section import mask_rays, recover, visible_core
from measurement.section_fixture import PLANES, loops_at, models

RADIUS = 2000
FOCAL = 1400
PIXEL = Bounds(0.5 * RADIUS / FOCAL, 0, 0)
STRESS = Bounds(0.5 * RADIUS / FOCAL, 0.002, 0.1)


def reference(ring):
    # Independent direct polygon lengths. The hull bridges concavities.
    contour = ring.astype(np.float32)
    return cv2.arcLength(cv2.convexHull(contour), True), cv2.arcLength(contour, True)


def split(rings):
    # Require a unique central loop and a full lateral gap on BOTH sides.
    # A cut through a hand can produce several disjoint finger loops.
    central = [r for r in rings if min(r[:, 0]) < 0 < max(r[:, 0])]
    if len(central) != 1:
        return None
    torso = central[0]
    left = sum(max(r[:, 0]) < min(torso[:, 0]) for r in rings)
    right = sum(min(r[:, 0]) > max(torso[:, 0]) for r in rings)
    if left and right and left + right == len(rings) - 1:
        return torso
    return None


def project(rings, angles, *, distance=RADIUS):
    """A binary horizontal mask sampled at integer pixel centres, no antialiasing.

    Project all silhouettes, then use only the connected run containing the
    optical axis. An overlapping arm cannot be separated by this operation.
    """
    samples = []
    for a in angles:
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        mask = np.zeros(1440, dtype=bool)
        for ring in rings:
            x, z = ring.T
            pixels = 719.5 + FOCAL * (c * x + s * z) / (distance + s * x - c * z)
            left, right = math.ceil(min(pixels)), math.floor(max(pixels))
            if left < 1 or right >= len(mask) - 1 or right < left:
                return None
            mask[left : right + 1] = True
        samples.append((a, mask))
    return samples


def capture(rings, angles):
    return mask_rays(project(rings, angles), FOCAL, require_gaps=False)


def score(entries):
    errors = [abs(p - r) for p, r in entries if p is not None and r is not None]
    return {
        "attempts": len(entries),
        "refused": sum(p is None for p, _ in entries),
        "unsupported": sum(p is not None and r is None for p, r in entries),
        "within_10": sum(e <= 10 for e in errors),
        "mae": round(fmean(errors), 3) if errors else None,
        "max": round(max(errors), 3) if errors else None,
    }


def study(directory):
    results = defaultdict(list)

    def record(name, point, ref):
        results[name].append((point, ref))

    for _, vertices, faces in models(directory):
        for site, idx in PLANES.items():
            y = vertices[idx, 1] + 0.000123
            rings = loops_at(vertices, faces, y)
            body = split(rings)
            ref, skin = reference(body) if body is not None else (None, None)
            record("hull_vs_surface", ref, skin)
            ideal = (
                ellipse_mm(*np.ptp(body, axis=0).tolist()) if body is not None else None
            )
            record("ellipse_exact_spans", ideal, ref)
            for n in (8, 12, 16, 24):
                angles = [360 * i / n for i in range(n)]
                views = capture([body], angles) if body is not None else None
                band = perspective(views, RADIUS, PIXEL)
                record(f"midpoint_{n}", band.midpoint_mm if band else None, ref)
                result = recover(views, RADIUS, PIXEL)
                point = result.point_mm if result else None
                record(f"integral_{n}", point, ref)
                record(
                    f"budget_{n}",
                    point if result and result.within_budget else None,
                    ref,
                )
                if band and not band.low_mm <= ref <= band.high_mm:
                    raise ValueError("Reference escaped geometric interval")
                if n != 24:
                    continue
                record(site, point, ref)
                record("integral_vs_surface", point, skin)
                frames = project(rings, angles)
                unguarded = mask_rays(frames, FOCAL, require_gaps=False)
                record("ungated_core", visible_core(unguarded, RADIUS, PIXEL), ref)
                raw = mask_rays(frames, FOCAL)
                core = visible_core(raw, RADIUS, PIXEL)
                record("core", core, ref)
                record(site + "_core", core, ref)
                # A systematic one-pixel segmentation dilation. The nominal
                # estimator still believes the original binary sampling model.
                expanded = (
                    None
                    if frames is None
                    else [
                        (a, mask | np.roll(mask, -1) | np.roll(mask, 1))
                        for a, mask in frames
                    ]
                )
                record(
                    "core_dilated",
                    visible_core(mask_rays(expanded, FOCAL), RADIUS, PIXEL),
                    ref,
                )
                record("core_wrong_scale", visible_core(raw, RADIUS * 1.03, PIXEL), ref)
                perturbed = project(
                    rings,
                    [a + (-1) ** i * 0.1 for i, a in enumerate(angles)],
                    distance=RADIUS * 1.002,
                )
                if perturbed is not None:
                    perturbed = [
                        (a, m) for a, (_, m) in zip(angles, perturbed, strict=True)
                    ]
                record(
                    "core_stress",
                    visible_core(mask_rays(perturbed, FOCAL), RADIUS, STRESS),
                    ref,
                )
                observed = recover(raw, RADIUS, PIXEL)
                record("arms_included", observed.point_mm if observed else None, ref)
                stress = recover(views, RADIUS, STRESS)
                record(
                    "budget_stress",
                    stress.point_mm if stress and stress.within_budget else None,
                    ref,
                )
                wrong = recover(views, RADIUS * 1.03, PIXEL)
                record("wrong_scale", wrong.point_mm if wrong else None, ref)
                for delta in (-20, 20):
                    shifted = loops_at(vertices, faces, y + delta)
                    record(
                        f"core_site_{delta}",
                        visible_core(
                            mask_rays(project(shifted, angles), FOCAL), RADIUS, PIXEL
                        ),
                        ref,
                    )
                    moved = split(shifted)
                    other = capture([moved], angles) if moved is not None else None
                    reading = recover(other, RADIUS, PIXEL) if ref is not None else None
                    record(f"site_{delta}", reading.point_mm if reading else None, ref)
    return {name: score(rows) for name, rows in results.items()}


if __name__ == "__main__":
    print(json.dumps(study(sys.argv[1])))
