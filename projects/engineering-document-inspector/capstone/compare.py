"""Compare explicit candidate values across two local engineering documents."""

from pathlib import Path
import hashlib

from inspector import inspect_pdf


CATEGORIES = ("dimensions", "materials", "tolerances")


def _label(entry: dict) -> str | None:
    label = entry.get("label")
    if label:
        return " ".join(label.casefold().split())
    evidence = entry.get("supporting_text", "")
    if ":" not in evidence:
        return None
    head = evidence.split(":", 1)[0].strip()
    return " ".join(head.casefold().split()) if head else None


def _groups(result: dict, category: str) -> tuple[dict[str, list[dict]], list[dict]]:
    grouped: dict[str, list[dict]] = {}
    unlabeled = []
    for entry in result["fields"].get(category) or []:
        label = _label(entry)
        if label:
            grouped.setdefault(label, []).append(entry)
        else:
            unlabeled.append(entry)
    return grouped, unlabeled


def compare_results(before: dict, after: dict) -> dict:
    """Use shared labels only; never infer that an absent OCR value was removed."""
    comparisons = []
    for category in CATEGORIES:
        left, left_unlabeled = _groups(before, category)
        right, right_unlabeled = _groups(after, category)
        for label in sorted(left.keys() | right.keys()):
            old = left.get(label, [])
            new = right.get(label, [])
            if len(old) > 1 or len(new) > 1:
                status = "ambiguous_label"
            elif old and new:
                status = "same_value" if old[0]["value"] == new[0]["value"] else "candidate_change"
            else:
                status = "one_sided_evidence"
            comparisons.append({"category": category, "label": label, "status": status,
                                "before": old or None, "after": new or None,
                                "review_required": status != "same_value" or any(
                                    x.get("method") == "ocr" for x in old + new)})
        if left_unlabeled or right_unlabeled:
            comparisons.append({"category": category, "label": None, "status": "unlabeled_evidence",
                                "before": left_unlabeled or None, "after": right_unlabeled or None,
                                "review_required": True})
    return {
        "before_file": before["source_file"], "after_file": after["source_file"],
        "before_page_count": before["page_count"], "after_page_count": after["page_count"],
        "comparisons": comparisons,
        "warnings": before.get("warnings", []) + after.get("warnings", []) + [
            "Changes are candidates. Check each source page; missing OCR text is not proof of removal."],
        "scope": "Explicit dimensions, materials and tolerances with matching labels; no geometric drawing comparison.",
    }


def compare_pdfs(before_path: str | Path, after_path: str | Path,
                 use_ocr: bool = False, auto_deskew: bool = False) -> dict:
    if auto_deskew and not use_ocr:
        raise ValueError("Auto deskew requires OCR")
    before = inspect_pdf(before_path, use_ocr=use_ocr, auto_deskew=auto_deskew)
    after = inspect_pdf(after_path, use_ocr=use_ocr, auto_deskew=auto_deskew)
    result = compare_results(before, after)
    result["source_sha256"] = {
        "before": hashlib.sha256(Path(before_path).read_bytes()).hexdigest(),
        "after": hashlib.sha256(Path(after_path).read_bytes()).hexdigest(),
    }
    return result
