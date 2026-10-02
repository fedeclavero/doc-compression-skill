#!/usr/bin/env python3
"""Run fixture integrity checks; semantic workflow cases remain agent evaluations."""
from pathlib import Path
import json
import sys

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / 'scripts'))
from doc_compression_core.document import parse, inventory, words
from fidelity_check import run

def main():
    suite = json.loads((SKILL / 'evals/evals.json').read_text())
    results = []
    for case in suite['fixtures']:
        path = SKILL / case['file']
        try:
            text = path.read_text(encoding='utf-8')
            blocks = parse(text)
            info = inventory(text)
            checks = {
                'nonempty': words(text) > 0,
                'lossless_partition': ''.join(b.text for b in blocks) == text,
                'protected_union_bounded': 0 <= info['protected_words'] <= info['words'],
                'unchanged_identity': run(text, text)['verdict'] == 'UNCHANGED',
                'heading_count': sum(b.kind == 'heading' for b in blocks) == case['headings'],
            }
            results.append({'file': case['file'], 'words': info['words'], 'checks': checks, 'passed': all(checks.values())})
        except (OSError, ValueError) as exc:
            results.append({'file': case['file'], 'passed': False, 'error': str(exc)})
    print(json.dumps({'suite': 'fixture_integrity', 'results': results,
                      'semantic_evaluation': 'not_run_by_this_script'}, ensure_ascii=False, indent=2))
    return 0 if all(r['passed'] for r in results) else 1

if __name__ == '__main__':
    raise SystemExit(main())
