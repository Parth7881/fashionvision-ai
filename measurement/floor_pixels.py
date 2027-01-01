"""Optional fixed-camera contradiction checks. Pixel evidence never verifies depth."""

import math

import cv2
import numpy as np

from .depth import project
from .station import TAPE, Retry, read_scale

# Provisional engineering settings for synthetic scenes, not phone tolerances.
MAX_AGE_MS = 30_000
MAX_TAG_SHIFT_PX = 1.5
WEAK, STRONG = 18, 40
MIN_PATTERN_CONTRAST = 48


def _runs(row, width):
    """All sufficiently wide continuous runs, as half-open column intervals."""
    edges = np.flatnonzero(np.diff(row.astype(np.int8), prepend=0, append=0))
    return [(a, b) for a, b in edges.reshape(-1, 2) if b - a >= width]


def _bgr(image):
    return (
        isinstance(image, np.ndarray)
        and image.dtype == np.uint8
        and image.ndim == 3
        and image.shape[2] == 3
        and min(image.shape[:2]) > 0
    )


def _extension_reason(background, current, runs):
    """Label a veto only. A darker image is not proof of a shadow or a shoe."""
    textured = True
    for a, b in runs:
        bg = background[:, a:b].astype(np.float32)
        now = current[:, a:b].astype(np.float32)
        # Require the same spatial pattern under one approximate brightness
        # gain. Use the entire patch, not independent fits to single pixels.
        power = float(np.sum(bg * bg))
        if power == 0:
            return "floor_extension"
        gain = float(np.sum(now * bg)) / power
        if not 0.25 <= gain <= 0.95:
            return "floor_extension"
        if np.sqrt(np.mean((now - gain * bg) ** 2)) > 8:
            return "floor_extension"
        if np.std(bg.mean(axis=2)) < 20:
            textured = False
    return "floor_shadow_possible" if textured else "floor_uncertain"


def check_strip(empty, current, x, bottom_y, bw, px_cm):
    """Look for changes crossing the inferred foot boundary within the body box."""
    if not _bgr(empty) or not _bgr(current) or current.shape != empty.shape:
        raise Retry("floor_reference")
    if not math.isfinite(px_cm) or px_cm < 2:
        raise Retry("floor_uncertain")
    h, w = current.shape[:2]
    width = math.ceil(1.5 * px_cm)
    above = math.ceil(px_cm)
    below = math.ceil(3 * px_cm)
    if x < 0 or bw < width or x + bw > w or bottom_y < above or bottom_y + below >= h:
        raise Retry("floor_uncertain")
    # The last row at index above is the inferred bottom. Require evidence
    # above it, otherwise poor contrast could appear to be a clean boundary.
    rows = slice(bottom_y - above, bottom_y + below + 1)
    cols = slice(x, x + bw)
    delta = cv2.absdiff(empty[rows, cols], current[rows, cols]).max(axis=2)
    active = [(0, bw)]
    ambiguous = False
    for i, row in enumerate(delta):
        # Keep every branch, including a narrower second shoe. A detached
        # change after a clear gap is not evidence of a continuous extension.
        # A shifted or covered pattern can still match every other pixel.
        # Bridge single internal gaps without growing an isolated speck.
        strong = row >= STRONG
        strong[1:-1] |= strong[:-2] & strong[2:]
        matches = [
            (a, b)
            for a, b in _runs(strong, width)
            if any(a < end and b > start for start, end in active)
        ]
        if i > above and matches:
            ambiguous = True
        if i > above and any(
            a < end and b > start
            for a, b in _runs(row >= WEAK, width)
            for start, end in active
        ):
            ambiguous = True
        if not matches:
            if i <= above or ambiguous:
                raise Retry("floor_uncertain")
            return
        if i > above and sum(b - a for a, b in matches) > 0.75 * bw:
            raise Retry("floor_uncertain")
        if i - above > px_cm:
            patch = slice(bottom_y + 1, bottom_y + 1 + i - above)
            raise Retry(
                _extension_reason(empty[patch, cols], current[patch, cols], matches)
            )
        active = matches
    raise Retry("floor_uncertain")


def _pattern_views(empty, current, shifts, x, bottom, bw, px_cm):
    """Align only the comparison windows. Never transform the pose or scale."""
    if not math.isfinite(px_cm) or px_cm < 2:
        raise Retry("floor_uncertain")
    # Three collinear tags cannot estimate a general plane transform.
    # Only try a common integer translation within the existing drift bound.
    shift = np.rint(shifts.mean(axis=0))
    if np.max(np.abs(shifts - shift)) > 0.25:
        raise Retry("floor_reference")
    dx, dy = map(int, shift)
    h, w = empty.shape[:2]
    left, top = max(0, dx), max(0, dy)
    right, end = min(w, w + dx), min(h, h + dy)
    # Crop to common support. Do not wrap pixels or interpolate a floor.
    bg = empty[top - dy : end - dy, left - dx : right - dx]
    now = current[top:end, left:right]
    x -= left
    bottom -= top
    width = math.ceil(1.5 * px_cm)
    flank = math.ceil(4 * px_cm)
    if (
        x < flank
        or x + bw + flank > bg.shape[1]
        or bw < width
        or bottom < math.ceil(px_cm)
        or bottom + math.ceil(3 * px_cm) >= bg.shape[0]
    ):
        raise Retry("floor_reference")

    # Check background on BOTH sides of the body, on the floor itself.
    # These patches are independent of whether the shoe covers the pattern.
    rows = slice(bottom + 1, bottom + 1 + math.ceil(3 * px_cm))
    for start in (x - flank, x + bw):
        patch = bg[rows, start : start + flank]
        if np.ptp(cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)) < MIN_PATTERN_CONTRAST:
            raise Retry("floor_texture")
        delta = cv2.absdiff(patch, now[rows, start : start + flank])
        if np.mean(delta.max(axis=2) >= WEAK) > 0.05:
            raise Retry("floor_reference")

    # Even with textured flanks, a flat area under a toe can hide an
    # extension. Require contrast in each possible minimum-width footprint.
    band = bg[bottom + 1 : bottom + 1 + math.ceil(2 * px_cm), x : x + bw]
    gray = cv2.cvtColor(band, cv2.COLOR_BGR2GRAY)
    windows = np.lib.stride_tricks.sliding_window_view(gray, width, axis=1)
    if np.any(np.ptp(windows, axis=(0, 2)) < MIN_PATTERN_CONTRAST):
        raise Retry("floor_texture")
    # A short extension covers only the first centimetre. If its intensity
    # range is narrower than twice the weak threshold, a constant midtone
    # can be invisible throughout. This tests observability, not toe colour.
    near = windows[: math.ceil(px_cm)]
    if np.any(np.ptp(near, axis=(0, 2)) < 2 * WEAK):
        raise Retry("floor_texture")
    return bg, now, x, bottom


