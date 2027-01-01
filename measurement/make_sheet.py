"""Rebuild the two printable A4 pages used by the marker experiment."""

from pathlib import Path

import cv2
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from .station import TAPE, VOCAB

INK = "#152D38"
TEAL = "#096B69"
GRAY = "#405862"
LIGHT = "#A7B6B7"
BLACK = "#000000"


def build(path):
    pdf = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    pdf.setTitle("FashionVision.ai | G3 camera scale trial")
    pdf.setAuthor("FashionVision.ai")

    def label(x, y, s, size=10, color=INK, bold=False, align="left"):
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        pdf.setFillColor(HexColor(color))
        {
            "left": pdf.drawString,
            "right": pdf.drawRightString,
            "center": pdf.drawCentredString,
        }[align](x * mm, (297 - y) * mm, s)

    def rule(x1, y1, x2, y2, color=LIGHT, thick=0.55):
        pdf.setLineWidth(thick)
        pdf.setStrokeColor(HexColor(color))
        pdf.line(x1 * mm, (297 - y1) * mm, x2 * mm, (297 - y2) * mm)

    def marker(code, x, y, width):
        pixels = cv2.aruco.generateImageMarker(VOCAB, code, 6)
        pdf.setFillColor(HexColor(BLACK))
        # Vector cells for sharp output at printer resolution.
        cell = width * mm / 6
        for row, line in enumerate(pixels):
            for col, value in enumerate(line):
                if value == 0:
                    pdf.rect(
                        (x - width / 2) * mm + col * cell,
                        (297 - y + width / 2) * mm - (row + 1) * cell,
                        cell + 0.02,
                        cell + 0.02,
                        stroke=0,
                        fill=1,
                    )

    def head(n):
        label(12, 11, "FASHIONVISION.AI    /    G3    CAMERA SCALE", 9, TEAL, True)
        label(
            198,
            11,
            f"A4    /    ACTUAL SIZE                      0{n}    /    02",
            8,
            GRAY,
            True,
            "right",
        )
        rule(12, 15, 198, 15)

    head(1)
    label(12, 26, "Tape markers", 22, INK, True)
    label(
        198,
        26,
        "Print both pages at 100% on separate sheets.",
        10,
        GRAY,
        False,
        "right",
    )
    for j, (code, title, lines) in enumerate(
        [
            (
                12,
                "Cut the three cards.",
                [
                    "Cut on the dashed edges. Keep the",
                    "white margins and black squares intact.",
                    "Use a rigid stand beside the tape.",
                    "Keep this side facing the camera.",
                ],
            ),
            (
                11,
                "Align the centre ticks.",
                [
                    "Start the tape at zero on the floor.",
                    "Line up each pair of ticks with its",
                    "height on the tape. Keep the three",
                    "centres on one vertical line.",
                ],
            ),
            (
                10,
                "Check the camera view.",
                [
                    "Fix the phone upright at 1x. Keep",
                    "the lens level and show the floor.",
                    "Place page 2 beside the stand at",
                    "the same distance from the lens.",
                ],
            ),
        ]
    ):
        y = 74 + 83 * j
        pdf.setDash(3, 2)
        pdf.setStrokeColor(HexColor(GRAY))
        pdf.setLineWidth(0.55)
        pdf.rect(12 * mm, (297 - y - 40) * mm, 88 * mm, 80 * mm, fill=0, stroke=1)
        pdf.setDash()
        marker(code, 56, y, 60)
        for x in (12, 93):
            rule(x, y, x + 7, y, TEAL, 1.3)
        label(16, y - 34.5, f"UP   /   ID {code}", 7, TEAL, True)
        label(96, y - 34.5, f"{TAPE[code]} cm", 8, TEAL, True, "right")
        label(110, y - 26, f"ID {code}     /     CENTRE HEIGHT", 8, TEAL, True)
        label(110, y - 13, f"{TAPE[code]} cm", 27, INK, True)
        rule(110, y - 7, 198, y - 7)
        label(110, y + 3, title, 13, INK, True)
        for k, s in enumerate(lines):
            label(110, y + 11 + 5.6 * k, s, 10.6, GRAY)
    label(
        12,
        290,
        "Use the height printed on each card. The gap between cards on this sheet has no physical meaning.",
        9,
        INK,
    )
    pdf.showPage()

    head(2)
    for code, x, y in [(20, 35, 51), (21, 175, 51), (22, 175, 261), (23, 35, 261)]:
        marker(code, x, y, 48)
        sign = 1 if x < 105 else -1
        down = 1 if y < 150 else -1
        # Short marks well outside the quiet zone for ruler alignment.
        rule(x + sign * 33, y, x + sign * 38, y, TEAL, 1)
        rule(x, y + down * 33, x, y + down * 38, TEAL, 1)
    label(105, 43, "HORIZONTAL", 8, TEAL, True, "center")
    label(105, 54, "14 cm", 20, INK, True, "center")
    label(105, 62, "centre to centre", 9, GRAY, False, "center")
    label(105, 100, "KEEP THIS PAGE WHOLE", 9, TEAL, True, "center")
    label(105, 116, "Scale check", 27, INK, True, "center")
    label(
        105,
        127,
        "Mount this sheet flat on a rigid board, facing the lens.",
        11,
        GRAY,
        False,
        "center",
    )
    rule(41, 137, 169, 137)
    for k, (title, body) in enumerate(
        [
            (
                "Measure the printed spans with a ruler.",
                "Use the centres of the black squares. The short ticks mark each axis.",
            ),
            (
                "Write down the actual values in centimetres.",
                "Use these two measurements when scoring the photos.",
            ),
            (
                "Photograph the board and all three tape markers.",
                "Keep the board upright on the standing line. No person is needed.",
            ),
        ]
    ):
        y = 150 + 23 * k
        label(41, y, f"0{k + 1}", 10, TEAL, True)
        label(51, y, title, 11.3, INK, True)
        label(51, y + 7, body, 10, GRAY)
    rule(41, 212, 169, 212)
    for x, axis in [(41, "Width"), (110, "Height")]:
        label(x, 222, axis, 10, GRAY, True)
        rule(x + 14, 222, x + 47, 222, GRAY)
        label(x + 49, 222, "cm", 10, GRAY)
    label(105, 253, "VERTICAL", 8, TEAL, True, "center")
    label(105, 264, "21 cm", 20, INK, True, "center")
    label(105, 272, "centre to centre", 9, GRAY, False, "center")
    pdf.showPage()
    pdf.save()


if __name__ == "__main__":
    build(Path(__file__).with_name("G3-station.pdf"))
