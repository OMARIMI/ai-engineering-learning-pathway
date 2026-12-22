"""Compare blind fixed page rotations without using ground truth to select a setting."""

import argparse
import json
from pathlib import Path
import sys

from evaluation.evaluate import evaluate
from inspector import inspect_pdf
from .evaluate import MANIFEST, dataset_hash


ROTATIONS = (0, -4, 4)


def compare_rotations(manifest_path: Path = MANIFEST, inspect=inspect_pdf) -> dict:
    runs = {}
    for angle in ROTATIONS:
        def run(pdf, use_ocr):
            return inspect(pdf, use_ocr=use_ocr, ocr_rotation=angle)
        result = evaluate(manifest_path, inspect=run)
        runs[str(angle)] = {
            "angle_degrees": angle,
            "evaluation": result,
            "by_condition": {condition: {
                "exact": sum(c["exact_match"] for c in result["cases"] if c["condition"] == condition),
                "total": sum(c["condition"] == condition for c in result["cases"]),
            } for condition in sorted({c["condition"] for c in result["cases"]})},
        }
    baseline = {case["file"]: case["exact_match"] for case in runs["0"]["evaluation"]["cases"]}
    for run in runs.values():
        cases = run["evaluation"]["cases"]
        run["paired_changes"] = {
            "gained": [c["file"] for c in cases if c["exact_match"] and not baseline[c["file"]]],
            "regressed": [c["file"] for c in cases if not c["exact_match"] and baseline[c["file"]]],
        }
    return {
        "question": "Does a fixed image rotation improve exact OCR extraction on the same 20 scans?",
        "hypothesis": "Reversing the 4-degree tilt may recover rotated sheets, but a fixed correction may damage unrotated sheets.",
        "method": "Render each PDF page at 200 DPI with PyMuPDF matrix rotation, then use unchanged Tesseract PSM 6 and extraction rules. Apply each angle to every case. Ground truth is used only for scoring.",
        "dataset_sha256": dataset_hash(manifest_path),
        "manifest": manifest_path.name,
        "runs": runs,
        "limitations": ["Synthetic printed sheets have one known 4-degree rotation magnitude.",
                        "Fixed rotation is not an automatic angle detector or a general deskew algorithm.",
                        "No claims about real engineering drawings or handwriting; verify measurements by eye."],
    }


def markdown_report(results: dict) -> str:
    lines = ["# Module 9: fixed rotation experiment", "", "## Question and hypothesis", "",
             results["question"], "", results["hypothesis"], "", "## Method", "",
             results["method"], "", f"Dataset SHA-256: `{results['dataset_sha256']}`", "",
             "## Results", "",
             "| Render rotation | Exact cases | Rotated exact | Clear exact | Precision | Recall | Avg ms |",
             "| ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for angle, run in results["runs"].items():
        ev = run["evaluation"]
        rotated = run["by_condition"].get("rotated", {"exact": 0, "total": 0})
        clear = run["by_condition"].get("clear", {"exact": 0, "total": 0})
        lines.append(f"| {angle} degrees | {ev['exact_match_cases']}/{ev['case_count']} | "
                     f"{rotated['exact']}/{rotated['total']} | {clear['exact']}/{clear['total']} | "
                     f"{ev['field_precision']} | {ev['field_recall']} | {ev['average_elapsed_ms']} |")
    lines += ["", "## Paired gains and regressions versus zero rotation", ""]
    for angle, run in results["runs"].items():
        if angle == "0":
            continue
        changes = run["paired_changes"]
        lines.append(f"- {angle} degrees: gained {', '.join(changes['gained']) or 'none'}; "
                     f"regressed {', '.join(changes['regressed']) or 'none'}.")
    lines += ["", "## Conclusion", ""]
    baseline = results["runs"]["0"]["evaluation"]["exact_match_cases"]
    best = max((run["evaluation"]["exact_match_cases"] for run in results["runs"].values()))
    if best <= baseline:
        lines.append("A fixed rotation did not improve overall exact matches on this set. Keep the original setting.")
    else:
        lines.append("At least one fixed rotation improved overall exact matches on this set. Check paired regressions before changing defaults.")
    rotated_baseline = results["runs"]["0"]["by_condition"].get("rotated", {}).get("exact", 0)
    rotated_plus = results["runs"]["4"]["by_condition"].get("rotated", {}).get("exact", 0)
    if rotated_plus > rotated_baseline:
        lines.append("The +4-degree render recovered more tilted cases, but blindly rotating every page "
                     "damaged originally readable pages. This is not an automatic deskew method. "
                     "The angle sign follows PyMuPDF's render coordinate system and should not be "
                     "assumed for other image tools.")
    lines += ["", "## Limits", ""] + [f"- {limit}" for limit in results["limitations"]]
    lines += ["", "Run `python -m research.deskew` from the project root to reproduce.", ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare fixed OCR render rotations")
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--out", type=Path, default=Path(__file__).with_name("deskew_results.json"))
    parser.add_argument("--report", type=Path, default=Path(__file__).with_name("DESKEW_REPORT.md"))
    args = parser.parse_args()
    try:
        results = compare_rotations(args.manifest)
        args.out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        args.report.write_text(markdown_report(results), encoding="utf-8")
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        print(f"Experiment failed: {exc}", file=sys.stderr)
        return 1
    for angle, run in results["runs"].items():
        ev = run["evaluation"]
        print(f"{angle} degrees: {ev['exact_match_cases']}/{ev['case_count']} exact; "
              f"rotated {run['by_condition']['rotated']['exact']}/5; "
              f"average {ev['average_elapsed_ms']} ms")
    print(f"Saved {args.out} and {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
