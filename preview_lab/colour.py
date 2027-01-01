"""D65 sRGB test swatches. CIEDE2000 with all parametric factors equal to one."""

from math import atan2, cos, degrees, exp, hypot, radians, sin, sqrt


def lab(rgb):
    def linear(channel):
        s = channel / 255
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

    def f(t):
        return t ** (1 / 3) if t > (6 / 29) ** 3 else (841 / 108) * t + 4 / 29

    r, g, b = map(linear, rgb)
    x = f((0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047)
    y = f(0.2126729 * r + 0.7151522 * g + 0.072175 * b)
    z = f((0.0193339 * r + 0.119192 * g + 0.9503041 * b) / 1.08883)
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def delta_e(left, right):
    l1, a1, b1 = left
    l2, a2, b2 = right

    def weight(chroma):
        return sqrt(chroma**7 / (chroma**7 + 25**7))

    gain = 1 + (1 - weight((hypot(a1, b1) + hypot(a2, b2)) / 2)) / 2
    a1 *= gain
    a2 *= gain
    c1, c2 = hypot(a1, b1), hypot(a2, b2)
    h1 = degrees(atan2(b1, a1)) % 360 if c1 else 0
    h2 = degrees(atan2(b2, a2)) % 360 if c2 else 0
    diff, total = h2 - h1, h1 + h2
    if not c1 * c2:
        diff, h = 0, total
    elif abs(diff) <= 180:
        h = total / 2
    else:
        diff += -360 if diff > 0 else 360
        h = (total + (360 if total < 360 else -360)) / 2
    c = (c1 + c2) / 2
    offset = ((l1 + l2) / 2 - 50) ** 2
    t = (
        1
        - 0.17 * cos(radians(h - 30))
        + 0.24 * cos(radians(2 * h))
        + 0.32 * cos(radians(3 * h + 6))
        - 0.20 * cos(radians(4 * h - 63))
    )
    rotation = -2 * weight(c) * sin(radians(60 * exp(-(((h - 275) / 25) ** 2))))
    dl = (l2 - l1) / (1 + 0.015 * offset / sqrt(20 + offset))
    dc = (c2 - c1) / (1 + 0.045 * c)
    dh = 2 * sqrt(c1 * c2) * sin(radians(diff / 2)) / (1 + 0.015 * c * t)
    return sqrt(dl * dl + dc * dc + dh * dh + rotation * dc * dh)
