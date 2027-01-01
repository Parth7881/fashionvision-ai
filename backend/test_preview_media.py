"""Small synthetic buffers only. No filesystem media or provider connections."""

import sys
import unittest
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / ".deps"))

from fashion_api.preview_media import clean_png, prepare_still
from PIL import Image, PngImagePlugin


def sample(fmt="PNG", mode="RGB", size=(300, 256), **kwargs):
    buffer = BytesIO()
    Image.new(mode, size, color="navy").save(buffer, format=fmt, **kwargs)
    return buffer.getvalue()


class Intake(unittest.TestCase):
    def test_orientation(self):
        exif = Image.Exif()
        exif[274] = 6
        exif[270] = "private visit"
        clean = prepare_still(sample("JPEG", exif=exif))
        with Image.open(BytesIO(clean)) as im:
            self.assertEqual(im.size, (256, 300))
            self.assertEqual(im.format, "PNG")
            self.assertEqual(im.info, {})
            self.assertFalse(im.getexif())
        self.assertNotIn(b"private", clean)

    def test_comments_and_suffix(self):
        text = PngImagePlugin.PngInfo()
        text.add_text("Comment", "private sample")
        tagged = sample(pnginfo=text) + b"not image data"
        clean = prepare_still(tagged)
        self.assertEqual(clean, clean_png(sample()))
        self.assertEqual(clean, clean_png(tagged))
        self.assertEqual(clean, prepare_still(clean))

    def test_refusals(self):
        for raw in [
            b"",
            b"x" * 7_000_001,
            sample()[:65],
            sample(mode="RGBA"),
            sample(size=(255, 300)),
            sample(icc_profile=b"unverified"),
            sample(size=(4100, 256)),
        ]:
            with self.subTest(length=len(raw)), self.assertRaises(ValueError):
                prepare_still(raw)

    def test_dispatch_requires_prepared_png(self):
        with self.assertRaises(ValueError):
            clean_png(sample("JPEG"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
