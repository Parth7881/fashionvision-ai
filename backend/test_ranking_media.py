"""Offline visual checks on the fixed-layout fictional contact sheet and its H.264 reel."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / ".deps"))
import cv2
import numpy as np
from fashion_api.outfit_ranking import compare
from ranking_replay import MANUAL, fitting, garment, signals

MEDIA = ROOT.parent / "output/imagegen/part4-01"
EXPECTED = (("navy", "grey"), ("teal", "sand"), ("navy", "sand"), ("teal", "grey"))


def classify(patch):
    """Fixture-specific HSV ranges. Require most pixels to agree, else abstain."""
    h, s, v = cv2.split(cv2.cvtColor(patch, cv2.COLOR_BGR2HSV))
    masks = {
        "navy": (h >= 106) & (h <= 126) & (s >= 65) & (v >= 35) & (v <= 155),
        "teal": (h >= 83) & (h <= 101) & (s >= 110) & (v >= 45) & (v <= 180),
        "sand": (h >= 9) & (h <= 28) & (s >= 36) & (s <= 105) & (v >= 135),
        "grey": (s <= 30) & (v >= 65) & (v <= 185),
    }
    matches = [name for name, mask in masks.items() if mask.mean() >= 0.80]
    return matches[0] if len(matches) == 1 else None


def read_look(panel):
    if panel.shape != (1024, 384, 3):
        raise ValueError("Unexpected studio framing")
    # Two disjoint sampling regions per garment. Ignore the face and all captions.
    labels = []
    for top, bottom in ((265, 355), (512, 616)):
        left = classify(panel[top:bottom, 125:166])
        right = classify(panel[top:bottom, 218:259])
        if left is None or left != right:
            return None
        labels.append(left)
    return tuple(labels)


def inventory(sold=False):
    return [
        garment(1),
        garment(2, colour="teal"),
        garment(3, "trousers", colour="grey"),
        garment(4, "trousers", colour="sand", quantity=0 if sold else 1),
    ]


def select(rows, observed, *, consent=True):
    # Inventory and approval are trusted fixture data. Pixels only check the display.
    policy = signals(colours=["teal", "sand"], consent=consent)
    by_id = {r["variant_id"]: r for r in rows if r["quantity"]}
    result = compare(rows, fitting("full_set"), MANUAL, policy)
    if not result.challenger:
        return None
    top = result.challenger[0]
    target = tuple(by_id[edition[0]]["colour"] for edition in top.ids)
    indices = [i for i, pair in enumerate(observed, 1) if pair == target]
    return indices[0] if len(indices) == 1 else None


class Media(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        image = cv2.imread(str(MEDIA / "outfits.png"))
        if image is None or image.shape != (1024, 1536, 3):
            raise ValueError("Missing original four-look contact sheet")
        cls.panels = np.split(image, 4, axis=1)
        cls.photo = tuple(read_look(panel) for panel in cls.panels)
        capture = cv2.VideoCapture(str(MEDIA / "outfits.mp4"))
        frames = []
        try:
            if not capture.isOpened() or capture.get(cv2.CAP_PROP_FPS) != 24:
                raise ValueError("Expected a 24 fps test reel")
            while True:
                ok, frame = capture.read()
                if not ok:
                    break
                if frame.shape != (1024, 1024, 3) or len(frames) >= 240:
                    raise ValueError("Unexpected video format")
                frames.append(read_look(frame[:, :384]))
        finally:
            capture.release()
        if len(frames) != 240:
            raise ValueError("Incomplete video")
        cls.frames = tuple(frames)
        cls.clips = tuple(
            segment[0] if len(set(segment)) == 1 else None
            for segment in (cls.frames[i : i + 60] for i in range(0, 240, 60))
        )

    def test_four_photo_looks(self):
        self.assertEqual(self.photo, EXPECTED)

    def test_every_compressed_frame(self):
        for index, observed in enumerate(self.frames):
            self.assertEqual(observed, EXPECTED[index // 60], index)
        self.assertEqual(self.clips, self.photo)

    def test_opt_in_choice(self):
        for source in (self.photo, self.clips):
            self.assertEqual(select(inventory(), source), 2)
            self.assertEqual(select(inventory(), source, consent=False), 1)

    def test_sold_favourite(self):
        for source in (self.photo, self.clips):
            self.assertEqual(select(inventory(sold=True), source), 4)

    def test_no_full_set(self):
        for source in (self.photo, self.clips):
            self.assertIsNone(select(inventory()[:2], source))

    def test_reject_ambiguous_or_missing_media(self):
        self.assertIsNone(select(inventory(), self.photo + self.clips))
        self.assertIsNone(select(inventory(), self.clips[2:]))
        with self.assertRaises(ValueError):
            read_look(self.panels[0][:500])
        self.assertIsNone(classify(self.panels[0][:30, :30]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
