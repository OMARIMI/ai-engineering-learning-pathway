# Engineering Document Inspector

Module 8 local prototype: extract candidate engineering fields from one PDF, PNG, or JPEG. Selectable PDF text works directly; `--ocr` uses local Tesseract for scanned PDF pages, and image input uses local OCR automatically. Optional `--vision` sends one page or image to a local Ollama model for a human-reviewed candidate list. None of these modes verifies engineering measurements automatically.

## Run

Requires Python 3.10 or newer. From this folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m inspector sample/sample_spec.pdf
python -m inspector sample/sample_spec.pdf --out result.json
```

For image-only PDFs on Windows, install Tesseract OCR separately, then run:

```powershell
winget install -e --id UB-Mannheim.TesseractOCR
python -m inspector "C:\path\to\scan.pdf" --ocr
python -m inspector "C:\path\to\scan.pdf" --ocr --show-ocr-text
python -m inspector sample/illustrated_bracket.png --timing --out result.json
python -m inspector.validate result.json
```

If Tesseract is absent, `--ocr` exits with a clear error. The program finds it on PATH or in the standard Program Files location. It renders only pages without selectable text at 200 DPI and sends the pixels to the local executable. `--show-ocr-text` includes the raw recognized text so you can check whether OCR worked even when no candidate field matches. No documents are uploaded.

The included `illustrated_bracket.png` and `.jpg` are synthetic image samples. Images require Tesseract, even without `--ocr`. `--timing` includes measured `elapsed_ms` for this run. `python -m inspector.validate result.json` checks JSON structure, page bounds, and that each value occurs in its supporting text; it **cannot** confirm that the source image agrees. Check values and units against the original by eye.

For faint scans or tables, optionally install [Ollama](https://ollama.com/download), pull a local image-capable model (about 3.3 GB), and review **one page** at a time:

```powershell
ollama pull qwen3-vl:4b-instruct
python -m inspector "C:\path\to\scan.pdf" --vision --page 1
python -m inspector "C:\path\to\scan.pdf" --vision --page 1 --crop-top 0.35
```

`--crop-top 0.35` focuses on the top 35% of the page, useful for the worksheet table. Only the selected page pixels are sent to `127.0.0.1:11434` (local Ollama). The command does not call a hosted API and needs no API key. Ollama must be running, and the chosen vision model must be pulled. You can pass another installed model with `--model`.

## Review candidates by eye

Save a candidate JSON, open the same PDF next to your terminal, and run the interactive reviewer:

```powershell
python -m inspector "C:\path\to\scan.pdf" --vision --page 1 --crop-top 0.35 --out candidates.json
python -m inspector.review candidates.json --out reviewed.json
```

For each candidate, type `y` only after checking its label, value, and unit on the PDF; pressing Enter rejects it. Add a missing field with `d` (dimension), `m` (material), `t` (tolerance), `n` (model), `r` (rating), or `w` (warning), then enter its label, value, page, and supporting text containing the value. Enter on the category prompt finishes. The original candidate file is preserved. `reviewed.json` includes only approved or manually entered fields, each with a review status, and keeps rejected candidates separately. The reviewer records your decisions; it cannot verify that your transcription matches the PDF.

## Two matching example PDFs

`sample/illustrated_bracket.pdf` shows a synthetic mounting plate with vector illustrations and selectable specifications. `sample/scanned_bracket.pdf` is a rasterized, image-only copy of that same page. Compare both using:

```powershell
python -m inspector sample/illustrated_bracket.pdf
python -m inspector sample/scanned_bracket.pdf --ocr
```

Both should find length `120 mm`, width `80 mm`, plate thickness `6 mm`, hole diameter `8 mm`, material `Aluminum 6061-T6`, and general tolerance `+/-0.2 mm`. The scanned output marks its entries as OCR and warns that visual verification is needed. These are synthetic test documents, not fabrication plans. The image-only test demonstrates reading a **clear printed scan**; it does not prove reliable handwriting or drawing interpretation. Rebuild samples with `sample/make_illustrated_bracket.py` followed by `sample/make_scanned_bracket.py` (generators require `reportlab` in addition to normal requirements).

## Evaluate printed scans

Twenty synthetic image-only PDFs cover five simple part sheets under clear, dim, blurred, and 4-degree rotated conditions. Run from the project root:

```powershell
python -m evaluation.evaluate
```

Read `evaluation/results.json` for every expected, missed, and unexpected candidate plus local timing. With Tesseract page setting 6, the current run found 17/20 cases with exact values; field precision and recall were each 0.958 (92 correct of 96 expected). All three nonmatching cases were rotated. This run averaged 856.1 ms per PDF (p95 898.9 ms); times vary by machine. The rotated mounting plate read `120 mm` as `420 mm`, and the rotated shaft read `12 mm` as `42mm`. A split tolerance is omitted with a warning rather than presented as a complete value. Results are synthetic printed text only; they do not establish reliability on real drawings or handwriting. `evaluation/REPORT.md` records the limitations.

The generated PDFs and manifest are included. To regenerate them, separately install `reportlab` and `Pillow` (`python -m pip install reportlab Pillow`), then run `python -m evaluation.generate`. Normal inspection and evaluation of the included PDFs do not require those generator packages.

The output contains `dimensions`, `materials`, `tolerances`, `model_numbers`, `ratings`, and `warning_labels`. Each candidate has its literal value, 1-based page number, and supporting line of text. Ratings include a unit. `confidence` is `null` because no calibrated confidence score exists; never treat it as a probability. Empty or unreadable labeled fields appear in `unclear_fields`. If a category is absent, its value is `null`. Empty pages get a warning. Use `--include-text` to include full page text locally; it is omitted by default to keep JSON compact.

The synthetic equipment-label examples exercise model number, voltage/current/power ratings, a warning, and an empty input rating:

```powershell
python -m inspector sample/equipment_label.pdf --include-text
python -m inspector sample/scanned_equipment_label.pdf --ocr
```

The scanned copy may collapse `2 A` to `2A`; the literal OCR output is retained for review. The blank input rating is listed as unclear, not filled in.

`sample/table_diagram.pdf` and `sample/scanned_table_diagram.pdf` show a six-row rating table and a simple supply-to-controller-to-pump diagram. The inspector extracts the printed table labels and their page evidence; `dimensions` stays null because the diagram specifies none. This checks conservative behavior, not geometric or circuit interpretation:

```powershell
python -m inspector sample/scanned_table_diagram.pdf --ocr
```

## Module 9 research

The reproducible [OCR settings comparison](research/README.md) reruns the 20 synthetic scans under three fixed Tesseract settings, saves case-level metrics and a dataset hash, and reports paired gains/regressions. The first run found no improvement over the 200 DPI / PSM 6 baseline: 17/20 exact versus 16/20 for both alternatives. Run `python -m research.evaluate` to reproduce it locally. The report is an experiment on printed synthetic scans, not a claim about reading real drawings.

The [fixed rotation follow-up](research/DESKEW_REPORT.md) runs 0, -4, and +4 degree render rotations on every scan. A +4 degree render recovered 5/5 tilted synthetic cases but regressed other pages, reaching only 7/20 overall. Run `python -m research.deskew` to repeat it. General angle detection remains future work; the normal inspector still uses zero rotation.

An [experimental automatic tilt detector](research/AUTO_DESKEW_REPORT.md) now chooses among -4, 0, and +4 degrees using pixel alignment before OCR. It improved exact matches from 17/20 to 19/20 on the same synthetic set, with no regressions there. Use `python -m inspector scan.pdf --ocr --auto-deskew` or `python -m inspector image.png --auto-deskew`; the selected rotation appears in `deskew_pages`. This is optional and unvalidated on held-out real scans. The normal inspector still uses zero rotation.

A [separate synthetic holdout](research/HOLDOUT_REPORT.md) with 16 new image-only part sheets scored 8/16 exact at baseline and 12/16 with the unchanged detector. All four +6 degree sheets failed exact match; the detector only considers -4, 0, and +4. This is not evidence of accuracy on real scans or engineering drawing geometry.

## Private real-document check

On a local CAD drawing, the selectable text used diameter and length shorthand with a separate page-wide inch note. The parser now records the visible numbers with unit `in`, page, and combined supporting text **only when the page explicitly provides that unit note**. Without an explicit page unit, bare CAD numbers are left unfilled. A synthetic fixture uses `DIA 2.500 x 3.250 LONG` to test this rule. On a separate handwritten worksheet, local OCR returned no dependable measurements, so the fields remain `null`. The private examples and extracted results are not included in the repository, and no accuracy score is claimed without verified ground truth. Compare all CAD callouts and OCR candidates to the original before use.

## Module 10 capstone milestone

The [Engineering Revision Audit](capstone/README.md) compares two local PDF versions by explicit category and label, keeping both source values, pages, and supporting text. A separate interactive reviewer verifies that the original PDFs match their saved hashes and records confirmed evidence, rejected candidates, or unresolved findings without overwriting the comparison. The fictional revision pair demonstrates candidate changes, unchanged material, and one-sided evidence. This is an **in-progress capstone**, not an approved engineering change review.

## Test

```powershell
python -m unittest discover -s tests -v
```

The original sample is a synthetic two-page equipment specification. Tests cover page evidence, missing fields, invalid inputs, CLI, stubbed OCR, PNG rendering, a mocked local vision response, review acceptance/rejection/manual entries, equipment labels, and comparison of printed versus image-only examples using real Tesseract when installed. They do not test real vision-model accuracy. Check a real PDF by eye.

## How it works

`pypdf` reads selectable page text. `PyMuPDF` renders image-only pages when OCR is requested; Tesseract returns raw recognized text. Small conservative patterns find explicit units and labeled fields. OCR candidates include `"method": "ocr"`. The program does not calculate, convert units, assign calibrated confidence, or infer hidden measurements. Results are *candidates* for human review, not verified specifications.

The vision output includes explicit `unclear_fields`, a verification checklist, and a warning. Missing categories remain `null`. The model can still invent apparently plausible supporting text or confuse table cells; an exact substring check only checks internal consistency. Compare each value, label, and unit to the original PDF. PDF text extraction and OCR can split a table or miss handwriting. Low-light and rotated images need separate evaluation. This prototype cannot infer geometry or hidden measurements. Do not use its output alone for fabrication or safety decisions. Avoid publishing private documents or their extracted text.

This project was built with AI assistance. The owner should review the code, tests, and extracted fields before using or publishing it.
