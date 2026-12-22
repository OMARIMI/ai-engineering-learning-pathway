"""Generate a synthetic, selectable-text engineering PDF with vector drawings."""

from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter


OUT = Path(__file__).with_name("illustrated_bracket.pdf")
c = canvas.Canvas(str(OUT), pagesize=letter)
c.setTitle("Sample Mounting Plate - Synthetic Engineering Drawing")

navy = HexColor("#19334A")
teal = HexColor("#168B8A")
muted = HexColor("#5C6D78")
light = HexColor("#EAF2F4")

c.setFillColor(navy)
c.rect(0, 733, 612, 59, fill=1, stroke=0)
c.setFillColor(HexColor("#FFFFFF"))
c.setFont("Helvetica-Bold", 19)
c.drawString(40, 754, "SAMPLE MOUNTING PLATE")
c.setFont("Helvetica", 9)
c.drawRightString(570, 757, "SYNTHETIC TEST DOCUMENT  |  MP-001")

c.setFillColor(muted)
c.setFont("Helvetica", 10)
c.drawString(42, 706, "Illustrated test part: flat plate with two through holes")
c.setFont("Helvetica-Bold", 11)
c.setFillColor(navy)
c.drawString(42, 671, "ISOMETRIC VIEW")

# Vector illustration: a 120 x 80 flat plate, visibly 6 units thick.
top = [(132, 548), (390, 548), (473, 606), (215, 606)]
front = [(132, 548), (390, 548), (390, 532), (132, 532)]
right = [(390, 548), (473, 606), (473, 590), (390, 532)]
def poly(points, fill):
    p = c.beginPath()
    p.moveTo(*points[0])
    for x, y in points[1:]:
        p.lineTo(x, y)
    p.close()
    c.setFillColor(HexColor(fill))
    c.setStrokeColor(navy)
    c.setLineWidth(1.2)
    c.drawPath(p, fill=1, stroke=1)

poly(front, "#93B6BF")
poly(right, "#6E99A6")
poly(top, "#D7E8EA")
for x, y in [(220, 570), (383, 570)]:
    c.setFillColor(HexColor("#FFFFFF"))
    c.setStrokeColor(navy)
    c.ellipse(x - 10, y - 5, x + 10, y + 5, fill=1, stroke=1)
    c.setFillColor(HexColor("#B7D0D5"))
    c.ellipse(x - 6, y - 3, x + 6, y + 3, fill=1, stroke=0)

c.setFont("Helvetica", 9)
c.setFillColor(muted)
c.drawString(395, 522, "Plate thickness")
c.setStrokeColor(teal)
c.line(396, 527, 385, 539)

c.setFillColor(navy)
c.setFont("Helvetica-Bold", 11)
c.drawString(42, 485, "TOP VIEW")
c.drawString(340, 485, "EDGE VIEW")

# Orthographic views.
c.setFillColor(light)
c.setStrokeColor(navy)
c.setLineWidth(1.5)
c.roundRect(75, 354, 230, 105, 5, fill=1, stroke=1)
for x in (125, 255):
    c.setFillColor(HexColor("#FFFFFF"))
    c.circle(x, 406, 8, fill=1, stroke=1)
c.setFillColor(light)
c.rect(356, 398, 184, 11, fill=1, stroke=1)

def dimension(x1, y1, x2, y2, label):
    c.setStrokeColor(teal)
    c.setFillColor(teal)
    c.setLineWidth(1)
    c.line(x1, y1, x2, y2)
    if y1 == y2:
        c.line(x1, y1 - 5, x1, y1 + 5)
        c.line(x2, y2 - 5, x2, y2 + 5)
        c.setFont("Helvetica", 9)
        c.drawCentredString((x1 + x2) / 2, y1 + 6, label)
    else:
        c.line(x1 - 5, y1, x1 + 5, y1)
        c.line(x2 - 5, y2, x2 + 5, y2)
        c.saveState()
        c.translate(x1 - 7, (y1 + y2) / 2)
        c.rotate(90)
        c.setFont("Helvetica", 9)
        c.drawCentredString(0, 0, label)
        c.restoreState()

dimension(75, 330, 305, 330, "Length")
dimension(52, 354, 52, 459, "Width")
c.setFillColor(teal)
c.setFont("Helvetica", 9)
c.drawString(134, 429, "Two through holes")

c.setFillColor(navy)
c.setFont("Helvetica-Bold", 11)
c.drawString(42, 279, "SPECIFICATION")
c.setStrokeColor(HexColor("#CAD9DF"))
c.line(42, 270, 570, 270)
specs = [
    "Overall length: 120 mm",
    "Width: 80 mm",
    "Plate thickness: 6 mm",
    "Hole diameter: 8 mm",
    "Material: Aluminum 6061-T6",
    "General tolerance: +/-0.2 mm",
]
c.setFillColor(navy)
c.setFont("Helvetica", 11)
for index, line in enumerate(specs):
    c.drawString(52, 246 - index * 25, line)

c.setFillColor(muted)
c.setFont("Helvetica", 8.5)
c.drawString(42, 55, "Training example only. Dimensions are synthetic and must not be used to fabricate a real part.")
c.drawRightString(570, 34, "Page 1 of 1")
c.save()
print(OUT)
