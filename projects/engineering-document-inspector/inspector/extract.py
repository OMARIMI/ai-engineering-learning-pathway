"""Conservative candidate extraction from selectable PDF text."""

from pathlib import Path
import re

from pypdf import PdfReader

from .ocr import find_tesseract, ocr_page
from .skew import estimate_render_rotation


DIMENSION = re.compile(
    r"(?<![\w.])(?:[\u00D8\u2300O?R]\s*)?\d+(?:\.\d+)?"
    r"(?:\s*x\s*\d+(?:\.\d+)?){0,2}"
    r"\s*(?:mm|cm|inches|inch|in|m|\")(?=$|[\s,;.)])",
    re.IGNORECASE,
)
MATERIAL = re.compile(r"^\s*materials?\s*:\s*(.+?)\s*$", re.IGNORECASE)
TOLERANCE = re.compile(
    r"(?:\u00B1|\+/-)\s*\d+(?:\.\d+)?(?:\s*(?:mm|cm|inches|inch|in|m|\"))?",
    re.IGNORECASE,
)
TOLERANCE_LABEL = re.compile(
    r"^\s*(?:general\s+)?tolerances?\s*:\s*(.+?)\s*$", re.IGNORECASE
)
MODEL_LABEL = re.compile(r"^\s*((?:model(?:\s*(?:number|no\.?))?|part\s*(?:number|no\.?)))\s*[:#]\s*(.*?)\s*$", re.IGNORECASE)
RATING_LABEL = re.compile(r"^\s*((?:(?:voltage|current|power|input|output)\s+)?rating|voltage|current|power)\s*:\s*(.*?)\s*$", re.IGNORECASE)
WARNING_LABEL = re.compile(r"^\s*(warning|caution|danger)\s*:\s*(.*?)\s*$", re.IGNORECASE)
RATING_UNIT = re.compile(r"(?<![A-Za-z])(?:VAC|VDC|kW|mA|V|A|W|Hz)(?![A-Za-z])", re.IGNORECASE)
PAGE_UNITS = re.compile(r"ALL\s+DIMENSIONS\s+IN\s+(INCHES|MILLIMETERS|MILLIMETRES|MM)\b", re.IGNORECASE)
CAD_DIAMETER = re.compile(r"\bDIA(?:METER)?\.?\s*(\d+(?:\.\d+)?)\b", re.IGNORECASE)
CAD_LENGTH = re.compile(r"\bX\s*(\d+(?:\.\d+)?)\s*(LONG|THICK)\b", re.IGNORECASE)


def _add(items: list[dict], value: str, page: int, line: str,
         label: str | None = None, unit: str | None = None) -> None:
    value = value.strip()
    item = {"value": value, "page": page, "supporting_text": line,
            "confidence": None}
    if label is not None:
        item["label"] = label
    if unit is not None:
        item["unit"] = unit
    if value and item not in items:
        items.append(item)


