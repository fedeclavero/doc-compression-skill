#!/usr/bin/env python3
"""Render canonical Markdown without executing HTML or fetching resources.

API: render_document(document, output, strict_format=False, timeout=60,
                     memory_mb=2048) -> dict. See extract_document for errors.
Supported subset: ATX headings, paragraphs, flat lists, pipe tables, fenced code,
inline code (also in tables), simple emphasis, blockquotes and single-line footnotes.
Links render as inert label + URL text. Images/math/nested lists fail explicitly.
PDF uses one isolated LibreOffice conversion and one pdftotext verification.
"""
from __future__ import annotations

import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import tempfile

from extract_document import (DocumentError, JSONArgumentParser, capabilities, ensure_new, read_strict,
                              run_tool, write_new)


def inline(text, references=None):
    """Escape all raw HTML; links preserve label and URL without active hrefs."""
    tokens = re.split(r'(`[^`\n]+`|\[[^]\n]+\]\([^()\s]+\)|\[\^[A-Za-z0-9_-]+\])', text)
    result = []
    for index, part in enumerate(tokens):
        if part.startswith('`') and part.endswith('`') and len(part) > 2:
            result.append('<code>' + html.escape(part[1:-1]) + '</code>')
            continue
        note = re.fullmatch(r'\[\^([A-Za-z0-9_-]+)\]', part)
        if note:
            if references is None:
                raise DocumentError('footnote requires a document context')
            references.add(note[1])
            result.append('<sup>[' + html.escape(note[1]) + ']</sup>')
            continue
        link = re.fullmatch(r'\[([^]\n]+)\]\(([^()\s]+)\)', part)
        if link:
            if not re.match(r'https?://|mailto:|#', link[2], re.I):
                raise DocumentError('unsupported link scheme; only http(s), mailto or fragments')
            result.append('<span>' + inline(link[1], references) + ' (' + html.escape(link[2]) + ')</span>')
            continue
        if (part.endswith('!') and index + 1 < len(tokens) and tokens[index + 1].startswith('[')) or re.search(r'!\[|\[\^|\]\(|\]\[|\$|\\[\[(]|`', part):
            raise DocumentError('unsupported Markdown: images, notes, links, math or malformed inline code')
        escaped = html.escape(part)
        escaped = re.sub(r'\*\*([^*\n]+)\*\*', r'<strong>\1</strong>', escaped)
        escaped = re.sub(r'(?<!\*)\*([^*\n]+)\*(?!\*)', r'<em>\1</em>', escaped)
        if re.search(r'[*_~]', escaped):
            raise DocumentError('unsupported emphasis syntax; use fenced or inline code for literal markers')
        result.append(escaped)
    return ''.join(result)


def table_cells(line):
    """Split table pipes outside single-backtick code; accept escaped pipes."""
    if not line.endswith('|'):
        raise DocumentError('table requires outer pipes')
    cells, cell, in_code = [], [], False
    pos = 1
    while pos < len(line) - 1:
        char = line[pos]
        if char == '\\' and pos + 1 < len(line) - 1 and line[pos + 1] == '|':
            cell.append('|')
            pos += 2
            continue
        if char == '`':
            in_code = not in_code
        if char == '|' and not in_code:
            cells.append(''.join(cell).strip())
            cell = []
        else:
            cell.append(char)
        pos += 1
    if in_code:
        raise DocumentError('unclosed inline code in table')
    cells.append(''.join(cell).strip())
    return cells


