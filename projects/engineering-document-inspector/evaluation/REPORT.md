# Synthetic printed-scan evaluation

Run `python -m evaluation.evaluate` from the project root to regenerate `results.json`.

## Setup

- Five different synthetic part sheets: mounting plate, steel shaft, brass spacer, acrylic panel, and steel bracket.
- Four raster scan conditions per part: clear, dim, Gaussian blur, and 4-degree rotation.
- All 20 PDFs are image-only; OCR uses local Tesseract. Expected values are explicit in `manifest.json`.
- Matching is strict: `8mm` does not equal `8 mm`. Counts are per distinct value and category, so this is a limited text-recovery benchmark.

## Results

| Measure | Result |
| --- | ---: |
| Exact cases | 17 / 20 |
| Correct fields | 92 / 96 expected |
| Field precision | 0.958 |
| Field recall | 0.958 |
| Clear / dim / blurred cases | 15 / 15 exact |
| Rotated cases | 2 / 5 exact |
| Average OCR time per PDF on this run | 856.1 ms |
| 95th percentile OCR time on this run | 898.9 ms |

Rotation caused missed whitespace and wrong digits: `120 mm` was read as `420 mm` in one sheet and `12 mm` as `42mm` in another. Changing Tesseract's page setting from 11 to 6 improved exact matches from 16 to 17 on this synthetic set, but does not guarantee improvement on other documents. The parser rejects incomplete split tolerances rather than presenting `+/-` as a complete measurement. It does not silently repair uncertain OCR values.

These are clean computer-generated sheets with printed specifications, not real scans, handwritten entries, or geometric understanding tests. The timings are one local run, not a performance guarantee. The earlier faint handwritten worksheet remained incomplete. A person must check every candidate against the PDF before using it. Image-only engineering drawings are not reliably supported for interpreting geometry.