def inspect_pdf(
    path: str | Path, use_ocr: bool = False, show_ocr_text: bool = False,
    include_text: bool = False, ocr_dpi: int = 200, ocr_psm: int = 6,
    ocr_rotation: float = 0, auto_deskew: bool = False,
) -> dict:
    """Return explicitly visible candidates; never infer missing fields."""
    pdf_path = Path(path)
    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")
    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError("Input must be a .pdf file")

    reader = PdfReader(str(pdf_path))
    ocr_exe = find_tesseract() if use_ocr else None
    if use_ocr and ocr_exe is None:
        raise RuntimeError(
            "OCR requested but Tesseract was not found. Install Tesseract OCR first."
        )
    if use_ocr and (not 100 <= ocr_dpi <= 600 or ocr_psm not in (6, 11)
                    or not -10 <= ocr_rotation <= 10):
        raise ValueError("OCR settings require DPI 100-600, PSM 6 or 11, and rotation -10 to 10")
    if auto_deskew and (not use_ocr or ocr_rotation):
        raise ValueError("Auto deskew requires OCR and cannot combine with fixed rotation")
    found: dict[str, list[dict]] = {
        "dimensions": [],
        "materials": [],
        "tolerances": [],
        "model_numbers": [],
        "ratings": [],
        "warning_labels": [],
    }
    warnings: list[str] = []
    ocr_text: list[dict] = []
    visible_text: list[dict] = []
    unclear_fields: list[str] = []
    deskew_pages: list[dict] = []

    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        method = "pdf_text"
        if not text.strip():
            if use_ocr:
                rotation = ocr_rotation
                if auto_deskew:
                    estimate = estimate_render_rotation(pdf_path, page_number - 1)
                    rotation = estimate["rotation"]
                    deskew_pages.append({"page": page_number, **estimate})
                    if rotation:
                        warnings.append(f"Page {page_number} used experimental {rotation:+g}-degree deskew; verify against the image.")
                if ocr_dpi == 200 and ocr_psm == 6 and rotation == 0:
                    text = ocr_page(pdf_path, page_number - 1, ocr_exe)
                else:
                    text = ocr_page(pdf_path, page_number - 1, ocr_exe,
                                    dpi=ocr_dpi, psm=ocr_psm, rotation=rotation)
                method = "ocr"
                if show_ocr_text:
                    ocr_text.append({"page": page_number, "text": text})
                if text.strip():
                    warnings.append(
                        f"Page {page_number} used OCR; verify all values against the image."
                    )
                else:
                    warnings.append(f"Page {page_number} has no readable text after OCR.")
                    continue
            else:
                warnings.append(
                    f"Page {page_number} has no extractable text; image-only content is not inspected."
                )
                continue

        if include_text:
            visible_text.append({"page": page_number, "text": text})

        page_unit_match = PAGE_UNITS.search(text)
        page_unit = ("in" if page_unit_match and page_unit_match.group(1).upper() == "INCHES"
                     else "mm" if page_unit_match else None)

        incomplete_tolerance = False
        for raw_line in text.splitlines():
            line = " ".join(raw_line.split())
            if not line:
                continue
            if incomplete_tolerance:
                incomplete_tolerance = False
                # A split +/- line must not turn its numeric half into a dimension.
                if re.fullmatch(r"\d+(?:\.\d+)?\s*(?:mm|cm|inches|inch|in|m|\")", line, re.IGNORECASE):
                    warnings.append(f"Page {page_number} has a split tolerance; verify it manually.")
                    continue
            material = MATERIAL.match(line)
            if material:
                _add(found["materials"], material.group(1), page_number, line)

            for pattern, category in ((MODEL_LABEL, "model_numbers"),
                                      (RATING_LABEL, "ratings"),
                                      (WARNING_LABEL, "warning_labels")):
                labeled = pattern.match(line)
                if not labeled:
                    continue
                label = line[:labeled.start(2)].rstrip(" :#")
                value = labeled.group(2).strip()
                if not value:
                    unclear_fields.append(f"Page {page_number}: {label} has no readable value")
                    continue
                if category == "ratings":
                    unit_match = RATING_UNIT.search(value)
                    if not unit_match:
                        unclear_fields.append(f"Page {page_number}: {label} has no clear unit")
                        continue
                    _add(found[category], value, page_number, line, label, unit_match.group())
                else:
                    _add(found[category], value, page_number, line, label)

            tolerance_label = TOLERANCE_LABEL.match(line)
            if tolerance_label:
                raw_value = tolerance_label.group(1)
                if re.search(r"\d", raw_value):
                    _add(found["tolerances"], raw_value, page_number, line)
                else:
                    incomplete_tolerance = True
                    warnings.append(f"Page {page_number} has an incomplete tolerance label; verify it manually.")
            else:
                for match in TOLERANCE.finditer(line):
                    _add(found["tolerances"], match.group(), page_number, line)

            for match in DIMENSION.finditer(line):
                prefix = line[: match.start()].rstrip()
                if prefix.endswith(("\u00B1", "+/-")):
                    continue
                if tolerance_label and line.lower().startswith(("tolerance", "general tolerance")):
                    continue
                unit = re.search(r'(mm|cm|inches|inch|in|m|")$', match.group(), re.IGNORECASE)
                _add(found["dimensions"], match.group(), page_number, line,
                     unit=unit.group() if unit else None)

            if page_unit and "DIA" in line.upper():
                evidence = f"{line} | {page_unit_match.group()}"
                for match in CAD_DIAMETER.finditer(line):
                    _add(found["dimensions"], match.group(1), page_number,
                         evidence, label="diameter", unit=page_unit)
                for match in CAD_LENGTH.finditer(line):
                    label = "length" if match.group(2).upper() == "LONG" else "thickness"
                    _add(found["dimensions"], match.group(1), page_number,
                         evidence, label=label, unit=page_unit)

        if method == "ocr":
            for entries in found.values():
                for entry in entries:
                    if entry["page"] == page_number:
                        entry["method"] = "ocr"

    result = {
        "source_file": pdf_path.name,
        "page_count": len(reader.pages),
        "fields": {name: values or None for name, values in found.items()},
        "warnings": warnings,
        "unclear_fields": unclear_fields,
    }
    if show_ocr_text:
        result["ocr_text"] = ocr_text
    if include_text:
        result["visible_text"] = visible_text
    if auto_deskew:
        result["deskew_pages"] = deskew_pages
    return result