def _check_pattern_residual(empty, current, x, bottom, bw, px_cm):
    # A matching first row can terminate the continuity check even if a
    # shoe covers the next stripe. Reject unexplained changes, not height.
    patch = np.s_[bottom + 1 : bottom + 1 + math.ceil(2 * px_cm), x : x + bw]
    changed = cv2.absdiff(empty[patch], current[patch]).max(axis=2) >= WEAK
    windows = np.lib.stride_tricks.sliding_window_view(
        changed, math.ceil(1.5 * px_cm), axis=1
    )
    if np.any(windows.mean(axis=(0, 2)) >= 0.25):
        raise Retry("floor_uncertain")


class FloorReference:
    """Session-local empty scene. No image writes or persisted identification."""

    def __init__(self, image, tags, ms, *, patterned=False):
        if not _bgr(image) or not math.isfinite(ms) or ms < 0:
            raise Retry("floor_reference")
        read_scale(tags)
        self._tags = np.array([tags[k] for k in TAPE], dtype=float)
        self._image = image.copy()
        self._ms = ms
        self.patterned = patterned
        self.checks = 0
        # Optional half-open sensor interval from a successful station check.
        self._window = None
        self._failed = False

    def _views(self, image, tags, ms, x, bottom_y, bw, px_cm):
        if (
            not _bgr(image)
            or image.shape != self._image.shape
            or not 0 < ms - self._ms <= MAX_AGE_MS
            or not TAPE.keys() <= tags.keys()
        ):
            raise Retry("floor_reference")
        points = np.asarray([tags[k] for k in TAPE], dtype=float)
        if (
            points.shape != self._tags.shape
            or not np.isfinite(points).all()
            or np.max(np.linalg.norm(points - self._tags, axis=1)) > MAX_TAG_SHIFT_PX
        ):
            raise Retry("floor_reference")
        empty = self._image
        if self.patterned:
            empty, image, x, bottom_y = _pattern_views(
                empty, image, points - self._tags, x, bottom_y, bw, px_cm
            )
        # Sample the outer margins as a coarse illumination control. Local
        # shadows can still look like extensions, so this is a veto only.
        margin = max(1, image.shape[1] // 16)
        for band in (slice(None, margin), slice(-margin, None)):
            diff = cv2.absdiff(empty[::8, band], image[::8, band])
            if np.mean(diff.max(axis=2) >= WEAK) > 0.25:
                raise Retry("floor_reference")
        return empty, image, x, bottom_y

    def check_station(self, image, tags, ms, left, right, *, survey=None):
        """Compare a second empty frame before the shopper enters the scene.

        [left, right) names a test region in the current frame. It must be
        independent of any later body detection. This cannot validate depth.

        A pass binds [left, right) as the only columns a later body box may
        occupy. A failed attempt blocks body checks until a fresh station
        check succeeds. The original reference expiry still applies.
        """
        self._window = None
        self._failed = True
        self._station(image, tags, ms, left, right, survey)
        self._window = (left, right)
        self._failed = False

    def _station(self, image, tags, ms, left, right, survey):
        if not self.patterned or not _bgr(image):
            raise Retry("floor_reference")
        if not 0 <= left < right <= image.shape[1]:
            raise Retry("station_window")
        scale = read_scale(tags)
        if not image.shape[0] * 0.55 < scale.floor_y < image.shape[0]:
            raise Retry("floor")
        if left <= scale.tape_x < right:
            raise Retry("station_window")
        if survey is not None:
            scale = project(scale, survey)
        width = right - left
        empty, now, x, bottom = self._views(
            image, tags, ms, left, round(scale.floor_y), width, scale.px_cm
        )
        # There are no shoes yet. Only test the exposed floor, never infer
        # a body boundary or count this as a shopper check.
        _check_pattern_residual(empty, now, x, bottom, width, scale.px_cm)

    def check(self, image, tags, ms, x, bottom_y, bw, px_cm):
        if self._failed:
            raise Retry("floor_window")
        if self._window is not None:
            # Compare in original sensor columns, before _views crops or
            # shifts anything. The window is fixed; the body box is not.
            left, right = self._window
            if x < left or x + bw > right:
                raise Retry("floor_window")
        empty, image, x, bottom_y = self._views(image, tags, ms, x, bottom_y, bw, px_cm)
        self.checks += 1
        check_strip(empty, image, x, bottom_y, bw, px_cm)
        if self.patterned:
            _check_pattern_residual(empty, image, x, bottom_y, bw, px_cm)
