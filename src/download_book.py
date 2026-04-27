"""Download a single Project Gutenberg book as plain UTF-8 text."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"

USER_AGENT = "PageIndex-Gutenberg-Demo/0.1 (educational; one-time download)"

URL_CANDIDATES = [
    "https://www.gutenberg.org/cache/epub/{id}/pg{id}.txt",
    "https://www.gutenberg.org/ebooks/{id}.txt.utf-8",
    "https://www.gutenberg.org/files/{id}/{id}-0.txt",
]


def download(book_id: int, force: bool = False) -> Path:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    target = RAW_DIR / f"{book_id}.txt"
    if target.exists() and not force:
        print(f"[skip] already downloaded: {target}")
        return target

    last_err: Exception | None = None
    for url in URL_CANDIDATES:
        full = url.format(id=book_id)
        print(f"[get ] {full}")
        try:
            resp = requests.get(full, headers={"User-Agent": USER_AGENT}, timeout=30)
        except requests.RequestException as e:
            last_err = e
            time.sleep(2)
            continue
        if resp.status_code == 200 and resp.text.strip():
            target.write_text(resp.text, encoding="utf-8")
            print(f"[ok  ] saved {len(resp.text):,} chars to {target}")
            return target
        last_err = RuntimeError(f"HTTP {resp.status_code}")
        time.sleep(2)

    raise RuntimeError(f"Failed to download book {book_id}: {last_err}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("book_id", type=int, nargs="?", default=64317,
                        help="Project Gutenberg book ID (default: 64317 = The Great Gatsby)")
    parser.add_argument("--force", action="store_true", help="Re-download even if cached")
    args = parser.parse_args()
    download(args.book_id, force=args.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())
