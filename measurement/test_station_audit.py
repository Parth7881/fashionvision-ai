"""Independent arithmetic checks for the rigid target protocol."""

import copy
import unittest
from unittest.mock import patch

import numpy as np

from measurement import station_audit as audit
from measurement.station_resolution import evaluate


class StationAuditTest(unittest.TestCase):
    def setUp(self):
        # Two pixels/cm. Floor row 400. Fixed observations, no renderer.
        self.tags = {
            10: [30, 340],
            11: [30, 220],
            12: [30, 100],
            20: [90, 60],
            21: [130, 60],
            22: [130, 360],
            23: [90, 360],
        }
        self.reading = audit.predict(self.tags)
        self.reference = {
            "before_mm": [200, 1700],
            "after_mm": [200, 1700],
            "uncertainty_mm": 2,
            "coplanar": True,
            "visible": True,
        }

    def test_floor_and_scale(self):
        self.assertEqual(self.reading, (200, 1700, 200, 1700))
        checked = audit.compare(self.reading, self.reference)
        self.assertEqual(checked["outcome"], "within")
        self.assertEqual(checked["worst_mm"], 0)

    def test_shift_both_ends_passes_length_only(self):
        for i in (20, 21, 22, 23):
            self.tags[i][1] -= 10
        result = audit.compare(audit.predict(self.tags), self.reference)
        self.assertEqual(result["span_error_mm"], 0)
        self.assertEqual(result["worst_mm"], 50)
        self.assertEqual(result["outcome"], "outside")

    def test_sides_must_not_cancel(self):
        result = audit.compare((225, 1725, 175, 1675), self.reference)
        self.assertEqual(result["outcome"], "outside")
        self.assertEqual(result["worst_mm"], 25)

    def test_error_bound_includes_two_endpoints(self):
        for error, expected in [
            (16, "within"),
            (17, "uncertain"),
            (24, "uncertain"),
            (25, "outside"),
        ]:
            reading = (200, 1700 + error, 200, 1700 + error)
            # A true 24 mm shift already fails the top endpoint (2 mm allowance).
            if error == 24:
                reading = (188, 1712, 188, 1712)
            self.assertEqual(
                audit.compare(reading, self.reference)["outcome"], expected
            )

    def test_independent_support_is_required(self):
        for change in (
            {"coplanar": False},
            {"visible": False},
            {"after_mm": [210, 1700]},
        ):
            result = audit.compare(self.reading, dict(self.reference, **change))
            self.assertEqual(result["outcome"], "unsupported")
            self.assertIsNone(result["worst_mm"])

    def test_invalid_references(self):
        for change in (
            {"visible": 1},
            {"uncertainty_mm": True},
            {"uncertainty_mm": 0},
            {"before_mm": [0, True]},
            {"after_mm": [200, 100]},
            {"comment": "x"},
        ):
            with self.assertRaises(ValueError):
                audit.compare(self.reading, dict(self.reference, **change))

    def test_missing_tag_and_bad_coordinates(self):
        for bad in (None, [True, 120], [3, float("nan")], [-1, 100]):
            tags = copy.deepcopy(self.tags)
            if bad is None:
                del tags[20]
            else:
                tags[20] = bad
            with self.assertRaises(audit.Retry):
                audit.predict(tags)

    def test_incomplete_or_extra_attempts_are_rejected(self):
        records = audit.fixture()
        for key in ("observations", "references"):
            broken = copy.deepcopy(records)
            broken[key].pop("long-1")
            with self.assertRaises(ValueError):
                audit.review(broken)
            broken[key]["extra"] = {}
            with self.assertRaises(ValueError):
                audit.review(broken)

    def test_refusal_stays_in_denominator(self):
        records = audit.fixture()
        records["observations"]["long-1"] = None
        report = audit.review(records)
        self.assertEqual((report["within"], report["planned"]), (5, 6))
        self.assertEqual(report["attempts"]["long-1"]["outcome"], "refused")
        self.assertFalse(report["sizing_enabled"])
        self.assertIsNone(report["usable_height_cm"])

    def test_two_views_cannot_fill_six_slots(self):
        batch = audit.fixture()
        obs = batch["observations"]
        batch["observations"] = {
            k: dict(reversed(list(obs[k[:-1] + "2"].items())))
            for k in reversed(audit.PLAN)
        }
        report = audit.review(batch)
        self.assertEqual((report["within"], report["planned"]), (0, 6))
        for row in report["attempts"].values():
            self.assertEqual(row["reason"], "duplicate_observation")

    def test_subpixel_resampling_cannot_fill_six_slots(self):
        # Only the central image per target is used. The camera never moved.
        images = dict(audit.fixture_frames())
        def resampled():
            for slot in audit.PLAN:
                image = images[slot[:-1] + "2"]
                zoom = 1 + (2 - int(slot[-1])) / 1200
                transform = audit.cv2.getRotationMatrix2D((360, 640), 0, zoom)
                yield slot, audit.cv2.warpAffine(
                    image, transform, (720, 1280), borderValue=224
                )

        obs, failures = audit.observe_frames(resampled())
        self.assertEqual(failures, {})
        result = audit.review(dict(observations=obs, references=audit.fixture_references()))
        self.assertEqual((result["within"], result["planned"]), (0, 6))
        for row in result["attempts"].values():
            self.assertEqual(row["reason"], "distance_unresolved")

    def test_unresolved_distance_boundary_and_failed_reading(self):
        batch = audit.fixture()
        obs = batch["observations"]
        obs["long-1"] = copy.deepcopy(obs["long-2"])
        obs["long-1"]["10"][1] += 1
        obs["long-1"]["12"][1] -= 1
        report = audit.review(batch)
        self.assertEqual(report["within"], 4)
        for code in ("20", "21"):
            obs["long-1"][code][1] -= 25
        rows = audit.review(batch)["attempts"]
        self.assertEqual(rows["long-1"]["outcome"], "outside")
        self.assertEqual(rows["long-2"]["reason"], "distance_unresolved")

    def test_distance_order_uses_tape_even_when_target_moves(self):
        for same_scale in (True, False):
            batch = audit.fixture()
            obs = batch["observations"]
            if same_scale:
                obs["short-2"] = copy.deepcopy(obs["short-1"])
                for point in obs["short-2"].values():
                    point[0] += 3
            else:
                obs["short-2"], obs["short-1"] = obs["short-1"], obs["short-2"]
            report = audit.review(batch)
            self.assertEqual(report["within"], 4)
            for key in ("short-1", "short-2"):
                self.assertEqual(report["attempts"][key]["reason"], "distance_order")

    def test_missing_middle_does_not_hide_inverted_pair(self):
        batch = audit.fixture()
        obs = batch["observations"]
        obs["long-2"] = None
        obs["long-1"], obs["long-3"] = obs["long-3"], obs["long-1"]
        rows = audit.review(batch)["attempts"]
        self.assertEqual(rows["long-2"]["reason"], "no_detection")
        self.assertEqual(rows["long-3"]["reason"], "distance_order")

    def test_real_detector_bridge_separates_observations_from_references(self):
        obs, failures = audit.observe_frames(audit.fixture_frames())
        self.assertEqual(failures, {})
        self.assertEqual(tuple(obs), audit.PLAN)
        self.assertEqual(set(obs["long-2"]), {"10", "11", "12", "20", "21", "22", "23"})
        batch = {"observations": obs, "references": dict.fromkeys(audit.PLAN)}
        self.assertEqual(audit.review(batch)["within"], 0)
        batch["references"] = audit.fixture()["references"]
        self.assertEqual(audit.review(batch)["within"], 6)

    def test_unusable_frames_stay_in_their_original_slots(self):
        frames = list(audit.fixture_frames())
        for i, frame in enumerate(
            (
                None,
                np.zeros((100, 100, 3), np.uint8),
                np.zeros((1280, 720), np.uint8),
                np.zeros((720, 1280), np.uint8),
            )
        ):
            frames[i] = (audit.PLAN[i], frame)
        obs, failures = audit.observe_frames(frames)
        self.assertEqual(list(obs.values())[:4], [None] * 4)
        self.assertEqual(
            list(failures.values()),
            ["missing_frame", "frame_format", "marker_missing", "frame_dimensions"],
        )
        self.assertIsNotNone(obs["long-3"])

    def test_detector_refusal_is_local(self):
        frames = list(audit.fixture_frames())
        with patch.object(audit, "detect", side_effect=audit.Retry("duplicate_marker")):
            obs, failures = audit.observe_frames(frames)
        self.assertEqual(obs, dict.fromkeys(audit.PLAN))
        self.assertEqual(failures, dict.fromkeys(audit.PLAN, "duplicate_marker"))

    def test_slot_identity_must_be_explicit(self):
        frames = list(audit.fixture_frames())
        for invalid in (
            frames[:-1],
            frames[::-1],
            frames + [frames[0]],
            [frames[1]] + frames[1:],
        ):
            with self.assertRaises(ValueError):
                audit.observe_frames(invalid)

    def test_bad_reference_cannot_hide_behind_refused_capture(self):
        batch = audit.fixture()
        batch["observations"]["short-1"] = None
        batch["references"]["short-1"]["visible"] = "yes"
        with self.assertRaises(ValueError):
            audit.review(batch)

    def test_distinct_targets_and_missing_evidence(self):
        batch = audit.fixture()
        for group in batch.values():
            group["short-1"] = group["long-1"]
        batch["references"]["long-2"] = None
        report = audit.review(batch)
        self.assertEqual(report["within"], 4)
        self.assertEqual(report["attempts"]["short-1"]["reason"], "wrong_target")
        self.assertEqual(report["attempts"]["long-2"]["reason"], "no_reference")

    def test_rendered_marker_displacements(self):
        self.assertEqual(audit.review(audit.fixture())["within"], 6)
        for defect in ({"shift": 50}, {"tape_shift": 50}):
            results = audit.review(audit.fixture(**defect))
            for attempt in results["attempts"].values():
                self.assertEqual(attempt["outcome"], "outside")
                self.assertLess(attempt["span_error_mm"], 3)
                self.assertGreater(attempt["worst_mm"], 45)

    def test_smaller_printed_tags_at_low_sampling_are_rejected(self):
        poor = evaluate((720, 540), 501, 0)
        self.assertEqual((poor["within"], poor["planned"]), (0, 6))
        self.assertIsNone(poor["worst_scored_mm"])
        self.assertEqual(set(poor["outcomes"].values()), {"marker_distorted_or_small"})
        self.assertEqual(evaluate((1440, 1080), 1003, 1)["within"], 6)

    def test_clipped_fixture_cannot_wrap_around_the_frame(self):
        with self.assertRaises(ValueError):
            next(audit.fixture_frames(shape=(100, 100)))

    def test_outside_results_survive_replay(self):
        batch = audit.fixture(shift=50)
        obs = batch["observations"]
        obs["long-1"] = obs["long-2"]
        rows = audit.review(batch)["attempts"]
        self.assertEqual(rows["long-1"]["outcome"], "outside")

    def test_geometry_requires_external_confirmation(self):
        batch = audit.fixture(depth_offset=10)
        for attempt in audit.review(batch)["attempts"].values():
            self.assertEqual(attempt["outcome"], "unsupported")
        # Wrong external evidence can fool the single-view check.
        for ref in batch["references"].values():
            ref["coplanar"] = True
        result = audit.review(batch)
        self.assertEqual(result["within"], 6)
        self.assertFalse(result["sizing_enabled"])
