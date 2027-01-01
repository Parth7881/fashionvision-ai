"""Synthetic stereo study for G3: a 30 cm baseline against a 5 cm displacement.

Projection algebra only, derived from the pinhole relation d = f * B / Z with
the replay baseline f = 408 px, B = 30 cm and the 204 cm versus 199 cm depths.
No camera, no capture, no device claim and no runtime integration: this module
imports nothing from the measurement CLI and asserts nothing about real
hardware. It bounds what a hypothetical rectified pair could decide, which is
why the CLI still blocks numeric heights by default.
"""

import unittest

FOCAL_PX = 408.0
BASELINE_CM = 30.0
TAPE_DEPTH_CM = 204.0
PERSON_DEPTH_CM = 199.0
DISPARITY_BOUND_PX = 1.0


def disparity_px(depth, focal_px=FOCAL_PX, baseline_cm=BASELINE_CM):
    """Rectified stereo disparity in pixels: d = f * B / Z."""
    return focal_px * baseline_cm / depth


def depth_cm(disparity, focal_px=FOCAL_PX, baseline_cm=BASELINE_CM):
    """Inverse of disparity_px. A depth, never an occupancy claim."""
    return focal_px * baseline_cm / disparity


def depth_interval_cm(disparity, bound=DISPARITY_BOUND_PX, **geometry):
    """Depths consistent with one reading whose error is within bound pixels."""
    return (
        depth_cm(disparity + bound, **geometry),
        depth_cm(disparity - bound, **geometry),
    )


class StereoPlaneEvidence(unittest.TestCase):
    def test_five_centimetres_is_smaller_than_the_paired_error_bound(self):
        far = disparity_px(TAPE_DEPTH_CM)
        near = disparity_px(PERSON_DEPTH_CM)
        self.assertAlmostEqual(far, 60.0, places=6)
        self.assertAlmostEqual(near, 61.5075, places=4)
        self.assertAlmostEqual(near - far, 1.5075, places=4)
        # Two readings, each bounded by +/-1 px, can differ by 2 px of noise.
        self.assertLess(near - far, 2 * DISPARITY_BOUND_PX)

    def test_one_reading_is_consistent_with_both_depths(self):
        reading = 60.9
        for depth in (TAPE_DEPTH_CM, PERSON_DEPTH_CM):
            with self.subTest(depth=depth):
                error = abs(reading - disparity_px(depth))
                self.assertLessEqual(error, DISPARITY_BOUND_PX)
        low, high = depth_interval_cm(reading)
        self.assertLess(low, PERSON_DEPTH_CM)
        self.assertGreater(high, TAPE_DEPTH_CM)

    def test_the_two_depth_hypotheses_overlap(self):
        far_low, far_high = depth_interval_cm(disparity_px(TAPE_DEPTH_CM))
        near_low, near_high = depth_interval_cm(disparity_px(PERSON_DEPTH_CM))
        self.assertAlmostEqual(far_low, 200.66, delta=0.01)
        self.assertAlmostEqual(near_high, 202.29, delta=0.01)
        self.assertLess(near_low, far_high)
        self.assertGreater(near_high, far_low)

    def test_resolving_the_displacement_needs_more_focal_or_baseline(self):
        gap = disparity_px(PERSON_DEPTH_CM) - disparity_px(TAPE_DEPTH_CM)
        factor = 2 * DISPARITY_BOUND_PX / gap
        self.assertGreater(factor, 1.0)
        focal = FOCAL_PX * factor
        baseline = BASELINE_CM * factor
        self.assertAlmostEqual(focal, 541.3, delta=0.5)
        self.assertAlmostEqual(baseline, 39.8, delta=0.05)
        widened = disparity_px(PERSON_DEPTH_CM, focal_px=focal) - disparity_px(
            TAPE_DEPTH_CM, focal_px=focal
        )
        self.assertAlmostEqual(widened, 2 * DISPARITY_BOUND_PX, places=9)

    def test_unsynchronised_exposures_forge_the_same_signal(self):
        signal = disparity_px(PERSON_DEPTH_CM) - disparity_px(TAPE_DEPTH_CM)
        per_cm = disparity_px(TAPE_DEPTH_CM) - disparity_px(TAPE_DEPTH_CM + 1.0)
        self.assertAlmostEqual(per_cm, 0.2927, places=4)
        # Under 4 cm of sway between exposures already spends a whole pixel.
        self.assertLess(DISPARITY_BOUND_PX / per_cm, 5.0)
        sway = disparity_px(TAPE_DEPTH_CM - 5.0) - disparity_px(TAPE_DEPTH_CM)
        self.assertAlmostEqual(sway, signal, places=9)

    def test_a_common_mode_bias_does_not_average_away(self):
        reading = disparity_px(TAPE_DEPTH_CM) + DISPARITY_BOUND_PX
        biased = depth_cm(reading)
        self.assertAlmostEqual(biased, 200.66, delta=0.01)
        error = TAPE_DEPTH_CM - biased
        self.assertGreater(error, 0.6 * (TAPE_DEPTH_CM - PERSON_DEPTH_CM))
        frames = [reading] * 50
        self.assertAlmostEqual(depth_cm(sum(frames) / len(frames)), biased, places=9)


if __name__ == "__main__":
    unittest.main()
