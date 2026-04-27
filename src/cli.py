"""Unified CLI: build the index, query PageIndex, run the RAG baseline, or compare."""

from __future__ import annotations

import argparse
import sys

# Force UTF-8 stdout/stderr so model output containing em-dashes, smart quotes,
# Korean, etc. doesn't crash on Windows cp949 consoles.
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure") and stream.encoding and stream.encoding.lower() not in ("utf-8", "utf8"):
        stream.reconfigure(encoding="utf-8", errors="replace")

from src import build_index, download_book, pageindex_query, preprocess, rag_baseline


def cmd_setup(args) -> int:
    download_book.download(args.book_id)
    preprocess.preprocess(args.book_id)
    build_index.build(
        book_id=args.book_id,
        model=args.model,
        summary=True,
        keep_text=True,
    )
    return 0


def cmd_build(args) -> int:
    build_index.build(
        book_id=args.book_id,
        model=args.model,
        summary=not args.no_summary,
        keep_text=True,
    )
    return 0


def cmd_query(args) -> int:
    result = pageindex_query.query(args.book_id, args.question,
                                   model=args.model, verbose=args.verbose)
    print("\n" + "=" * 60)
    print("PageIndex answer")
    print("=" * 60)
    print(result["answer"])
    print("\nCited chapters:")
    for c in result["cited_chapters"]:
        print(f"  - [{c['node_id']}] {' > '.join(c['path'])}")
    return 0


def cmd_rag(args) -> int:
    result = rag_baseline.query(args.book_id, args.question, model=args.model, k=args.k)
    print("\n" + "=" * 60)
    print("Vector-RAG answer")
    print("=" * 60)
    print(result["answer"])
    print("\nRetrieved chunks:")
    for c in result["retrieved_chunks"]:
        print(f"  - chunk #{c['idx']} (word offset {c['word_start']})")
    return 0


def cmd_compare(args) -> int:
    print("\n" + "#" * 70)
    print(f"# Q: {args.question}")
    print("#" * 70)

    print("\n" + "=" * 70)
    print("[1] PageIndex (vectorless, structure-aware, reasoning-based)")
    print("=" * 70)
    pi = pageindex_query.query(args.book_id, args.question,
                                model=args.model, verbose=args.verbose)
    print(pi["answer"])
    print("\nCited chapters:")
    for c in pi["cited_chapters"]:
        print(f"  - [{c['node_id']}] {' > '.join(c['path'])}")

    print("\n" + "=" * 70)
    print("[2] Vector RAG (sentence-transformers + cosine, chapter-blind)")
    print("=" * 70)
    rag = rag_baseline.query(args.book_id, args.question, model=args.model, k=args.k)
    print(rag["answer"])
    print("\nRetrieved chunks (no chapter info available):")
    for c in rag["retrieved_chunks"]:
        print(f"  - chunk #{c['idx']} (word offset {c['word_start']})")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="pageindex-gatsby",
                                description="PageIndex × Project Gutenberg demo")
    p.add_argument("--model", default="ollama_chat/qwen2.5:7b",
                   help="litellm model string (default: local Ollama qwen2.5:7b)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s_setup = sub.add_parser("setup", help="Download + preprocess + build index in one shot")
    s_setup.add_argument("book_id", type=int, nargs="?", default=64317)
    s_setup.set_defaults(func=cmd_setup)

    s_build = sub.add_parser("build", help="Re-build the PageIndex tree only")
    s_build.add_argument("book_id", type=int, nargs="?", default=64317)
    s_build.add_argument("--no-summary", action="store_true")
    s_build.set_defaults(func=cmd_build)

    s_query = sub.add_parser("query", help="Ask a question via PageIndex")
    s_query.add_argument("question")
    s_query.add_argument("--book-id", type=int, default=64317)
    s_query.add_argument("-v", "--verbose", action="store_true")
    s_query.set_defaults(func=cmd_query)

    s_rag = sub.add_parser("rag", help="Ask a question via the vector-RAG baseline")
    s_rag.add_argument("question")
    s_rag.add_argument("--book-id", type=int, default=64317)
    s_rag.add_argument("-k", type=int, default=5)
    s_rag.set_defaults(func=cmd_rag)

    s_cmp = sub.add_parser("compare", help="Run both systems on the same question")
    s_cmp.add_argument("question")
    s_cmp.add_argument("--book-id", type=int, default=64317)
    s_cmp.add_argument("-k", type=int, default=5)
    s_cmp.add_argument("-v", "--verbose", action="store_true")
    s_cmp.set_defaults(func=cmd_compare)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
