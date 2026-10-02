#!/usr/bin/env python3
"""Count source/output words and disjoint protected spans; no default ratio."""
from __future__ import annotations
import argparse
import json
import math
import sys
from doc_compression_core.document import QUOTES as QUOTE_RE, WORD_RE, inventory, words as count_words
from doc_compression_core.io import ReadError, read_text

def breakdown(text: str) -> dict:
    doc = inventory(text)
    return {'total': doc['words'], 'protected_estimate': doc['protected_words'],
            'compressible_estimate': doc['compressible_words'],
            'method': 'union_of_source_spans', 'semantic_coverage': 'requires_review'}

def prose_target(global_target: float, total: int, protected: int) -> dict:
    budget = total * global_target / 100 - protected
    compressible = total - protected
    return {'compressible_words': compressible, 'protected_words': protected,
            'prose_target_percent': round(100 * budget / compressible, 2) if compressible else None,
            'prose_target_words': max(0, round(budget)),
            'arithmetically_possible': budget >= 0,
            'semantic_feasibility': 'unknown_until_review'}

def target_block(target: float, original: int, compressed: int) -> dict:
    ratio = 100 * compressed / original if original else None
    tolerance = max(5.0, target * .1)
    low, high = max(0, target-tolerance), min(100, target+tolerance)
    status = 'below_range' if ratio is not None and ratio < low else 'above_range' if ratio is not None and ratio > high else 'in_range'
    return {'percent': target, 'range_percent': [low, high], 'status': status,
            'target_words': round(original * target / 100),
            'delta_words': compressed-round(original * target / 100), 'in_range': status == 'in_range',
            'advisory_only': True}

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original')
    parser.add_argument('compressed', nargs='?')
    parser.add_argument('--target', type=float, help='Optional percentage retained; advisory, never a quality verdict')
    parser.add_argument('--breakdown', action='store_true')
    parser.add_argument('--encoding')
    parser.add_argument('--text', action='store_true')
    args = parser.parse_args()
    try:
        if args.original == args.compressed == '-':
            raise ReadError('Only one input can use stdin.')
        if args.target is not None and (not math.isfinite(args.target) or not 0 < args.target <= 100):
            raise ReadError('--target must be finite and greater than 0, at most 100.')
        original, enc = read_text(args.original, args.encoding)
        n = count_words(original)
        if not n:
            raise ReadError('Original has no words.')
        result = {'original': {'path': args.original, 'words': n, 'encoding': enc}}
        if args.breakdown or args.target is not None:
            result['breakdown'] = breakdown(original)
        if args.target is not None:
            result['prose_target'] = prose_target(args.target, n, result['breakdown']['protected_estimate'])
        if args.compressed:
            compressed, enc = read_text(args.compressed, args.encoding)
            c = count_words(compressed)
            if not c:
                raise ReadError('Compressed document has no words.')
            result.update(compressed={'path': args.compressed, 'words': c, 'encoding': enc}, ratio_percent=round(c/n*100, 2))
            if args.target is not None:
                result['target'] = target_block(args.target, n, c)
        if args.text:
            print(f'Original: {n} palabras')
            if 'compressed' in result:
                print(f"Comprimido: {result['compressed']['words']} palabras; conservado {result['ratio_percent']}%")
            if 'breakdown' in result:
                print(f"Protegidas (heurística): {result['breakdown']['protected_estimate']}; la fidelidad semántica requiere revisión.")
            if 'prose_target' in result:
                print(json.dumps(result['prose_target'], ensure_ascii=False))
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ReadError, OSError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 2

if __name__ == '__main__':
    raise SystemExit(main())
