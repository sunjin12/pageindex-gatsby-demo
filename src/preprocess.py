"""Convert raw Gutenberg text to chapter-structured Markdown for PageIndex.

The Great Gatsby (id 64317) chapter format:
  - Centered roman numerals on a line of their own (with leading whitespace)
  - The Table of Contents lists the same numerals flush-left (no whitespace) — skip those
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
MD_DIR = ROOT / "data" / "markdown"

ROMAN_ONLY = re.compile(r"^\s+([IVX]+)\s*$")  # leading whitespace required → excludes TOC


def strip_boilerplate(text: str) -> str:
    start = re.search(r"^\*\*\* START OF .* \*\*\*\s*$", text, re.MULTILINE)
    end = re.search(r"^\*\*\* END OF .* \*\*\*\s*$", text, re.MULTILINE)
    if not start or not end:
        raise ValueError("Project Gutenberg START/END markers not found")
    return text[start.end():end.start()].strip()


def to_markdown(body: str) -> str:
    """Split body on indented roman numerals, emit `# Chapter N` markdown."""
    lines = body.split("\n")

    chapter_starts: list[int] = []
    for i, line in enumerate(lines):
        if ROMAN_ONLY.match(line):
            chapter_starts.append(i)

    if not chapter_starts:
        raise ValueError("No chapter headings detected")

    out: list[str] = []
    front_matter = "\n".join(lines[: chapter_starts[0]]).strip()
    if front_matter:
        out.append("# Front Matter\n")
        out.append(front_matter)
        out.append("")

    for idx, start in enumerate(chapter_starts):
        end = chapter_starts[idx + 1] if idx + 1 < len(chapter_starts) else len(lines)
        roman = ROMAN_ONLY.match(lines[start]).group(1)
        chapter_num = idx + 1
        body_lines = lines[start + 1: end]
        chapter_text = "\n".join(body_lines).strip()
        out.append(f"# Chapter {chapter_num} ({roman})\n")
        out.append(chapter_text)
        out.append("")

    return "\n".join(out).strip() + "\n"


def preprocess(book_id: int) -> Path:
    raw_path = RAW_DIR / f"{book_id}.txt"
    if not raw_path.exists():
        raise FileNotFoundError(f"Run src.download_book first: {raw_path} missing")

    raw = raw_path.read_text(encoding="utf-8")
    body = strip_boilerplate(raw)
    md = to_markdown(body)

    MD_DIR.mkdir(parents=True, exist_ok=True)
    out_path = MD_DIR / f"{book_id}.md"
    out_path.write_text(md, encoding="utf-8")

    chapters = md.count("\n# Chapter ") + (1 if md.startswith("# Chapter ") else 0)
    print(f"[ok  ] wrote {out_path}  ({len(md):,} chars, {chapters} chapters)")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("book_id", type=int, nargs="?", default=64317)
    args = parser.parse_args()
    preprocess(args.book_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
