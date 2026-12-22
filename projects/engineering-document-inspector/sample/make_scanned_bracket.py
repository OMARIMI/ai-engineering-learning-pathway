"""Create an image-only test scan from the illustrated synthetic PDF."""

from pathlib import Path
import pymupdf


root = Path(__file__).parent
source = root / "illustrated_bracket.pdf"
destination = root / "scanned_bracket.pdf"
with pymupdf.open(source) as original:
    with pymupdf.open() as scanned:
        for page in original:
            image = page.get_pixmap(matrix=pymupdf.Matrix(2.5, 2.5), alpha=False).tobytes("png")
            new_page = scanned.new_page(width=page.rect.width, height=page.rect.height)
            new_page.insert_image(new_page.rect, stream=image)
        scanned.save(destination, deflate=True)
with pymupdf.open(destination) as check:
    assert all(not page.get_text().strip() for page in check), "Expected an image-only PDF"
print(destination)
