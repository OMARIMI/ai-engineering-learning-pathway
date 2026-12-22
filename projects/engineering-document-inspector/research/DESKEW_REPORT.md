# Module 9: fixed rotation experiment

## Question and hypothesis

Does a fixed image rotation improve exact OCR extraction on the same 20 scans?

Reversing the 4-degree tilt may recover rotated sheets, but a fixed correction may damage unrotated sheets.

## Method

Render each PDF page at 200 DPI with PyMuPDF matrix rotation, then use unchanged Tesseract PSM 6 and extraction rules. Apply each angle to every case. Ground truth is used only for scoring.

Dataset SHA-256: `cd65319fe4c89f101ab380d66045876239822fa13f40e89c9ab13f80c09e56bd`

## Results

| Render rotation | Exact cases | Rotated exact | Clear exact | Precision | Recall | Avg ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 degrees | 17/20 | 2/5 | 5/5 | 0.958 | 0.958 | 854.2 |
| -4 degrees | 4/20 | 0/5 | 2/5 | 0.643 | 0.469 | 848.4 |
| 4 degrees | 7/20 | 5/5 | 1/5 | 0.882 | 0.625 | 845.2 |

## Paired gains and regressions versus zero rotation

- -4 degrees: gained none; regressed cases/mounting_plate_clear.pdf, cases/mounting_plate_dim.pdf, cases/mounting_plate_blurred.pdf, cases/steel_shaft_clear.pdf, cases/steel_shaft_dim.pdf, cases/steel_shaft_blurred.pdf, cases/brass_spacer_clear.pdf, cases/brass_spacer_dim.pdf, cases/brass_spacer_blurred.pdf, cases/acrylic_panel_dim.pdf, cases/acrylic_panel_rotated.pdf, cases/steel_bracket_dim.pdf, cases/steel_bracket_rotated.pdf.
- 4 degrees: gained cases/mounting_plate_rotated.pdf, cases/steel_shaft_rotated.pdf, cases/brass_spacer_rotated.pdf; regressed cases/mounting_plate_clear.pdf, cases/mounting_plate_dim.pdf, cases/steel_shaft_clear.pdf, cases/steel_shaft_dim.pdf, cases/steel_shaft_blurred.pdf, cases/brass_spacer_clear.pdf, cases/brass_spacer_dim.pdf, cases/brass_spacer_blurred.pdf, cases/acrylic_panel_dim.pdf, cases/acrylic_panel_blurred.pdf, cases/steel_bracket_clear.pdf, cases/steel_bracket_dim.pdf, cases/steel_bracket_blurred.pdf.

## Conclusion

A fixed rotation did not improve overall exact matches on this set. Keep the original setting.
The +4-degree render recovered more tilted cases, but blindly rotating every page damaged originally readable pages. This is not an automatic deskew method. The angle sign follows PyMuPDF's render coordinate system and should not be assumed for other image tools.

## Limits

- Synthetic printed sheets have one known 4-degree rotation magnitude.
- Fixed rotation is not an automatic angle detector or a general deskew algorithm.
- No claims about real engineering drawings or handwriting; verify measurements by eye.

Run `python -m research.deskew` from the project root to reproduce.
