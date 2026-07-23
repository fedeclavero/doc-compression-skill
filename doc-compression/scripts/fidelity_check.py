#!/usr/bin/env python3
"""Verificar que un texto comprimido sea realmente una compresión por eliminación.

Comprueba mecánicamente la promesa central de la skill: que el output sea un
subconjunto del original, en el mismo orden, sin palabras inventadas.

Uso:
    fidelity_check.py original.md comprimido.md
    fidelity_check.py original.md comprimido.md --target 70
    fidelity_check.py original.md - --target 70        (comprimido por stdin)
    fidelity_check.py original.md comprimido.md --text

Exit code: 0 si no hay errores, 1 si hay al menos un error, 2 si no se pudo leer.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from bisect import bisect_left
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from word_count import (  # noqa: E402
    QUOTE_RE,
    WORD_RE,
    ReadError,
    breakdown,
    count_words,
    read_text,
    target_block,
)

# Frases de framing de asistente: si aparecen en el comprimido y no en el
# original, el agente escribió por su cuenta en vez de eliminar.
FRAMING_PATTERNS = [
    r"\bel (?:autor|texto|documento|art[íi]culo|cap[íi]tulo) (?:argumenta|explica|sostiene|plantea|describe|se[ñn]ala)\b",
    r"\ben (?:este|el presente) (?:documento|texto|cap[íi]tulo|art[íi]culo)\b",
    r"\besta secci[óo]n (?:cubre|trata|aborda|explica)\b",
    r"\ben (?:resumen|s[íi]ntesis|conclusi[óo]n,)\b",
    r"\ba modo de (?:resumen|s[íi]ntesis)\b",
    r"\bpodemos concluir que\b",
    r"\bthe (?:author|text|document|chapter|article) (?:argues|explains|states|describes|notes)\b",
    r"\bthis (?:section|document|chapter) (?:covers|explains|describes|discusses)\b",
    r"\bin (?:summary|conclusion)\b",
]

MD_HEADING_RE = re.compile(r"^[ \t]{0,3}(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$", re.MULTILINE)
CAPS_HEADING_RE = re.compile(r"^[ \t]*([A-ZÁÉÍÓÚÑÜ0-9][A-ZÁÉÍÓÚÑÜ0-9 .,:;()\-–—]{4,80})[ \t]*$", re.MULTILINE)
NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)*\s?%?", re.UNICODE)

TRANSLATE = str.maketrans({
    "“": '"', "”": '"', "„": '"', "«": '"', "»": '"',
    "‘": "'", "’": "'", "‚": "'",
    "–": "-", "—": "-", "‑": "-", " ": " ",
})


def normalize(text: str) -> str:
    return unicodedata.normalize("NFC", text.translate(TRANSLATE))


def tokens(text: str) -> list[str]:
    return [t.lower() for t in WORD_RE.findall(normalize(text))]


def collapse(text: str) -> str:
    return re.sub(r"\s+", " ", normalize(text)).strip().lower()


def subsequence_diff(original: list[str], compressed: list[str]) -> list[dict]:
    """Recorrer el comprimido exigiendo que sea subsecuencia del original.

    Cada token que rompe el orden se clasifica:
      - "foreign": no existe en ninguna parte del original -> palabra inventada.
      - "out_of_order": existe en el original, pero antes del puntero -> indica
        reordenamiento, reescritura o sustitución de pronombre por antecedente.
    """
    positions: dict[str, list[int]] = defaultdict(list)
    for idx, tok in enumerate(original):
        positions[tok].append(idx)
    vocabulary = set(positions)

    pointer = 0
    problems: list[dict] = []
    for idx, tok in enumerate(compressed):
        slots = positions.get(tok)
        if slots:
            hit = bisect_left(slots, pointer)
            if hit < len(slots):
                pointer = slots[hit] + 1
                continue
        problems.append({
            "index": idx,
            "token": tok,
            "kind": "out_of_order" if tok in vocabulary else "foreign",
            "context": " ".join(compressed[max(0, idx - 5): idx + 6]),
        })
    return problems


def extract_headings(text: str) -> tuple[list[str], str]:
    md = [collapse(m.group(2)) for m in MD_HEADING_RE.finditer(text)]
    if md:
        return md, "markdown"
    caps = [collapse(m.group(1)) for m in CAPS_HEADING_RE.finditer(text)]
    caps = [h for h in caps if len(h.split()) <= 12]
    if caps:
        return caps, "uppercase-lines"
    return [], "none"


def check_headings(original: str, compressed: str) -> tuple[list[dict], list[dict], str]:
    original_headings, mode = extract_headings(original)
    if not original_headings:
        return [], [], mode
    compressed_headings, _ = extract_headings(compressed)
    present = set(compressed_headings)

    errors = [
        {"check": "heading_missing", "detail": h}
        for h in original_headings if h not in present
    ]

    kept = [h for h in original_headings if h in present]
    seen, order_in_compressed = [], []
    for h in compressed_headings:
        if h in set(kept) and h not in seen:
            seen.append(h)
            order_in_compressed.append(h)
    warnings: list[dict] = []
    if order_in_compressed and order_in_compressed != [h for h in kept if h in set(order_in_compressed)]:
        warnings.append({
            "check": "heading_order",
            "detail": "El orden de los títulos conservados no coincide con el original.",
        })
    return errors, warnings, mode


def check_quotes(original: str, compressed: str) -> tuple[list[dict], list[dict]]:
    compressed_flat = collapse(compressed)
    errors: list[dict] = []
    warnings: list[dict] = []
    seen: set[str] = set()

    for match in QUOTE_RE.finditer(normalize(original)):
        raw = match.group(0)
        inner = collapse(raw[1:-1])
        if not inner or inner in seen:
            continue
        seen.add(inner)
        if inner in compressed_flat:
            continue
        head = " ".join(inner.split()[:5])
        if head and head in compressed_flat:
            errors.append({
                "check": "quote_altered",
                "detail": f"La cita fue modificada: «{inner[:90]}…»" if len(inner) > 90 else f"La cita fue modificada: «{inner}»",
            })
        else:
            warnings.append({
                "check": "quote_missing",
                "detail": f"Cita del original ausente: «{inner[:90]}…»" if len(inner) > 90 else f"Cita del original ausente: «{inner}»",
            })
    return errors, warnings


def check_numbers(original: str, compressed: str) -> list[dict]:
    original_numbers = Counter(m.group(0).strip() for m in NUMBER_RE.finditer(normalize(original)))
    compressed_numbers = Counter(m.group(0).strip() for m in NUMBER_RE.finditer(normalize(compressed)))
    missing = []
    for value, count in original_numbers.items():
        gap = count - compressed_numbers.get(value, 0)
        if gap > 0:
            missing.append({"value": value, "missing_occurrences": gap})
    missing.sort(key=lambda item: -item["missing_occurrences"])
    if not missing:
        return []
    return [{
        "check": "numbers_missing",
        "detail": "Datos numéricos del original ausentes en el comprimido.",
        "values": missing[:25],
        "total_missing": sum(item["missing_occurrences"] for item in missing),
    }]


def check_framing(original: str, compressed: str) -> list[dict]:
    original_flat = collapse(original)
    compressed_flat = collapse(compressed)
    found = []
    for pattern in FRAMING_PATTERNS:
        in_compressed = re.findall(pattern, compressed_flat)
        if in_compressed and not re.search(pattern, original_flat):
            found.append({
                "check": "assistant_framing",
                "detail": f"Frase de framing introducida: «{in_compressed[0]}»",
            })
    return found


def run(original: str, compressed: str, target: float | None) -> dict:
    original_tokens = tokens(original)
    compressed_tokens = tokens(compressed)

    errors: list[dict] = []
    warnings: list[dict] = []

    problems = subsequence_diff(original_tokens, compressed_tokens)
    foreign = [p for p in problems if p["kind"] == "foreign"]
    out_of_order = [p for p in problems if p["kind"] == "out_of_order"]
    drift = len(out_of_order) / len(compressed_tokens) * 100 if compressed_tokens else 0.0

    if foreign:
        errors.append({
            "check": "invented_words",
            "detail": f"{len(foreign)} palabra(s) del comprimido no existen en el original.",
            "samples": foreign[:15],
        })
    if drift > 3.0:
        errors.append({
            "check": "reordered_or_paraphrased",
            "detail": (
                f"{len(out_of_order)} token(s) ({drift:.1f}% del comprimido) aparecen fuera del "
                "orden del original. Indica reescritura o reordenamiento, no eliminación."
            ),
            "samples": out_of_order[:15],
        })
    elif out_of_order:
        warnings.append({
            "check": "minor_reordering",
            "detail": (
                f"{len(out_of_order)} token(s) fuera de orden ({drift:.1f}%). Aceptable si son "
                "ajustes gramaticales permitidos; revisar las muestras."
            ),
            "samples": out_of_order[:10],
        })

    heading_errors, heading_warnings, heading_mode = check_headings(original, compressed)
    errors.extend(heading_errors)
    warnings.extend(heading_warnings)

    quote_errors, quote_warnings = check_quotes(original, compressed)
    errors.extend(quote_errors)
    warnings.extend(quote_warnings)

    warnings.extend(check_numbers(original, compressed))
    errors.extend(check_framing(original, compressed))

    original_words = count_words(original)
    compressed_words = count_words(compressed)
    summary = {
        "original_words": original_words,
        "compressed_words": compressed_words,
        "ratio_percent": round(compressed_words / original_words * 100, 2) if original_words else 0.0,
        "heading_detection": heading_mode,
        "subsequence_purity_percent": round(100 - (len(problems) / len(compressed_tokens) * 100), 2)
        if compressed_tokens else 0.0,
    }

    if target is not None and original_words:
        block = target_block(target, original_words, compressed_words)
        summary["target"] = block
        if block["status"] == "above_range":
            warnings.append({
                "check": "under_compressed",
                "detail": (
                    f"Ratio {summary['ratio_percent']}% por encima del rango "
                    f"{block['range_percent']}. Seguir eliminando según la rúbrica."
                ),
            })
        elif block["status"] == "below_range":
            warnings.append({
                "check": "over_compressed",
                "detail": (
                    f"Ratio {summary['ratio_percent']}% por debajo del rango "
                    f"{block['range_percent']}. Si no se tocó contenido protegido, reportarlo "
                    "al usuario en vez de reinyectar relleno."
                ),
            })
        summary["protected_estimate"] = breakdown(original)["protected_estimate"]

    return {
        "verdict": "FAIL" if errors else "PASS",
        "summary": summary,
        "errors": errors,
        "warnings": warnings,
    }


def render_text(result: dict) -> str:
    lines = [f"VEREDICTO: {result['verdict']}"]
    s = result["summary"]
    lines.append(
        f"  {s['original_words']} -> {s['compressed_words']} palabras "
        f"({s['ratio_percent']}%), pureza de subsecuencia {s['subsequence_purity_percent']}%"
    )
    if "target" in s:
        t = s["target"]
        lines.append(
            f"  Objetivo {t['percent']}% | rango {t['range_percent'][0]}-{t['range_percent'][1]}% "
            f"| {t['status'].upper()} ({t['delta_words']:+d} palabras)"
        )
    for label, items in (("ERROR", result["errors"]), ("AVISO", result["warnings"])):
        for item in items:
            lines.append(f"  [{label}] {item['check']}: {item['detail']}")
            for sample in item.get("samples", [])[:3]:
                lines.append(f"           …{sample['context']}…")
            for value in item.get("values", [])[:8]:
                lines.append(f"           falta {value['missing_occurrences']}x «{value['value']}»")
    if not result["errors"] and not result["warnings"]:
        lines.append("  Sin observaciones.")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verificar que el comprimido sea un subconjunto ordenado del original.",
        epilog="Usar '-' como ruta para leer de stdin.",
    )
    parser.add_argument("original", help="Texto original (ruta o '-')")
    parser.add_argument("compressed", help="Texto comprimido (ruta o '-')")
    parser.add_argument("--target", type=float, help="Objetivo en %% de palabras conservadas")
    parser.add_argument("--text", action="store_true", help="Salida legible en vez de JSON")
    args = parser.parse_args()

    if args.original == "-" and args.compressed == "-":
        print("Error: solo una de las dos entradas puede ser stdin.", file=sys.stderr)
        return 2
    if args.target is not None and not 0 < args.target <= 100:
        print("Error: --target debe estar entre 0 y 100.", file=sys.stderr)
        return 2

    try:
        original_text, _ = read_text(args.original)
        compressed_text, _ = read_text(args.compressed)
    except ReadError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if count_words(original_text) == 0:
        print(f"Error: el original ({args.original}) no contiene palabras.", file=sys.stderr)
        return 2
    if count_words(compressed_text) == 0:
        print(f"Error: el comprimido ({args.compressed}) no contiene palabras.", file=sys.stderr)
        return 2

    result = run(original_text, compressed_text, args.target)
    print(render_text(result) if args.text else json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
