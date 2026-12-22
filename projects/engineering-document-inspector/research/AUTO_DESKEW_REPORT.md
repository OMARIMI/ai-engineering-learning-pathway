# Module 9: automatic tilt selection experiment

## Question and method

Can a pixel-only row alignment test select rotation before OCR without damaging clear scans?

At 72 DPI, score dark-pixel horizontal row alignment for -4, 0, +4 degrees; choose zero when the best rotated score is less than 8% better. Then OCR at 200 DPI / PSM 6. No expected values or scan-condition labels are used to choose a rotation.

Dataset SHA-256: `cd65319fe4c89f101ab380d66045876239822fa13f40e89c9ab13f80c09e56bd`

## Result

| Setting | Exact cases | Precision | Recall | Average ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| No rotation | 17/20 | 0.958 | 0.958 | 840.8 | 905.4 |
| Pixel-based selection | 19/20 | 0.99 | 0.99 | 867.7 | 923.5 |

Tilted scans selected for rotation: 4/5.
Other scans left unchanged: 15/15.
Gained exact cases: cases/mounting_plate_rotated.pdf, cases/steel_shaft_rotated.pdf.
Regressed exact cases: none.

## Interpretation

The detector improved exact matches on this exploratory synthetic set. Keep automatic deskew optional until it passes a separate held-out set of real scans.

## Limits

- The fixed angle candidates and threshold were explored using this same synthetic dataset: this is not held-out validation.
- Only five synthetic designs and a single 4-degree tilt magnitude were tested.
- Line-heavy real drawings, faint scans and different rotations may fool the alignment score.
- OCR candidates remain unverified; review every measurement against its source image.

Run `python -m research.auto_deskew` to repeat this local experiment.
