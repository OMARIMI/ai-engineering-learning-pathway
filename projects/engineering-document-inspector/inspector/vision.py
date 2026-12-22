"""One-page local vision review. Model output is always a candidate for human verification."""

import base64
import json
from pathlib import Path
import re
import urllib.error
import urllib.request

import pymupdf as fitz

from .image_input import IMAGE_SUFFIXES


PROMPT = """Read this engineering document image carefully. Return JSON only.
Find explicitly visible dimensions, materials, tolerances, model numbers,
equipment ratings with units, and warning labels. Also identify any
engineering field whose value is blank, faint, cut off, or ambiguous. Inspect
each table cell separately, including diameter, depth, mitre, and bevel when
present. Ignore personal form fields such as Name, Period, and Initials. For every
candidate include its category (dimensions/materials/tolerances/model_numbers/
ratings/warning_labels), exact value,
and a short literal supporting_text from the image containing its label and value.
Angles such as mitre 45 degrees and bevel 30 degrees are dimensions. Tolerances must be
explicitly called tolerances or marked with +/- or a plus-minus sign. Do not classify an angle
as a tolerance merely because it has a degree symbol.
If any digit, unit, or association to a label is uncertain, do NOT guess: put
that label in unclear_fields and omit the candidate. Never infer values from
tool names, common specifications, OCR noise, or another page. An empty table
cell is missing, not a zero. Use this shape:
{"candidates":[{"category":"dimensions","value":"120 mm","supporting_text":"Overall length: 120 mm"}],
 "unclear_fields":["Hole 1 diameter"]}
If nothing is clear, use empty lists. Preserve fraction and unit exactly.
"""


def render_page(path: Path, page_number: int, crop_top: float | None) -> tuple[bytes, int]:
    if not path.is_file():
        raise FileNotFoundError(f"PDF not found: {path}")
    if path.suffix.lower() not in IMAGE_SUFFIXES | {".pdf"}:
        raise ValueError("Input must be a PDF, PNG, or JPEG file")
    if crop_top is not None and not (0 < crop_top <= 1):
        raise ValueError("--crop-top must be greater than 0 and at most 1")
    with fitz.open(path) as document:
        count = len(document)
        if page_number < 1 or page_number > count:
            raise ValueError(f"--page must be between 1 and {count}")
        page = document[page_number - 1]
        rectangle = page.rect
        if crop_top is not None:
            rectangle = fitz.Rect(rectangle.x0, rectangle.y0, rectangle.x1,
                                  rectangle.y0 + rectangle.height * crop_top)
        png = page.get_pixmap(matrix=fitz.Matrix(2.5, 2.5), clip=rectangle, alpha=False).tobytes("png")
    return png, count


def ask_local_model(png: bytes, model: str) -> dict:
    payload = {
        "model": model,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0},
        "messages": [{"role": "user", "content": PROMPT,
                      "images": [base64.b64encode(png).decode("ascii")] }],
    }
    request = urllib.request.Request(
        "http://127.0.0.1:11434/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            envelope = json.load(response)
        answer = json.loads(envelope["message"]["content"])
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError("Could not reach local Ollama or the model timed out. Check 'ollama list' and that Ollama is running.") from exc
    except (KeyError, ValueError, TypeError) as exc:
        raise RuntimeError("Local model returned an invalid JSON response; no fields were accepted.") from exc
    if not isinstance(answer, dict):
        raise RuntimeError("Local model returned an invalid JSON object; no fields were accepted.")
    return answer


def inspect_vision_page(path: str | Path, page: int = 1,
                        crop_top: float | None = None,
                        model: str = "qwen3-vl:4b-instruct") -> dict:
    pdf_path = Path(path)
    png, count = render_page(pdf_path, page, crop_top)
    answer = ask_local_model(png, model)
    candidates = answer.get("candidates")
    unclear = answer.get("unclear_fields")
    if not isinstance(candidates, list) or not isinstance(unclear, list):
        raise RuntimeError("Local model omitted candidate/unclear lists; no fields were accepted.")
    fields: dict[str, list[dict]] = {name: [] for name in (
        "dimensions", "materials", "tolerances", "model_numbers", "ratings", "warning_labels")}
    for item in candidates:
        if not isinstance(item, dict):
            continue
        category, value, evidence = (item.get(key) for key in ("category", "value", "supporting_text"))
        if (not isinstance(category, str) or category not in fields
                or not isinstance(value, str) or not value.strip()
                or not isinstance(evidence, str) or not evidence.strip()):
            continue
        # Evidence must contain the exact value; this is a consistency check, not image verification.
        if value.strip() not in evidence:
            continue
        # Degree values are angular dimensions unless an explicit tolerance is visible.
        if category == "tolerances" and re.fullmatch(r"\d+(?:\.\d+)?\s*\u00B0", value.strip()) \
                and not re.search(r"toleranc|\u00B1|\+/-", evidence, re.IGNORECASE):
            category = "dimensions"
        if category == "tolerances" and not re.search(r"toleranc|\u00B1|\+/-", evidence, re.IGNORECASE):
            continue
        rating_unit = re.search(r"(?<![A-Za-z])(?:VAC|VDC|kW|mA|V|A|W|Hz)(?![A-Za-z])", value, re.IGNORECASE) if category == "ratings" else None
        if category == "ratings" and rating_unit is None:
            continue
        record = {"value": value.strip(), "category": category, "page": page,
                  "supporting_text": evidence.strip(), "method": "local_vision",
                  "confidence": None}
        if rating_unit:
            record["unit"] = rating_unit.group()
        if record not in fields[category]:
            fields[category].append(record)
    return {
        "source_file": pdf_path.name,
        "source_type": "image" if pdf_path.suffix.lower() in IMAGE_SUFFIXES else "pdf",
        "page_count": count, "reviewed_page": page,
        "crop_top": crop_top, "fields": {key: values or None for key, values in fields.items()},
        "unclear_fields": [x.strip() for x in unclear if isinstance(x, str) and x.strip()
                           and x.strip().lower() not in {"name", "period", "initials"}],
        "verification_checklist": [
            "Compare every candidate and its unit with the original PDF page.",
            "Check every unclear or blank table cell by eye; leave unreadable values null.",
            "Only approve measurements after checking their label and page number.",
        ],
        "warnings": ["Local vision output is unverified; it can misread or omit fields without listing them as unclear."],
    }
