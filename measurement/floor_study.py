"""Replay a deterministic matrix of synthetic G3 controls. No files or camera input."""

from collections import Counter
from dataclasses import dataclass
from functools import partial
from itertools import product
from time import perf_counter_ns

import cv2
import numpy as np

from .capture import Session, inspect_pose
from .floor_pixels import FloorReference
from .station import Retry, read_scale
from .test_capture import projected_sample

FLOORS = ("flat", "stripe", "checker", "grain")
BANDS = ("band0", "band1", "band2", "band3")
LIGHTS = ("steady", "dim", "bright", "shadow", "over_limit")
SHIFTS = ((0, 0), (1, 0), (0, -1), (-1, 1), (2, 0))
CASES = ("aligned", "dark_tip", "matching_tip")
TAGS = {10: (25, 320), 11: (25, 200), 12: (25, 80)}


@dataclass(frozen=True)
class Trial:
    floor: str
    light: str
    shift: tuple[int, int]
    case: str
    forward_cm: int = 5


def background(floor):
    y, x = np.indices((400, 240))
    if floor == "flat":
        tile = np.full(x.shape, 160)
    elif floor == "stripe":
        tile = 90 + 140 * (x % 2)
    elif floor == "checker":
        tile = 90 + 140 * ((x // 6 + y // 6) % 2)
    elif floor == "grain":
        tile = np.random.default_rng(130).integers(90, 231, x.shape)
    elif floor in BANDS:
        tile = np.array([160, 90, 230, 160])[(y - 381 + BANDS.index(floor)) % 4]
    else:
        raise ValueError(floor)
    tile[:320] = 160
    return np.repeat(tile.astype(np.uint8)[:, :, None], 3, axis=2)


def view(trial, empty, side):
    """Shift image, mask, landmarks and observed marker coordinates together."""
    gap = 0 if trial.case == "aligned" else trial.forward_cm
    points, mask = projected_sample(gap, side)
    image = empty.copy()
    shoe_end = round(232 + 148 * 204 / (204 - gap))
    if gap:
        mask[381:] = 0
        for i in (31, 32):
            points[i].y -= 3 / 400
    # Only the strip around the shoes is rendered. Marker readings are
    # synthetic coordinates supplied directly to read_scale, not detected.
    shoes = [(100, 134)] if side else [(92, 112), (128, 148)]
    for left, right in shoes:
        image[300:381, left:right] = 20
        image[381 : shoe_end + 1, left:right] = (
            160 if trial.case == "matching_tip" else 20
        )
        if trial.light == "shadow":
            image[shoe_end + 1 : shoe_end + 7, left:right] //= 2
    offset = {"steady": 0, "dim": -12, "bright": 12, "over_limit": 24, "shadow": 0}
    image = np.clip(image.astype(np.int16) + offset[trial.light], 0, 255).astype(
        np.uint8
    )
    dx, dy = trial.shift
    matrix = np.float32([[1, 0, dx], [0, 1, dy]])
    image = cv2.warpAffine(image, matrix, (240, 400), borderMode=cv2.BORDER_REPLICATE)
    mask = cv2.warpAffine(mask, matrix, (240, 400), flags=cv2.INTER_NEAREST)
    for point in points:
        point.x += dx / 240
        point.y += dy / 400
    tags = {i: (x + dx, y + dy) for i, (x, y) in TAGS.items()}
    return points, mask, image, tags


def run_pair(trial, reference_type=FloorReference):
    empty = background(trial.floor)
    reference = reference_type(empty, TAGS, 0)
    session = Session()
    times = []
    for side in (False, True):
        points, mask, image, tags = view(trial, empty, side)
        start = 4000 if side else 100
        check = partial(reference.check, image, tags, start)
        before = perf_counter_ns()
        try:
            obs = inspect_pose([points], mask, read_scale(tags), floor_check=check)
        except Retry as exc:
            obs, reason = None, str(exc)
        else:
            reason = ""
        times.append((perf_counter_ns() - before) / 1e6)
        # Hold each static observation through the real countdown. This
        # controls geometry, not frame-to-frame tracking or person identity.
        for ms in range(start, start + (1100 if side else 3700), 100):
            event = session.advance(ms, obs, reason)
        if obs is None:
            return None, reason, times
        expected = "capture_side" if side else "capture_front"
        if event != expected:
            raise AssertionError((trial, event))
    return session.height_cm, "completed", times


def score(trial, height):
    # The target is held out of the algorithm. A rejection is not a zero error.
    if height is not None and not np.isfinite(height):
        raise ValueError("Non-finite result")
    if trial.case != "aligned":
        return "wrong_position_passed" if height is not None else "blocked"
    if height is None:
        return "aligned_retry"
    return "aligned_passed" if abs(height - 170) <= 0.5 else "wrong_height"


def study(reference_type=FloorReference, floors=FLOORS, *, offset=None):
    # Stress-test other distances without the intentionally invalid lighting,
    # marker drift or flat-floor controls that could disguise a failure.
    trials = (
        product(floors, LIGHTS, SHIFTS, CASES)
        if offset is None
        else product(floors, LIGHTS[:3], SHIFTS[:4], CASES[1:], [offset])
    )
    for trial in (Trial(*values) for values in trials):
        height, reason, times = run_pair(trial, reference_type)
        yield trial, score(trial, height), height, reason, times


def report(rows):
    rows = list(rows)
    for key, values in (
        ("all", [None]),
        ("floor", sorted({row[0].floor for row in rows})),
        ("light", LIGHTS),
        ("shift", SHIFTS),
        ("case", CASES),
    ):
        for value in values:
            counts = Counter(
                label
                for trial, label, *_ in rows
                if value is None or getattr(trial, key) == value
            )
            print(key, value if value is not None else "", dict(sorted(counts.items())))
    times = [ms for *_, timing in rows for ms in timing]
    print("Reasons", dict(Counter(row[3] for row in rows)))
    print(
        "Static checks",
        len(times),
        "p50/p95 ms",
        np.percentile(times, [50, 95]).round(3),
    )


if __name__ == "__main__":
    for mode, ref in (
        ("Original empty-frame check", FloorReference),
        ("Patterned-floor experiment", partial(FloorReference, patterned=True)),
    ):
        for name, surfaces in (("primary", FLOORS), ("band phase challenge", BANDS)):
            print(mode, name)
            report(study(ref, surfaces))
        for distance in (3, 7):
            print(mode, "additional forward cm", distance)
            report(study(ref, FLOORS[1:] + BANDS, offset=distance))
