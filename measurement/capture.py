"""Replay the one-Start front and automatic side capture protocol."""

import math
from dataclasses import dataclass, replace

import cv2
import numpy as np

from . import torso
from .depth import MAX_RESIDUAL_CM, Survey, apparent_height_at_line_cm, project
from .station import Retry, Scale

DEPTH_FAILURES = frozenset(
    {
        "floor",
        "floor_tight",
        "foot_contact",
        "floor_reference",
        "floor_texture",
        "floor_extension",
        "floor_uncertain",
        "floor_shadow_possible",
        "floor_window",
        "depth_geometry",
        "depth_resolution",
        "tape_geometry",
        "tape_missing",
        "marker_distorted_or_small",
        "duplicate_marker",
        "show_synthetic_board",
        "board_geometry",
        "board_registration",
        "torso_geometry",
    }
)


@dataclass(frozen=True)
class Observation:
    view: str
    height_cm: float
    center_cm: float
    scale: Scale
    survey: Survey | None = None
    profile: torso.Profile | None = None


def _profile_heading(pts, width, height):
    """Additional side evidence for the torso experiment only.

    Require the face and both feet to agree when the nose-to-shoulder
    offset alone is inconclusive. All offsets are fractions of body height.
    """
    for i in (7, 8, 29, 30, 31, 32):
        p = pts[i]
        if not (
            0 < p.x < 1
            and 0 < p.y < 1
            and (p.visibility or 0) > 0.5
            and (p.presence or 0) > 0.5
        ):
            return False
    ratio = width / height
    if abs(pts[7].x - pts[8].x) * ratio >= 0.025:
        return False
    heading = (pts[0].x - (pts[7].x + pts[8].x) / 2) * ratio
    sign = 1 if heading > 0 else -1
    offset = (pts[0].x - (pts[11].x + pts[12].x) / 2) * ratio
    return (
        abs(heading) > 0.025
        and offset * sign > 0.025
        and all((pts[i + 2].x - pts[i].x) * ratio * sign > 0.045 for i in (29, 30))
    )


def inspect_pose(
    people,
    mask,
    scale,
    *,
    survey: Survey | None = None,
    floor_check=None,
    diagnostic_torso=False,
    source_image=None,
):
    """Experimental framing heuristics. Height is floor to visible crown."""
    if len(people) != 1:
        raise Retry("one_person")
    pts = people[0]
    if len(pts) != 33 or mask is None or mask.ndim != 2 or not np.isfinite(mask).all():
        raise Retry("silhouette")
    h, w = mask.shape
    if survey is not None:
        scale = project(scale, survey)
        if scale.floor_y >= h:
            raise Retry("depth_geometry")
    nose = pts[0]
    for i in (0, 11, 12, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32):
        p = pts[i]
        if not (0 < p.x < 1 and 0 < p.y < 1 and (p.presence or 0) > 0.5):
            raise Retry("landmark")

    def visible(i):
        return (pts[i].visibility or 0) > 0.5

    if not visible(0) or not any(
        all(visible(i) for i in chain) for chain in [(11, 23, 25, 27), (12, 24, 26, 28)]
    ):
        raise Retry("landmark")
    # Ignore detached mask noise. Restrict the measurement to the person at the nose.
    _, labels, stats, _ = cv2.connectedComponentsWithStats(
        (mask > 0.5).astype(np.uint8)
    )
    person = labels[int(nose.y * h), int(nose.x * w)]
    if person == 0:
        raise Retry("silhouette")
    box = stats[person]
    if diagnostic_torso and source_image is not None:
        if source_image.shape[:2] != mask.shape:
            raise Retry("torso_geometry")
        box = torso.connected_box(source_image, labels, stats, person, pts)
    x, y, bw, bh, _ = map(int, box)
    if (
        bh < 0.42 * h
        or x < 0.01 * w
        or x + bw > 0.99 * w
        or y < 0.01 * h
        or y + bh > 0.99 * h
        or x <= scale.tape_x <= x + bw
    ):
        raise Retry("framing")
    bottom_y = y + bh - 1
    height_cm = apparent_height_at_line_cm(y, bottom_y, scale)
    shoulder_y = (pts[11].y + pts[12].y) * h / 2
    hip_y = (pts[23].y + pts[24].y) * h / 2
    shoulder_x = (pts[11].x + pts[12].x) * w / 2
    hip_x = (pts[23].x + pts[24].x) * w / 2
    if not (
        0 < nose.y * h - y < 0.18 * bh
        and nose.y * h < shoulder_y < hip_y
        and abs(shoulder_y - hip_y) > 0.15 * bh
        and abs(shoulder_x - hip_x) < 0.08 * bh
        and abs(pts[11].y - pts[12].y) * h < 0.06 * bh
        and any(
            visible(i) and abs(pts[i].y * h - scale.floor_y) < 0.09 * bh
            for i in (27, 28)
        )
    ):
        raise Retry("stand_upright")

    # A wide stance or bent leg can materially shorten the head-to-floor span.
    for hip, knee, ankle in [(23, 25, 27), (24, 26, 28)]:
        if not all(visible(i) for i in (hip, knee, ankle)):
            continue
        if not (
            (pts[knee].y - pts[hip].y) * h > 0.1 * bh
            and (pts[ankle].y - pts[knee].y) * h > 0.1 * bh
            and abs(pts[ankle].y * h - scale.floor_y) < 0.09 * bh
            and abs(pts[ankle].x * w - hip_x) < 0.17 * bh
        ):
            raise Retry("stand_upright")

    shoulders = abs(pts[11].x - pts[12].x) * w / bh
    hips = abs(pts[23].x - pts[24].x) * w / bh
    nose_offset = abs(nose.x * w - shoulder_x) / bh
    if shoulders > 0.14 and hips > 0.075 and nose_offset < 0.06:
        # An unmirrored frontal view has anatomical left on image right.
        if pts[11].x <= pts[12].x or pts[23].x <= pts[24].x:
            raise Retry("orientation")
        if not all(visible(i) for i in (11, 12, 23, 24, 25, 26, 27, 28)):
            raise Retry("landmark")
        view = "front"
    elif (
        diagnostic_torso
        and shoulders < 0.085
        and hips < 0.045
        and _profile_heading(pts, w, bh)
    ) or (
        not diagnostic_torso
        and shoulders < 0.085
        and hips < 0.065
        and nose_offset > 0.035
    ):
        view = "side"
    else:
        raise Retry("orientation")
    # Require one visible heel and forefoot on the same side. Check the
    # other foot too if visible. These points share a model with the mask,
    # so agreement still cannot prove ground contact or depth.
    feet = ((27, 29, 31), (28, 30, 32))
    if not any(
        visible(ankle)
        and visible(heel)
        and visible(toe)
        and pts[ankle].y < min(pts[heel].y, pts[toe].y)
        for ankle, heel, toe in feet
    ):
        raise Retry("foot_contact")
    limit_y = bottom_y + scale.px_cm * MAX_RESIDUAL_CM
    if any(visible(i) and pts[i].y * h > limit_y for i in (29, 30, 31, 32)):
        raise Retry("foot_contact")
    if floor_check is not None:
        floor_check(x, bottom_y, bw, scale.px_cm)
    # Frame-relative centre, to detect lateral motion during a hold.
    return Observation(view, height_cm, hip_x / scale.px_cm, scale, survey)


