"""Regression and lifecycle tests, executed with the Python standard library."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'doc-compression/scripts'
sys.path.insert(0, str(SCRIPTS))
from doc_compression_core.document import parse, inventory, sha, words
from doc_compression_core.edits import apply_plan, new_plan, review_template, validate_review, ValidationError, CHECKS, GLOBAL_CHECKS
from doc_compression_core.io import read_text, ReadError
from word_count import breakdown, prose_target
import fidelity_check
import compress


def deletion(source, fragment):
    block = next(b for b in parse(source) if fragment in b.text)
    start = block.text.index(fragment)
    plan = new_plan(source)
    plan['edits'] = [{'block_id': block.id, 'start': start, 'end': start+len(fragment), 'expected': fragment, 'reason': 'Redundant emphasis; the assertion remains.', 'kind': 'delete'}]
    return plan


def reviewed(source, plan):
    output, report = apply_plan(source, plan)
    review = review_template(source, plan, report)
    review['reviewer'] = 'test-fixture-author'
    for entry in review['blocks']:
        entry.update(accepted=True, checks={k: True for k in CHECKS}, source_evidence='La memoria mejora.', rationale='The same memory improvement claim remains verbatim; only redundant emphasis was removed.')
    review['global_checks'] = {k: True for k in GLOBAL_CHECKS}
    review['comprehension_checks'] = [{'question': 'What improves?', 'source_evidence': 'La memoria mejora.', 'output_evidence': 'La memoria mejora.', 'equivalent': True}]
    return output, report, review


class FidelityRegression(unittest.TestCase):
    def test_bad_outputs_never_pass(self):
        cases = [
            ('El tratamiento no mejora la memoria.', 'El tratamiento mejora la memoria.'),
            ('El efecto aparece solo en adultos.', 'El efecto aparece en adultos.'),
            ('Los resultados podrían indicar una mejora.', 'Los resultados indicar una mejora.'),
            ('La variación fue de -5 %.', 'La variación fue de 5 %.'),
            ('La ecuación es x = a + b.', 'La ecuación es x = a - b.'),
            ('```python\nvalid = a > b\n```', '```python\nvalid = a < b\n```'),
            ('Dijo "el aprendizaje requiere interacción social". Terminó.', 'Dijo. Terminó.'),
            ('Respondió "no". Terminó.', 'Respondió. Terminó.'),
            ('Dijo "El aprendizaje requiere interacción social".', 'Dijo El aprendizaje requiere interacción social.'),
            ('# Tema\n## Detalle\nTexto válido.', '# Tema\n# Detalle\nTexto válido.'),
            ('| Clase | Rasgo |\n|---|---|\n| Alfa | social |\n| Beta | individual |', '| Clase | Rasgo |\n|---|---|\n| Alfa | social |'),
            ('# Texto\nUna idea.\n## Referencias\nAutor. Obra importante.', '# Texto\nUna idea.\n## Referencias'),
            ('# Tema\nEl argumento es importante.\n## Cierre\nLa conclusión requiere el argumento.', '# Tema\n## Cierre'),
            ('Participaron 150 estudiantes. Se evaluó memoria.', 'Participaron estudiantes. Se evaluó memoria.'),
            ('Dijo "El aprendizaje requiere\ninteracción social permanente". Terminó.', 'Dijo. Terminó.'),
        ]
        for source, output in cases:
            with self.subTest(source=source):
                self.assertIn(fidelity_check.run(source, output)['verdict'], ('FAIL', 'REVIEW_REQUIRED'))

    def test_plain_deletion_requires_semantic_review(self):
        self.assertEqual(fidelity_check.run('La memoria mejora. Realmente.', 'La memoria mejora.')['verdict'], 'REVIEW_REQUIRED')

    def test_unchanged_is_not_claimed_compressed(self):
        self.assertEqual(fidelity_check.run('Texto original.', 'Texto original.')['verdict'], 'UNCHANGED')

    def test_code_symbols_protected(self):
        with self.assertRaises(ValidationError):
            apply_plan('```\na > b\n```', deletion('```\na > b\n```', '>'))

    def test_qualifiers_cannot_be_cut(self):
        for fragment in ('no ', 'solo ', 'podría '):
            source = 'El efecto ' + fragment + 'mejora.'
            with self.subTest(fragment=fragment), self.assertRaises(ValidationError):
                apply_plan(source, deletion(source, fragment))

    def test_quotes_multiline_short_and_single(self):
        for quote in ('"no"', '“texto\ncon salto”', '«a»', "'breve'"):
            source = 'Dijo ' + quote + '. Terminó.'
            with self.subTest(quote=quote), self.assertRaises(ValidationError):
                apply_plan(source, deletion(source, quote))

    def test_repeated_headings_count_and_level(self):
        source = '# Tema\n\n## Nota\n\nTexto.\n\n## Nota\n\nCierre.'
        self.assertEqual(fidelity_check.run(source, source.replace('## Nota\n', '', 1))['verdict'], 'FAIL')


class StructureTests(unittest.TestCase):
    def test_lossless_partition(self):
        for fixture in (ROOT/'doc-compression/evals/fixtures').glob('*.md'):
            source = fixture.read_text()
            blocks = parse(source)
            self.assertEqual(''.join(b.text for b in blocks), source)
            for b in blocks:
                self.assertEqual(source[b.start:b.end], b.text)

    def test_union_does_not_double_count(self):
        b = breakdown('| Texto |\n|---|\n| "una cita con muchas palabras" |\n\nEsta prosa es totalmente comprimible.')
        self.assertEqual(b['compressible_estimate'], 5)

    def test_appendix_not_bibliography(self):
        source = '## Referencias\n\nAutor libro.\n\n## Apéndice\n\nEsta prosa aporta información.'
        self.assertEqual(parse(source)[-1].kind, 'prose')

    def test_number_units_signs_protected(self):
        source = 'La dosis es -5 mg y aumenta.'
        for fragment in ('-', '5', 'mg'):
            with self.subTest(fragment=fragment), self.assertRaises(ValidationError):
                apply_plan(source, deletion(source, fragment))

    def test_all_protected_full_retention_is_possible(self):
        self.assertTrue(prose_target(100, 10, 10)['arithmetically_possible'])
        self.assertFalse(prose_target(70, 10, 10)['arithmetically_possible'])

    def test_no_semantic_feasibility_claim(self):
        self.assertEqual(prose_target(30, 100, 20)['semantic_feasibility'], 'unknown_until_review')

    def test_fence_length_and_setext(self):
        source = 'Title\n=====\n\n````py\n```\nvalue = 5\n````\n\nEnd.'
        b = parse(source)
        self.assertEqual(b[0].kind, 'heading')
        self.assertEqual([x.kind for x in b].count('code'), 1)


class PlanTests(unittest.TestCase):
    source = 'La memoria mejora. Realmente.\n'

    def test_plan_provenance_and_review_gate(self):
        plan = deletion(self.source, ' Realmente.')
        output, report = apply_plan(self.source, plan)
        self.assertEqual(output, 'La memoria mejora.\n')
        self.assertEqual(report['semantic_status'], 'review_required')
        with self.assertRaises(ValidationError):
            validate_review(self.source, output, plan, report, review_template(self.source, plan, report))

    def test_review_accepted_and_stale_rejected(self):
        plan = deletion(self.source, ' Realmente.')
        output, report, review = reviewed(self.source, plan)
        self.assertEqual(validate_review(self.source, output, plan, report, review)['semantic_status'], 'reviewed')
        review['output_sha256'] = 'stale'
        with self.assertRaises(ValidationError):
            validate_review(self.source, output, plan, report, review)

    def test_exact_review_coverage(self):
        plan = deletion(self.source, ' Realmente.')
        output, report, review = reviewed(self.source, plan)
        review['blocks'] = []
        with self.assertRaises(ValidationError):
            validate_review(self.source, output, plan, report, review)

    def test_anchor_source_hash_and_overlap(self):
        for mutation in ('anchor', 'source', 'overlap'):
            plan = deletion(self.source, ' Realmente.')
            if mutation == 'anchor': plan['edits'][0]['expected'] = 'oops'
            if mutation == 'source': plan['source_sha256'] = 'oops'
            if mutation == 'overlap': plan['edits'].append(copy.deepcopy(plan['edits'][0]))
            with self.subTest(mutation=mutation), self.assertRaises(ValidationError):
                apply_plan(self.source, plan)

    def test_repair_agreement_explicit(self):
        source = 'La teoría y el modelo son necesarios.'
        plan = deletion(source, ' y el modelo')
        b = parse(source)[0]
        for old, new in [('son', 'es'), ('necesarios', 'necesaria')]:
            start = b.text.index(old)
            plan['edits'].append({'block_id': b.id, 'start': start, 'end': start+len(old), 'expected': old, 'replacement': new, 'kind': 'agreement', 'reason': 'Singular agreement after removing coordinated subject.'})
        output, report = apply_plan(source, plan)
        self.assertEqual(output, 'La teoría es necesaria.')
        self.assertEqual(report['repair_count'], 2)
        self.assertEqual(report['semantic_status'], 'review_required')
        # This edit is grammatically permitted, but drops a distinct subject.
        # It must NOT be automatically accepted as semantically equivalent.

    def test_bad_repair_does_not_hide_rewrite(self):
        plan = deletion(self.source, 'Realmente')
        plan['edits'][0].update(kind='punctuation', replacement='Nuevo argumento')
        with self.assertRaises(ValidationError): apply_plan(self.source, plan)

    def test_comprehension_evidence_bound_to_both_texts(self):
        plan = deletion(self.source, ' Realmente.')
        output, report, review = reviewed(self.source, plan)
        review['comprehension_checks'][0]['output_evidence'] = 'Una nueva afirmación'
        with self.assertRaises(ValidationError): validate_review(self.source, output, plan, report, review)


class LifecycleTests(unittest.TestCase):
    def test_resume_collision_and_tampering(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); source = p/'source.md'; work = p/'work'
            source.write_text('La memoria mejora. Realmente.\n')
            compress.prepare(source, work)
            plan = deletion(source.read_text(), ' Realmente.')
            (work/'plan.json').write_text(json.dumps(plan))
            compress.apply(work, work/'plan.json')
            compress.apply(work, work/'plan.json')  # Idempotent recovery.
            _, _, review = reviewed(source.read_text(), plan)
            rp = p/'review.json'; rp.write_text(json.dumps(review))
            result = compress.finalize(work, rp, p/'out.md')
            self.assertEqual(result['status'], 'completed')
            with self.assertRaises(FileExistsError): compress.finalize(work, rp, p/'out.md')
            self.assertEqual(source.read_text(), 'La memoria mejora. Realmente.\n')
            (work/'original.md').write_text('Changed source')
            with self.assertRaises(ValidationError): compress.read_run(work)

    def test_hard_limit_unmet_is_explicit(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); src=p/'source.md'; src.write_text('La memoria mejora. Realmente.\n'); work=p/'work'
            compress.prepare(src, work, max_words=1)
            plan=deletion(src.read_text(),' Realmente.'); (work/'plan.json').write_text(json.dumps(plan)); compress.apply(work,work/'plan.json')
            _,_,review=reviewed(src.read_text(),plan); rp=p/'review.json'; rp.write_text(json.dumps(review))
            result=compress.finalize(work,rp,p/'out.md')
            self.assertEqual(result['status'],'completed_with_constraint_unmet')

    def test_extraction_gate_rejects_unreviewed_pages(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); source=p/'extracted.txt'; source.write_text('Texto que necesita revisión visual.')
            manifest={'canonical': {'sha256': sha(source.read_text())}, 'status': 'review_required',
                      'assets': {'visual_review_required': True}, 'pages': [{'page': 1}]}
            Path(str(source)+'.manifest.json').write_text(json.dumps(manifest))
            with self.assertRaises(ValidationError): compress.prepare(source,p/'blocked')
            self.assertFalse((p/'blocked').exists())
            from doc_compression_core.edits import object_hash
            review={'manifest_sha256':object_hash(manifest), 'canonical_sha256':sha(source.read_text()),
                    'reviewer':'test fixture', 'visuals_accounted_for':True,
                    'pages':[{'page':1, 'accepted':True, 'evidence':'Synthetic text-only page checked.'}]}
            rp=p/'review.json';rp.write_text(json.dumps(review))
            compress.prepare(source,p/'work',extraction_review=rp)
            self.assertTrue((p/'work/extraction.json').exists())

    def test_legacy_cli_no_false_success(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); a=p/'a.md'; b=p/'b.md'
            a.write_text('La memoria mejora. Realmente.'); b.write_text('La memoria mejora.')
            r=subprocess.run([sys.executable,str(SCRIPTS/'fidelity_check.py'),str(a),str(b)],capture_output=True,text=True)
            self.assertEqual(r.returncode,3)
            a.write_text('El efecto no mejora.'); b.write_text('El efecto mejora.')
            r=subprocess.run([sys.executable,str(SCRIPTS/'fidelity_check.py'),str(a),str(b)],capture_output=True,text=True)
            self.assertEqual(r.returncode,1)

    def test_encodings_and_binary_rejection(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'text.txt'; p.write_bytes('Acción válida.'.encode('cp1252'))
            with self.assertRaises(ReadError): read_text(str(p))
            self.assertEqual(read_text(str(p),'cp1252')[0],'Acción válida.')
            p.write_bytes('Acción válida.'.encode('utf-16'))
            self.assertEqual(read_text(str(p))[0],'Acción válida.')
            p.write_bytes(b'abc\x00def')
            with self.assertRaises(ReadError): read_text(str(p))

if __name__ == '__main__':
    unittest.main()
