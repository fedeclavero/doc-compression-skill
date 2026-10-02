#!/usr/bin/env python3
"""Prepare, apply, review and finalize a traceable compression. No model/API required.

The host agent selects edits and performs semantic review. This CLI constructs
and verifies artifacts; it does not autonomously understand or summarize text.
"""
from __future__ import annotations
import argparse
import json
import math
import sys
from pathlib import Path
from doc_compression_core import VERSION
from doc_compression_core.document import inventory, sha, words
from doc_compression_core.edits import ValidationError, apply_plan, new_plan, review_template, validate_review, object_hash
from doc_compression_core.io import ReadError, read_text, load_json, write_new, atomic_json, json_text

def read_run(work: Path) -> tuple[str, dict]:
    state = load_json(work / 'state.json')
    source, _ = read_text(str(work / 'original.md'))
    if sha(source) != state['source_sha256']:
        raise ValidationError('Saved original was modified. Start a new run from the intact source.')
    return source, state

def candidate(work: Path, state: dict, source: str) -> tuple[str, dict, dict]:
    if not state.get('candidate'):
        raise ValidationError('Apply a plan before reviewing/finalizing.')
    plan = load_json(work / state['plan'])
    output, report = apply_plan(source, plan)
    stored, _ = read_text(str(work / state['candidate']))
    if output != stored or report['output_sha256'] != state['output_sha256']:
        raise ValidationError('Candidate or plan changed. Re-apply the intended plan.')
    return output, plan, report

def check_extraction(source_path: Path, source: str, review_path: Path | None) -> dict | None:
    manifest_path = Path(str(source_path) + '.manifest.json')
    if not manifest_path.exists():
        if review_path:
            raise ValidationError('Extraction review supplied without a companion manifest.')
        return None
    manifest = load_json(manifest_path)
    if manifest.get('canonical', {}).get('sha256') != sha(source):
        raise ValidationError('Extracted text differs from its manifest; document normalization separately and update provenance before preparing.')
    needs_review = manifest.get('status') == 'review_required' or manifest.get('assets', {}).get('visual_review_required')
    if needs_review:
        if not review_path:
            raise ValidationError('Extraction/visual review is pending. Resolve pages and supply --extraction-review.')
        review = load_json(review_path)
        if review.get('manifest_sha256') != object_hash(manifest) or review.get('canonical_sha256') != sha(source):
            raise ValidationError('Extraction review is stale or belongs to another document.')
        if not isinstance(review.get('reviewer'), str) or not review['reviewer'].strip() or review.get('visuals_accounted_for') is not True:
            raise ValidationError('Extraction review must identify reviewer and account for visual assets.')
        entries = review.get('pages', [])
        if not isinstance(entries, list) or any(not isinstance(e, dict) for e in entries):
            raise ValidationError('Extraction review pages must be objects.')
        if sorted(e.get('page', -1) for e in entries) != sorted(p['page'] for p in manifest['pages']):
            raise ValidationError('Extraction review must cover every page exactly once.')
        for entry in entries:
            if entry.get('accepted') is not True or not isinstance(entry.get('evidence'), str) or not entry['evidence'].strip():
                raise ValidationError('An extraction page is unresolved or lacks review evidence.')
        return {'manifest': manifest, 'review': review}
    return {'manifest': manifest}

def prepare(source_path: Path, work: Path, encoding: str | None = None, target: float | None = None, max_words: int | None = None, extraction_review: Path | None = None) -> dict:
    source, enc = read_text(str(source_path), encoding)
    if not words(source):
        raise ReadError('No readable text in source.')
    if target is not None and (not math.isfinite(target) or not 0 < target <= 100):
        raise ReadError('Target must be finite and within (0, 100].')
    if max_words is not None and max_words < 1:
        raise ReadError('max-words must be positive.')
    extraction = check_extraction(source_path, source, extraction_review)
    work.mkdir(parents=True, exist_ok=False)
    write_new(work / 'original.md', source)
    write_new(work / 'inventory.json', json_text(inventory(source)))
    write_new(work / 'plan.json', json_text(new_plan(source)))
    if extraction:
        write_new(work / 'extraction.json', json_text(extraction))
    state = {'schema_version': 1, 'version': VERSION, 'source_path': str(source_path.resolve()),
             'source_sha256': sha(source), 'encoding': enc, 'stage': 'prepared',
             'target_retained_percent': target, 'max_words': max_words, 'history': []}
    atomic_json(work / 'state.json', state)
    return state

