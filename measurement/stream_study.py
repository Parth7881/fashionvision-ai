"""Offline comparison when the camera's correction mode is not reported.

A held-out fold never supplies its own correction or a fallback choice.
Only built-in public numeric fixtures can be evaluated from the command line.
"""

import json
from time import perf_counter

import cv2
import numpy as np

from . import grid_study as grid


def _evaluate(view, lens):
    if lens is not None:
        view = grid.apply_lens(view, lens)
    result = grid.score(grid.rectify(view))
    return result["boundary_ok"] and result["interior_ok"], result


def _select(training):
    # Rectification is always applied. Only add a lens model if it generalizes
    # across all four development views, with each left out in turn.
    if all(_evaluate(view, None)[0] for view in training):
        return None
    for index, view in enumerate(training):
        lens = grid.fit(np.delete(training, index, axis=0))
        if not _evaluate(view, lens)[0]:
            raise ValueError("inconsistent correction")
    return grid.fit(training)


def study(views, *, baseline=False):
    if (
        views.shape != (5, 64, 2)
        or not np.isfinite(views).all()
        or len(np.unique(views, axis=0)) != 5
        or np.any(views < 0)
        or np.any(views >= (640, 480))
    ):
        raise ValueError("five distinct complete views required")
    rows = []
    for test in range(5):
        row = {
            "test": test + 1,
            "choice": None,
            "outcome": "refused",
        }
        rows.append(row)
        try:
            if baseline:
                # Reproduce the first policy's single-view decision.
                validation = (test - 1) % 5
                lens = None
                if not _evaluate(views[validation], None)[0]:
                    lens = grid.fit(np.delete(views, [test, validation], axis=0))
                    if not _evaluate(views[validation], lens)[0]:
                        continue
            else:
                lens = _select(np.delete(views, test, axis=0))
            row["choice"] = "as_delivered" if lens is None else "estimated_lens"
            passed, stats = _evaluate(views[test], lens)
            row.update(stats)
            row["outcome"] = "within" if passed else "outside"
        except (cv2.error, ValueError):
            # Neither invalid fit nor missing test evidence triggers another try.
            continue
    return rows


if __name__ == "__main__":
    pixels = grid.load_views()
    baseline = study(pixels, baseline=True)
    start = perf_counter()
    rows = study(pixels)
    print(
        json.dumps(
            {
                "sizing_enabled": False,
                "band_pct": grid.BAND_PCT,
                "elapsed_ms": (perf_counter() - start) * 1000,
                "rows": rows,
                "single_view_baseline": baseline,
            },
            allow_nan=False,
            indent=2,
        )
    )
