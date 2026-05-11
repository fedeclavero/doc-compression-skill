#!/usr/bin/env python3
"""Count words and optionally calculate a compression ratio."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


WORD_RE = re.compile(r"[^\W_]+(?:[-'][^\W_]+)*", re.UNICODE)


def count_words(path: Path) -> int:
    text = path.read_text(encoding="utf-8-sig")
    return len(WORD_RE.findall(text))


def main() -> int:
    parser = argparse.ArgumentParser(description="Count words in one or two UTF-8 text files.")
    parser.add_argument("original", type=Path, help="Original text file")
    parser.add_argument("compressed", type=Path, nargs="?", help="Compressed text file")
    args = parser.parse_args()

    original_count = count_words(args.original)
    result = {"original_words": original_count}

    if args.compressed:
        compressed_count = count_words(args.compressed)
        result["compressed_words"] = compressed_count
        result["ratio_percent"] = round((compressed_count / original_count) * 100, 2) if original_count else 0

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
