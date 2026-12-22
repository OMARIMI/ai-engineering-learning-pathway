"""Interactive review of a saved extraction JSON. No model or network calls."""

import argparse
import json
from pathlib import Path
import sys

from .extract import RATING_UNIT


CATEGORIES = ("dimensions", "materials", "tolerances", "model_numbers", "ratings", "warning_labels")


def _yes(answer: str) -> bool:
    return answer.strip().lower() in {"y", "yes"}


def review_result(source: dict, ask=input, show=print) -> dict:
    if not isinstance(source, dict) or not isinstance(source.get("fields"), dict):
        raise ValueError("Input must contain a fields object")
    count = source.get("page_count")
    if not isinstance(count, int) or isinstance(count, bool) or count < 1:
        raise ValueError("Input must contain a positive page_count")
    approved = {name: [] for name in CATEGORIES}
    rejected = []
    show("Open the original PDF and compare each value, label, and unit before approving.")
    for category in CATEGORIES:
        entries = source["fields"].get(category)
        if entries is None:
            continue
        if not isinstance(entries, list):
            raise ValueError(f"fields.{category} must be a list or null")
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError(f"fields.{category} contains an invalid candidate")
            value, page, evidence = (entry.get(k) for k in ("value", "page", "supporting_text"))
            if (not isinstance(value, str) or not value.strip()
                    or not isinstance(evidence, str) or not evidence.strip()
                    or not isinstance(page, int) or isinstance(page, bool)
                    or not 1 <= page <= count):
                raise ValueError(f"fields.{category} contains an invalid value, page, or evidence")
            show(f"\n{category} | page {page} | {value}\n  Evidence: {evidence}")
            if _yes(ask("Does this exactly match the PDF? [y/N]: ")):
                approved[category].append({**entry, "category": category,
                                           "review_status": "approved_by_user"})
            else:
                rejected.append({**entry, "category": category,
                                 "review_status": "rejected_by_user"})

    show("\nAdd a field you can read directly in the PDF. Leave category blank to finish.")
    while True:
        choice = ask("Category [d=dimension, m=material, t=tolerance, n=model, r=rating, w=warning, Enter=done]: ").strip().lower()
        if not choice:
            break
        category = {"d": "dimensions", "m": "materials", "t": "tolerances",
                    "n": "model_numbers", "r": "ratings", "w": "warning_labels"}.get(choice)
        if category is None:
            show("Choose d, m, t, n, r, w, or Enter.")
            continue
        label = ask("Label as printed (for example, Hole 1 diameter): ").strip()
        value = ask("Value exactly as shown (include unit if present): ").strip()
        page_text = ask(f"Page number [1-{count}]: ").strip()
        evidence = ask("Supporting text you checked in the PDF: ").strip()
        if not label or not value or not evidence or value not in evidence or not page_text.isdecimal() \
                or not 1 <= int(page_text) <= count:
            show("Incomplete entry, invalid page, or evidence missing the value; nothing added.")
            continue
        unit_match = RATING_UNIT.search(value) if category == "ratings" else None
        if category == "ratings" and not unit_match:
            show("Rating needs a visible unit; nothing added.")
            continue
        if not _yes(ask(f"Confirm {label}: {value} on page {page_text}? [y/N]: ")):
            show("Entry skipped.")
            continue
        record = {"label": label, "value": value,
                  "category": category, "page": int(page_text),
                  "supporting_text": evidence, "method": "manual_transcription",
                  "confidence": None, "review_status": "entered_by_user"}
        if unit_match:
            record["unit"] = unit_match.group()
        approved[category].append(record)

    return {"source_file": source.get("source_file"), "page_count": count,
            "reviewed_page": source.get("reviewed_page"),
            "review_status": "user_review_recorded",
            "fields": {name: items or None for name, items in approved.items()},
            "rejected_candidates": rejected,
            "unclear_fields": source.get("unclear_fields", []),
            "warnings": ["User-entered and approved values require checking against the original PDF; this tool cannot verify them."]}


def main() -> int:
    parser = argparse.ArgumentParser(description="Review saved inspector JSON against the original PDF")
    parser.add_argument("input", type=Path, help="Saved candidate JSON")
    parser.add_argument("--out", required=True, type=Path, help="New reviewed JSON path")
    args = parser.parse_args()
    try:
        if args.input.resolve() == args.out.resolve():
            raise ValueError("Output must differ from input; original candidates are preserved")
        source = json.loads(args.input.read_text(encoding="utf-8"))
        result = review_result(source)
        args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Saved review to {args.out}")
    except (OSError, ValueError, EOFError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
