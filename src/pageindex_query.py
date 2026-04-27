"""Agentic tree-walk retrieval over a PageIndex tree.

The LLM examines (title, summary) of nodes at each level, decides which branches
are relevant, drills down, and finally answers from the selected leaf-level chapter
text — citing the chapters it used.

Runs entirely on a local Ollama model via litellm — no API key required.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
INDEX_DIR = ROOT / "data" / "index"

sys.path.insert(0, str(ROOT / "third_party" / "PageIndex"))

import litellm  # noqa: E402

litellm.drop_params = True

DEFAULT_MODEL = "ollama_chat/qwen2.5:7b"
MAX_DEPTH = 4
TOP_K_LEAVES = 6  # cap leaves passed to final answer to keep context manageable


# ── helpers ───────────────────────────────────────────────────────────────────

def _llm(model: str, prompt: str, system: str | None = None) -> str:
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    resp = litellm.completion(model=model, messages=messages, temperature=0)
    return resp.choices[0].message.content or ""


def _extract_json(content: str) -> Any:
    fenced = re.search(r"```(?:json)?\s*(.*?)```", content, re.DOTALL)
    if fenced:
        content = fenced.group(1)
    content = content.strip()
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        # Try to recover an object/list substring
        for opener, closer in [("[", "]"), ("{", "}")]:
            i, j = content.find(opener), content.rfind(closer)
            if 0 <= i < j:
                try:
                    return json.loads(content[i:j + 1])
                except json.JSONDecodeError:
                    continue
        return []


def _flatten(nodes: list[dict]) -> list[dict]:
    out = []
    for n in nodes:
        out.append(n)
        if n.get("nodes"):
            out.extend(_flatten(n["nodes"]))
    return out


# ── tree walk ─────────────────────────────────────────────────────────────────

@dataclass
class Selected:
    node: dict
    path: list[str]   # titles from root to this node


def _summarise_for_choice(node: dict) -> str:
    summary = node.get("summary") or node.get("prefix_summary") or ""
    if len(summary) > 400:
        summary = summary[:400] + "…"
    return summary


def _ask_which_children(model: str, query: str, parent_path: list[str], children: list[dict]) -> list[str]:
    """Return the list of child node_ids the LLM thinks are relevant."""
    options_lines = []
    for c in children:
        options_lines.append(
            f"- node_id: {c['node_id']}\n"
            f"  title: {c['title']}\n"
            f"  summary: {_summarise_for_choice(c)}"
        )
    options_block = "\n".join(options_lines)
    path_str = " > ".join(parent_path) if parent_path else "(root)"

    prompt = f"""You are navigating a hierarchical index of a book to answer a user question.

Current location in the index: {path_str}
User question: {query}

Below are the candidate child sections. Pick ONLY the ones that are likely relevant
to the question. If a section is clearly off-topic, omit it. If multiple sections
together are needed (e.g., a question about a character arc spanning chapters), select
all of them.

Candidates:
{options_block}

Respond with ONLY a JSON array of node_id strings, e.g. ["0002", "0005"]. No prose."""
    raw = _llm(model, prompt)
    parsed = _extract_json(raw)
    if isinstance(parsed, list):
        valid = {c["node_id"] for c in children}
        return [str(x) for x in parsed if str(x) in valid]
    return []


def walk_tree(model: str, query: str, structure: list[dict], verbose: bool = False) -> list[Selected]:
    """Recurse from the root, picking relevant children at each level."""
    selected: list[Selected] = []

    def recurse(nodes: list[dict], depth: int, path: list[str]) -> None:
        if depth > MAX_DEPTH or not nodes:
            return
        chosen_ids = _ask_which_children(model, query, path, nodes)
        if verbose:
            indent = "  " * depth
            print(f"{indent}[depth {depth}] chose {chosen_ids} from {[n['node_id'] for n in nodes]}")
        if not chosen_ids:
            # Fallback: keep all children at this level so we don't dead-end.
            chosen_ids = [n["node_id"] for n in nodes]
        for child in nodes:
            if child["node_id"] not in chosen_ids:
                continue
            child_path = path + [child["title"]]
            if child.get("nodes"):
                recurse(child["nodes"], depth + 1, child_path)
            else:
                selected.append(Selected(node=child, path=child_path))

    recurse(structure, depth=0, path=[])
    return selected


# ── final answer ──────────────────────────────────────────────────────────────

ANSWER_SYSTEM = """You answer questions about a literary work using ONLY the provided
chapter excerpts. You MUST cite the chapter titles you used inline, e.g. "(Chapter 3)".
If the excerpts do not contain enough information, say so plainly. Be concise but specific."""


def synthesise_answer(model: str, query: str, selected: list[Selected],
                      max_chars_per_node: int = 6000) -> str:
    if not selected:
        return "No relevant chapters were selected."
    blocks = []
    for s in selected[:TOP_K_LEAVES]:
        text = s.node.get("text", "") or ""
        text = text[:max_chars_per_node]
        blocks.append(f"### {' > '.join(s.path)} (node_id={s.node['node_id']})\n{text}")
    excerpts = "\n\n".join(blocks)

    prompt = f"""User question: {query}

Chapter excerpts (use these to answer; cite by chapter title):

{excerpts}

Answer the question. Cite chapters inline like (Chapter 1), (Chapter 5)."""
    return _llm(model, prompt, system=ANSWER_SYSTEM)


# ── public API ────────────────────────────────────────────────────────────────

def query(book_id: int, question: str, model: str = DEFAULT_MODEL,
          verbose: bool = False) -> dict:
    index_path = INDEX_DIR / f"{book_id}.json"
    if not index_path.exists():
        raise FileNotFoundError(f"Run src.build_index first: {index_path} missing")
    tree = json.loads(index_path.read_text(encoding="utf-8"))
    structure = tree.get("structure", [])

    selected = walk_tree(model, question, structure, verbose=verbose)
    answer = synthesise_answer(model, question, selected)

    return {
        "answer": answer,
        "cited_chapters": [
            {"node_id": s.node["node_id"], "path": s.path}
            for s in selected[:TOP_K_LEAVES]
        ],
        "model": model,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", help="The question to ask")
    parser.add_argument("--book-id", type=int, default=64317)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    result = query(args.book_id, args.question, model=args.model, verbose=args.verbose)
    print("\n" + "=" * 60)
    print("ANSWER")
    print("=" * 60)
    print(result["answer"])
    print("\nCited chapters:")
    for c in result["cited_chapters"]:
        print(f"  - [{c['node_id']}] {' > '.join(c['path'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