def _markdown_blocks(markdown, notes, references, depth=0):
    if depth > 8:
        raise DocumentError('blockquote nesting exceeds 8 levels')
    def fmt(text):
        return inline(text, references)
    lines = markdown.splitlines()
    blocks = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        fence = re.fullmatch(r'(`{3,}|~{3,})([\w+-]*)\s*', line)
        if fence:
            marker = fence[1]
            code = []
            i += 1
            while i < len(lines) and lines[i] != marker:
                code.append(lines[i])
                i += 1
            if i == len(lines):
                raise DocumentError('unclosed code fence')
            blocks.append('<pre><code>' + html.escape('\n'.join(code)) + '</code></pre>')
            i += 1
            continue
        if line.startswith('>'):
            quoted = []
            while i < len(lines) and lines[i].startswith('>'):
                quoted.append(re.sub(r'^> ?', '', lines[i]))
                i += 1
            blocks.append('<blockquote>' + _markdown_blocks('\n'.join(quoted), notes, references, depth + 1) + '</blockquote>')
            continue
        note = re.fullmatch(r'\[\^([A-Za-z0-9_-]+)\]:\s+(.+)', line)
        if note:
            if note[1] in notes:
                raise DocumentError('duplicate footnote: ' + note[1])
            notes.add(note[1])
            blocks.append('<p class="footnote">[' + html.escape(note[1]) + '] ' + fmt(note[2]) + '</p>')
            i += 1
            continue
        if re.match(r'\s|\[.*\]:|---\s*$|===\s*$|```|~~~', line):
            raise DocumentError('unsupported Markdown block: indentation, quotation, reference, frontmatter or rule')
        heading = re.fullmatch(r'(#{1,6})\s+(.+)', line)
        if heading:
            level = len(heading[1])
            blocks.append(f'<h{level}>' + fmt(heading[2]) + f'</h{level}>')
            i += 1
            continue
        if line.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].startswith('|'):
                rows.append(table_cells(lines[i]))
                i += 1
            if len(rows) < 2 or not all(re.fullmatch(r':?-{3,}:?', c) for c in rows[1]):
                raise DocumentError('table requires a header and delimiter row')
            if any(len(row) != len(rows[0]) for row in rows):
                raise DocumentError('table column count mismatch')
            blocks.append('<table><thead><tr>' + ''.join('<th nowrap="nowrap">' + fmt(c) + '</th>' for c in rows[0]) + '</tr></thead><tbody>')
            for row in rows[2:]:
                blocks.append('<tr>' + ''.join('<td nowrap="nowrap">' + fmt(c) + '</td>' for c in row) + '</tr>')
            blocks.append('</tbody></table>')
            continue
        item = re.fullmatch(r'([-+*]|\d+[.)])\s+(.+)', line)
        if item:
            ordered = item[1][0].isdigit()
            tag = 'ol' if ordered else 'ul'
            blocks.append('<' + tag + '>')
            while i < len(lines):
                item = re.fullmatch(r'([-+*]|\d+[.)])\s+(.+)', lines[i])
                if not item or item[1][0].isdigit() != ordered:
                    break
                # Explicit numbering preserves discontinuous source numbers in PDF/text.
                prefix = html.escape(item[1]) + ' ' if ordered else '• '
                blocks.append('<li>' + prefix + fmt(item[2]) + '</li>')
                i += 1
            blocks.append('</' + tag + '>')
            continue
        paragraph = [fmt(line)]
        i += 1
        while i < len(lines) and lines[i].strip():
            if re.match(r'\s|[#|>]|[-+*]\s|\d+[.)]\s|```|~~~|\[.*\]:|---\s*$|===\s*$', lines[i]):
                break
            paragraph.append(fmt(lines[i]))
            i += 1
        blocks.append('<p>' + '\n'.join(paragraph) + '</p>')
    return '\n'.join(blocks)


def markdown_to_html(markdown):
    """Conservative subset, with explicit failure for unsupported constructs."""
    notes, references = set(), set()
    body = _markdown_blocks(markdown, notes, references)
    if references - notes:
        raise DocumentError('undefined footnotes: ' + ', '.join(sorted(references - notes)))
    return ('<!doctype html>\n<html><head><meta charset="utf-8">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'
            '<style>body{font-family:serif;font-size:12pt;line-height:1.15;max-width:48em;margin:2em auto}'
            'table{border-collapse:collapse;width:100%;font-size:10pt}th,td{border:1px solid #888;padding:0.3em;white-space:nowrap}'
            'pre{white-space:pre-wrap}ul,ol{list-style:none;padding-left:1.5em}'
            '@page{margin:2cm}</style></head><body>\n' + body + '\n</body></html>\n')


class _VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_body = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == 'body':
            self.in_body = True
        if self.in_body and tag not in ('em', 'strong', 'code'):
            self.parts.append(' ')

    def handle_endtag(self, tag):
        if tag == 'body':
            self.in_body = False
        if self.in_body and tag not in ('em', 'strong', 'code'):
            self.parts.append(' ')

    def handle_data(self, data):
        if self.in_body:
            self.parts.append(data)


