"""Evaluate pixel-based angle selection against the unchanged OCR baseline."""

import argparse
import json
from pathlib import Path
import sys

from evaluation.evaluate import evaluate
from inspector import inspect_pdf
from .evaluate import MANIFEST, dataset_hash


def compare_auto(manifest_path: Path = MANIFEST, inspect=inspect_pdf) -> dict:
    baseline = evaluate(manifest_path, inspect=lambda path, use_ocr:
                        inspect(path, use_ocr=use_ocr))
    decisions: dict[str, int] = {}

    def inspect_with_detector(path, use_ocr):
        result = inspect(path, use_ocr=use_ocr, auto_deskew=True)
        pages = result.get("deskew_pages", [])
        decisions[path.name] = pages[0]["rotation"] if pages else 0
        return result

    automatic = evaluate(manifest_path, inspect=inspect_with_detector)
    before = {case["file"]: case["exact_match"] for case in baseline["cases"]}
    paired = {"gained": [c["file"] for c in automatic["cases"] if c["exact_match"] and not before[c["file"]]],
              "regressed": [c["file"] for c in automatic["cases"] if not c["exact_match"] and before[c["file"]]]}
    decisions_by_case = [{"file": case["file"], "condition": case["condition"],
                          "selected_rotation": decisions[Path(case["file"]).name]}
                         for case in automatic["cases"]]
    return {
        "question": "Can a pixel-only row alignment test select rotation before OCR without damaging clear scans?",
        "hypothesis": "Conservatively rotate tilted pages and leave readable pages unchanged.",
        "method": "At 72 DPI, score dark-pixel horizontal row alignment for -4, 0, +4 degrees; choose zero when the best rotated score is less than 8% better. Then OCR at 200 DPI / PSM 6. No expected values or scan-condition labels are used to choose a rotation.",
        "dataset_sha256": dataset_hash(manifest_path),
        "manifest": manifest_path.name,
        "baseline": baseline,
        "automatic": automatic,
        "decisions": decisions_by_case,
        "paired_changes": paired,
        "limitations": ["The fixed angle candidates and threshold were explored using this same synthetic dataset: this is not held-out validation.",
                        "Only five synthetic designs and a single 4-degree tilt magnitude were tested.",
                        "Line-heavy real drawings, faint scans and different rotations may fool the alignment score.",
                        "OCR candidates remain unverified; review every measurement against its source image."],
    }


def markdown_report(result: dict) -> str:
    baseline, automatic = result["baseline"], result["automatic"]
    decisions = result["decisions"]
    rotated = [x for x in decisions if x["condition"] == "rotated"]
    unrotated = [x for x in decisions if x["condition"] != "rotated"]
    lines = ["# Module 9: automatic tilt selection experiment", "", "## Question and method", "",
             result["question"], "", result["method"], "",
             f"Dataset SHA-256: `{result['dataset_sha256']}`", "",
             "## Result", "",
             "| Setting | Exact cases | Precision | Recall | Average ms | p95 ms |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for name, ev in (("No rotation", baseline), ("Pixel-based selection", automatic)):
        lines.append(f"| {name} | {ev['exact_match_cases']}/{ev['case_count']} | "
                     f"{ev['field_precision']} | {ev['field_recall']} | "
                     f"{ev['average_elapsed_ms']} | {ev['p95_elapsed_ms']} |")
    lines += ["", f"Tilted scans selected for rotation: {sum(x['selected_rotation'] != 0 for x in rotated)}/{len(rotated)}.",
              f"Other scans left unchanged: {sum(x['selected_rotation'] == 0 for x in unrotated)}/{len(unrotated)}.",
              f"Gained exact cases: {', '.join(result['paired_changes']['gained']) or 'none'}.",
              f"Regressed exact cases: {', '.join(result['paired_changes']['regressed']) or 'none'}.", "",
              "## Interpretation", ""]
    if automatic["exact_match_cases"] > baseline["exact_match_cases"]:
        lines.append("The detector improved exact matches on this exploratory synthetic set. "
                     "Keep automatic deskew optional until it passes a separate held-out set of real scans.")
    else:
        lines.append("The detector did not improve exact matches. Leave the default unchanged.")
    lines += ["", "## Limits", ""] + [f"- {limit}" for limit in result["limitations"]]
    lines += ["", "Run `python -m research.auto_deskew` to repeat this local experiment.", ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Reproduce automatic deskew comparison")
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--out", type=Path, default=Path(__file__).with_name("auto_deskew_results.json"))
    parser.add_argument("--report", type=Path, default=Path(__file__).with_name("AUTO_DESKEW_REPORT.md"))
    args = parser.parse_args()
    try:
        result = compare_auto(args.manifest)
        args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        args.report.write_text(markdown_report(result), encoding="utf-8")
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        print(f"Experiment failed: {exc}", file=sys.stderr)
        return 1
    print(f"Baseline {result['baseline']['exact_match_cases']}/{result['baseline']['case_count']} exact; "
          f"automatic {result['automatic']['exact_match_cases']}/{result['automatic']['case_count']} exact")
    print(f"Gains: {len(result['paired_changes']['gained'])}; regressions: {len(result['paired_changes']['regressed'])}")
    print(f"Saved {args.out} and {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
