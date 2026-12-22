"""Run the first capstone milestone from PowerShell."""

import argparse
import json
from pathlib import Path
import sys

from .compare import compare_pdfs


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare two local engineering PDF versions")
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--ocr", action="store_true", help="OCR pages without selectable text")
    parser.add_argument("--auto-deskew", action="store_true", help="Experimental tilt detection; requires --ocr")
    parser.add_argument("--out", type=Path, help="Optional JSON file; otherwise print to console")
    args = parser.parse_args()
    try:
        result = compare_pdfs(args.before, args.after, use_ocr=args.ocr,
                              auto_deskew=args.auto_deskew)
        output = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
        if args.out:
            args.out.write_text(output, encoding="utf-8")
        else:
            print(output, end="")
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
