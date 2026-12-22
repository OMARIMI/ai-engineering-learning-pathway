"""Score unchanged auto deskew on separate synthetic designs and tilts."""

import argparse
import json
from pathlib import Path

from .auto_deskew import compare_auto
from .holdout_generate import ROOT


def report(result: dict, manifest_path: Path) -> str:
    baseline, automatic = result["baseline"], result["automatic"]
    cases = {x["file"]: x for x in automatic["cases"]}
    decisions = result["decisions"]
    lines = ["# Module 9: separate synthetic holdout", "", "## Method", "",
             "Four new part sheets use different layouts, labels, materials, and sizes. Each is rasterized "
             "at 0, +4, -4, and +6 degrees (16 image-only PDFs). The detector code, candidate "
             "angles (-4/0/+4), 8% threshold, and OCR parser were unchanged from the earlier set. "
             "Only after extraction are values compared to the manifest.", "",
             f"Dataset SHA-256: `{result['dataset_sha256']}`", "",
             "| Setting | Exact cases | Precision | Recall | Average ms |",
             "| --- | ---: | ---: | ---: | ---: |",
             f"| No rotation | {baseline['exact_match_cases']}/{baseline['case_count']} | "
             f"{baseline['field_precision']} | {baseline['field_recall']} | {baseline['average_elapsed_ms']} |",
             f"| Auto tilt selection | {automatic['exact_match_cases']}/{automatic['case_count']} | "
             f"{automatic['field_precision']} | {automatic['field_recall']} | {automatic['average_elapsed_ms']} |",
             "", "## Angle decisions and exact cases", "",
             "| Case | Actual tilt | Selected render rotation | Exact |",
             "| --- | ---: | ---: | --- |"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    actual = {x["file"]: x["angle"] for x in manifest["cases"]}
    for item in decisions:
        case = item["file"]
        lines.append(f"| {case} | {actual[case]} degrees | {item['selected_rotation']} degrees | "
                     f"{'yes' if cases[case]['exact_match'] else 'no'} |")
    lines += ["", f"Gained: {', '.join(result['paired_changes']['gained']) or 'none'}.",
              f"Regressed: {', '.join(result['paired_changes']['regressed']) or 'none'}.",
              "", "## Interpretation", ""]
    if automatic["exact_match_cases"] > baseline["exact_match_cases"]:
        lines.append("The unchanged detector improved exact matches on these separate synthetic layouts.")
    else:
        lines.append("The unchanged detector did not improve exact matches on these separate synthetic layouts.")
    lines += ["This is still computer-generated printed text. It does not establish accuracy on real engineering drawings or handwriting.",
              "The +6 degree cases test an angle outside the detector's candidate list; inspect their errors rather than guessing values.",
              "", "## Reproduce", "",
              "Run `python -m research.holdout_generate` then `python -m research.holdout_eval`. "
              "Read `research/holdout_results.json` for field-level misses and unexpected values.", ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate fixed detector on new synthetic sheets")
    parser.add_argument("--manifest", type=Path, default=ROOT / "manifest.json")
    parser.add_argument("--out", type=Path, default=Path(__file__).with_name("holdout_results.json"))
    parser.add_argument("--report", type=Path, default=Path(__file__).with_name("HOLDOUT_REPORT.md"))
    args = parser.parse_args()
    if not args.manifest.is_file():
        parser.error("Generate the holdout set first: python -m research.holdout_generate")
    result = compare_auto(args.manifest)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    args.report.write_text(report(result, args.manifest), encoding="utf-8")
    print(f"Baseline {result['baseline']['exact_match_cases']}/{result['baseline']['case_count']}; "
          f"auto {result['automatic']['exact_match_cases']}/{result['automatic']['case_count']}")
    print(f"Gained {len(result['paired_changes']['gained'])}; regressed {len(result['paired_changes']['regressed'])}")
    print(f"Saved {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
