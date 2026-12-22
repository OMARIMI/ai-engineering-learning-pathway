"""Measure exact candidate recovery against a synthetic scan manifest."""

import argparse
import json
from pathlib import Path
from time import perf_counter

from inspector import inspect_pdf


CATEGORIES = ("dimensions", "materials", "tolerances", "model_numbers", "ratings", "warning_labels")


def evaluate(manifest_path: Path, inspect=inspect_pdf) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cases = manifest.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("Manifest must have a nonempty cases list")
    scores = []
    totals = {"expected": 0, "found": 0, "correct": 0}
    durations = []
    for case in cases:
        relative = Path(case["file"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Case paths must stay inside the evaluation folder")
        pdf = (manifest_path.parent / relative).resolve()
        started = perf_counter()
        result = inspect(pdf, use_ocr=True)
        elapsed_ms = round((perf_counter() - started) * 1000, 1)
        durations.append(elapsed_ms)
        expected = case["expected"]
        matches = {}
        for category in CATEGORIES:
            truth = set(expected.get(category) or [])
            predictions = {entry["value"] for entry in (result["fields"].get(category) or [])}
            hits = truth & predictions
            totals["expected"] += len(truth)
            totals["found"] += len(predictions)
            totals["correct"] += len(hits)
            matches[category] = {"correct": sorted(hits), "missed": sorted(truth - predictions),
                                 "unexpected": sorted(predictions - truth)}
        scores.append({"file": relative.as_posix(), "part": case["part"],
                       "condition": case["condition"], "exact_match": all(
                           not v["missed"] and not v["unexpected"] for v in matches.values()),
                       "categories": matches, "warnings": result["warnings"],
                       "elapsed_ms": elapsed_ms})
    sorted_durations = sorted(durations)
    return {"case_count": len(scores), "exact_match_cases": sum(x["exact_match"] for x in scores),
            "field_precision": round(totals["correct"] / totals["found"], 3) if totals["found"] else None,
            "field_recall": round(totals["correct"] / totals["expected"], 3) if totals["expected"] else None,
            "field_totals": totals, "cases": scores,
            "average_elapsed_ms": round(sum(durations) / len(durations), 1),
            "p95_elapsed_ms": sorted_durations[max(0, (95 * len(durations) + 99) // 100 - 1)],
            "scope": "Synthetic printed scans only; does not establish handwriting or drawing-reading accuracy."}


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate local OCR on synthetic image-only PDFs")
    parser.add_argument("--manifest", type=Path, default=Path(__file__).with_name("manifest.json"))
    parser.add_argument("--out", type=Path, default=Path(__file__).with_name("results.json"))
    args = parser.parse_args()
    result = evaluate(args.manifest)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Exact cases: {result['exact_match_cases']}/{result['case_count']}")
    print(f"Field precision: {result['field_precision']} | recall: {result['field_recall']}")
    print(f"Average: {result['average_elapsed_ms']} ms | p95: {result['p95_elapsed_ms']} ms")
    print(f"Details: {args.out}")


if __name__ == "__main__":
    main()
