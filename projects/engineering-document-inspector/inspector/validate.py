"""Check Inspector JSON structure and internal evidence consistency."""

import argparse
import json
from pathlib import Path
import sys


CATEGORIES = ("dimensions", "materials", "tolerances", "model_numbers", "ratings", "warning_labels")


def validate_result(result: dict) -> list[str]:
    errors: list[str] = []
    if not isinstance(result, dict):
        return ["Root must be a JSON object"]
    count = result.get("page_count")
    if not isinstance(count, int) or isinstance(count, bool) or count < 1:
        errors.append("page_count must be a positive integer")
    if not isinstance(result.get("source_file"), str) or not result["source_file"].strip():
        errors.append("source_file must be a nonempty string")
    fields = result.get("fields")
    if not isinstance(fields, dict):
        return errors + ["fields must be a JSON object"]
    for category in CATEGORIES:
        if category not in fields:
            errors.append(f"Missing category: {category}")
            continue
        entries = fields[category]
        if entries is None:
            continue
        if not isinstance(entries, list):
            errors.append(f"fields.{category} must be a list or null")
            continue
        for index, entry in enumerate(entries):
            place = f"fields.{category}[{index}]"
            if not isinstance(entry, dict):
                errors.append(f"{place} must be an object")
                continue
            value, evidence, page = (entry.get(k) for k in ("value", "supporting_text", "page"))
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{place}.value must be nonempty text")
            if not isinstance(evidence, str) or not evidence.strip():
                errors.append(f"{place}.supporting_text must be nonempty text")
            elif isinstance(value, str) and value.strip() not in evidence:
                errors.append(f"{place}.value is absent from supporting_text")
            if (not isinstance(page, int) or isinstance(page, bool) or
                    not isinstance(count, int) or isinstance(count, bool) or not 1 <= page <= count):
                errors.append(f"{place}.page is outside the document")
            confidence = entry.get("confidence", "missing")
            if confidence == "missing":
                errors.append(f"{place}.confidence is required (null if unmeasured)")
            elif confidence is not None and (isinstance(confidence, bool) or
                    not isinstance(confidence, (float, int)) or not 0 <= confidence <= 1):
                errors.append(f"{place}.confidence must be null or a number from 0 to 1")
            if entry.get("category", category) != category:
                errors.append(f"{place}.category does not match its field group")
            if category == "ratings":
                unit = entry.get("unit")
                if not isinstance(unit, str) or not unit.strip() or not isinstance(value, str) or unit not in value:
                    errors.append(f"{place}.unit must be visible in the value")
    for name in ("warnings", "unclear_fields"):
        entries = result.get(name)
        if not isinstance(entries, list) or any(not isinstance(x, str) for x in entries):
            errors.append(f"{name} must be a list of strings")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Inspector JSON structure and internal evidence")
    parser.add_argument("json_file", type=Path)
    args = parser.parse_args()
    try:
        errors = validate_result(json.loads(args.json_file.read_text(encoding="utf-8")))
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if errors:
        for error in errors:
            print(f"INVALID: {error}", file=sys.stderr)
        return 1
    print("VALID structure and evidence consistency (source image still needs review)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
