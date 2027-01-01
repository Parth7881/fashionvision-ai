"""One A4 cut sheet plus a separate placement guide. Run from the project root."""

from pathlib import Path

import cv2
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

from .station import VOCAB

OUT = Path(__file__).resolve().parents[1] / "output" / "pdf"
INK = "#132F43"
TEAL = "#00665C"
RULE = "#8096A0"


def page(name, title):
    pdf = Canvas(str(OUT / f"{name}.pdf"), pagesize=A4, invariant=1)
    pdf.setTitle(title)
    pdf.setAuthor("Fashion Vision AI")
    pdf.translate(0, A4[1])
    pdf.scale(mm, -mm)
    return pdf


def text(pdf, x, y, value, size=10, color=INK, bold=False, center=False):
    pdf.saveState()
    pdf.translate(x, y)
    pdf.scale(1 / mm, -1 / mm)
    pdf.setFillColor(color)
    pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    (pdf.drawCentredString if center else pdf.drawString)(0, 0, value)
    pdf.restoreState()


def cards():
    pdf = page("station-cards", "Fashion Vision AI | Seven marker cards")
    text(pdf, 11, 13, "Seven marker cards", 18, INK, True)
    text(pdf, 122, 12, "A4    /    ACTUAL SIZE    /    100%", 10, TEAL, True)
    text(pdf, 11, 20, "Dashed lines par kaato. Har black square ka white border rehne do.", 10)
    for left, height, side, group in (
        (11, 84, 60, [(12, "150 cm"), (11, "90 cm"), (10, "30 cm")]),
        (108, 63, 48, [(20, "Top left"), (21, "Top right"), (23, "Base left"), (22, "Base right")]),
    ):
        for row, (code, role) in enumerate(group):
            top = 26 + row * height
            x, y = left + 34, top + height / 2
            pdf.setStrokeColor(RULE)
            pdf.setLineWidth(0.15)
            pdf.setDash(1, 1)
            pdf.rect(left, top, 91, height)
            pdf.setDash()
            pdf.setFillColor("#000000")
            cell = side / 6
            pattern = cv2.aruco.generateImageMarker(VOCAB, code, 6)
            for j, line in enumerate(pattern):
                for i, bit in enumerate(line):
                    if not bit:
                        pdf.rect(x + (i-3)*cell, y + (j-3)*cell, cell+.005, cell+.005,
                                 stroke=0, fill=1)
            pdf.setStrokeColor(TEAL)
            pdf.setLineWidth(.35)
            for sign in (-1, 1):
                pdf.line(x+sign*(side/2+2), y, x+sign*(side/2+3.4), y)
                pdf.line(x, y+sign*(side/2+2), x, y+sign*(side/2+4.5))
            text(pdf, left+71, y-5, f"ID {code}", 12, INK, True)
            text(pdf, left+71, y+2, role, 10, TEAL, True)
            text(pdf, left+71, y+8, "Floor se" if code < 20 else "Target", 8)
    text(pdf, 11, 286, "Print check    /    ID 12 ka black square 60 mm aur ID 20 ka 48 mm hona chahiye.", 9)
    pdf.showPage()
    pdf.save()


def guide():
    pdf = page("station-guide", "Fashion Vision AI | Wall placement")
    text(pdf, 13, 16, "FASHION VISION AI     /     GRID PROBE     /     SCREEN GUIDE", 9, TEAL, True)
    text(pdf, 13, 30, "Wall par markers kaise lagayein", 21, INK, True)
    text(pdf, 13, 40, "Sirf cards wali sheet print karo. Guide ko screen par dekho.", 11)
    text(pdf, 13, 47, "Saari heights floor se black square ke centre tak hain. Cards ek hi flat wall par rakho.", 10)
    for left, name, base, top in ((13, "01   Pehle 80 cm", 50, 130), (109, "02   Phir 150 cm", 20, 170)):
        pdf.setFillColor("#EFF5F5")
        pdf.roundRect(left, 56, 88, 139, 3, stroke=0, fill=1)
        text(pdf, left+6, 67, name, 14, INK, True)
        text(pdf, left+6, 75, "Reference", 9, TEAL, True)
        text(pdf, left+44, 75, "Target", 9, INK, True)
        floor = 186
        pdf.setStrokeColor(RULE)
        pdf.setLineWidth(.28)
        pdf.line(left+5, floor, left+83, floor)
        for offset, col, marks in (
            (20, TEAL, [(12, 150), (11, 90), (10, 30)]),
            (49, INK, [(20, top), (23, base)]),
            (62, INK, [(21, top), (22, base)]),
        ):
            x = left + offset
            pdf.setStrokeColor(RULE)
            pdf.setDash(.8, 1.2)
            pdf.line(x, floor-.59*marks[0][1], x, floor)
            pdf.setDash()
            for code, height in marks:
                y = floor - .59*height
                pdf.setFillColor(col)
                pdf.roundRect(x-4.5, y-4.5, 9, 9, 1, stroke=0, fill=1)
                text(pdf, x, y+1.25, str(code), 10, "#FFFFFF", True, True)
                if offset != 49:
                    label_x = left+3 if offset == 20 else left+68
                    text(pdf, label_x, y+1, f"{height} cm", 9, col, True)
        text(pdf, left+5, 191, "Floor", 8)
    text(pdf, 13, 208, "Centre se centre", 13, INK, True)
    for i, line in enumerate((
        "Reference column se target ka left column 30 cm right rakho. Phir 20 cm right par last column.",
        "Har column vertical ho. Har target pair ek hi height par ho. Sab cards seedhe aur flat rakho.",
        "Tape ka zero upar hai toh pehle floor reading check karo. Floor reading se height ghatao.",
        "Example    /    Agar floor par 204 cm hai, toh ID 12 ka centre tape ke 54 cm mark par aayega.",
    )):
        text(pdf, 13, 217+i*7, line, 10)
    pdf.setFillColor("#E3F4EB")
    pdf.roundRect(13, 248, 184, 36, 3, stroke=0, fill=1)
    text(pdf, 19, 257, "Empty wall only", 11, TEAL, True)
    text(pdf, 19, 265, "Phone ko support par seedha rakho. Rear lens floor se 90 cm upar aur wall ke parallel ho.", 10)
    text(pdf, 19, 272, "Dono layouts ke liye lens se wall tak 195, 200 aur 205 cm. Har jagah saare markers dikhein.", 10)
    text(pdf, 19, 279, "Person, reflection ya private details frame mein aayein toh ruk jao.", 10)
    pdf.showPage()
    pdf.save()


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    cards()
    guide()
