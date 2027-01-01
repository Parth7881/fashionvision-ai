"""Two separate paper contours, dimensions known only to the tests."""

import unittest

import cv2
import numpy as np

from measurement.paper_trial import predict, review
from measurement.station import Retry


def fixture():
    scene = np.full((800, 960), 42, np.uint8)
    scene[100:694, 60:480] = 238
    scene[210:570, 560:810] = 212
    return scene


class PaperTrialTest(unittest.TestCase):
    def test_guard_input_shadow_and_notch(self):
        scene = fixture()
        scene[250:290, 560:575] = 42
        for bad in (
            scene,
            fixture() // 4,
            None,
            fixture()[:100],
            fixture().astype(float),
        ):
            with self.assertRaises(Retry):
                predict(bad)

    def test_variable_lighting_size_and_tilt(self):
        # Two fixed batches. Allow framing refusals but never hide an accepted miss.
        src = np.float32([[0, 0], [960, 0], [960, 800], [0, 800]])
        for seed in (384, 1384):
            rng = np.random.default_rng(seed)
            scored = 0
            for _ in range(60):
                img = fixture()
                a, b = rng.integers(80, 140), rng.integers(145, 220)
                img[:, 500:] = 42
                img[150 : 150 + b * 2, 560 : 560 + a * 2] = rng.integers(185, 251)
                light = np.linspace(-1, 1, 960) * rng.uniform(-25, 25)
                img = np.clip(img.astype(float) + light, 0, 255).astype("uint8")
                dst = src + np.float32(rng.uniform(-36, 36, (4, 2)))
                raw = cv2.warpPerspective(
                    img,
                    cv2.getPerspectiveTransform(src, dst),
                    (960, 800),
                    borderValue=42,
                )
                raw = cv2.imdecode(
                    cv2.imencode(".jpg", raw, [cv2.IMWRITE_JPEG_QUALITY, 80])[1], 0
                )
                try:
                    estimate = predict(raw)
                except Retry as exc:
                    self.assertEqual(str(exc), "check_a4_and_tilt")
                    continue
                np.testing.assert_allclose(estimate, [a, b], atol=2, rtol=0)
                scored += 1
            self.assertGreaterEqual(scored, 55)

    def test_refuse_missing_ambiguous_clipped_and_merged(self):
        for kind in ("none", "one", "three", "crop", "merge", "square"):
            scene = fixture()
            if kind == "none":
                scene.fill(42)
            if kind == "one":
                scene[:, 500:] = 42
            if kind == "three":
                scene[580:750, 600:850] = 220
            if kind == "crop":
                scene = scene[:, :800]
            if kind == "merge":
                scene[300:330, 450:580] = 220
            if kind == "square":
                scene[520:700, :500] = 42
            with self.subTest(kind=kind), self.assertRaises(Retry):
                predict(scene)

    def test_rotation_perspective_and_jpeg(self):
        h = np.array([[0.99, 0.04, 5], [-0.03, 0.99, 35], [0.00005, -0.00003, 1]])
        scene = cv2.warpPerspective(fixture(), h, (960, 800), borderValue=42)
        scene = cv2.imdecode(cv2.imencode(".jpg", scene)[1], 0)
        for k in range(4):
            result = predict(np.rot90(scene, k))
            np.testing.assert_allclose(result, [125, 180], atol=1.0)

    def test_wrong_scale_can_look_rectangular(self):
        # A scaled copy with the right aspect can fool the pixel checks.
        scene = fixture()
        scene[640:700, :500] = 42
        scene[:, 442:500] = 42
        estimate = predict(scene)
        self.assertGreater(estimate[1], 195)
        self.assertEqual(review(estimate, (125, 180), (125, 180))["result"], "outside")

    def test_review_keeps_both_axes_and_reference_allowance(self):
        pair = (125, 180)
        self.assertEqual(review(pair, pair, pair)["result"], "consistent")
        self.assertEqual(review((129, 180), pair, pair)["result"], "uncertain")
        self.assertEqual(review((125, 191), pair, pair)["result"], "outside")
        self.assertEqual(review(pair, pair, (125, 182))["result"], "unstable")
        for bad in [(125, 0), (180, 125), (True, 180), (125, float("nan"))]:
            with self.assertRaises(ValueError):
                review(pair, pair, bad)
