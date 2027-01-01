"""Procedural RGB test targets for Link Probe Object. No camera or private inputs."""

import cv2
import numpy as np

# Millimetres in simulation space only. Android receives JPEGs with opaque names.
CASES = (
    (1040, 2000, ""), (800, 1950, ""), (1500, 2050, ""),
    (1040, 1950, ""), (800, 2050, ""), (1500, 2000, ""),
    (1500, 1950, ""), (1040, 2050, ""), (800, 2000, ""),
    (1040, 2000, "missing"), (1040, 2000, "spacing"),
    (1040, 2000, "extra"), (1040, 2000, "tilt"),
    (1040, 2000, "depth"),
    (1040, 2000, "behind"), (985, 2025, ""),
    (1200, 2000, "upper"), (1200, 2000, "lower"),
    (1040, 2000, "legacy"), (1040, 2000, "correlated"),
)


def render(index):
    """Draw independent reference and object projections at a fixed focal length."""
    span, distance, fault = CASES[index]
    focal = 1335.0
    ref = focal / distance
    offset = {"depth": 125, "behind": -125, "correlated": 125}.get(fault, 0)
    obj = focal / (distance - offset)
    cy = 635
    left = round(480 - 380 * ref)
    right = round(480 + 240 * obj)
    yy, xx = np.ogrid[:1280, :960]
    wall = 237 - 30 * (xx / 960) ** 2 - 17 * (yy / 1280)
    wall += np.random.default_rng(512 + index).normal(0, 2.2, wall.shape)
    image = np.stack((wall - 6, wall - 2, wall), axis=-1).astype(np.uint8)

    def box(x0, y0, x1, y1, bgr):
        cv2.rectangle(image, (int(x0), int(y0)), (int(x1), int(y1)), bgr, -1)

    def label(value, x, y, size, colour, weight=1):
        cv2.putText(image, value, (x, y), cv2.FONT_HERSHEY_SIMPLEX,
                    size, colour, weight, cv2.LINE_AA)

    def patch(x, y, scale, colour):
        half = round(14 * scale)
        box(x-half, y-half, x+half, y+half, colour)

    ink, white = (56, 45, 32), (249, 249, 249)
    pink, lime = (171, 20, 239), (37, 235, 75)
    box(0, 0, 959, 71, ink)
    label("FV   /   OBJECT TEST", 34, 47, .78, white, 2)
    label("SYNTHETIC     %02d" % (index + 1), 709, 45, .65, white)
    box(0, 1206, 959, 1279, ink)
    label("01    REFERENCE", 34, 1251, .64, white)
    label("02    TARGET", 637, 1251, .64, white)
    box(247, 1230, 266, 1249, white)
    box(817, 1230, 836, 1249, white)

    # Neutral scale rail and independent target rod. Only the coloured centres count.
    top, bottom = round(cy-765*ref), round(cy+765*ref)
    box(left-16, top+6, left+29, bottom+6, (159, 158, 154))
    box(left-21, top, left+21, bottom, (100, 99, 97))
    box(left-19, top+1, left+19, bottom-1, white)
    for mm in range(-750, 751, 10):
        y = round(cy + mm*ref)
        box(left-18, y, left-(6 if mm % 50 == 0 else 13), y, ink)
    for pos in (-500, 0, 500):
        shift = 40 if fault == "spacing" and pos == 0 else 0
        y = round(cy + (pos+shift)*ref)
        patch(left, y, ref, pink)
    if fault == "extra":
        patch(left, cy+125, ref, pink)

    top = round(cy - span*obj/2)
    bottom = round(cy + span*obj/2)
    box(right-12, top-12, right+32, bottom+30, (156, 153, 148))
    box(right-22, top-22, right+22, bottom+22, (31, 28, 23))
    for dx in range(-20, 21):
        shade = int(35 + 37*np.exp(-((dx+10)/7)**2))
        box(right+dx, top-21, right+dx, bottom+21, (shade+5, shade+2, shade))
    for y in (top-22, bottom+16):
        box(right-22, y, right+22, y+6, (135, 135, 135))
    patch(right, top, obj, lime)
    if fault != "legacy":
        # "correlated" deliberately moves the two interior marks so their
        # projection conceals the depth mismatch. This cannot certify scale.
        check_scale = ref if fault == "correlated" else obj
        patch(right, top + round((300 if fault == "upper" else 280)*check_scale), obj, lime)
        patch(right, bottom - round((260 if fault == "lower" else 280)*check_scale), obj, lime)
    if fault != "missing":
        patch(right+(32 if fault == "tilt" else 0), bottom, obj, lime)
    ok, jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not ok:
        raise RuntimeError("JPEG encoder unavailable")
    return jpeg.tobytes()
