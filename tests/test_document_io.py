"""stdlib unit tests plus optional real Poppler/LibreOffice smoke tests.

Run: python3 -m unittest discover -s tests -p test_document_io.py -v
All artifacts live in TemporaryDirectory; absent local engines are skipped.
"""
import contextlib
import hashlib
import io
import json
import os
import re
import zlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'doc-compression' / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import extract_document as extract
import render_document as render


def make_pdf(path, pages):
    """Tiny valid multipage PDF fixture; no third-party PDF library."""
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>', b'',
               b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>']
    kids = []
    for text in pages:
        number = len(objects) + 1
        kids.append(f'{number} 0 R')
        objects.append((f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] '
                        f'/Resources << /Font << /F1 3 0 R >> >> /Contents {number+1} 0 R >>').encode())
        escaped = text.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
        stream = ('BT /F1 14 Tf 20 TL 72 720 Td ' + ' T* '.join(f'({line}) Tj' for line in escaped.split('\n')) + ' ET').encode('cp1252')
        objects.append(f'<< /Length {len(stream)} >>\nstream\n'.encode() + stream + b'\nendstream')
    objects[1] = f'<< /Type /Pages /Kids [{" ".join(kids)}] /Count {len(kids)} >>'.encode()
    write_pdf_objects(path, objects)


def write_pdf_objects(path, objects):
    data = bytearray(b'%PDF-1.4\n')
    offsets = [0]
    for i, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(f'{i} 0 obj\n'.encode() + obj + b'\nendobj\n')
    xref = len(data)
    data.extend(f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode())
    for offset in offsets[1:]:
        data.extend(f'{offset:010d} 00000 n \n'.encode())
    data.extend(f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
    path.write_bytes(data)


def make_scanned_pdf(directory, text):
    """Rasterize a known native fixture and embed ONLY pixels in a new PDF."""
    native = directory / 'scan-original.pdf'
    make_pdf(native, [text])
    prefix = directory / 'scan-pixels'
    extract.run_tool(['pdftoppm', '-f', '1', '-l', '1', '-singlefile',
                      '-r', '300', '-gray', native, prefix])
    pgm = prefix.with_suffix('.pgm').read_bytes()
    header = re.match(rb'P5\s+(\d+)\s+(\d+)\s+255\s', pgm)
    if not header:
        raise AssertionError('unexpected Poppler PGM header')
    width, height = map(int, header.groups())
    pixels = pgm[header.end():]
    assert len(pixels) == width * height
    compressed = zlib.compress(pixels)
    paint = b'q 612 0 0 792 0 0 cm /Scan Do Q'
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>',
               b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
               b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /XObject << /Scan 5 0 R >> >> /Contents 4 0 R >>',
               f'<< /Length {len(paint)} >>\nstream\n'.encode() + paint + b'\nendstream',
               (f'<< /Type /XObject /Subtype /Image /Width {width} /Height {height} '
                f'/ColorSpace /DeviceGray /BitsPerComponent 8 /Filter /FlateDecode /Length {len(compressed)} >>\nstream\n').encode() + compressed + b'\nendstream']
    scanned = directory / 'scanned.pdf'
    write_pdf_objects(scanned, objects)
    return scanned


TECHNICAL_MARKDOWN = """# Verificación técnica

> No invertir la desigualdad: `x <= -3`.
> La condición `a != b` no implica `a == b`.

| Expresión | Resultado |
| --- | --- |
| `a | b` | `x >= 0` |
| `value_count` | `-125,50 + 3,25 = -122,25` |

Consultar [manual](https://example.com/guide?q=1&lang=es).[^n1]

[^n1]: No eliminar el signo menos ni cambiar 3,25 por 325.

```python
if x <= -3 and a != b:
    result = a | b
```
"""


class DocumentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'source.md'
        self.source.write_text('# Título\n\nTexto original de prueba suficientemente largo para conservar datos 123.\n', encoding='utf-8')
        self.output = self.root / 'canonical.md'

    def pdf(self):
        pdf = self.root / 'source.pdf'
        pdf.write_bytes(b'fixture')
        return pdf

    def test_strict_decode_no_guessing(self):
        self.source.write_bytes(b'\xff invalid')
        with self.assertRaises(UnicodeDecodeError):
            extract.extract_document(self.source, self.output)
        self.assertFalse(self.output.exists())
        result = extract.extract_document(self.source, self.output, encoding='latin-1')
        self.assertEqual(self.output.read_text(), 'ÿ invalid')
        self.assertEqual(result['status'], 'review_required')

    def test_manifest_hashes_and_preservation(self):
        original = self.source.read_bytes()
        result = extract.extract_document(self.source, self.output)
        manifest = json.loads(Path(result['manifest_path']).read_text())
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(manifest['source']['sha256'], hashlib.sha256(original).hexdigest())
        self.assertEqual(manifest['canonical']['sha256'], extract.sha256(self.output))
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(self.output.read_bytes(), original)

    def test_no_overwrite_including_manifest_and_symlink(self):
        for path in (self.source, self.output):
            if path == self.output:
                path.symlink_to(self.source)
            with self.assertRaises(extract.DocumentError):
                extract.extract_document(self.source, path)
        target = self.root / 'other.md'
        Path(str(target) + '.manifest.json').write_text('existing')
        with self.assertRaises(extract.DocumentError):
            extract.extract_document(self.source, target)
        self.assertFalse(target.exists())

    def test_unsupported_format(self):
        for suffix in ('.docx', '.html', '.epub'):
            source = self.root / ('source' + suffix)
            source.write_text('test')
            with self.assertRaisesRegex(extract.DocumentError, 'unsupported'):
                extract.extract_document(source, self.output)

    def test_capabilities_without_engines(self):
        with patch.object(extract.shutil, 'which', return_value=None):
            caps = extract.capabilities()
            self.assertFalse(caps['extract']['pdf'])
            self.assertFalse(caps['extract']['ocr_spa_eng'])
            self.assertFalse(caps['render']['pdf'])
            with self.assertRaisesRegex(extract.DocumentError, 'unavailable'):
                extract.run_tool(['pdftotext', 'x'])

    def test_capability_language_probe_timeout(self):
        with patch.object(extract.shutil, 'which', return_value='/fake'), patch.object(
                extract, 'run_tool', side_effect=extract.DocumentError('timeout')):
            caps = extract.capabilities()
        self.assertFalse(caps['extract']['ocr_spa_eng'])
        self.assertIn('timeout', caps['warnings'])

    def test_timeout_kills_process_group(self):
        with patch.object(extract.shutil, 'which', return_value='/fake'), patch.object(
                extract.subprocess, 'Popen') as popen, patch.object(extract.os, 'killpg') as kill:
            proc = popen.return_value
            proc.wait.side_effect = [subprocess.TimeoutExpired('engine', 1), 0]
            with self.assertRaisesRegex(extract.DocumentError, 'timeout'):
                extract.run_tool(['engine'], timeout=1)
            kill.assert_called_once_with(proc.pid, extract.signal.SIGKILL)

    def test_limits(self):
        for options in ({'dpi': 900}, {'max_pages': 0}, {'memory_mb': 32}, {'timeout': float('nan')}):
            with self.assertRaises(extract.DocumentError):
                extract.extract_document(self.source, self.output, **options)
        with patch.object(extract, 'run_tool', return_value='Pages: 501\n') as runner:
            with self.assertRaisesRegex(extract.DocumentError, 'page count'):
                extract.extract_document(self.pdf(), self.output)
            self.assertEqual(runner.call_count, 1)

    def test_pdf_native_first_offsets_and_warning(self):
        first = 'Native text with enough characters to pass the weak triage signal.\n'
        with patch.object(extract, 'run_tool', side_effect=['Pages: 2\n', first, '']) as runner:
            result = extract.extract_document(self.pdf(), self.output)
        manifest = json.loads(Path(result['manifest_path']).read_text())
        self.assertEqual(result['status'], 'review_required')
        self.assertTrue(manifest['assets']['visual_review_required'])
        self.assertEqual(manifest['pages'][1]['start'], len(first) + 2)
        self.assertIn('-layout', runner.call_args_list[1].args[0])
        self.assertEqual(manifest['pages'][0]['method'], 'native')

    def test_missing_ocr_language_preserves_native(self):
        with patch.object(extract, 'run_tool', side_effect=['Pages: 1\n', 'short', 'List of available languages (1):\neng\n']):
            result = extract.extract_document(self.pdf(), self.output, ocr=True)
        self.assertEqual(self.output.read_text(), 'short')
        self.assertEqual(result['status'], 'review_required')
        self.assertIn('spa', ' '.join(result['warnings']))

    def test_ocr_never_certified_and_page_temp_removed(self):
        paths = []
        def engine(args, **kwargs):
            if args[0] == 'pdfinfo':
                return 'Page    1 size: 612 x 792 pts\n' if '-f' in args else 'Pages: 1\n'
            if args[0] == 'pdftotext':
                return 'short native'
            if '--list-langs' in args:
                return 'List of available languages (2):\nspa\neng\n'
            if args[0] == 'pdftoppm':
                paths.append(Path(args[-1]).parent)
                self.assertEqual(args[args.index('-r') + 1], 300)
                return ''
            return 'Very plausible OCR output with many readable words and digits 12345.'
        with patch.object(extract, 'run_tool', side_effect=engine), patch.object(extract.shutil, 'which', return_value='/fake'):
            result = extract.extract_document(self.pdf(), self.output, ocr=True)
        page = json.loads(Path(result['manifest_path']).read_text())['pages'][0]
        self.assertEqual(page['method'], 'ocr')
        self.assertEqual(page['status'], 'review_required')
        self.assertFalse(page['quality']['suspicious'])
        self.assertEqual(page['native_text'], 'short native')
        self.assertTrue(all(not p.exists() for p in paths))

    def test_ocr_timeout_preserves_native(self):
        with patch.object(extract.shutil, 'which', return_value='/fake'), patch.object(
                extract, 'run_tool', side_effect=['Pages: 1\n', 'short', 'spa\neng\n',
                                                  'Page 1 size: 612 x 792 pts\n', extract.DocumentError('timeout')]):
            result = extract.extract_document(self.pdf(), self.output, ocr=True)
        self.assertEqual(self.output.read_text(), 'short')
        page = json.loads(Path(result['manifest_path']).read_text())['pages'][0]
        self.assertIn('timeout', page['issues'])

    def test_html_escapes_and_supported_blocks(self):
        source = '# Title\n\n<script>alert(1)</script> https://example.com\n\n- One\n- Two\n\n4. Four\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\n```html\n<img src="https://evil">\n```\n'
        output = render.markdown_to_html(source)
        self.assertIn('&lt;script&gt;', output)
        self.assertNotIn('<script>', output)
        self.assertNotIn('<img ', output)
        for tag in ('<h1>', '<ul>', '<ol>', '<table>', '<pre>'):
            self.assertIn(tag, output)
        self.assertNotIn('href=', output)

    def test_explicit_unsupported_markdown(self):
        for text in ('![image](x.png)', '[^note]', '[link](javascript:alert)',
                     '  - nested', '```\nnever closed', '| A |\n| --- | --- |', '$x^2$'):
            with self.subTest(text=text), self.assertRaises(extract.DocumentError):
                render.markdown_to_html(text)

    def test_technical_html_quote_table_links_notes(self):
        output = render.markdown_to_html(TECHNICAL_MARKDOWN)
        self.assertIn('<blockquote>', output)
        self.assertIn('<code>a | b</code>', output)
        self.assertIn('<code>value_count</code>', output)
        self.assertIn('https://example.com/guide?q=1&amp;lang=es', output)
        self.assertNotIn('href=', output)
        self.assertIn('<sup>[n1]</sup>', output)
        self.assertIn('<p class="footnote">[n1]', output)
        self.assertIn('¡No!', render.markdown_to_html('¡No!'))
        self.assertEqual(render.table_cells('| `a | b` | c\\|d |'), ['`a | b`', 'c|d'])

    def test_notes_and_links_fail_explicitly_when_unsupported(self):
        for text in ('[^missing]', '[^n]: first\n[^n]: duplicate',
                     '[^n]: first\n    continued', '[x](data:text/html,evil)',
                     '[x](file:///etc/passwd)', '![alt][image]',
                     '> ' * 10 + 'deep'):
            with self.subTest(text=text), self.assertRaises(extract.DocumentError):
                render.markdown_to_html(text)

    def test_verification_only_expands_ligatures_and_discards_whitespace(self):
        self.assertEqual(render.verification_text('oﬃce \n'), 'office')
        for original, altered in (('a <= b', 'a >= b'), ('-3,25', '3,25'),
                                  ('x²', 'x2'), ('a != b', 'a = b'),
                                  ('3,25', '325'), ('−3', '-3')):
            self.assertNotEqual(render.verification_text(original), render.verification_text(altered))

    def test_pdf_operator_change_is_never_ok(self):
        self.source.write_text('`a <= -3`\n', encoding='utf-8')
        def engine(args, **kwargs):
            if args[0] == 'libreoffice':
                (Path(args[-1]).parent / 'document.pdf').write_bytes(b'fixture')
                return ''
            return 'a >= -3'
        with patch.object(render, 'run_tool', side_effect=engine):
            with self.assertRaisesRegex(extract.DocumentError, 'characters'):
                render.render_document(self.source, self.root / 'strict.pdf', strict_format=True)
            result = render.render_document(self.source, self.root / 'fallback.pdf')
        self.assertEqual(result['status'], 'fallback')
        self.assertFalse((self.root / 'strict.pdf').exists())
        self.assertFalse((self.root / 'fallback.pdf').exists())

    @unittest.skipUnless(os.name == 'posix' and shutil.which('libreoffice') and shutil.which('pdftotext'), 'LibreOffice/Poppler not installed')
    def test_real_technical_pdf_characters(self):
        self.source.write_text(TECHNICAL_MARKDOWN, encoding='utf-8')
        result = render.render_document(self.source, self.root / 'technical.pdf', strict_format=True)
        self.assertEqual(result['status'], 'ok')
        recovered = extract.run_tool(['pdftotext', '-layout', result['path'], '-'])
        self.assertIn('a != b', recovered)
        self.assertIn('-125,50 + 3,25 = -122,25', recovered)

    def test_render_fallback_and_strict_failure(self):
        with patch.object(render, 'run_tool', side_effect=extract.DocumentError('engine missing')):
            result = render.render_document(self.source, self.root / 'result.pdf')
            self.assertEqual(result['status'], 'fallback')
            self.assertEqual(Path(result['path']).read_bytes(), self.source.read_bytes())
            with self.assertRaises(extract.DocumentError):
                render.render_document(self.source, self.root / 'strict.pdf', strict_format=True)
            self.assertFalse((self.root / 'strict.md').exists())

    def test_render_bad_pdf_not_published(self):
        def engine(args, **kwargs):
            if args[0] == 'libreoffice':
                (Path(args[-1]).parent / 'document.pdf').write_bytes(b'invalid')
                return ''
            return 'wrong text'
        with patch.object(render, 'run_tool', side_effect=engine):
            result = render.render_document(self.source, self.root / 'bad.pdf')
        self.assertEqual(result['status'], 'fallback')
        self.assertFalse((self.root / 'bad.pdf').exists())
        self.assertIn('verification failed', result['warnings'][0])

    def test_cli_json(self):
        for module in (extract, render):
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = module.main([])
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(stdout.getvalue())['status'], 'error')

    def test_native_healthy_does_not_rasterize(self):
        text = 'Native text is readable and sufficiently long for this conservative signal.'
        with patch.object(extract, 'run_tool', side_effect=['Pages: 1\n', text]) as engine, patch.object(extract.shutil, 'which', return_value='/fake'):
            result = extract.extract_document(self.pdf(), self.output, ocr=True)
        self.assertEqual(result['status'], 'ok')
        self.assertEqual([call.args[0][0] for call in engine.call_args_list], ['pdfinfo', 'pdftotext'])

    def test_pdfinfo_failure_does_not_publish(self):
        with patch.object(extract, 'run_tool', side_effect=extract.DocumentError('pdfinfo timeout')):
            with self.assertRaisesRegex(extract.DocumentError, 'timeout'):
                extract.extract_document(self.pdf(), self.output)
        self.assertFalse(self.output.exists())

    def test_invalid_cli_arguments_are_json(self):
        for module in (extract, render):
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout), self.assertRaises(SystemExit) as exc:
                module.main(['--timeout', 'invalid'])
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(json.loads(stdout.getvalue())['status'], 'error')

    def test_render_never_overwrites(self):
        target = self.root / 'existing.html'
        target.write_text('keep')
        with self.assertRaises(extract.DocumentError):
            render.render_document(self.source, target)
        self.assertEqual(target.read_text(), 'keep')
        with self.assertRaises(extract.DocumentError):
            render.render_document(self.source, self.source)

    @unittest.skipUnless(os.name == 'posix' and shutil.which('pdftoppm') and shutil.which('pdfinfo'), 'Poppler rasterizer not installed')
    def test_real_raster_with_mock_ocr(self):
        pdf = self.root / 'raster.pdf'
        make_pdf(pdf, [''])
        original_run = extract.run_tool
        original_which = shutil.which
        def engine(args, **kwargs):
            if args[0] == 'tesseract':
                if '--list-langs' in args:
                    return 'spa\neng\n'
                self.assertTrue(Path(args[1]).read_bytes().startswith(b'\x89PNG'))
                return 'OCR result needs human verification against the source image.'
            return original_run(args, **kwargs)
        with patch.object(extract, 'run_tool', side_effect=engine), patch.object(extract.shutil, 'which', side_effect=lambda name: '/fake' if name == 'tesseract' else original_which(name)):
            result = extract.extract_document(pdf, self.output, ocr=True)
        page = json.loads(Path(result['manifest_path']).read_text())['pages'][0]
        self.assertEqual(page['method'], 'ocr')
        self.assertEqual(result['status'], 'review_required')

    @unittest.skipUnless(os.name == 'posix' and shutil.which('pdfinfo') and shutil.which('pdftotext'), 'Poppler not installed')
    def test_real_poppler_multipage(self):
        pdf = self.root / 'real.pdf'
        make_pdf(pdf, ['The first page contains enough real text for a native extraction.', ''])
        before = extract.sha256(pdf)
        result = extract.extract_document(pdf, self.output)
        manifest = json.loads(Path(result['manifest_path']).read_text())
        self.assertEqual(len(manifest['pages']), 2)
        self.assertIn('first page', self.output.read_text())
        self.assertEqual(result['status'], 'review_required')
        self.assertEqual(extract.sha256(pdf), before)

    @unittest.skipUnless(os.name == 'posix' and all(shutil.which(t) for t in ('tesseract', 'pdftoppm', 'pdfinfo', 'pdftotext')), 'real OCR engines not available on PATH')
    def test_real_ocr_spanish_numbers_negation(self):
        languages = extract.run_tool(['tesseract', '--list-langs']).splitlines()
        if not {'spa', 'eng'} <= set(languages):
            self.skipTest('real OCR requires spa and eng traineddata')
        expected = ('La evaluación técnica no autoriza la operación.\n'
                    'El niño recibió información: atención, precisión y revisión.\n'
                    'No se permite superar 125,50 euros ni reducir 3,25 litros.\n'
                    'Nunca aceptar 0 como 8; tampoco cambiar 2026 por 2028.')
        scanned = make_scanned_pdf(self.root, expected)
        self.assertFalse(extract.run_tool(['pdftotext', scanned, '-']).strip(), 'fixture must contain no text layer')
        result = extract.extract_document(scanned, self.output, ocr=True)
        recovered = self.output.read_text()
        # Report actual differences without treating confidence as evidence.
        self.assertEqual(''.join(recovered.split()), ''.join(expected.split()),
                         'OCR transcription differs from known Spanish/numeric/negation fixture: ' + recovered)
        page = json.loads(Path(result['manifest_path']).read_text())['pages'][0]
        self.assertEqual(page['method'], 'ocr')
        self.assertEqual(page['ocr']['effective_dpi'], 300)
        self.assertEqual(result['status'], 'review_required')

    @unittest.skipUnless(os.name == 'posix' and shutil.which('libreoffice') and shutil.which('pdftotext'), 'LibreOffice/Poppler not installed')
    def test_real_libreoffice_verified_pdf(self):
        result = render.render_document(self.source, self.root / 'result.pdf', strict_format=True)
        self.assertEqual(result['status'], 'ok')
        self.assertTrue(Path(result['path']).read_bytes().startswith(b'%PDF'))


if __name__ == '__main__':
    unittest.main()
