"""Estimate small page tilt from pixels alone; no OCR answers or labels are used."""

from math import radians, tan
from pathlib import Path

import pymupdf


CANDIDATES = (-4, 0, 4)


def estimate_render_rotation(pdf_path: Path, page_index: int = 0) -> dict:
    """Score alignment of dark pixels in horizontal rows after trial shear.

    This is a deliberately small, fixed-angle experiment, not general deskew.
    Return zero if there is too little evidence or the winning score is close.
    """
    with pymupdf.open(pdf_path) as document:
        pix = document[page_index].get_pixmap(dpi=72, colorspace=pymupdf.csGRAY,
                                               alpha=False)
    width, height = pix.width, pix.height
    samples = pix.samples
    points = []
    for y in range(height // 12, 11 * height // 12, 2):
        for x in range(width // 12, 11 * width // 12, 2):
            if samples[y * width + x] < 160:
                points.append((x - width // 2, y))
    if len(points) < 200:
        return {"rotation": 0, "scores": {}, "reason": "insufficient dark pixels"}
    scores = {}
    for angle in CANDIDATES:
        slope = tan(radians(angle))
        histogram = [0] * (height + width // 4)
        offset = width // 8
        for x, y in points:
            row = round(y + slope * x) + offset
            histogram[row] += 1
        scores[str(angle)] = sum(count * count for count in histogram)
    best = max(CANDIDATES, key=lambda a: scores[str(a)])
    # A small gain over no rotation is not enough to change a readable page.
    if best and scores[str(best)] < scores["0"] * 1.08:
        best = 0
    return {"rotation": best, "scores": scores, "reason": "row alignment"}
