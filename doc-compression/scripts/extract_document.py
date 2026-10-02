#!/usr/bin/env python3
"""Conservative document I/O, stdlib only; no dependency installation.

API: extract_document(document, output, **options) -> JSON-compatible dict.
Errors raise DocumentError/OSError/UnicodeError; CLI emits status=error, exit 2.
Success/review_required exit 0 (review_required is NOT permission to compress).
PDF page offsets are Unicode character offsets in canonical UTF-8 text, end exclusive.
PDF text is layout text, not reconstructed Markdown. Manifest is OUTPUT.manifest.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile


class DocumentError(ValueError):
    """Unsupported input, unavailable engine, or bounded processing failure."""


class JSONArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        print(json.dumps({'status': 'error', 'path': None, 'warnings': [message]}))
        raise SystemExit(2)


# Child-only resource limits avoid preexec_fn in callers with multiple threads.
_LIMIT_EXEC = """import os, resource, sys
mem = int(sys.argv[1]) * 1024 * 1024
resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
resource.setrlimit(resource.RLIMIT_FSIZE, (64*1024*1024, 64*1024*1024))
os.execvp(sys.argv[2], sys.argv[2:])
"""


def run_tool(args, *, timeout=60, memory_mb=1024):
    """Bound each command and its descendants; cap output/files at 64 MiB.

    POSIX resource limits are required. Memory is per process, not aggregate.
    Temporary stdout/stderr prevent unbounded pipe buffering in the parent.
    """
    if not math.isfinite(timeout) or not 0 < timeout <= 600:
        raise DocumentError('timeout must be in (0, 600] seconds')
    if not 128 <= memory_mb <= 8192:
        raise DocumentError('memory_mb must be between 128 and 8192')
    if os.name != 'posix':
        raise DocumentError('bounded external engines require POSIX')
    if not shutil.which(str(args[0])):
        raise DocumentError(f'engine unavailable: {args[0]}')
    env = dict(os.environ, LC_ALL='C', OMP_THREAD_LIMIT='1')
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        proc = subprocess.Popen([sys.executable, '-c', _LIMIT_EXEC, str(memory_mb),
                                 *map(str, args)], stdout=out, stderr=err,
                                env=env, start_new_session=True)
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            raise DocumentError(f'{args[0]} timeout after {timeout}s') from exc
        if proc.returncode:
            err.seek(0)
            detail = err.read(2000).decode('utf-8', errors='replace').strip()
            raise DocumentError(f'{args[0]} failed ({proc.returncode}): {detail}')
        out.seek(0)
        return out.read().decode('utf-8', errors='strict')


def capabilities():
    engines = {name: shutil.which(name) for name in
               ('pdfinfo', 'pdftotext', 'pdftoppm', 'tesseract', 'libreoffice', 'pandoc')}
    langs, warnings = [], []
    if engines['tesseract']:
        try:
            langs = [s.strip() for s in run_tool(['tesseract', '--list-langs'], timeout=10).splitlines()
                     if re.fullmatch(r'[\w/.-]+', s.strip())]
        except (DocumentError, OSError, UnicodeError) as exc:
            warnings.append(str(exc))
    bounded = os.name == 'posix'
    return {'status': 'ok', 'path': None, 'engines': engines, 'languages': langs,
            'extract': {'txt': True, 'md': True,
                        'pdf': bounded and bool(engines['pdfinfo'] and engines['pdftotext']),
                        'ocr_spa_eng': bounded and bool(engines['pdftoppm'] and engines['tesseract']
                                                       and {'spa', 'eng'} <= set(langs)),
                        'docx': False, 'html': False, 'epub': False},
            'render': {'md': True, 'html': True,
                       'pdf': bounded and bool(engines['libreoffice'] and engines['pdftotext'])},
            'warnings': warnings + ['Engine presence is not a successful conversion test.',
                                   'Pandoc availability is informational only; PDF backend is LibreOffice.',
                                   'External-engine memory limit is per process.']}


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_new(path):
    path = Path(path).absolute()
    if path.exists() or path.is_symlink():
        raise DocumentError(f'refusing to overwrite: {path}')
    if not path.parent.is_dir():
        raise DocumentError(f'output directory does not exist: {path.parent}')
    return path


def write_new(path, data):
    """Exclusive create also protects against races/symlinks at the destination."""
    stream = Path(path).open('xb')
    try:
        with stream:
            stream.write(data)
    except OSError:
        Path(path).unlink()
        raise


def read_strict(path, encoding='utf-8-sig', max_bytes=64 * 1024 * 1024):
    with Path(path).open('rb') as stream:
        data = stream.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise DocumentError('text exceeds 64 MiB limit')
    text = data.decode(encoding, errors='strict')
    if '\x00' in text:
        raise DocumentError('NUL in text: select the correct encoding or input format')
    return text


def quality_signal(text):
    """Triage signal only; never a fidelity or OCR confidence certificate."""
    visible = [c for c in text if not c.isspace()]
    bad = sum(c == '\ufffd' or (ord(c) < 32 and c not in '\t\n\r') for c in text)
    issues = []
    if len(visible) < 40:
        issues.append('sparse_or_empty_text')
    if bad:
        issues.append('replacement_or_control_characters')
    if visible and sum(c.isalnum() for c in visible) / len(visible) < .45:
        issues.append('low_alphanumeric_ratio')
    return {'signal_only': True, 'characters': len(text), 'suspicious': bool(issues),
            'issues': issues}


def extract_document(document, output, *, encoding='utf-8-sig', ocr=False,
                     lang='spa+eng', timeout=60, max_pages=500, dpi=300,
                     memory_mb=1024):
    source = Path(document).resolve(strict=True)
    target = ensure_new(output)
    manifest_path = ensure_new(str(target) + '.manifest.json')
    if not 1 <= max_pages <= 10000 or not 72 <= dpi <= 400:
        raise DocumentError('max_pages must be 1..10000 and dpi 72..400')
    if not math.isfinite(timeout) or not 0 < timeout <= 600 or not 128 <= memory_mb <= 8192:
        raise DocumentError('invalid timeout or memory limit')
    source_hash = sha256(source)
    pages, warnings, chunks = [], [], []
    suffix = source.suffix.lower()
    options = {'timeout': timeout, 'memory_mb': memory_mb}
    if suffix in ('.txt', '.md', '.markdown'):
        text = read_strict(source, encoding)
        quality = quality_signal(text)
        pages.append({'page': 1, 'method': 'native', 'quality': quality,
                      'issues': quality['issues'], 'status': 'review_required' if quality['suspicious'] else 'ok',
                      'start': 0, 'end': len(text)})
        chunks.append(text)
    elif suffix == '.pdf':
        info = run_tool(['pdfinfo', source], **options)
        count = re.search(r'^Pages:\s+(\d+)\s*$', info, re.M)
        if not count:
            raise DocumentError('pdfinfo did not report a page count')
        count = int(count[1])
        if not 1 <= count <= max_pages:
            raise DocumentError(f'PDF page count {count} exceeds allowed range 1..{max_pages}')
        warnings.append('PDF layout text cannot certify reading order, tables, equations or visual fidelity; inspect source.')
        warnings.append('Images, diagrams, annotations and other visual assets are not extracted.')
        ocr_problem = None
        ocr_probed = False
        if ocr and not re.fullmatch(r'[A-Za-z0-9_]+(?:\+[A-Za-z0-9_]+)*', lang):
            raise DocumentError('invalid OCR language list')
        offset = 0
        for page in range(1, count + 1):
            issues = []
            try:
                native = run_tool(['pdftotext', '-f', page, '-l', page, '-layout',
                                   '-enc', 'UTF-8', '-nopgbrk', source, '-'], **options)
            except (DocumentError, OSError, UnicodeError) as exc:
                native = ''
                issues.append(str(exc))
            text, method = native, 'native'
            effective_dpi = None
            quality = quality_signal(native)
            issues.extend(quality['issues'])
            doubtful = bool(issues)
            if doubtful and ocr:
                if not ocr_probed:
                    ocr_probed = True
                    try:
                        available = run_tool(['tesseract', '--list-langs'], **options).splitlines()
                        missing = set(lang.split('+')) - {s.strip() for s in available}
                        if missing:
                            raise DocumentError('missing OCR languages: ' + ', '.join(sorted(missing)))
                        if not shutil.which('pdftoppm'):
                            raise DocumentError('engine unavailable: pdftoppm')
                    except (DocumentError, OSError, UnicodeError) as exc:
                        ocr_problem = str(exc)
                        warnings.append(ocr_problem)
                if ocr_problem:
                    issues.append(ocr_problem)
                else:
                    try:
                        # A page is rasterized only once; no confidence-based retries.
                        with tempfile.TemporaryDirectory(prefix='document-ocr-') as tmp:
                            prefix = Path(tmp) / 'page'
                            # Bound both DPI and raster dimensions, even for oversized PDF pages.
                            side = min(6000, int(math.sqrt(memory_mb * 1024 * 1024 / 32)))
                            page_info = run_tool(['pdfinfo', '-f', page, '-l', page, source], **options)
                            size = re.search(r'(?:Page\s+\d+\s+size|Page size):\s+([\d.]+) x ([\d.]+) pts', page_info)
                            if not size or min(float(size[1]), float(size[2])) <= 0:
                                raise DocumentError('cannot bound OCR raster: page dimensions unavailable')
                            effective_dpi = min(dpi, 72 * side / max(float(size[1]), float(size[2])))
                            if effective_dpi < dpi:
                                issues.append('ocr_dpi_reduced_to_bound_raster')
                            run_tool(['pdftoppm', '-f', page, '-l', page, '-singlefile',
                                      '-r', effective_dpi, '-png', source, prefix], **options)
                            candidate = run_tool(['tesseract', str(prefix) + '.png', 'stdout',
                                                  '-l', lang, '--psm', '3'], **options)
                        if candidate.strip():
                            text, method = candidate, 'ocr'
                            issues.append('ocr_requires_source_review; native text retained in manifest')
                        else:
                            issues.append('ocr_empty; native text retained')
                    except (DocumentError, OSError, UnicodeError) as exc:
                        issues.append(str(exc))
            final_quality = quality_signal(text)
            issues = list(dict.fromkeys(issues + final_quality['issues']))
            entry = {'page': page, 'method': method, 'quality': final_quality,
                     'native_quality': quality, 'issues': issues,
                     'status': 'review_required' if doubtful or method == 'ocr' else 'ok',
                     'start': offset, 'end': offset + len(text)}
            if method == 'ocr':
                entry['native_text'] = native
                entry['ocr'] = {'lang': lang, 'requested_dpi': dpi, 'effective_dpi': effective_dpi}
            pages.append(entry)
            chunks.append(text)
            offset += len(text) + 2  # Canonical separator is two newlines.
            if offset > 16 * 1024 * 1024:
                raise DocumentError('PDF canonical text exceeds 16 million character limit')
    else:
        raise DocumentError(f'unsupported extraction format: {suffix}; supported: TXT, MD, PDF')
    canonical = ('\n\n'.join(chunks)).encode('utf-8')
    if sha256(source) != source_hash:
        raise DocumentError('source changed during extraction')
    status = 'review_required' if any(p['status'] == 'review_required' for p in pages) else 'ok'
    if status == 'review_required':
        warnings.append('One or more pages require source review; see manifest page issues before downstream processing.')
    manifest = {'schema_version': 1, 'status': status,
                'source': {'path': str(source), 'sha256': source_hash},
                'canonical': {'path': str(target), 'sha256': hashlib.sha256(canonical).hexdigest(),
                              'encoding': 'utf-8', 'kind': 'layout_text' if suffix == '.pdf' else 'text'},
                'pages': pages, 'assets': {'extracted': False, 'visual_review_required': suffix == '.pdf'},
                'warnings': warnings}
    write_new(target, canonical)
    try:
        write_new(manifest_path, (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    except OSError:
        target.unlink()  # Roll back only the new file created by this call.
        raise
    return {'status': status, 'path': str(target), 'manifest_path': str(manifest_path), 'warnings': warnings}


def main(argv=None):
    parser = JSONArgumentParser(description=__doc__)
    parser.add_argument('document', nargs='?')
    parser.add_argument('--output')
    parser.add_argument('--capabilities', action='store_true')
    parser.add_argument('--encoding', default='utf-8-sig')
    parser.add_argument('--ocr', action='store_true')
    parser.add_argument('--lang', default='spa+eng')
    parser.add_argument('--timeout', type=float, default=60)
    parser.add_argument('--max-pages', type=int, default=500)
    parser.add_argument('--dpi', type=int, default=300)
    parser.add_argument('--memory-mb', type=int, default=1024)
    args = vars(parser.parse_args(argv))
    try:
        if args.pop('capabilities'):
            result = capabilities()
        else:
            if not args['document'] or not args['output']:
                raise DocumentError('document and --output are required')
            result = extract_document(**args)
    except (OSError, ValueError, LookupError) as exc:
        print(json.dumps({'status': 'error', 'path': None, 'warnings': [str(exc)]}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
