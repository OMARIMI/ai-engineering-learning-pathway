# Module 9: separate synthetic holdout

## Method

Four new part sheets use different layouts, labels, materials, and sizes. Each is rasterized at 0, +4, -4, and +6 degrees (16 image-only PDFs). The detector code, candidate angles (-4/0/+4), 8% threshold, and OCR parser were unchanged from the earlier set. Only after extraction are values compared to the manifest.

Dataset SHA-256: `4aeb94f52a1b9774196b1b2f28f79506dbccb58ce0a1f1aa9bd55c4972fcb688`

| Setting | Exact cases | Precision | Recall | Average ms |
| --- | ---: | ---: | ---: | ---: |
| No rotation | 8/16 | 0.88 | 0.844 | 800.1 |
| Auto tilt selection | 12/16 | 0.935 | 0.896 | 845.1 |

## Angle decisions and exact cases

| Case | Actual tilt | Selected render rotation | Exact |
| --- | ---: | ---: | --- |
| vp-27_clear.pdf | 0 degrees | 0 degrees | yes |
| vp-27_plus4.pdf | 4 degrees | -4 degrees | yes |
| vp-27_minus4.pdf | -4 degrees | 4 degrees | yes |
| vp-27_plus6.pdf | 6 degrees | 0 degrees | no |
| mc-14_clear.pdf | 0 degrees | 0 degrees | yes |
| mc-14_plus4.pdf | 4 degrees | -4 degrees | yes |
| mc-14_minus4.pdf | -4 degrees | 4 degrees | yes |
| mc-14_plus6.pdf | 6 degrees | 0 degrees | no |
| pc-73_clear.pdf | 0 degrees | 0 degrees | yes |
| pc-73_plus4.pdf | 4 degrees | -4 degrees | yes |
| pc-73_minus4.pdf | -4 degrees | 4 degrees | yes |
| pc-73_plus6.pdf | 6 degrees | 0 degrees | no |
| te-52_clear.pdf | 0 degrees | 0 degrees | yes |
| te-52_plus4.pdf | 4 degrees | -4 degrees | yes |
| te-52_minus4.pdf | -4 degrees | 4 degrees | yes |
| te-52_plus6.pdf | 6 degrees | 0 degrees | no |

Gained: vp-27_minus4.pdf, mc-14_minus4.pdf, pc-73_plus4.pdf, pc-73_minus4.pdf.
Regressed: none.

## Interpretation

The unchanged detector improved exact matches on these separate synthetic layouts.
This is still computer-generated printed text. It does not establish accuracy on real engineering drawings or handwriting.
The +6 degree cases test an angle outside the detector's candidate list; inspect their errors rather than guessing values.

## Reproduce

Run `python -m research.holdout_generate` then `python -m research.holdout_eval`. Read `research/holdout_results.json` for field-level misses and unexpected values.
