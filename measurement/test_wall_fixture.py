"""Unit tests for the walls.bin exporter. No files are written."""

import contextlib
import io
import unittest

import numpy as np

from measurement import wall_fixture
from measurement.wall_study import synth_scene


def expected_rgb(seed, shadow):
    scene = synth_scene(seed, wall_fixture.TEXTURE, shadow, False)
    return np.ascontiguousarray(scene[:, :, ::-1])


class PlanTest(unittest.TestCase):
    def test_order_is_seed_major_shadow_on_then_off(self):
        self.assertEqual(wall_fixture.frame_plan(), (
            (1255, True), (1255, False),
            (1123, True), (1123, False),
            (1026, True), (1026, False),
            (1446, True), (1446, False),
            (1252, True), (1252, False)))

    def test_contract_constants(self):
        self.assertEqual(wall_fixture.FRAME_COUNT, 10)
        self.assertEqual(wall_fixture.FRAME_BYTES, 921600)
        self.assertEqual(wall_fixture.PAYLOAD_BYTES, 9216000)


class PayloadTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = wall_fixture.build_payload()

    def test_size_has_no_header(self):
        self.assertEqual(len(self.payload), 9216000)

    def test_frames_match_plan_in_order(self):
        for index, (seed, shadow) in enumerate(wall_fixture.frame_plan()):
            with self.subTest(index=index, seed=seed, shadow=shadow):
                start = index * wall_fixture.FRAME_BYTES
                chunk = self.payload[start:start + wall_fixture.FRAME_BYTES]
                self.assertEqual(chunk, expected_rgb(seed, shadow).tobytes())

    def test_colour_is_channel_reversed(self):
        bgr = synth_scene(1255, "geometric", True, False)
        first = self.payload[:wall_fixture.FRAME_BYTES]
        frame = np.frombuffer(first, dtype=np.uint8).reshape(640, 480, 3)
        self.assertTrue(np.array_equal(frame, bgr[:, :, ::-1]))
        self.assertNotEqual(first, np.ascontiguousarray(bgr).tobytes())

    def test_bytes_are_deterministic(self):
        self.assertEqual(self.payload, wall_fixture.build_payload())


class BoundsTest(unittest.TestCase):
    def test_rejects_wrong_shape(self):
        for shape in ((640, 480, 4), (480, 640, 3), (640, 480)):
            with self.subTest(shape=shape), self.assertRaises(wall_fixture.FixtureError):
                wall_fixture.to_rgb(np.zeros(shape, dtype=np.uint8))

    def test_rejects_wrong_dtype(self):
        with self.assertRaises(wall_fixture.FixtureError):
            wall_fixture.to_rgb(np.zeros((640, 480, 3), dtype=np.float32))

    def test_accepts_upright_uint8_scene(self):
        frame = wall_fixture.to_rgb(synth_scene(1026, "geometric", False, False))
        self.assertEqual(frame.shape, (640, 480, 3))
        self.assertEqual(frame.dtype, np.uint8)
        self.assertEqual(len(frame.tobytes()), wall_fixture.FRAME_BYTES)

    def test_clobber_only_when_identical(self):
        self.assertTrue(wall_fixture.clobber_ok(b"same", b"same"))
        self.assertFalse(wall_fixture.clobber_ok(b"other", b"same"))


class FlagTest(unittest.TestCase):
    def test_exact_flag(self):
        self.assertEqual(wall_fixture.FLAG, "--synthetic")

    def test_rejects_invalid_arguments(self):
        cases = ([], ["--public"], ["--synthetic", "extra"], ["--synthetic=1"],
                 ["-s"], ["--Synthetic"], ["tmp/fv230/walls.bin"])
        for argv in cases:
            with self.subTest(argv=argv), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(wall_fixture.main(argv), 2)


if __name__ == "__main__":
    unittest.main()
