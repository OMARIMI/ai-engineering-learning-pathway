# Module 10 capstone: Engineering Revision Audit

**Status:** revision comparison and human evidence review milestones; not a finished capstone.

Compare two local PDF versions using the Inspector's explicit text extraction. Output groups candidate dimensions, materials, and tolerances by category and visible label, with values, pages, and supporting text from each document. This is a review aid, not engineering certification.

## Run

From the project root with the existing Python environment:

```powershell
.\.venv\Scripts\python.exe -m capstone sample\revision_before.pdf sample\revision_after.pdf --out comparison.json
.\.venv\Scripts\python.exe -m capstone.review comparison.json --before sample\revision_before.pdf --after sample\revision_after.pdf --out reviewed_comparison.json
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

The PDFs are fictional and have selectable text. Regenerate them with `python -m sample.make_revision_pair`. For scanned pages, use `--ocr` with local Tesseract; `--ocr --auto-deskew` enables the experimental tilt detector. No hosted API or key is required.

The review command shows each candidate's value, page, and supporting text for both versions. Open both PDFs. Type `c` only if the **visible evidence** matches; `r` rejects a candidate; Enter leaves it unresolved. Confirmation and rejection require a note. `evidence_confirmed` means a human checked the transcription, **not** engineering approval. The command checks both PDF hashes against the comparison and records a hash of that comparison. It refuses to overwrite an existing review file. Use a new output name for another review. `sample/revision_review_unresolved.json` demonstrates the safe default: zero confirmations and three unresolved findings.

## Statuses

| Status | Meaning |
| --- | --- |
| `candidate_change` | One entry under the same label in each version, with different literal values. Requires review. |
| `same_value` | Same literal value under the same label. OCR entries still require review. |
| `one_sided_evidence` | Label appeared in only one version. This is **not** proof of addition or removal. |
| `ambiguous_label` | More than one candidate has the same label in one version. No pairing is invented. |
| `unlabeled_evidence` | A value lacks a usable label. No pairing is invented. |

## Architecture and limits

`inspector.inspect_pdf` extracts text or optional OCR. `capstone.compare_results` derives literal labels and compares matching category and label pairs. JSON records both source entries and review flags. `capstone.review` stores a separate human evidence record. Missing or ambiguous data stays unpaired. The method does not understand drawing geometry, tables with broken OCR order, equivalent units, reworded labels, or semantic changes. A matching value does not prove the documents are otherwise identical. Check every candidate against both original PDFs before any design decision.

`sample/revision_comparison.json` shows the comparison and source hashes. Tests use generated PDFs, check that one-sided evidence is not called a removal, reject mismatched PDF hashes, and verify the review file preserves its inputs. The next milestone is evaluation on a verified set of version pairs, including ambiguous labels and missed OCR fields.

Keep real PDFs, comparisons, and review JSON outside the public repository. This work was built with AI assistance and verified with local tests; the user should review every real-document conclusion.
