#!/usr/bin/env python3
"""Contar palabras, estimar contenido protegido y verificar el objetivo de compresión.

Uso:
    word_count.py original.md
    word_count.py original.md --breakdown
    word_count.py original.md comprimido.md --target 70
    cat texto.txt | word_count.py -
    word_count.py - comprimido.md --target 70   (original por stdin)

Salida JSON por defecto. Usar --text para formato legible.
Exit code 0 siempre que se pueda leer la entrada; 2 en error de lectura.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# Un "token de palabra": letras/dígitos unicode, con guiones y apóstrofos internos.
WORD_RE = re.compile(r"[^\W_]+(?:[-'’][^\W_]+)*", re.UNICODE)

# Encodings probados en orden. utf-8-sig cubre BOM; cp1252/latin-1 cubren
# archivos exportados desde Word en Windows, muy comunes en el público objetivo.
ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")

FRONTMATTER_RE = re.compile(r"\A---\r?\n.*?\r?\n---\r?\n", re.DOTALL)
FENCED_CODE_RE = re.compile(r"^[ \t]*(```|~~~).*?^[ \t]*\1[ \t]*$", re.DOTALL | re.MULTILINE)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
TABLE_ROW_RE = re.compile(r"^[ \t]*\|.*\|[ \t]*$", re.MULTILINE)
URL_RE = re.compile(r"<?https?://\S+>?|\bwww\.\S+")
HEADING_RE = re.compile(r"^[ \t]{0,3}#{1,6}[ \t]+.*$", re.MULTILINE)
QUOTE_RE = re.compile(r"\"[^\"\n]{15,}\"|“[^”\n]{15,}”|«[^»\n]{15,}»")
REFERENCES_RE = re.compile(
    r"^[ \t]{0,3}(?:#{1,6}[ \t]+)?"
    r"(?:referencias|bibliograf[ií]a|obras citadas|references|bibliography|works cited)"
    r"[ \t]*:?[ \t]*$.*\Z",
    re.MULTILINE | re.IGNORECASE | re.DOTALL,
)


class ReadError(Exception):
    """No se pudo leer la entrada."""


def read_text(source: str) -> tuple[str, str]:
    """Devolver (texto, encoding_usado). `-` lee de stdin."""
    if source == "-":
        data = sys.stdin.buffer.read()
        path_label = "<stdin>"
    else:
        path = Path(source)
        if not path.exists():
            raise ReadError(f"No existe el archivo: {source}")
        if path.is_dir():
            raise ReadError(f"Es un directorio, no un archivo: {source}")
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise ReadError(f"No se pudo leer {source}: {exc}") from exc
        path_label = str(path)

    for encoding in ENCODINGS:
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise ReadError(
        f"No se pudo decodificar {path_label} con ninguno de: {', '.join(ENCODINGS)}. "
        "Convertir el archivo a UTF-8 antes de continuar."
    )


def count_words(text: str) -> int:
    return len(WORD_RE.findall(text))


def breakdown(text: str) -> dict:
    """Estimar cuánto del texto es contenido protegido (no comprimible).

    Heurística deliberadamente conservadora: sirve para calcular el objetivo
    sobre prosa comprimible, no para auditar. Los bloques se cuentan sobre el
    texto completo, por lo que pueden solaparse levemente entre categorías.
    """
    total = count_words(text)

    def words_in(pattern: re.Pattern[str], src: str) -> int:
        return sum(count_words(m.group(0)) for m in pattern.finditer(src))

    frontmatter = words_in(FRONTMATTER_RE, text)
    code = words_in(FENCED_CODE_RE, text) + words_in(INLINE_CODE_RE, text)
    tables = words_in(TABLE_ROW_RE, text)
    urls = words_in(URL_RE, text)
    headings = words_in(HEADING_RE, text)
    quotes = words_in(QUOTE_RE, text)
    references = words_in(REFERENCES_RE, text)

    protected = frontmatter + code + tables + urls + headings + quotes + references
    protected = min(protected, total)

    return {
        "total": total,
        "frontmatter": frontmatter,
        "code": code,
        "tables": tables,
        "urls": urls,
        "headings": headings,
        "quotes": quotes,
        "references_section": references,
        "protected_estimate": protected,
        "compressible_estimate": total - protected,
    }


def target_block(target: float, original: int, compressed: int) -> dict:
    """Rango de aceptación: ±5 puntos porcentuales o ±10% relativo, el mayor."""
    tolerance = max(5.0, target * 0.10)
    low, high = max(0.0, target - tolerance), min(100.0, target + tolerance)
    ratio = (compressed / original * 100) if original else 0.0
    ideal = round(original * target / 100)
    if ratio < low:
        status = "below_range"
    elif ratio > high:
        status = "above_range"
    else:
        status = "in_range"
    return {
        "percent": target,
        "tolerance_points": round(tolerance, 2),
        "range_percent": [round(low, 2), round(high, 2)],
        "target_words": ideal,
        "delta_words": compressed - ideal,
        "status": status,
        "in_range": status == "in_range",
    }


def prose_target(global_target: float, total: int, protected: int) -> dict:
    """Convertir un objetivo global en el objetivo real sobre prosa comprimible."""
    compressible = total - protected
    if compressible <= 0:
        return {
            "compressible_words": 0,
            "prose_target_percent": None,
            "feasible": False,
            "note": "Todo el texto es contenido protegido: no hay prosa comprimible.",
        }
    keep_total = total * global_target / 100
    keep_prose = keep_total - protected
    pct = keep_prose / compressible * 100
    result = {
        "compressible_words": compressible,
        "protected_words": protected,
        "prose_target_percent": round(pct, 2),
        "prose_target_words": max(0, round(keep_prose)),
        "feasible": pct >= 25.0,
    }
    if pct < 0:
        result["note"] = (
            "Objetivo imposible: el contenido protegido ya supera el total pedido. "
            "Proponer un objetivo global mayor."
        )
    elif pct < 25.0:
        result["note"] = (
            f"Objetivo agresivo: exige conservar solo {pct:.0f}% de la prosa comprimible. "
            "Advertir al usuario antes de comprimir."
        )
    return result


def render_text(result: dict) -> str:
    lines = []
    orig = result["original"]
    lines.append(f"Original: {orig['words']} palabras  ({orig['path']}, {orig['encoding']})")
    if "compressed" in result:
        comp = result["compressed"]
        lines.append(f"Comprimido: {comp['words']} palabras  ({comp['path']}, {comp['encoding']})")
        lines.append(f"Ratio: {result['ratio_percent']}%")
    if "breakdown" in result:
        b = result["breakdown"]
        lines.append(
            f"Protegido (estimado): {b['protected_estimate']} palabras "
            f"[código {b['code']}, tablas {b['tables']}, citas {b['quotes']}, "
            f"referencias {b['references_section']}, títulos {b['headings']}, urls {b['urls']}]"
        )
        lines.append(f"Comprimible (estimado): {b['compressible_estimate']} palabras")
    if "prose_target" in result:
        p = result["prose_target"]
        if p.get("prose_target_percent") is not None:
            lines.append(
                f"Objetivo sobre prosa comprimible: {p['prose_target_percent']}% "
                f"({p['prose_target_words']} palabras)"
            )
        if p.get("note"):
            lines.append(f"AVISO: {p['note']}")
    if "target" in result:
        t = result["target"]
        if t["status"] == "pending":
            lines.append(f"Objetivo: {t['percent']}% -> {t['target_words']} palabras (aún sin comprimido)")
        else:
            lines.append(
                f"Objetivo: {t['percent']}% (rango {t['range_percent'][0]}-{t['range_percent'][1]}%) "
                f"-> {t['status'].upper()} (delta {t['delta_words']:+d} palabras)"
            )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Contar palabras y verificar el objetivo de compresión.",
        epilog="Usar '-' como ruta para leer de stdin.",
    )
    parser.add_argument("original", help="Texto original (ruta o '-')")
    parser.add_argument("compressed", nargs="?", help="Texto comprimido (ruta o '-')")
    parser.add_argument("--target", type=float, help="Objetivo en %% de palabras conservadas (ej: 70)")
    parser.add_argument("--breakdown", action="store_true", help="Estimar contenido protegido vs comprimible")
    parser.add_argument("--text", action="store_true", help="Salida legible en vez de JSON")
    args = parser.parse_args()

    if args.original == "-" and args.compressed == "-":
        print("Error: solo una de las dos entradas puede ser stdin.", file=sys.stderr)
        return 2

    if args.target is not None and not 0 < args.target <= 100:
        print("Error: --target debe estar entre 0 y 100.", file=sys.stderr)
        return 2

    try:
        original_text, original_enc = read_text(args.original)
    except ReadError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    original_count = count_words(original_text)
    if original_count == 0:
        print(
            f"Error: el original ({args.original}) no contiene palabras. "
            "Verificar que la extracción de texto haya funcionado.",
            file=sys.stderr,
        )
        return 2

    result: dict = {
        "original": {"path": args.original, "words": original_count, "encoding": original_enc}
    }

    if args.breakdown or args.target is not None:
        result["breakdown"] = breakdown(original_text)

    if args.target is not None and "breakdown" in result:
        result["prose_target"] = prose_target(
            args.target, original_count, result["breakdown"]["protected_estimate"]
        )

    if args.compressed:
        try:
            compressed_text, compressed_enc = read_text(args.compressed)
        except ReadError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        compressed_count = count_words(compressed_text)
        result["compressed"] = {
            "path": args.compressed,
            "words": compressed_count,
            "encoding": compressed_enc,
        }
        result["ratio_percent"] = round(compressed_count / original_count * 100, 2)
        if args.target is not None:
            result["target"] = target_block(args.target, original_count, compressed_count)
    elif args.target is not None:
        result["target"] = {
            "percent": args.target,
            "target_words": round(original_count * args.target / 100),
            "status": "pending",
            "in_range": None,
        }

    print(render_text(result) if args.text else json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
