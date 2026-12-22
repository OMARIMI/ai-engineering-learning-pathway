"""Make a distinct synthetic OCR set without reusing the original sheet layouts."""

import json
from pathlib import Path

import pymupdf


ROOT = Path(__file__).resolve().parent / "holdout"
SPECS = (
    ("VALVE PLATE", "VP-27", "Bronze C932", "96 mm", "58 mm", "5 mm", "+/-0.3 mm"),
    ("MOTOR COVER", "MC-14", "ABS polymer", "144 mm", "92 mm", "4 mm", "+/-0.4 mm"),
    ("PIPE CLAMP", "PC-73", "Steel 4140", "72 mm", "36 mm", "7 mm", "+/-0.2 mm"),
    ("TEST ENCLOSURE", "TE-52", "Polycarbonate", "186 mm", "110 mm", "3 mm", "+/-0.5 mm"),
)
ANGLES = (0, 4, -4, 6)


def generate(directory: Path = ROOT) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    cases = []
    for index, (title, model, material, length, width, thickness, tolerance) in enumerate(SPECS):
        lines = [f"Model number: {model}", f"Material: {material}",
                 f"Overall length: {length}", f"Width: {width}",
                 f"Thickness: {thickness}", f"General tolerance: {tolerance}"]
        with pymupdf.open() as design:
            page = design.new_page(width=612, height=792)
            page.insert_text((64, 90), title, fontsize=19)
            page.draw_rect(pymupdf.Rect(65, 148, 260 + index * 13, 235), width=2)
            page.draw_line((84, 190), (245 + index * 13, 190), width=1)
            page.insert_text((65, 280), "PRINTED TEST SPECIFICATIONS", fontsize=11)
            for n, line in enumerate(lines):
                page.insert_text((78, 322 + n * 37), line, fontsize=12)
            page.insert_text((65, 684), "Synthetic holdout sheet - check text against the image", fontsize=9)
            for angle in ANGLES:
                # Rotation happens before raster insertion: the final PDF has no selectable text.
                pix = page.get_pixmap(matrix=pymupdf.Matrix(2.2, 2.2).prerotate(angle),
                                      alpha=False)
                name = f"{model.lower()}_{'clear' if angle == 0 else ('plus' if angle > 0 else 'minus') + str(abs(angle))}.pdf"
                path = directory / name
                with pymupdf.open() as scan:
                    target = scan.new_page(width=612, height=792)
                    target.insert_image(target.rect, stream=pix.tobytes("png"))
                    scan.save(path, deflate=True)
                cases.append({"file": name, "part": model, "condition": "clear" if angle == 0 else "rotated",
                              "angle": angle, "expected": {
                                  "dimensions": [length, width, thickness],
                                  "materials": [material], "tolerances": [tolerance],
                                  "model_numbers": [model]}})
    manifest = directory / "manifest.json"
    manifest.write_text(json.dumps({"cases": cases}, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    print(f"Created {len(json.loads(generate().read_text(encoding='utf-8'))['cases'])} new image-only cases")
