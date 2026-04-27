"""Build a PageIndex tree from a chapter-structured markdown file using a local Ollama model.

PageIndex uses litellm internally; passing model='ollama_chat/<name>' routes the call
to a local Ollama server (default http://localhost:11434) — no API key required.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure") and _s.encoding and _s.encoding.lower() not in ("utf-8", "utf8"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
MD_DIR = ROOT / "data" / "markdown"
INDEX_DIR = ROOT / "data" / "index"

# Make the vendored PageIndex package importable.
sys.path.insert(0, str(ROOT / "third_party" / "PageIndex"))

from pageindex.page_index_md import md_to_tree  # noqa: E402
from pageindex.utils import print_tree  # noqa: E402


def build(book_id: int, model: str, summary: bool, keep_text: bool) -> Path:
    md_path = MD_DIR / f"{book_id}.md"
    if not md_path.exists():
        raise FileNotFoundError(f"Run src.preprocess first: {md_path} missing")

    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    out_path = INDEX_DIR / f"{book_id}.json"

    print(f"[build] md={md_path.name} model={model} summary={summary}")

    tree = asyncio.run(md_to_tree(
        md_path=str(md_path),
        if_thinning=False,
        if_add_node_summary="yes" if summary else "no",
        summary_token_threshold=200,
        model=model,
        if_add_doc_description="no",
        if_add_node_text="yes" if keep_text else "no",
        if_add_node_id="yes",
    ))

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(tree, f, indent=2, ensure_ascii=False)

    print(f"[ok   ] tree saved to {out_path}")
    print("\n[tree summary]")
    print_tree(tree["structure"])
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("book_id", type=int, nargs="?", default=64317)
    parser.add_argument("--model", default="ollama_chat/qwen2.5:7b",
                        help="litellm model string (default: ollama_chat/qwen2.5:7b)")
    parser.add_argument("--no-summary", action="store_true",
                        help="Skip per-node summary generation (faster but worse retrieval)")
    parser.add_argument("--no-text", action="store_true",
                        help="Don't embed chapter text in the JSON (saves space; "
                             "retrieval will need to re-read the markdown)")
    args = parser.parse_args()

    build(
        book_id=args.book_id,
        model=args.model,
        summary=not args.no_summary,
        keep_text=not args.no_text,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
