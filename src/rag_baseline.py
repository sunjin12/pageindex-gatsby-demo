"""Vector-RAG baseline for the same book, using FAISS + sentence-transformers.

Deliberately simple: chunk the markdown into fixed-size windows (no chapter
awareness), embed with a small local model, retrieve top-k by cosine similarity,
and feed the chunks to the same Ollama LLM. This contrasts with PageIndex's
structure- and reasoning-based retrieval.
"""

from __future__ import annotations

import argparse
import pickle
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
MD_DIR = ROOT / "data" / "markdown"
INDEX_DIR = ROOT / "data" / "index"

sys.path.insert(0, str(ROOT / "third_party" / "PageIndex"))

import litellm  # noqa: E402
litellm.drop_params = True

DEFAULT_MODEL = "ollama_chat/qwen2.5:7b"
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
CHUNK_SIZE = 500   # words
CHUNK_OVERLAP = 50  # words
TOP_K = 5


@dataclass
class Chunk:
    idx: int
    text: str
    word_start: int


def _chunk(md_text: str) -> list[Chunk]:
    # Strip markdown headings to avoid "# Chapter N" hints leaking structure.
    flat = re.sub(r"^#+\s+.*$", "", md_text, flags=re.MULTILINE)
    words = flat.split()
    chunks: list[Chunk] = []
    step = CHUNK_SIZE - CHUNK_OVERLAP
    for i in range(0, len(words), step):
        window = words[i:i + CHUNK_SIZE]
        if len(window) < 50:
            break
        chunks.append(Chunk(idx=len(chunks), text=" ".join(window), word_start=i))
    return chunks


def _build_or_load(book_id: int) -> tuple[list[Chunk], np.ndarray]:
    cache = INDEX_DIR / f"{book_id}_rag.pkl"
    md_path = MD_DIR / f"{book_id}.md"
    if cache.exists() and cache.stat().st_mtime >= md_path.stat().st_mtime:
        with open(cache, "rb") as f:
            return pickle.load(f)

    print(f"[rag  ] building chunks + embeddings (one-time, ~30s)...")
    md = md_path.read_text(encoding="utf-8")
    chunks = _chunk(md)

    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(EMBED_MODEL)
    embeddings = model.encode(
        [c.text for c in chunks],
        normalize_embeddings=True,
        show_progress_bar=False,
    ).astype(np.float32)

    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    with open(cache, "wb") as f:
        pickle.dump((chunks, embeddings), f)
    print(f"[ok   ] cached {len(chunks)} chunks → {cache}")
    return chunks, embeddings


def _search(query: str, chunks: list[Chunk], embeddings: np.ndarray, k: int) -> list[Chunk]:
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(EMBED_MODEL)
    q = model.encode([query], normalize_embeddings=True).astype(np.float32)
    scores = (embeddings @ q.T).flatten()
    top = np.argsort(-scores)[:k]
    return [chunks[i] for i in top]


ANSWER_SYSTEM = (
    "You answer questions using ONLY the provided text excerpts. "
    "If the excerpts do not contain the answer, say so plainly. "
    "Be concise but specific."
)


def query(book_id: int, question: str, model: str = DEFAULT_MODEL, k: int = TOP_K) -> dict:
    chunks, embeddings = _build_or_load(book_id)
    hits = _search(question, chunks, embeddings, k=k)

    excerpts = "\n\n---\n\n".join(
        f"[chunk {h.idx}, words {h.word_start}-{h.word_start + CHUNK_SIZE}]\n{h.text}"
        for h in hits
    )
    prompt = f"User question: {question}\n\nText excerpts:\n\n{excerpts}\n\nAnswer the question."
    resp = litellm.completion(
        model=model,
        messages=[
            {"role": "system", "content": ANSWER_SYSTEM},
            {"role": "user", "content": prompt},
        ],
        temperature=0,
    )
    answer = resp.choices[0].message.content or ""
    return {
        "answer": answer,
        "retrieved_chunks": [{"idx": h.idx, "word_start": h.word_start} for h in hits],
        "model": model,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--book-id", type=int, default=64317)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("-k", type=int, default=TOP_K)
    args = parser.parse_args()

    result = query(args.book_id, args.question, model=args.model, k=args.k)
    print("\n" + "=" * 60)
    print("ANSWER (vector RAG baseline)")
    print("=" * 60)
    print(result["answer"])
    print("\nRetrieved chunks (no chapter info):")
    for c in result["retrieved_chunks"]:
        print(f"  - chunk #{c['idx']} (word offset {c['word_start']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