def consistent(a, b):
    k = a.scale.px_cm
    return (
        a.survey == b.survey
        and torso.compatible(a.profile, b.profile, a.view == b.view)
        and abs(b.scale.px_cm / k - 1) < 0.02
        and abs(b.scale.floor_y - a.scale.floor_y) < k * 2
        and abs(b.scale.tape_x - a.scale.tape_x) < k * 2
        and abs(b.height_cm - a.height_cm) < 3
        and abs(b.center_cm - a.center_cm) < 4
    )


class Session:
    """Create once at Start. Call advance for each sampled frame, including failures."""

    def __init__(self):
        self.front = None
        self.height_cm = None
        self.torso_result = None
        self._profiles = []
        self._last = None
        self._anchor = None
        self._since = 0
        self._front_time = 0
        self._last_seen = 0

    def advance(self, ms, observation, reason="missing"):
        if (
            not math.isfinite(ms)
            or ms < 0
            or (self._last is not None and ms <= self._last)
        ):
            raise ValueError("Expected increasing capture timestamps")
        if self.height_cm is not None:
            return "complete"
        gap = self._last is not None and ms - self._last > 350
        self._last = ms
        if gap:
            self._anchor = None
        if self.front and ms - self._front_time > 15000:
            self.front = self._anchor = None
            return "red_pair_timeout"
        if self.front and (
            ms - self._last_seen > 1000
            or (observation is None and reason == "one_person")
        ):
            self.front = self._anchor = None
            return "red_pair_lost"
        if self.front and observation is None and reason in DEPTH_FAILURES:
            # The line or reference is no longer trustworthy. Reacquire both views.
            self.front = self._anchor = None
            return "red_pair_depth"
        if observation is not None or reason == "orientation":
            self._last_seen = ms
        if observation is None:
            self._anchor = None
            return "red_" + reason
        if self.front is None and observation.view != "front":
            self._anchor = None
            return "red_face_front"
        if self.front is not None:
            if not consistent(self.front, observation):
                self.front = self._anchor = None
                return "red_pair_changed"
            if observation.view != "side":
                self._anchor = None
                return "turn_side"
        if self._anchor is None or not consistent(self._anchor, observation):
            self._anchor = observation
            self._since = ms
            self._profiles.clear()
        if observation.profile is not None:
            self._profiles.append(observation.profile)
        held = ms - self._since
        if held < 600:
            return "red_hold"
        if self.front is None:
            if held < 3600:
                return f"green_{3 - int((held - 600) // 1000)}"
            if self._profiles:
                try:
                    observation = replace(
                        observation, profile=torso.combine(self._profiles)
                    )
                except Retry as error:
                    self._anchor = None
                    return "red_" + str(error)
            self.front = observation
            self._front_time = ms
            self._anchor = None
            return "capture_front"
        if held < 1000:
            return "green_hold_side"
        if self._profiles:
            try:
                self.torso_result = torso.compare(
                    self.front.profile, torso.combine(self._profiles)
                )
            except Retry as error:
                self.front = self._anchor = None
                return "red_" + str(error)
        self.height_cm = round((self.front.height_cm + observation.height_cm) / 2, 1)
        return "capture_side"
