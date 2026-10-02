#!/usr/bin/env python3
"""Check literal/structural fidelity. Changed prose needs a hash-bound review.

Exit 0: unchanged or reviewed anchored plan. 1: integrity error. 2: input error.
Exit 3: review required. A mechanical check never proves equivalent meaning.
"""
from __future__ import annotations
import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path
from doc_compression_core.document import parse, QUOTES, INLINE, CITATION, NUMBER, SENSITIVE, words, sha
from doc_compression_core.edits import apply_plan, validate_review, ValidationError
from doc_compression_core.io import ReadError, read_text, load_json
from word_count import target_block

def _subsequence(source: str, output: str) -> bool:
    cursor = 0
    for char in output:
        cursor = source.find(char, cursor)
        if cursor < 0:
            return False
        cursor += 1
    return True

def run(original: str, compressed: str, target: float | None = None) -> dict:
    errors, warnings = [], []
    if not words(original) or not words(compressed):
        errors.append({'check': 'empty_document', 'detail': 'Source and result must contain words.'})
    if not _subsequence(original, compressed):
        errors.append({'check': 'untraced_edit', 'detail': 'Result is not an exact character subsequence. Supply an anchored plan for allowed repairs.'})
    structure = lambda text: [(b.kind, b.level, b.text) for b in parse(text) if b.protected and b.kind != 'spacing']
    if structure(original) != structure(compressed):
        errors.append({'check': 'protected_structure_changed', 'detail': 'Protected blocks, heading hierarchy or order changed.'})
    for name, pattern in [('quote', QUOTES), ('inline', INLINE), ('citation', CITATION), ('number', NUMBER), ('qualifier', SENSITIVE)]:
        before = Counter(m.group(0) for m in pattern.finditer(original))
        after = Counter(m.group(0) for m in pattern.finditer(compressed))
        if before != after:
            errors.append({'check': name + '_changed', 'detail': 'Protected occurrences differ.', 'missing': dict(before-after), 'added': dict(after-before)})
    n, c = words(original), words(compressed)
    summary = {'original_words': n, 'compressed_words': c,
               'ratio_percent': round(c/n*100, 2) if n else None,
               'source_sha256': sha(original), 'output_sha256': sha(compressed)}
    if target is not None and n:
        summary['target'] = target_block(target, n, c)
    unchanged = original == compressed
    return {'verdict': 'FAIL' if errors else 'UNCHANGED' if unchanged else 'REVIEW_REQUIRED',
            'summary': summary, 'errors': errors, 'warnings': warnings,
            'assurance': 'Literal/structural checks only. Semantic equivalence is not mechanically proven.'}

def render_text(result: dict) -> str:
    s = result['summary']
    lines = [f"VEREDICTO: {result['verdict']}", f"  {s['original_words']} -> {s['compressed_words']} palabras ({s['ratio_percent']}%)"]
    lines += [f"  [ERROR] {e['check']}: {e['detail']}" for e in result['errors']]
    lines.append('  ' + result['assurance'])
    return '\n'.join(lines)

def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('original'); p.add_argument('compressed')
    p.add_argument('--target', type=float); p.add_argument('--text', action='store_true')
    p.add_argument('--plan'); p.add_argument('--review'); p.add_argument('--encoding')
    a = p.parse_args()
    try:
        if a.original == a.compressed == '-':
            raise ReadError('Only one input may be stdin.')
        if a.target is not None and (not math.isfinite(a.target) or not 0 < a.target <= 100):
            raise ReadError('--target must be finite and within (0, 100].')
        if a.review and not a.plan:
            raise ReadError('--review requires --plan.')
        original, _ = read_text(a.original, a.encoding)
        compressed, _ = read_text(a.compressed, a.encoding)
        if not words(original) or not words(compressed):
            raise ReadError('Empty source or result.')
        if a.plan:
            plan = load_json(Path(a.plan))
            expected, report = apply_plan(original, plan)
            if expected != compressed:
                raise ValidationError('Output differs from the anchored plan.')
            verdict = 'UNCHANGED' if original == compressed else 'REVIEW_REQUIRED'
            if a.review:
                report = validate_review(original, compressed, plan, report, load_json(Path(a.review)))
                verdict = 'REVIEWED'
            result = {'verdict': verdict, 'summary': {**report, 'ratio_percent': report['retained_percent']},
                      'errors': [], 'warnings': [], 'assurance': report.get('assurance', 'Anchored edits verified. Meaning requires review.')}
        else:
            result = run(original, compressed, a.target)
        print(render_text(result) if a.text else json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if result['verdict'] == 'FAIL' else 3 if result['verdict'] == 'REVIEW_REQUIRED' else 0
    except ValidationError as exc:
        print(json.dumps({'verdict': 'FAIL', 'error': str(exc)}, ensure_ascii=False))
        return 1
    except (ReadError, OSError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 2

if __name__ == '__main__':
    raise SystemExit(main())
