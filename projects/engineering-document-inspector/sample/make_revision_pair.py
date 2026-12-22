"""Generate two fictional, selectable-text engineering specifications."""

from pathlib import Path

import pymupdf


ROOT = Path(__file__).resolve().parent


def make(path: Path, revision: str, length: str, tolerance: str,
         width: str | None) -> None:
    lines = [f"REVISION {revision} - SYNTHETIC MOUNTING TAB",
             f"Overall length: {length}",
             "Material: Aluminum 6061-T6",
             f"General tolerance: {tolerance}"]
    if width:
        lines.insert(2, f"Width: {width}")
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        for index, line in enumerate(lines):
            page.insert_text((70, 90 + index * 36), line, fontsize=13)
        pdf.save(path)


def generate(directory: Path = ROOT) -> tuple[Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    before, after = directory / "revision_before.pdf", directory / "revision_after.pdf"
    make(before, "A", "120 mm", "+/-0.2 mm", "80 mm")
    make(after, "B", "125 mm", "+/-0.1 mm", None)
    return before, after


if __name__ == "__main__":
    print("Generated:", *generate())
