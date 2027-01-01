import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np

from measurement import station


def photo(shift=0, width=70, top_x=90, middle_y=550, target=True):
    # 5 px/cm, 1000 px from image top to floor. Independent physical target.
    tags = {10: (90, 850), 11: (90, middle_y), 12: (top_x, 250)}
    if target:
        tags.update(
            {
                20: (300, 415),
                21: (300 + width, 415),
                22: (300 + width, 520),
                23: (300, 520),
            }
        )
    image = np.full((1100, 680), 255, np.uint8)
    for code, (x, y) in tags.items():
        put_tag(image, code, x + shift, y)
    return image


def put_tag(image, code, x, y):
    vocab = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    image[y - 16 : y + 17, x - 16 : x + 17] = cv2.aruco.generateImageMarker(
        vocab, code, 33
    )


class StationTest(unittest.TestCase):
    def test_different_depth_can_bias_an_apparently_valid_target(self):
        # Fronto-parallel pinhole projection. Tape is 3 m away, board is 2.5 m away.
        img = photo(target=False)
        for code, x, y in [
            (20, 300, 415),
            (21, 384, 415),
            (22, 384, 541),
            (23, 300, 541),
        ]:
            # 4.8 cm target tags at 6 px/cm.
            img[y - 14 : y + 15, x - 14 : x + 15] = cv2.aruco.generateImageMarker(
                station.VOCAB, code, 29
            )
        tags = station.detect(img)
        w, h = station.measure_target(tags, station.read_scale(tags))
        self.assertAlmostEqual(w, 16.8, places=1)
        self.assertAlmostEqual(h, 25.2, places=1)

    def test_known_scale_and_independent_holdout(self):
        tags = station.detect(photo())
        scale = station.read_scale(tags)
        self.assertAlmostEqual(scale.px_cm, 5, places=2)
        self.assertAlmostEqual(scale.floor_y, 1000, delta=0.5)
        w, h = station.measure_target(tags, scale)
        self.assertAlmostEqual(w, 14, places=1)
        self.assertAlmostEqual(h, 21, places=1)

    def test_does_not_force_target_to_correct_width(self):
        tags = station.detect(photo(width=80))
        w, h = station.measure_target(tags, station.read_scale(tags))
        self.assertAlmostEqual(w, 16, places=1)
        self.assertAlmostEqual(h, 21, places=1)

    def test_no_target_or_reference(self):
        tags = station.detect(photo(target=False))
        with self.assertRaisesRegex(station.Retry, "target_missing"):
            station.measure_target(tags, station.read_scale(tags))
        img = photo()
        img[520:580, :150] = 255
        with self.assertRaisesRegex(station.Retry, "tape_missing"):
            station.read_scale(station.detect(img))

    def test_duplicate_markers_and_wrong_geometry(self):
        img = photo()
        put_tag(img, 10, 560, 850)
        with self.assertRaisesRegex(station.Retry, "duplicate"):
            station.detect(img)
        for img in (
            photo(top_x=170),
            photo(middle_y=515),
            cv2.rotate(photo(), cv2.ROTATE_180),
        ):
            with self.assertRaisesRegex(station.Retry, "tape_geometry"):
                station.read_scale(station.detect(img))

    def test_lighting_and_compression(self):
        frame = (photo() * 0.55 + 22).astype("uint8")
        encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 65])[1]
        tags = station.detect(cv2.imdecode(encoded, cv2.IMREAD_COLOR))
        self.assertAlmostEqual(station.read_scale(tags).px_cm, 5, delta=0.05)

    def test_trials_keep_rejections_and_signed_errors(self):
        with TemporaryDirectory() as work:
            p = Path(work) / "test.jpg"
            cv2.imwrite(str(p), photo(width=80))
            row = station.trial(p, 14, 21)
            self.assertAlmostEqual(row["width_error_cm"], 2, delta=0.1)
            self.assertAlmostEqual(row["width_abs_cm"], 2, delta=0.1)
            self.assertNotIn("test.jpg", str(row))
            cv2.imwrite(str(p), photo(target=False))
            row = station.trial(p, 14, 21)
            self.assertEqual(row["status"], "target_missing")
            self.assertNotIn("width_cm", row)

    def test_target_must_face_camera(self):
        tags = station.detect(photo())
        tags[20], tags[21] = tags[21], tags[20]
        with self.assertRaisesRegex(station.Retry, "target_geometry"):
            station.measure_target(tags, station.read_scale(tags))
