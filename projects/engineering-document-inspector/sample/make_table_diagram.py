"""Create one synthetic rating table with a simple wiring diagram."""

from pathlib import Path
import pymupdf
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

out = Path(__file__).with_name("table_diagram.pdf")
c = canvas.Canvas(str(out), pagesize=letter)
c.setFont("Helvetica-Bold", 19)
c.drawString(55, 733, "PUMP CONTROLLER - TEST SHEET")
c.setFont("Helvetica", 10)
c.drawString(55, 709, "Synthetic ratings and simplified wiring diagram")

c.setFont("Helvetica-Bold", 12)
c.drawString(55, 656, "RATING TABLE")
rows = [
    "Model number: PC-12",
    "Voltage rating: 12 V DC",
    "Current rating: 3 A",
    "Power rating: 36 W",
    "Material: Polycarbonate case",
    "Warning: Isolate supply before servicing",
]
c.setStrokeColorRGB(.35, .48, .55)
for idx, row in enumerate(rows):
    y = 624 - idx * 36
    c.rect(55, y - 9, 500, 36, fill=0, stroke=1)
    c.setFont("Helvetica", 11)
    c.drawString(69, y + 4, row)

c.setFont("Helvetica-Bold", 12)
c.drawString(55, 357, "SIMPLE DIAGRAM")
c.setStrokeColorRGB(.12, .28, .38)
c.setLineWidth(2)
for x, label in ((65, "SUPPLY"), (250, "CONTROLLER"), (435, "PUMP")):
    c.roundRect(x, 242, 110, 57, 7, fill=0, stroke=1)
    c.setFont("Helvetica-Bold", 9)
    c.drawCentredString(x + 55, 266, label)
c.line(175, 270, 250, 270)
c.line(360, 270, 435, 270)
c.setFont("Helvetica", 9)
c.drawString(55, 190, "Diagram shows connections only. No wire gauge or hidden dimensions are specified.")
c.drawString(55, 50, "Illustrative test document; do not use as wiring instructions.")
c.save()

scan_out = out.with_name("scanned_table_diagram.pdf")
with pymupdf.open(out) as original:
    png = original[0].get_pixmap(matrix=pymupdf.Matrix(2.5, 2.5), alpha=False).tobytes("png")
    with pymupdf.open() as scanned:
        page = scanned.new_page(width=original[0].rect.width, height=original[0].rect.height)
        page.insert_image(page.rect, stream=png)
        scanned.save(scan_out, deflate=True)
print(out, scan_out)
