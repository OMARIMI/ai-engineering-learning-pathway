"""Render an image-only PDF page and pass its pixels to local Tesseract."""

import os
from pathlib import Path
import shutil
import subprocess

import pymupdf


def find_tesseract() -> str | None:
    exe = shutil.which("tesseract")
    if exe:
        return exe
    for env in ("ProgramFiles", "ProgramFiles(x86)"):
        base = os.environ.get(env)
        if base:
            candidate = Path(base) / "Tesseract-OCR" / "tesseract.exe"
            if candidate.is_file():
                return str(candidate)
    return None


def ocr_page(pdf_path: Path, zero_based_page: int, executable: str,
             dpi: int = 200, psm: int = 6) -> str:
    if not 100 <= dpi <= 600 or psm not in (6, 11):
        raise ValueError("OCR settings require DPI 100-600 and PSM 6 or 11")
    with pymupdf.open(str(pdf_path)) as document:
        png = document[zero_based_page].get_pixmap(dpi=dpi, alpha=False).tobytes("png")
    completed = subprocess.run(
        [executable, "stdin", "stdout", "-l", "eng", "--psm", str(psm)],
        input=png,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
        timeout=90,
    )
    if completed.returncode:
        detail = completed.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"Tesseract failed on page {zero_based_page + 1}: {detail}")
    return completed.stdout.decode("utf-8", errors="replace")
