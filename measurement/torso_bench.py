"""Compare fixed registered synthetic pairs. Never use participant inputs or fit labels."""

import json
import math
from collections import Counter

from . import torso
from .__main__ import pose_engine
from .angular_girth import Bounds, perimeter
from .capture import inspect_pose
from .depth import Survey
from .girth_study import _references
from .station import Retry, detect, read_scale
from .torso_fixture import phantom


def synthetic_profiles(engine, side, *, delta, chest_y, waist_y):
    image = phantom(side, delta=delta, chest_y=chest_y, waist_y=waist_y)
    people, mask = engine.observe(image)
    obs = inspect_pose(
        people,
        mask,
        read_scale(detect(image)),
        survey=Survey(90, 200, 200),
        diagnostic_torso=True,
        source_image=image,
    )
    if obs.view != ("side" if side else "front"):
        raise Retry("orientation")
    return tuple(
        torso.extract(image, people[0], mask, obs, waist=waist)
        for waist in (False, True)
    )


def compare_shapes(w, d, estimate):
    """Several rigid contours of the same spans. Ground truth is evaluation only."""
    references = _references(w, d)
    references.update(diamond=2 * math.hypot(w, d), rectangle=2 * (w + d))
    results = {}
    for name, truth in references.items():
        # Simulate widths observed at additional known angles, never pass
        # them to the two-image extractor as if measured by the phone.
        def projection(deg, shape=name):
            u, v = abs(math.cos(math.radians(deg))), abs(math.sin(math.radians(deg)))
            if shape == "diamond":
                return max(w * u, d * v)
            if shape == "rectangle":
                return w * u + d * v
            if shape == "ellipse":
                return math.hypot(w * u, d * v)
            radius = d / 2 if shape == "stadium" else d / 4
            return (w - 2 * radius) * u + (d - 2 * radius) * v + 2 * radius

        result = {"proxy_error": round(abs(estimate - truth), 3)}
        for count, bounds, key in (
            (12, Bounds(0, 0, 0), "ideal12"),
            (12, Bounds(1, 0.005, 0.5), "perturbed12"),
            (24, Bounds(1, 0.005, 0.5), "perturbed24"),
        ):
            angles = [i * 180 / count for i in range(count)]
            samples = [(a, projection(a)) for a in angles]
            interval = perimeter(samples, bounds)
            if interval is None or not interval.low_mm <= truth <= interval.high_mm:
                raise ValueError("invalid synthetic envelope")
            result[key] = interval.within_target
        results[name] = result
    return results


def run(engine):
    # Original straight-waist control, second Android pair, then all
    # exploratory variants, including the orientation refusals.
    cases = [
        (4, 280, None),
        (0, 284, 356),
        (6, 276, 348),
        (-4, 280, 352),
        (4, 280, 352),
        (2, 276, 352),
        (8, 284, 352),
    ]
    rows, refused, score = [], Counter(), Counter()
    for pair, (delta, cy, wy) in enumerate(cases):
        try:
            front, side = [
                synthetic_profiles(engine, s, delta=delta, chest_y=cy, waist_y=wy)
                for s in (False, True)
            ]
        except Retry as exc:
            refused[str(exc)] += 1
            rows.append({"pair": pair, "refused": str(exc)})
            continue
        for i, site in enumerate(("upper", "waist")):
            try:
                out = torso.compare(
                    front[i], side[i], waist=bool(i), require_alignment=True
                )
            except Retry as exc:
                refused[site + "_" + str(exc)] += 1
                rows.append({"pair": pair, "site": site, "refused": str(exc)})
                continue
            row = 760 - out["level_above_line_mm"] * 0.4
            w, d = out["apparent_width_mm"], out["apparent_depth_mm"]
            expected = (
                (cy, 360 + 5 * delta, 240 + 5 * delta)
                if not i
                else (wy, 290 + 5 * delta, 170 + 5 * delta)
            )
            if (
                row != expected[0]
                or abs(w - expected[1]) > 1
                or abs(d - expected[2]) > 1
            ):
                raise ValueError("unexpected synthetic span or level")
            rows.append(
                {
                    "pair": pair,
                    "site": site,
                    "row_px": row,
                    "width_px": w * 0.4,
                    "depth_px": d * 0.4,
                }
            )
            if pair > 1:
                continue
            for result in compare_shapes(w, d, out["ellipse_proxy_mm"]).values():
                score["contours"] += 1
                score["ellipse_within_10"] += result["proxy_error"] <= 10
                for key in ("ideal12", "perturbed12", "perturbed24"):
                    score[key] += result[key]
    return {
        "pairs": len(cases),
        "rows": rows,
        "refusals": dict(refused),
        "virtual_only": dict(score),
        "usable_chest_mm": None,
        "usable_waist_mm": None,
        "sizing_allowed": False,
    }


if __name__ == "__main__":
    with pose_engine(True) as model:
        print(json.dumps(run(model), allow_nan=False))
