# Module 9: OCR reliability experiment

Research question: do Tesseract page segmentation or render resolution improve exact extraction on rotated printed scans?

The hypothesis is that 300 DPI or sparse-text segmentation (PSM 11) improves rotated scans without losing clear cases. The **same 20 synthetic image-only PDFs** and fixed expected-value manifest are evaluated three times. Only the OCR setting changes: baseline 200 DPI / PSM 6, sparse text 200 DPI / PSM 11, and high resolution 300 DPI / PSM 6. The extraction rules and exact-match scorer are identical. Each run measures complete-case match, field precision/recall, rotated-case match, latency, and paired regressions. A SHA-256 digest includes the manifest and all input PDFs so another run can confirm identical inputs.

## Reproduce

In the project root, with the existing environment and local Tesseract installed:

```powershell
.\.venv\Scripts\python.exe -m research.evaluate
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

Read [`REPORT.md`](REPORT.md) for the measured comparison and [`results.json`](results.json) for every case and field. Timing varies by machine. You can specify `--manifest`, `--out`, and `--report` to write elsewhere. This is entirely local and needs no API key.

## Result and next experiment

In the first run, baseline was 17/20 exact, sparse-text mode 16/20, and high resolution 16/20. Neither setting improved rotated-case accuracy. Keep baseline PSM 6 at 200 DPI for this synthetic dataset.

## Fixed rotation follow-up

```powershell
.\.venv\Scripts\python.exe -m research.deskew
```

The [rotation report](DESKEW_REPORT.md) compares no rotation, -4 degrees, and +4 degrees on **all** 20 samples; it never chooses an angle using the expected answers. On the first run, +4 degrees recovered all five tilted samples, but only 7/20 cases matched exactly overall. Blind rotation is therefore unsuitable as a default. The next experiment should estimate the page's text angle from image evidence before choosing whether to rotate, with a fallback that leaves uncertain pages unchanged. Neither experiment establishes performance on real drawings or faint handwriting.

AI assistance helped implement the experiment. The hypothesis, metrics, raw case-level results, and known limits are saved so the work can be checked and rerun.
