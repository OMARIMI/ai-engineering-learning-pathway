"""Compare fixed OCR settings on identical synthetic scans and ground truth."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys

import pymupdf

from evaluation.evaluate import evaluate
from inspector import inspect_pdf
from inspector.ocr import find_tesseract


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "evaluation" / "manifest.json"
SETTINGS = (("baseline", 200, 6), ("sparse_text", 200, 11),
            ("higher_resolution", 300, 6))


def dataset_hash(manifest_path: Path) -> str:
    """Fingerprint manifest and ordered sample bytes to detect changed inputs."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cases = manifest.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("Manifest must have nonempty cases")
    digest = hashlib.sha256(manifest_path.read_bytes())
    for case in cases:
        relative = Path(case["file"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Case paths must stay inside the evaluation folder")
        source = manifest_path.parent / relative
        digest.update(relative.as_posix().encode("utf-8"))
        digest.update(source.read_bytes())
    return digest.hexdigest()


def compare(manifest_path: Path = MANIFEST, inspect=inspect_pdf) -> dict:
    settings_results = {}
    for name, dpi, psm in SETTINGS:
        def run(pdf, use_ocr):
            return inspect(pdf, use_ocr=use_ocr, ocr_dpi=dpi, ocr_psm=psm)
        settings_results[name] = {
            "settings": {"dpi": dpi, "psm": psm},
            "evaluation": evaluate(manifest_path, inspect=run),
        }
    baseline_cases = {x["file"]: x["exact_match"] for x in
                      settings_results["baseline"]["evaluation"]["cases"]}
    for name, item in settings_results.items():
        cases = item["evaluation"]["cases"]
        item["paired_changes"] = {
            "gained": [x["file"] for x in cases if x["exact_match"] and not baseline_cases[x["file"]]],
            "regressed": [x["file"] for x in cases if not x["exact_match"] and baseline_cases[x["file"]]],
        }
        conditions = sorted({x["condition"] for x in cases})
        item["by_condition"] = {c: {"exact": sum(x["exact_match"] for x in cases if x["condition"] == c),
                                    "total": sum(x["condition"] == c for x in cases)}
                                for c in conditions}
    exe = find_tesseract()
    version = None
    if exe:
        version = subprocess.run([exe, "--version"], capture_output=True, text=True,
                                 timeout=10, check=True).stdout.splitlines()[0]
    return {
        "research_question": "Do OCR page segmentation or render resolution improve exact extraction on rotated printed scans?",
        "hypothesis": "Higher resolution or sparse-text mode might recover more rotated cases without regressing clear cases.",
        "dataset_sha256": dataset_hash(manifest_path),
        "manifest": manifest_path.name,
        "environment": {"python": platform.python_version(), "pymupdf": pymupdf.VersionBind,
                        "tesseract": version, "platform": platform.platform()},
        "comparison": settings_results,
        "limitations": ["Synthetic printed image-only PDFs, five designs and four scan conditions.",
                        "Only exact category/value matches count; no human judgement of near misses.",
                        "Latency is machine-dependent and includes parsing, rendering and OCR.",
                        "This does not validate real drawings, faint handwriting, or safety-critical measurements."],
    }


def markdown_report(results: dict) -> str:
    lines = ["# Module 9 OCR experiment", "", "## Question", "",
             results["research_question"], "", "## Hypothesis", "",
             results["hypothesis"], "", "## Method", "",
             "The same 20 synthetic image-only PDFs and manifest are run through each fixed OCR setting.",
             "The parser and exact-match scoring stay unchanged. Results include case-level errors and timing.",
             f"Dataset SHA-256: `{results['dataset_sha256']}`", "",
             "| Setting | DPI | PSM | Exact cases | Rotated exact | Precision | Recall | Avg ms | p95 ms |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for name, item in results["comparison"].items():
        ev = item["evaluation"]
        rotated = item["by_condition"].get("rotated", {"exact": 0, "total": 0})
        lines.append(f"| {name} | {item['settings']['dpi']} | {item['settings']['psm']} | "
                     f"{ev['exact_match_cases']}/{ev['case_count']} | {rotated['exact']}/{rotated['total']} | "
                     f"{ev['field_precision']} | {ev['field_recall']} | "
                     f"{ev['average_elapsed_ms']} | {ev['p95_elapsed_ms']} |")
    lines.extend(["", "## Paired changes versus baseline", ""])
    for name, item in results["comparison"].items():
        if name == "baseline":
            continue
        gained = ", ".join(item["paired_changes"]["gained"]) or "none"
        regressed = ", ".join(item["paired_changes"]["regressed"]) or "none"
        lines.append(f"- {name}: gained {gained}; regressed {regressed}.")
    lines.extend(["", "## Interpretation", ""])
    best = max(results["comparison"].items(), key=lambda pair: (
        pair[1]["by_condition"].get("rotated", {}).get("exact", 0),
        pair[1]["evaluation"]["exact_match_cases"]))
    baseline = results["comparison"]["baseline"]
    if best[0] == "baseline":
        lines.append("Neither tested change improved the number of exact rotated cases over baseline.")
    else:
        lines.append(f"{best[0]} recovered the most rotated cases in this small synthetic set; "
                     "compare regressions and latency before changing production defaults.")
    lines.append(f"The baseline recovered {baseline['evaluation']['exact_match_cases']} of "
                 f"{baseline['evaluation']['case_count']} complete cases in this run.")
    lines.extend(["", "## Limits", ""])
    lines.extend(f"- {item}" for item in results["limitations"])
    lines.extend(["", "Rerun with `python -m research.evaluate`; inspect `research/results.json` for every field.", ""])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Reproduce Module 9 local OCR settings comparison")
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--out", type=Path, default=Path(__file__).with_name("results.json"))
    parser.add_argument("--report", type=Path, default=Path(__file__).with_name("REPORT.md"))
    args = parser.parse_args()
    try:
        results = compare(args.manifest)
        args.out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        args.report.write_text(markdown_report(results), encoding="utf-8")
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        print(f"Experiment failed: {exc}", file=sys.stderr)
        return 1
    for name, item in results["comparison"].items():
        ev = item["evaluation"]
        print(f"{name}: {ev['exact_match_cases']}/{ev['case_count']} exact, "
              f"rotated {item['by_condition']['rotated']['exact']}/5, "
              f"avg {ev['average_elapsed_ms']} ms")
    print(f"Saved {args.out} and {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