def apply(work: Path, plan_path: Path) -> dict:
    source, state = read_run(work)
    plan = load_json(plan_path)
    output, report = apply_plan(source, plan)
    key = report['plan_sha256']
    for name, content in [(f'plan-{key}.json', json_text(plan)), (f'candidate-{key}.md', output), (f'check-{key}.json', json_text(report))]:
        path = work / name
        if path.exists():
            if path.read_text(encoding='utf-8') != content:
                raise ValidationError(f'Existing run artifact changed: {name}')
        else:
            write_new(path, content)
    state.update(stage='review_required', candidate=f'candidate-{key}.md', plan=f'plan-{key}.json', output_sha256=sha(output))
    if key not in state['history']:
        state['history'].append(key)
    atomic_json(work / 'state.json', state)
    return report

def finalize(work: Path, review_path: Path, output_path: Path) -> dict:
    source, state = read_run(work)
    output, plan, report = candidate(work, state, source)
    review = load_json(review_path)
    report = validate_review(source, output, plan, report, review)
    limit = state.get('max_words')
    report['constraint_status'] = 'unmet' if limit and words(output) > limit else 'met' if limit else 'not_requested'
    report['target_retained_percent'] = state.get('target_retained_percent')
    if output_path.resolve() == Path(state['source_path']).resolve() or work.resolve() in output_path.resolve().parents:
        raise ValidationError('Final output must be outside the work directory and cannot overwrite the source.')
    report_path = output_path.with_suffix(output_path.suffix + '.audit.json')
    if output_path.exists() or report_path.exists():
        raise FileExistsError('Output or audit exists; choose a new versioned filename.')
    report['output_path'] = str(output_path.resolve())
    report['status'] = 'completed_with_constraint_unmet' if report['constraint_status'] == 'unmet' else 'completed'
    write_new(output_path, output)
    write_new(report_path, json_text(report))
    key = report['review_sha256']
    saved_review = work / f'review-{key}.json'
    if not saved_review.exists():
        write_new(saved_review, json_text(review))
    state.update(stage='finalized', review=saved_review.name, final_output=str(output_path.resolve()), final_sha256=sha(output))
    atomic_json(work / 'state.json', state)
    return report

def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--version', action='version', version=VERSION)
    sub = p.add_subparsers(dest='command', required=True)
    prepare_p = sub.add_parser('prepare'); prepare_p.add_argument('source', type=Path)
    prepare_p.add_argument('--work', type=Path, required=True); prepare_p.add_argument('--encoding')
    prepare_p.add_argument('--target', type=float); prepare_p.add_argument('--max-words', type=int)
    prepare_p.add_argument('--extraction-review', type=Path)
    apply_p = sub.add_parser('apply'); apply_p.add_argument('--work', type=Path, required=True); apply_p.add_argument('--plan', type=Path, required=True)
    review_p = sub.add_parser('review-template'); review_p.add_argument('--work', type=Path, required=True); review_p.add_argument('--output', type=Path, required=True)
    final_p = sub.add_parser('finalize'); final_p.add_argument('--work', type=Path, required=True); final_p.add_argument('--review', type=Path, required=True); final_p.add_argument('--output', type=Path, required=True)
    status_p = sub.add_parser('status'); status_p.add_argument('--work', type=Path, required=True)
    inspect_p = sub.add_parser('inspect'); inspect_p.add_argument('source'); inspect_p.add_argument('--encoding')
    a = p.parse_args()
    try:
        if a.command == 'prepare':
            result = prepare(a.source, a.work, a.encoding, a.target, a.max_words, a.extraction_review)
        elif a.command == 'apply':
            result = apply(a.work, a.plan)
        elif a.command == 'review-template':
            source, state = read_run(a.work)
            output, plan, report = candidate(a.work, state, source)
            result = review_template(source, plan, report)
            write_new(a.output, json_text(result))
        elif a.command == 'finalize':
            result = finalize(a.work, a.review, a.output)
        elif a.command == 'status':
            source, result = read_run(a.work)
            if result.get('candidate'):
                candidate(a.work, result, source)
        else:
            source, _ = read_text(a.source, a.encoding)
            result = inventory(source)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except ValidationError as exc:
        print(json.dumps({'status': 'blocked_integrity', 'error': str(exc)}, ensure_ascii=False)); return 1
    except (ReadError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({'status': 'input_error', 'error': str(exc)}, ensure_ascii=False)); return 2

if __name__ == '__main__':
    raise SystemExit(main())
