# Module 10 capstone: Engineering Revision Audit

**Status:** first milestone, not a finished capstone.

Compare two local PDF versions using the Inspector's explicit text extraction. The output groups candidate dimensions, materials, and tolerances by category and visible label, with the value, page, and supporting text from each document. This is a review aid; it does not certify an engineering change.

## Run

From the project root with the existing Python environment:

```powershell
.\.venv\Scripts\python.exe -m capstone sample\revision_before.pdf sample\revision_after.pdf --out comparison.json
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

The included PDFs are fictional and have selectable text. To regenerate them, run `python -m sample.make_revision_pair`. For scanned pages, use `--ocr` with local Tesseract; `--ocr --auto-deskew` enables the experimental tilt detector. No hosted API or key is required.

## Statuses

| Status | Meaning |
| --- | --- |
| `candidate_change` | One entry under the same label in each version, with different literal values. Requires review. |
| `same_value` | Same literal value under the same label. OCR entries still require review. |
| `one_sided_evidence` | Label appeared in only one version. This is **not** proof that a part or requirement was added or removed. |
| `ambiguous_label` | More than one candidate has the same label in one version. No pairing is invented. |
| `unlabeled_evidence` | A value lacks a usable label. No pairing is invented. |

## Architecture and limits

`inspector.inspect_pdf` extracts text or optional OCR → `capstone.compare_results` derives literal labels → only matching category and label pairs are compared → JSON records both source entries and review flags. Missing or ambiguous data stays unpaired. The method does not understand drawing geometry, tables with broken OCR order, equivalent units, reworded labels, or semantic changes. A matching value does not prove the documents are otherwise identical. Check every candidate against both original PDFs before any design decision.

`sample/revision_comparison.json` shows the first milestone output. Tests use generated PDFs and check that one-sided evidence is not called a removal. The next capstone milestone is an interactive approval/rejection workflow that records a human's decision without rewriting the source documents.

Keep real PDFs and their comparison JSON outside the public repository. This work was built with AI assistance and verified with local tests; the user should review every real-document conclusion.
