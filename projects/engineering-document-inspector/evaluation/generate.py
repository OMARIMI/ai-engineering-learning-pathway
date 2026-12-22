"""Generate 20 synthetic, image-only engineering sheets for OCR evaluation."""

import io
import json
from pathlib import Path

import pymupdf
from PIL import Image, ImageEnhance, ImageFilter
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


ROOT = Path(__file__).parent
OUT = ROOT / "cases"
PROFILES = [
    ("mounting_plate", "MOUNTING PLATE", ["Overall length: 120 mm", "Width: 80 mm", "Hole diameter: 8 mm", "Material: Aluminum 6061-T6", "General tolerance: +/-0.2 mm"],
     {"dimensions": ["120 mm", "80 mm", "8 mm"], "materials": ["Aluminum 6061-T6"], "tolerances": ["+/-0.2 mm"]}),
    ("steel_shaft", "STEEL SHAFT", ["Overall length: 75 mm", "Shaft diameter: 12 mm", "Material: Steel 1018", "General tolerance: +/-0.1 mm"],
     {"dimensions": ["75 mm", "12 mm"], "materials": ["Steel 1018"], "tolerances": ["+/-0.1 mm"]}),
    ("brass_spacer", "BRASS SPACER", ["Outer diameter: 24 mm", "Inner diameter: 10 mm", "Thickness: 4 mm", "Material: Brass C360", "General tolerance: +/-0.1 mm"],
     {"dimensions": ["24 mm", "10 mm", "4 mm"], "materials": ["Brass C360"], "tolerances": ["+/-0.1 mm"]}),
    ("acrylic_panel", "ACRYLIC PANEL", ["Overall length: 200 mm", "Width: 100 mm", "Thickness: 3 mm", "Material: Acrylic PMMA", "General tolerance: +/-0.5 mm"],
     {"dimensions": ["200 mm", "100 mm", "3 mm"], "materials": ["Acrylic PMMA"], "tolerances": ["+/-0.5 mm"]}),
    ("steel_bracket", "STEEL BRACKET", ["Leg height: 60 mm", "Width: 40 mm", "Slot width: 10 mm", "Material: Stainless Steel 304", "General tolerance: +/-0.2 mm"],
     {"dimensions": ["60 mm", "40 mm", "10 mm"], "materials": ["Stainless Steel 304"], "tolerances": ["+/-0.2 mm"]}),
]


def vector_pdf(title: str, specs: list[str], kind: int) -> bytes:
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    c.setFont("Helvetica-Bold", 19)
    c.drawString(55, 730, title)
    c.setFont("Helvetica", 10)
    c.drawString(55, 705, "Synthetic OCR evaluation sheet - all values are test data")
    c.setStrokeColorRGB(.16, .31, .39)
    c.setLineWidth(2)
    if kind in (0, 3):
        c.rect(125, 405, 340, 150)
        if kind == 0:
            c.circle(195, 480, 15)
            c.circle(395, 480, 15)
        else:
            c.line(145, 435, 445, 435)
    elif kind == 1:
        c.roundRect(95, 455, 420, 75, 25)
        c.line(130, 455, 130, 530)
        c.line(480, 455, 480, 530)
    elif kind == 2:
        c.circle(305, 480, 75)
        c.circle(305, 480, 32)
    else:
        c.line(145, 410, 145, 555)
        c.line(145, 410, 465, 410)
        c.line(465, 410, 465, 435)
        c.line(465, 435, 170, 435)
        c.line(170, 435, 170, 555)
        c.line(170, 555, 145, 555)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(55, 340, "SPECIFICATION")
    c.setFont("Helvetica", 12)
    for idx, line in enumerate(specs):
        c.drawString(70, 315 - idx * 31, line)
    c.setFont("Helvetica", 9)
    c.drawString(55, 55, "Drawing is illustrative. Verify measurements against the specification block.")
    c.save()
    return buffer.getvalue()


def make_image(pdf: bytes, condition: str) -> bytes:
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        pix = document[0].get_pixmap(matrix=pymupdf.Matrix(2.4, 2.4), alpha=False)
    image = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
    if condition == "dim":
        image = ImageEnhance.Contrast(image).enhance(.42)
        image = ImageEnhance.Brightness(image).enhance(.72)
    elif condition == "blurred":
        image = image.filter(ImageFilter.GaussianBlur(1.4))
    elif condition == "rotated":
        image = image.rotate(4, resample=Image.Resampling.BICUBIC, fillcolor="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def generate() -> list[dict]:
    OUT.mkdir(exist_ok=True)
    cases = []
    for idx, (slug, title, specs, expected) in enumerate(PROFILES):
        original = vector_pdf(title, specs, idx)
        for condition in ("clear", "dim", "blurred", "rotated"):
            filename = f"{slug}_{condition}.pdf"
            image = make_image(original, condition)
            with pymupdf.open() as scan:
                page = scan.new_page(width=letter[0], height=letter[1])
                page.insert_image(page.rect, stream=image)
                scan.save(OUT / filename, deflate=True)
            cases.append({"file": f"cases/{filename}", "part": slug,
                          "condition": condition, "expected": expected})
    (ROOT / "manifest.json").write_text(json.dumps({"cases": cases}, indent=2) + "\n", encoding="utf-8")
    return cases


if __name__ == "__main__":
    print(f"Generated {len(generate())} synthetic image-only PDFs")
