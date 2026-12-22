"""Command line entry point."""

import argparse
import json
from pathlib import Path
import sys
from time import perf_counter

from .extract import inspect_pdf
from .image_input import inspect_image, IMAGE_SUFFIXES
from .vision import inspect_vision_page


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Extract candidate fields from selectable PDF text."
    )
    parser.add_argument("pdf", type=Path, help="One local PDF, PNG, or JPEG to inspect")
    parser.add_argument("--out", type=Path, help="Optional JSON output file")
    parser.add_argument(
        "--ocr", action="store_true", help="OCR image-only pages with local Tesseract"
    )
    parser.add_argument(
        "--show-ocr-text",
        action="store_true",
        help="Include raw OCR text for local review (requires --ocr)",
    )
    parser.add_argument("--vision", action="store_true", help="Review one PDF page with local Ollama vision")
    parser.add_argument("--page", type=int, default=1, help="One-based page for --vision (default: 1)")
    parser.add_argument("--crop-top", type=float, help="Fraction of page height to show from top (0 to 1, --vision only)")
    parser.add_argument("--model", default="qwen3-vl:4b-instruct", help="Local Ollama vision model")
    parser.add_argument("--include-text", action="store_true", help="Include full page text in JSON (text/OCR modes)")
    parser.add_argument("--timing", action="store_true", help="Include elapsed processing time in milliseconds")
    parser.add_argument("--auto-deskew", action="store_true", help="Experimental local tilt estimate before OCR")
    args = parser.parse_args()
    if args.show_ocr_text and not (args.ocr or args.pdf.suffix.lower() in IMAGE_SUFFIXES):
        parser.error("--show-ocr-text requires --ocr or an image input")
    if (args.ocr or args.show_ocr_text) and args.vision:
        parser.error("--vision cannot be combined with --ocr")
    if args.crop_top is not None and not args.vision:
        parser.error("--crop-top requires --vision")
    if args.include_text and args.vision:
        parser.error("--include-text cannot be combined with --vision")
    if args.auto_deskew and (args.vision or not (args.ocr or args.pdf.suffix.lower() in IMAGE_SUFFIXES)):
        parser.error("--auto-deskew requires --ocr or an image input, and cannot use --vision")
    try:
        started = perf_counter()
        if args.vision:
            result = inspect_vision_page(args.pdf, args.page, args.crop_top, args.model)
        elif args.pdf.suffix.lower() in IMAGE_SUFFIXES:
            result = inspect_image(args.pdf, show_ocr_text=args.show_ocr_text,
                                   include_text=args.include_text, auto_deskew=args.auto_deskew)
        else:
            result = inspect_pdf(
                args.pdf, use_ocr=args.ocr, show_ocr_text=args.show_ocr_text,
                include_text=args.include_text,
                auto_deskew=args.auto_deskew,
            )
        if args.timing:
            result["elapsed_ms"] = round((perf_counter() - started) * 1000, 1)
        output = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
        if args.out:
            args.out.write_text(output, encoding="utf-8")
        else:
            print(output, end="")
    except Exception as exc:
        # PDF parse errors should be a clean CLI failure, not a JSON success.
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
