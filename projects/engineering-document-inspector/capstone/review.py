"""Human evidence check for a comparison, preserving original inputs."""

import argparse
import hashlib
import json
from pathlib import Path
import sys


def verify_sources(comparison: dict, before_pdf: Path, after_pdf: Path) -> None:
    hashes = comparison.get("source_sha256")
    if not isinstance(hashes, dict) or not all(isinstance(hashes.get(k), str)
                                               for k in ("before", "after")):
        raise ValueError("Comparison lacks PDF hashes; rerun python -m capstone first")
    for key, path in (("before", before_pdf), ("after", after_pdf)):
        if path.name != comparison.get(f"{key}_file"):
            raise ValueError(f"{key} PDF filename does not match comparison")
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != hashes[key]:
            raise ValueError(f"{key} PDF changed since comparison; regenerate candidates")


def review_result(comparison: dict, ask=input, show=print) -> dict:
    entries = comparison.get("comparisons")
    if not isinstance(entries, list):
        raise ValueError("Comparison must contain a comparisons list")
    show("Confirm only after checking both original PDFs. This records evidence, not design approval.")
    reviewed = []
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("status") not in {
            "candidate_change", "same_value", "one_sided_evidence",
            "ambiguous_label", "unlabeled_evidence"
        }:
            raise ValueError("Invalid comparison entry")
        item = dict(entry)
        values = (item.get("before") or []) + (item.get("after") or [])
        expected_review = item["status"] != "same_value" or any(
            x.get("method") == "ocr" for x in values)
        if item.get("review_required") is not expected_review:
            raise ValueError("Inconsistent review_required flag")
        item["decision"] = "not_reviewed"
        item["review_note"] = None
        if item.get("review_required"):
            show(f"\n{item['category']} / {item['label'] or '(unlabeled)'}: {item['status']}")
            for side in ("before", "after"):
                values = item.get(side) or []
                if not values:
                    show(f"  {side}: no candidate")
                for value in values:
                    show(f"  {side} page {value.get('page')}: {value.get('value')} | {value.get('supporting_text')}")
            while True:
                choice = ask("c=confirm visible evidence, r=reject candidate, Enter=unresolved: ").strip().lower()
                if choice in ("", "c", "r"):
                    break
                show("Type c, r, or press Enter.")
            if choice:
                note = ask("Review note (what you checked): ").strip()
                if not note:
                    show("No note entered; left unresolved.")
                    item["decision"] = "unresolved"
                else:
                    item["decision"] = "evidence_confirmed" if choice == "c" else "candidate_rejected"
                    item["review_note"] = note
            else:
                item["decision"] = "unresolved"
        reviewed.append(item)
    return {
        "before_file": comparison["before_file"],
        "after_file": comparison["after_file"],
        "source_sha256": comparison["source_sha256"],
        "comparisons": reviewed,
        "warning": "Evidence confirmation is a human transcription check, not engineering approval. One-sided evidence is not proof of removal.",
    }


def review_file(comparison_path: Path, before_pdf: Path, after_pdf: Path,
                output_path: Path, ask=input, show=print) -> dict:
    if output_path.resolve() in {comparison_path.resolve(), before_pdf.resolve(), after_pdf.resolve()}:
        raise ValueError("Review output must differ from every input")
    if output_path.exists():
        raise FileExistsError(f"Review output already exists: {output_path}")
    source_bytes = comparison_path.read_bytes()
    comparison = json.loads(source_bytes)
    verify_sources(comparison, before_pdf, after_pdf)
    reviewed = review_result(comparison, ask=ask, show=show)
    reviewed["comparison_sha256"] = hashlib.sha256(source_bytes).hexdigest()
    with output_path.open("x", encoding="utf-8") as target:
        json.dump(reviewed, target, indent=2, ensure_ascii=False)
        target.write("\n")
    return reviewed


def main() -> int:
    parser = argparse.ArgumentParser(description="Review comparison evidence against both original PDFs")
    parser.add_argument("comparison", type=Path)
    parser.add_argument("--before", type=Path, required=True, help="Original before PDF")
    parser.add_argument("--after", type=Path, required=True, help="Original after PDF")
    parser.add_argument("--out", type=Path, required=True, help="New private review JSON; never overwrites")
    args = parser.parse_args()
    try:
        result = review_file(args.comparison, args.before, args.after, args.out)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    counts = {status: sum(x["decision"] == status for x in result["comparisons"])
              for status in ("evidence_confirmed", "candidate_rejected", "unresolved", "not_reviewed")}
    print(f"Saved {args.out} | {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
