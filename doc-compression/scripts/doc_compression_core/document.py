"""Conservative Markdown/plain-text structure with exact character provenance.

This is a preservation parser, not a complete Markdown implementation. Unknown
markup is kept intact. Character offsets always refer to the stored source.
"""
from __future__ import annotations

import hashlib
import re
from bisect import bisect_right
from dataclasses import asdict, dataclass

WORD_RE = re.compile(r"[^\W_]+(?:[-'’][^\W_]+)*", re.UNICODE)
HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
REFERENCE = re.compile(r"^(referencias|bibliografía|bibliografia|obras citadas|references|bibliography|works cited)\s*:?$", re.I)
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
NUMBER = re.compile(r"(?<!\w)[+−-]?\d+(?:[.,:/–−-]\d+)*(?:\s?(?:%|‰|°[CF]?|mg|kg|g|km|cm|mm|ms|s|mL|ml|L|Hz|kPa))?(?!\w)")
QUOTES = re.compile(r'"[^"\n]*(?:\n[^"\n]*)*"|“[^”]*”|«[^»]*»|‘[^’]*’|(?<!\w)\x27[^\x27\n]+\x27(?!\w)')
INLINE = re.compile(r"(`+)[^`]+\1|!?\[[^\]\n]*\]\([^\n)]*\)|\[\^[^\]]+\]|\[[0-9,– -]+\]|https?://[^\s<>]+|\$[^$\n]+\$|\\\(.+?\\\)")
CITATION = re.compile(r"\([^()\n]*(?:\b\d{4}[a-z]?\b|et al\.)[^()\n]*\)")
SENSITIVE = re.compile(r"\b(?:no|not|never|nunca|jamás|sin|without|solo|sólo|only|excepto|except|unless|si|if|podría|podrían|puede|pueden|may|might|could|sugiere|sugieren|suggests|suggest|aproximadamente|approximately|todos|todas|all|ningún|ninguna|none|siempre|always|algunos|algunas|some)\b", re.I)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def words(text: str) -> int:
    return len(WORD_RE.findall(text))


@dataclass(frozen=True)
class Block:
    id: str
    start: int
    end: int
    kind: str
    text: str
    level: int = 0

    @property
    def protected(self) -> bool:
        return self.kind != "prose"

    def to_dict(self) -> dict:
        return {**asdict(self), "protected": self.protected}


def _line_kind(line: str) -> tuple[str, int]:
    s = line.strip()
    h = HEADING.match(line)
    if h:
        return "heading", len(h[1])
    if s and REFERENCE.fullmatch(s):
        return "heading", 1
    if len(s) >= 5 and s.isupper() and len(s.split()) <= 12:
        return "heading", 1
    if re.match(r"^\s*\|.*\|\s*$", line) or re.match(r"^\s*\|?\s*:?-{3,}:?\s*\|", line):
        return "table", 0
    if re.match(r"^\s*(?:>|\[\^[^\]]+\]:|\[[^\]]+\]:)", line):
        return "quote_or_note", 0
    if re.match(r"^\s*(?:\d+[.)]|[-+*])\s+", line):
        return "list", 0
    if line.startswith(("    ", "\t")):
        return "preformatted", 0
    if re.match(r"^(?:figura|figure|tabla|table|cuadro)\s+\d", s, re.I) or s.startswith("!["):
        return "figure", 0
    if s.startswith("<"):
        return "markup", 0
    if re.search(r"(?:\$\$|\\\[|\\\]|\\begin\{|\w\s*[=<>≤≥]\s*\w)", s):
        return "formula", 0
    if re.match(r"^(?:advertencia|precaución|warning|caution|deprecated|deprecación)\b", s, re.I):
        return "warning", 0
    return "prose", 0


def parse(text: str) -> list[Block]:
    lines = text.splitlines(keepends=True)
    offsets, pos = [], 0
    for line in lines:
        offsets.append(pos)
        pos += len(line)
    result: list[Block] = []
    i = 0
    reference_level = 0
    while i < len(lines):
        start_i = i
        line = lines[i]
        if not line.strip():
            i += 1
            kind, level = "spacing", 0
        elif i == 0 and line.strip() == "---":
            i += 1
            while i < len(lines) and lines[i].strip() not in ("---", "..."):
                i += 1
            i = min(i + 1, len(lines))
            kind, level = "frontmatter", 0
        elif FENCE.match(line):
            marker = FENCE.match(line)[1]
            i += 1
            while i < len(lines):
                closing = lines[i].strip()
                i += 1
                if len(closing) >= len(marker) and set(closing) == {marker[0]}:
                    break
            kind, level = "code", 0
        elif line.strip() in ("$$", r"\["):
            closer = "$$" if line.strip() == "$$" else r"\]"
            i += 1
            while i < len(lines) and lines[i].strip() != closer:
                i += 1
            i = min(i + 1, len(lines))
            kind, level = "formula", 0
        elif i + 1 < len(lines) and "|" in lines[i] and re.fullmatch(r"\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*", lines[i + 1]):
            kind, level = "table", 0
            i += 2
            while i < len(lines) and lines[i].strip() and "|" in lines[i]:
                i += 1
        elif i + 1 < len(lines) and re.fullmatch(r" {0,3}(?:={3,}|-{3,})\s*", lines[i + 1]):
            kind, level = "heading", 1 if "=" in lines[i + 1] else 2
            i += 2
        else:
            kind, level = _line_kind(line)
            i += 1
            if kind != "heading":
                while i < len(lines) and lines[i].strip():
                    if FENCE.match(lines[i]) or HEADING.match(lines[i]):
                        break
                    # Continuation lines belong to their enclosing special block.
                    next_kind, _ = _line_kind(lines[i])
                    if next_kind == "heading" or (kind == "prose" and next_kind != "prose"):
                        break
                    if i + 1 < len(lines) and re.fullmatch(r" {0,3}(?:={3,}|-{3,})\s*", lines[i + 1]):
                        break
                    i += 1
        start = offsets[start_i]
        end = offsets[i] if i < len(lines) else len(text)
        raw = text[start:end]
        if kind == "heading":
            if reference_level and level <= reference_level:
                reference_level = 0
            title = HEADING.sub(lambda m: m[2], line).strip()
            if REFERENCE.fullmatch(title):
                reference_level = level
        elif reference_level and kind != "spacing":
            kind = "reference"
        result.append(Block(f"b{len(result)+1:05d}", start, end, kind, raw, level))
    return result


def protected_spans(block: Block) -> list[dict]:
    if block.protected:
        return [{"start": 0, "end": len(block.text), "kind": block.kind}]
    spans = []
    for kind, pattern in (("quote", QUOTES), ("inline", INLINE), ("citation", CITATION), ("number", NUMBER), ("qualifier", SENSITIVE)):
        spans.extend({"start": m.start(), "end": m.end(), "kind": kind} for m in pattern.finditer(block.text))
    return sorted(spans, key=lambda x: (x["start"], x["end"]))


def union_intervals(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def inventory(text: str) -> dict:
    blocks = parse(text)
    ranges = union_intervals([(b.start + s["start"], b.start + s["end"]) for b in blocks for s in protected_spans(b)])
    starts = [a for a, _ in ranges]
    protected = 0
    for match in WORD_RE.finditer(text):
        index = bisect_right(starts, match.end() - 1) - 1
        if index >= 0 and ranges[index][1] > match.start():
            protected += 1
    return {"source_sha256": sha(text), "words": words(text), "protected_words": protected,
            "compressible_words": words(text) - protected,
            "blocks": [{**b.to_dict(), "protected_spans": protected_spans(b)} for b in blocks]}
