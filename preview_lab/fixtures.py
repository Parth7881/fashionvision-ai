"""Procedural lab rasters. No image loader, camera, network, user input or model."""

from colour import delta_e, lab
from PIL import Image, ImageDraw

PALETTE = {"teal-v1": (20, 119, 111), "rust-v1": (178, 72, 47)}
DIM = (240, 300)
PATCHES = ((78, 135), (160, 160), (88, 225), (158, 239))


def fixture(garment, fault=None):
    base = PALETTE[garment]
    image = Image.new("RGB", DIM, (235, 238, 236))
    draw = ImageDraw.Draw(image)
    draw.ellipse((92, 8, 148, 65), fill="#88969A")
    draw.rounded_rectangle((101, 49, 139, 91), radius=7, fill="#88969A")
    for x in (30, 183):
        draw.rounded_rectangle((x, 117, x + 27, 244), radius=13, fill="#88969A")
    draw.rectangle((67, 223, 173, 299), fill="#203845")
    cloth = (89, 72, 191) if fault == "colour" else base
    draw.polygon(
        [
            (97, 70),
            (55, 81),
            (16, 138),
            (56, 156),
            (69, 135),
            (62, 258),
            (178, 258),
            (171, 135),
            (184, 156),
            (224, 138),
            (185, 81),
            (143, 70),
            (134, 85),
            (106, 85),
        ],
        fill=cloth,
    )
    draw.line((120, 90, 120, 256), fill="#183A41", width=2)
    for y in range(102, 249, 29):
        draw.ellipse((118, y, 122, y + 4), fill="white")
    if fault != "print":
        draw.polygon([(145, 110), (157, 122), (145, 134), (133, 122)], fill="#FFDE99")
    if fault == "background":
        draw.rectangle((0, 0, 10, 10), fill="red")
    return image


def evaluate(garment, image):
    if image.mode != "RGB" or image.size != DIM:
        return "invalid_frame", None
    base = PALETTE[garment]
    error = max(delta_e(lab(base), lab(image.getpixel(p))) for p in PATCHES)
    # A synthetic fixture boundary only. The exact raster oracle catches print
    # and background corruption which colour patches alone would miss.
    if error > 1:
        return "swatch_change", error
    if fixture(garment).tobytes() != image.tobytes():
        return "structure_change", error
    return "accepted", error
