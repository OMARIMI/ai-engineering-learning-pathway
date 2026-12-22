"""Create a synthetic equipment-label sheet with an illustration."""

from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
import pymupdf

out = Path(__file__).with_name("equipment_label.pdf")
c = canvas.Canvas(str(out), pagesize=letter)
c.setTitle("Synthetic Motor Nameplate")
c.setFont("Helvetica-Bold", 19)
c.drawString(55, 735, "MOTOR NAMEPLATE - TEST EXAMPLE")
c.setFont("Helvetica", 10)
c.drawString(55, 710, "Synthetic values for Engineering Document Inspector evaluation")

# Simple pictured motor assembly.
c.setStrokeColorRGB(.15, .33, .42)
c.setFillColorRGB(.83, .91, .93)
c.roundRect(165, 445, 255, 135, 15, fill=1, stroke=1)
c.circle(165, 512, 58, fill=1, stroke=1)
c.setFillColorRGB(1, 1, 1)
c.circle(165, 512, 25, fill=1, stroke=1)
c.setFillColorRGB(.55, .69, .74)
c.rect(420, 500, 92, 25, fill=1, stroke=1)
c.setFont("Helvetica-Bold", 12)
c.setFillColorRGB(.1, .2, .3)
c.drawString(55, 393, "NAMEPLATE")
c.line(55, 384, 545, 384)
c.setFont("Helvetica", 12)
lines = [
    "Model number: MX-240",
    "Voltage rating: 24 V DC",
    "Current rating: 2 A",
    "Power rating: 48 W",
    "Material: Aluminum housing",
    "Warning: Disconnect power before service",
    "Input rating:",
]
for index, line in enumerate(lines):
    c.drawString(65, 355 - index * 34, line)
c.setFont("Helvetica", 9)
c.drawString(55, 45, "Illustrative only; this is not a real motor specification.")
c.save()
scan_out = out.with_name("scanned_equipment_label.pdf")
with pymupdf.open(out) as original:
    image = original[0].get_pixmap(matrix=pymupdf.Matrix(2.5, 2.5), alpha=False).tobytes("png")
    with pymupdf.open() as scan:
        page = scan.new_page(width=original[0].rect.width, height=original[0].rect.height)
        page.insert_image(page.rect, stream=image)
        scan.save(scan_out, deflate=True)
print(out, scan_out)
