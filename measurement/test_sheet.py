import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from measurement import make_sheet
from measurement.station import TAPE, TARGET, detect, measure_target, read_scale


@unittest.skipUnless(shutil.which("pdftoppm"), "Poppler for the print test")
class PrintTest(unittest.TestCase):
    def test_cut_sheet_and_independent_target(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            path = folder / "sheet.pdf"
            make_sheet.build(path)
            self.assertEqual(
                path.read_bytes(),
                (Path(__file__).parent / "G3-station.pdf").read_bytes(),
            )
            # At 127 dpi each mm is exactly 5 pixels.
            subprocess.run(
                ["pdftoppm", "-r", "127", "-png", str(path), str(folder / "paper")],
                check=True,
            )
            pages = sorted(folder.glob("paper-*.png"))
            self.assertEqual(len(pages), 2)
            tape, target = (
                cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
                for p in pages
            )
        self.assertAlmostEqual(tape.shape[0], 1485, delta=1)
        self.assertAlmostEqual(tape.shape[1], 1050, delta=1)
        centers = detect(tape)
        ref = detect(target)
        self.assertEqual(set(centers), set(TAPE))
        self.assertEqual(set(ref), set(TARGET))
        for a, b in [(20, 21), (23, 22)]:
            self.assertAlmostEqual(ref[b][0] - ref[a][0], 700, delta=1)
        for a, b in [(20, 23), (21, 22)]:
            self.assertAlmostEqual(ref[b][1] - ref[a][1], 1050, delta=1)

        # Simulate a correct cut and installation, with 5 px/cm instead of 5 px/mm.
        camera = np.full((1100, 680), 255, np.uint8)
        for code, (x, y) in centers.items():
            x, y = round(x), round(y)
            disk = tape[y - 185 : y + 185, x - 185 : x + 185]
            center = 1000 - 5 * TAPE[code]
            camera[center - 18 : center + 19, 52:89] = cv2.resize(
                disk, (37, 37), interpolation=cv2.INTER_AREA
            )
        camera[400:549, 270:375] = cv2.resize(
            target, (105, 149), interpolation=cv2.INTER_AREA
        )
        tags = detect(camera)
        w, h = measure_target(tags, read_scale(tags))
        self.assertAlmostEqual(w, 14, delta=0.35)
        self.assertAlmostEqual(h, 21, delta=0.35)