# Only presentation ligatures are expanded. NFKC would hide changed operators,
# superscripts and numeric forms. Whitespace is the sole discarded content.
_LIGATURES = str.maketrans({'ﬀ': 'ff', 'ﬁ': 'fi', 'ﬂ': 'fl', 'ﬃ': 'ffi',
                          'ﬄ': 'ffl', 'ﬅ': 'st', 'ﬆ': 'st'})


def verification_text(text):
    return ''.join(char for char in text.translate(_LIGATURES) if not char.isspace())


def render_document(document, output, *, strict_format=False, timeout=60, memory_mb=2048):
    source = Path(document).resolve(strict=True)
    if source.suffix.lower() not in ('.md', '.markdown', '.txt'):
        raise DocumentError('render input must be canonical UTF-8 Markdown or TXT')
    target = ensure_new(output)
    markdown = read_strict(source)
    suffix = target.suffix.lower()
    if suffix in ('.md', '.markdown'):
        write_new(target, markdown.encode('utf-8'))
        return {'status': 'ok', 'path': str(target), 'warnings': []}
    if suffix not in ('.html', '.htm', '.pdf'):
        raise DocumentError('supported render formats: MD, HTML, PDF')
    # Unsupported markup raises, or preserves the exact MD as an explicit fallback.
    try:
        rendered = markdown_to_html(markdown)
        if suffix in ('.html', '.htm'):
            write_new(target, rendered.encode('utf-8'))
            return {'status': 'ok', 'path': str(target), 'warnings': []}
        with tempfile.TemporaryDirectory(prefix='document-render-') as tmp:
            temp = Path(tmp)
            html_path = temp / 'document.html'
            html_path.write_text(rendered, encoding='utf-8')
            run_tool(['libreoffice', '-env:UserInstallation=' + (temp / 'profile').as_uri(),
                      '--headless', '--convert-to', 'pdf:writer_pdf_Export',
                      '--outdir', temp, html_path], timeout=timeout, memory_mb=memory_mb)
            pdf = temp / 'document.pdf'
            if not pdf.is_file() or not pdf.stat().st_size:
                raise DocumentError('LibreOffice did not produce a PDF')
            recovered = run_tool(['pdftotext', '-layout', '-enc', 'UTF-8', pdf, '-'],
                                 timeout=timeout, memory_mb=memory_mb)
            visible = _VisibleText()
            visible.feed(rendered)
            expected = verification_text(''.join(visible.parts))
            if not expected or verification_text(recovered) != expected:
                raise DocumentError('PDF text verification failed: missing, changed or reordered characters')
            write_new(target, pdf.read_bytes())
        return {'status': 'ok', 'path': str(target), 'warnings': [
            'PDF non-whitespace characters verified with pdftotext (presentation ligatures expanded only); visual layout requires review.']}
    except (DocumentError, OSError, UnicodeError) as exc:
        if suffix != '.pdf' or strict_format:
            raise
        fallback = ensure_new(target.with_suffix('.md'))
        write_new(fallback, markdown.encode('utf-8'))
        return {'status': 'fallback', 'path': str(fallback),
                'warnings': [str(exc), 'PDF unavailable or unverifiable; delivered canonical Markdown.']}


def main(argv=None):
    parser = JSONArgumentParser(description=__doc__)
    parser.add_argument('document', nargs='?')
    parser.add_argument('--output')
    parser.add_argument('--capabilities', action='store_true')
    parser.add_argument('--strict-format', action='store_true')
    parser.add_argument('--timeout', type=float, default=60)
    parser.add_argument('--memory-mb', type=int, default=2048)
    args = vars(parser.parse_args(argv))
    try:
        if args.pop('capabilities'):
            result = capabilities()
        else:
            if not args['document'] or not args['output']:
                raise DocumentError('document and --output are required')
            result = render_document(**args)
    except (OSError, ValueError, LookupError) as exc:
        print(json.dumps({'status': 'error', 'path': None, 'warnings': [str(exc)]}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
