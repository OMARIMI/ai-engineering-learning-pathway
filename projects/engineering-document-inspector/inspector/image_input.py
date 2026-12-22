"""Inspect a local PNG or JPEG as one image-only page."""

from pathlib import Path
import tempfile

import pymupdf

from .extract import inspect_pdf


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}


def inspect_image(path: str | Path, show_ocr_text: bool = False,
                  include_text: bool = False, auto_deskew: bool = False) -> dict:
    image_path = Path(path)
    if image_path.suffix.lower() not in IMAGE_SUFFIXES:
        raise ValueError("Image must be PNG or JPEG")
    if not image_path.is_file():
        raise FileNotFoundError(f"Image not found: {image_path}")
    with pymupdf.open(image_path) as image_document:
        if len(image_document) != 1:
            raise ValueError("Expected one image")
        pdf_bytes = image_document.convert_to_pdf()
    with tempfile.TemporaryDirectory() as directory:
        temporary_pdf = Path(directory) / "image.pdf"
        temporary_pdf.write_bytes(pdf_bytes)
        result = inspect_pdf(temporary_pdf, use_ocr=True,
                             show_ocr_text=show_ocr_text, include_text=include_text,
                             auto_deskew=auto_deskew)
    result["source_file"] = image_path.name
    result["source_type"] = "image"
    return result
