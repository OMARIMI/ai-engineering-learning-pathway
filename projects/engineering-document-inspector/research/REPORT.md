# Module 9 OCR experiment

## Question

Do OCR page segmentation or render resolution improve exact extraction on rotated printed scans?

## Hypothesis

Higher resolution or sparse-text mode might recover more rotated cases without regressing clear cases.

## Method

The same 20 synthetic image-only PDFs and manifest are run through each fixed OCR setting.
The parser and exact-match scoring stay unchanged. Results include case-level errors and timing.
Dataset SHA-256: `cd65319fe4c89f101ab380d66045876239822fa13f40e89c9ab13f80c09e56bd`

| Setting | DPI | PSM | Exact cases | Rotated exact | Precision | Recall | Avg ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 200 | 6 | 17/20 | 2/5 | 0.958 | 0.958 | 850.9 | 884.7 |
| sparse_text | 200 | 11 | 16/20 | 1/5 | 0.937 | 0.927 | 946.1 | 993.7 |
| higher_resolution | 300 | 6 | 16/20 | 2/5 | 0.938 | 0.938 | 1334.3 | 1411.0 |

## Paired changes versus baseline

- sparse_text: gained none; regressed cases/steel_bracket_rotated.pdf.
- higher_resolution: gained none; regressed cases/steel_bracket_blurred.pdf.

## Interpretation

Neither tested change improved the number of exact rotated cases over baseline.
The baseline recovered 17 of 20 complete cases in this run.

## Limits

- Synthetic printed image-only PDFs, five designs and four scan conditions.
- Only exact category/value matches count; no human judgement of near misses.
- Latency is machine-dependent and includes parsing, rendering and OCR.
- This does not validate real drawings, faint handwriting, or safety-critical measurements.

Rerun with `python -m research.evaluate`; inspect `research/results.json` for every field.
