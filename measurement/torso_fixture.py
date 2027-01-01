"""Synthetic test pattern only. No camera or model access."""

from pathlib import Path

import cv2
import numpy as np

from .station import VOCAB


def put_tag(image, code, x, y, radius=16):
    patch = cv2.aruco.generateImageMarker(VOCAB, code, 2 * radius + 1)
    image[y - radius : y + radius + 1, x - radius : x + radius + 1] = (
        patch if image.ndim == 2 else patch[:, :, None]
    )


def phantom(side, *, curved=True, delta=0, waist_y=None, chest_y=280):
    """Controlled raster input. The detector sees BGR pixels and tags only."""
    img = np.full((800, 620, 3), 238, np.uint8)
    skin, top, pants, shoe = (116, 156, 195), (172, 96, 42), (66, 56, 48), (40, 40, 40)

    def oval(x, y, a, b, color):
        cv2.ellipse(img, (x, y), (a, b), 0, 0, 360, color, -1, cv2.LINE_AA)

    def limb(a, b, size, color):
        cv2.line(img, a, b, color, size, cv2.LINE_AA)

    strip = np.full((800, 80), 255, np.uint8)
    for i in range(3):
        put_tag(strip, i + 10, 40, 640 - 240 * i)
    img[:, :80] = strip[:, :, None]
    for sign in (-1, 1):
        dx = sign * (6 if side else 1)
        x = 340 + (dx if side else 36 * dx)
        foot = 340 + (dx if side else 50 * dx)
        limb((x, 415), (foot, 567), 56, pants)
        limb((foot, 567), (foot, 727), 43, pants)
        oval(foot + (12 if side else 4 * dx), 742, 36 if side else 24, 17, shoe)
    oval(340, 412, 50 if side else 72, 47, pants)
    limb((340, 139), (340, 210), 40, skin)
    oval(340, 124, 39, 48, skin)
    oval(335 if side else 340, 100, 40, 26, shoe)
    if side:
        oval(378, 132, 10, 7, skin)
        oval(366, 120, 4, 3, shoe)
    else:
        for x in (325, 355):
            oval(x, 120, 9, 5, (255, 255, 255))
            oval(x, 120, 4, 5, shoe)
        oval(340, 148, 13, 3, (45, 45, 120))
        oval(340, 135, 4, 6, (80, 120, 155))
    a = 48 if side else 72
    oval(340, 211, a, 33, top)
    for y in range(210, 406):
        offset = min(8, round(((y - chest_y) / 9) ** 2)) if curved else 0
        if waist_y is not None:
            offset += max(0, 6 - round(((y - waist_y) / 9) ** 2))
        radius = a + delta - offset
        img[y, 340 - radius : 340 + radius] = top
    for sign in [1] if side else [-1, 1]:
        limb((340 + sign * 126, 201), (340 + sign * 230, 197), 31, skin)
        oval(340 + sign * 246, 197, 23, 13, skin)
        limb((340 + sign * (0 if side else 60), 207), (340 + sign * 139, 201), 43, top)
    return np.concatenate(
        (
            img[:, :80],
            np.full((800, 80, 3), 238, np.uint8),
            img[:, 80:],
            np.full((800, 100, 3), 238, np.uint8),
        ),
        axis=1,
    )


def board(side):
    image = np.full((960, 960, 3), 255, np.uint8)
    image[80:880, 80:880] = phantom(side, delta=4)
    for i, (x, y) in enumerate(((40, 40), (920, 40), (920, 920), (40, 920))):
        put_tag(image, 20 + i, x, y, 25)
    return image


if __name__ == "__main__":
    # Open exclusively. Never read or replace any user inputs.
    target = Path(__file__).parent / "private" / "synthetic-torso"
    target.mkdir(parents=True, exist_ok=True)
    for side, name in enumerate(("front.png", "side.png")):
        ok, pixels = cv2.imencode(".png", board(side))
        if not ok:
            raise ValueError("Test board encoding failed")
        path = target / name
        if not path.exists():
            with path.open("xb") as output:
                output.write(pixels)
        elif path.read_bytes() != pixels.tobytes():
            raise FileExistsError("Different synthetic board already present")
        print(path)
