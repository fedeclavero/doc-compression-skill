"""True backend E2E tests and installed CLI subprocess tests for cli-anything-docpress."""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from cli_anything.docpress.core import edits as edits_mod
from cli_anything.docpress.core import export as export_mod
from cli_anything.docpress.core import preview as preview_mod
from cli_anything.docpress.core import project as proj_mod
from cli_anything.docpress.core import review as review_mod

# Minimal 64x64 solid blue PNG (valid PNG file) for testing PDF image extraction & preservation
_TINY_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAAASklEQVR4nO3PQQ0AIBDAsAP/nkPA"
    "gE0s6M65M91zAgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADgv6qqtgEAAAAAAAAAAAAAAAAA"
    "cL8F8g8B/w8b7TAAAAAASUVORK5CYII="
)


def _resolve_cli(name: str) -> list[str]:
    """Resolve installed CLI command; falls back to python -m for dev.

    Set env CLI_ANYTHING_FORCE_INSTALLED=1 to require the installed command.
    """
    force = os.environ.get("CLI_ANYTHING_FORCE_INSTALLED", "").strip() == "1"
    path = shutil.which(name)
    if path:
        print(f"[_resolve_cli] Using installed command: {path}")
        return [path]
    if force:
        raise RuntimeError(f"{name} not found in PATH. Install with: pip install -e .")
    module = name.replace("cli-anything-", "cli_anything.") + "." + name.split("-")[-1] + "_cli"
    print(f"[_resolve_cli] Falling back to: {sys.executable} -m {module}")
    return [sys.executable, "-m", module]


def _build_styled_academic_pdf(tmp_path: Path) -> Path:
    """Create a real multi-page styled PDF with custom font/colors, an embedded PNG, and a table."""
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    assert chrome, "google-chrome or chromium is required for E2E PDF fixture generation"
    html_path = tmp_path / "source_textbook.html"
    pdf_path = tmp_path / "source_textbook.pdf"
    html_content = f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8" />
<style>
@page {{ size: 210mm 297mm; margin: 22mm 20mm; }}
body {{ font-family: "DejaVu Serif", serif; font-size: 11pt; line-height: 1.45; color: #1b1b1b; }}
h1 {{ font-family: "DejaVu Sans", sans-serif; font-size: 19pt; color: #0c3b82; }}
h2 {{ font-family: "DejaVu Sans", sans-serif; font-size: 14pt; color: #14532d; }}
table {{ border-collapse: collapse; width: 100%; margin: 12pt 0; }}
th, td {{ border: 1px solid #888; padding: 5pt; }}
.pagebreak {{ page-break-before: always; }}
</style>
</head>
<body>
<h1>Capítulo 1: Bioenergética Celular</h1>
<p>En primer lugar, cabe señalar que, sin lugar a dudas, todas las células vivas dependen del trifosfato de adenosina (ATP) como intermediario energético central para acoplar reacciones exergónicas y endergónicas (Lehninger, 2021). Sin embargo, a pesar de todo lo anteriormente expuesto, la célula nunca almacena grandes reservas de ATP, sino que lo recicla de manera continua a una tasa superior a 40 kg diarios en el cuerpo humano adulto.</p>
<p><img src="data:image/png;base64,{_TINY_PNG_B64}" width="120" height="120" alt="Esquema ATP" /></p>
<table>
<thead><tr><th>Proceso</th><th>Rendimiento</th><th>Compartimento</th></tr></thead>
<tbody>
<tr><td>Glucólisis</td><td>2 ATP</td><td>Citosol</td></tr>
<tr><td>Ciclo de Krebs</td><td>2 GTP</td><td>Matriz mitocondrial</td></tr>
</tbody>
</table>
<div class="pagebreak"></div>
<h2>Regulación Alostérica</h2>
<p>Es sumamente importante destacar que las enzimas reguladoras clave responden con enorme rapidez a señales energéticas intracelulares. Por consiguiente, cuando la relación AMP/ATP aumenta significativamente, la enzima fosfofructoquinasa-1 acelera la glucólisis para restablecer el equilibrio energético celular.</p>
</body>
</html>
"""
    html_path.write_text(html_content, encoding="utf-8")
    proc = subprocess.run(
        [
            chrome,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path}",
            f"file://{html_path}",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert pdf_path.is_file() and pdf_path.stat().st_size > 2000, proc.stderr
    return pdf_path


def _build_real_docx(tmp_path: Path) -> Path:
    """Create a valid minimal OOXML DOCX file with styles, heading, prose, and a table."""
    docx_path = tmp_path / "notes.docx"
    styles_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:docDefaults><w:rPrDefault><w:rPr>
    <w:rFonts w:ascii="Georgia" w:hAnsi="Georgia"/>
    <w:sz w:val="22"/>
  </w:rPr></w:rPrDefault></w:docDefaults>
</w:styles>"""
    doc_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Resumen de Derecho Civil</w:t></w:r></w:p>
    <w:p><w:r><w:t>En primer lugar, resulta fundamental señalar que el contrato produce efectos vinculantes exclusivamente entre las partes contratantes, salvo disposición legal expresa en contrario.</w:t></w:r></w:p>
    <w:tbl>
      <w:tr><w:tc><w:p><w:r><w:t>Elemento</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Requisito</w:t></w:r></w:p></w:tc></w:tr>
      <w:tr><w:tc><w:p><w:r><w:t>Consentimiento</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Libre y válido</w:t></w:r></w:p></w:tc></w:tr>
    </w:tbl>
    <w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>
  </w:body>
</w:document>"""
    with zipfile.ZipFile(docx_path, "w") as zf:
        zf.writestr("word/styles.xml", styles_xml)
        zf.writestr("word/document.xml", doc_xml)
    return docx_path


def _extract_pdf_text(pdf_path: Path) -> str:
    proc = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", str(pdf_path), "-"],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout


def _pdf_page_size(pdf_path: Path) -> str:
    proc = subprocess.run(["pdfinfo", str(pdf_path)], capture_output=True, text=True, check=True)
    for line in proc.stdout.splitlines():
        if line.startswith("Page size:"):
            return line
    return ""


def _sign_review(proj: dict, tmp_path: Path, quote: str) -> Path:
    tmpl = review_mod.create_review_template(proj, str(tmp_path / "rev_tmpl.json"))["template"]
    inv = proj_mod.inspect_document(proj)
    bmap = {b["id"]: b["text"] for b in inv["blocks"]}
    tmpl["reviewer"] = "e2e-agent"
    tmpl["review_method"] = "agent_comparison"
    for entry in tmpl["blocks"]:
        entry["accepted"] = True
        for k in entry["checks"]:
            entry["checks"][k] = True
        entry["source_evidence"] = bmap[entry["block_id"]].strip()[:25]
        entry["rationale"] = "Ideas centrales y cohesión natural preservadas."
    for k in tmpl["global_checks"]:
        tmpl["global_checks"][k] = True
    tmpl["comprehension_checks"] = [
        {
            "question": "¿Qué idea central conserva el documento comprimido?",
            "source_evidence": quote,
            "output_evidence": quote,
            "equivalent": True,
        }
    ]
    out = tmp_path / "rev_signed.json"
    out.write_text(json.dumps(tmpl, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


class TestTrueBackendPDFWorkflows:
    def test_multipage_styled_pdf_extract_compress_and_preserve_style(self, tmp_path: Path):
        src_pdf = _build_styled_academic_pdf(tmp_path)
        proj_path = tmp_path / "bio.json"
        proj = proj_mod.init_project(str(src_pdf), str(proj_path))

        # 1. Verify StyleManifest extracted real typography, page size, and PNG asset
        manifest = json.loads(Path(proj["manifest_path"]).read_text(encoding="utf-8"))
        assert manifest["source_format"] == "pdf"
        assert len(manifest["pages"]) == 2
        assert "DejaVu" in manifest["body_style"]["family"]
        assert 9.5 <= manifest["body_style"]["size_pt"] <= 12.5
        assert len(manifest["assets"]) >= 1
        assert (Path(proj["work_dir"]) / manifest["assets"][0]["rel_path"]).is_file()

        # 2. Adaptive compression across page 1 & page 2 using delete + micro-connector + highlight
        inv = proj_mod.inspect_document(proj)
        p1_prose = [b for b in inv["blocks"] if b["kind"] == "prose" and b["page_start"] == 1][0]
        p2_prose = [b for b in inv["blocks"] if b["kind"] == "prose" and b["page_start"] == 2][0]

        edits_mod.add_delete_edit(
            proj,
            block_id=p1_prose["id"],
            match_text="En primer lugar, cabe señalar que, sin lugar a dudas, ",
            reason="Fórmula introductoria ornamental sin aporte sustantivo",
            qualifier_justification="'sin lugar a dudas' es muletilla enfática",
        )
        edits_mod.add_glue_edit(
            proj,
            block_id=p1_prose["id"],
            kind="capitalization",
            match_text="t",
            occurrence=1,
            replacement="T",
            reason="Mayúscula inicial tras suprimir introducción",
        )
        edits_mod.add_glue_edit(
            proj,
            block_id=p1_prose["id"],
            kind="connector",
            match_text="Sin embargo, a pesar de todo lo anteriormente expuesto,",
            replacement="Sin embargo,",
            reason="Micro-conector conciso conservando contraste",
        )
        edits_mod.apply_highlight_spec(
            proj,
            block_id=p2_prose["id"],
            keep_texts=[
                "las enzimas reguladoras clave responden con enorme rapidez a señales energéticas intracelulares.",
                "cuando la relación AMP/ATP aumenta significativamente, la enzima fosfofructoquinasa-1 acelera la glucólisis para restablecer el equilibrio energético celular.",
            ],
            bridges=[" Así, "],
            reason="Conservar mecanismo alostérico con micro-conector natural",
        )

        # 3. Validate hash-bound semantic review
        rev_path = _sign_review(proj, tmp_path, "trifosfato de adenosina (ATP)")
        rev_res = review_mod.submit_review(proj, str(rev_path))
        assert rev_res["status"] == "completed"

        # 4. Render default PDF preserving original PDF style
        out_orig_pdf = tmp_path / "bio_compressed_original.pdf"
        res_orig = export_mod.render_output(proj, str(out_orig_pdf))
        assert res_orig["format"] == "pdf"
        assert res_orig["style"] == "original"
        assert res_orig["verified"] is True
        assert out_orig_pdf.read_bytes()[:5] == b"%PDF-"
        assert Path(res_orig["audit_path"]).is_file()
        pdf_text = _extract_pdf_text(out_orig_pdf)
        assert "trifosfato de adenosina (ATP)" in pdf_text
        assert "En primer lugar, cabe señalar que" not in pdf_text
        assert "fosfofructoquinasa-1" in pdf_text
        print(f"\n  PDF (original style): {out_orig_pdf} ({res_orig['file_size']:,} bytes)")

        # 5. Render optional APA 7th edition PDF
        out_apa_pdf = tmp_path / "bio_compressed_apa.pdf"
        res_apa = export_mod.render_output(proj, str(out_apa_pdf), style="apa")
        assert out_apa_pdf.read_bytes()[:5] == b"%PDF-"
        assert "612" in _pdf_page_size(out_apa_pdf)  # US Letter 8.5in = 612pt
        print(f"\n  PDF (APA 7th): {out_apa_pdf} ({res_apa['file_size']:,} bytes)")

        # 6. Render Highlighted Study PDF & Side-by-Side HTML
        out_hl_pdf = tmp_path / "bio_highlighted.pdf"
        res_hl = export_mod.render_output(proj, str(out_hl_pdf), mode="highlighted")
        assert out_hl_pdf.read_bytes()[:5] == b"%PDF-"
        print(f"\n  PDF (highlighted): {out_hl_pdf} ({res_hl['file_size']:,} bytes)")

        out_sbs_html = tmp_path / "bio_side_by_side.html"
        res_sbs = export_mod.render_output(proj, str(out_sbs_html), fmt="html", mode="side-by-side")
        html_str = out_sbs_html.read_text(encoding="utf-8")
        assert "dp-sbs-table" in html_str and "Original" in html_str and "Comprimido" in html_str
        print(f"\n  HTML (side-by-side): {out_sbs_html} ({res_sbs['file_size']:,} bytes)")

        # 7. Render DOCX and verify OOXML ZIP structure
        out_docx = tmp_path / "bio_compressed.docx"
        res_docx = export_mod.render_output(proj, str(out_docx), fmt="docx")
        assert zipfile.is_zipfile(out_docx)
        with zipfile.ZipFile(out_docx) as zf:
            assert "word/document.xml" in zf.namelist()
        print(f"\n  DOCX: {out_docx} ({res_docx['file_size']:,} bytes)")

    def test_native_rust_docx_extract_and_pdf_export(self, tmp_path: Path):
        src_docx = _build_real_docx(tmp_path)
        proj_path = tmp_path / "civil.json"
        proj = proj_mod.init_project(str(src_docx), str(proj_path))
        manifest = json.loads(Path(proj["manifest_path"]).read_text(encoding="utf-8"))
        assert manifest["source_format"] == "docx"
        assert "Georgia" in manifest["body_style"]["family"]

        inv = proj_mod.inspect_document(proj)
        prose = [b for b in inv["blocks"] if b["kind"] == "prose"][0]
        edits_mod.add_delete_edit(
            proj,
            block_id=prose["id"],
            match_text="En primer lugar, resulta fundamental señalar que ",
            reason="Fórmula introductoria ornamental",
        )
        rev_path = _sign_review(proj, tmp_path, "el contrato produce efectos vinculantes")
        review_mod.submit_review(proj, str(rev_path))

        out_pdf = tmp_path / "civil_study.pdf"
        res = export_mod.render_output(proj, str(out_pdf))
        assert out_pdf.read_bytes()[:5] == b"%PDF-"
        txt = _extract_pdf_text(out_pdf)
        assert "efectos vinculantes" in txt
        assert "Consentimiento" in txt  # table preserved!
        print(f"\n  PDF (from DOCX): {out_pdf} ({res['file_size']:,} bytes)")

    def test_preview_bundle_v1_capture_diff_latest(self, tmp_path: Path):
        src = tmp_path / "essay.md"
        src.write_text(
            "# Ensayo\n\nCabe destacar inicialmente que la memoria de trabajo integra información verbal y espacial de forma activa.\n",
            encoding="utf-8",
        )
        proj_path = tmp_path / "essay.json"
        proj = proj_mod.init_project(str(src), str(proj_path))
        inv = proj_mod.inspect_document(proj)
        prose = [b for b in inv["blocks"] if b["kind"] == "prose"][0]
        edits_mod.add_delete_edit(
            proj,
            block_id=prose["id"],
            match_text="Cabe destacar inicialmente que ",
            reason="Introducción innecesaria",
        )

        recipes = preview_mod.preview_recipes()
        assert len(recipes["recipes"]) == 3

        cap = preview_mod.capture_preview(proj, project_path=str(proj_path), recipe="compressed-pdf")
        assert cap["protocol_version"] == "preview-bundle/v1"
        assert Path(cap["_manifest_path"]).is_file()
        assert Path(cap["_summary_path"]).is_file()
        assert any(a["kind"] == "image" for a in cap["artifacts"])

        diff_b = preview_mod.diff_preview(proj, project_path=str(proj_path))
        assert diff_b["recipe"] == "highlighted-study"

        latest = preview_mod.latest_preview(project_path=str(proj_path), recipe="compressed-pdf")
        assert latest["bundle_id"] == cap["bundle_id"]


class TestCLISubprocess:
    CLI_BASE = _resolve_cli("cli-anything-docpress")

    def _run(self, args: list[str], check: bool = True) -> subprocess.CompletedProcess:
        return subprocess.run(
            self.CLI_BASE + args,
            capture_output=True,
            text=True,
            check=check,
        )

    def test_help_and_version(self):
        r1 = self._run(["--help"])
        assert r1.returncode == 0 and "DocPress CLI" in r1.stdout
        r2 = self._run(["--version"])
        assert r2.returncode == 0 and "1.0.0" in r2.stdout

    def test_capabilities_json(self):
        r = self._run(["--json", "project", "capabilities"])
        data = json.loads(r.stdout)
        assert data["status"] == "ok"
        assert data["extract"]["pdf"] is True
        assert data["render"]["pdf"] is True

    def test_full_cli_workflow_with_autosave_undo_dryrun_and_pdf(self, tmp_path: Path):
        src = tmp_path / "study.md"
        src.write_text(
            "<!-- docpress:page 1 -->\n\n# Termodinámica\n\nEn primer lugar, cabe señalar que la entropía de un sistema aislado nunca disminuye en procesos espontáneos (Callen, 1985). Sin embargo, a pesar de ello, la energía total se conserva siempre.\n",
            encoding="utf-8",
        )
        proj = tmp_path / "study.json"

        # 1. project init
        r = self._run(["--json", "project", "init", str(src), "-o", str(proj)])
        init_data = json.loads(r.stdout)
        assert init_data["compression_mode"] == "adaptive"

        # 2. chunk next
        r = self._run(["--json", "--project", str(proj), "chunk", "next"])
        chunk = json.loads(r.stdout)
        prose_id = [b["id"] for b in chunk["blocks"] if b["kind"] == "prose"][0]

        # 3. glossary add (auto-saved)
        r = self._run([
            "--json", "--project", str(proj),
            "glossary", "add", "--term", "Entropía", "--definition", "Medida de desorden termodinámico", "--page", "1",
        ])
        assert json.loads(r.stdout)["status"] == "added"

        # 4. --dry-run does NOT persist mutation
        r = self._run([
            "--json", "--project", str(proj), "--dry-run",
            "edit", "delete", "--block", prose_id, "--match", "En primer lugar, ", "--reason", "Dry run check",
        ])
        assert json.loads(r.stdout)["edit_count"] == 1
        reloaded = json.loads(proj.read_text(encoding="utf-8"))
        assert len(reloaded["plan"]["edits"]) == 0

        # 5. Real one-shot delete + micro-connector (auto-saved)
        self._run([
            "--json", "--project", str(proj),
            "edit", "delete", "--block", prose_id, "--match", "En primer lugar, cabe señalar que ", "--reason", "Relleno introductorio",
        ])
        self._run([
            "--json", "--project", str(proj),
            "edit", "glue", "--block", prose_id, "--kind", "connector",
            "--match", "Sin embargo, a pesar de ello,", "--replacement", "Sin embargo,", "--reason", "Micro-conector conciso",
        ])
        reloaded = json.loads(proj.read_text(encoding="utf-8"))
        assert len(reloaded["plan"]["edits"]) == 2

        # 6. session undo & redo via CLI
        r_undo = self._run(["--json", "--project", str(proj), "session", "undo"])
        assert json.loads(r_undo.stdout)["status"] == "ok"
        assert len(json.loads(proj.read_text(encoding="utf-8"))["plan"]["edits"]) == 1

        r_redo = self._run(["--json", "--project", str(proj), "session", "redo"])
        assert json.loads(r_redo.stdout)["status"] == "ok"
        assert len(json.loads(proj.read_text(encoding="utf-8"))["plan"]["edits"]) == 2

        # 7. review template + submit
        rev_file = tmp_path / "cli_review.json"
        self._run(["--json", "--project", str(proj), "review", "template", "-o", str(rev_file)])
        rev_data = json.loads(rev_file.read_text(encoding="utf-8"))
        rev_data["reviewer"] = "cli-subprocess-agent"
        for entry in rev_data["blocks"]:
            entry["accepted"] = True
            for k in entry["checks"]:
                entry["checks"][k] = True
            entry["source_evidence"] = "la entropía de un sistema aislado"
            entry["rationale"] = "Ley de entropía, cita y conservación intactas."
        for k in rev_data["global_checks"]:
            rev_data["global_checks"][k] = True
        rev_data["comprehension_checks"] = [
            {
                "question": "¿Qué ocurre con la entropía de un sistema aislado?",
                "source_evidence": "la entropía de un sistema aislado nunca disminuye",
                "output_evidence": "la entropía de un sistema aislado nunca disminuye",
                "equivalent": True,
            }
        ]
        rev_file.write_text(json.dumps(rev_data, ensure_ascii=False, indent=2), encoding="utf-8")
        r_rev = self._run(["--json", "--project", str(proj), "review", "submit", str(rev_file)])
        assert json.loads(r_rev.stdout)["status"] == "completed"

        # 8. export render default PDF + verify
        out_pdf = tmp_path / "termodinamica_estudio.pdf"
        r_exp = self._run(["--json", "--project", str(proj), "export", "render", str(out_pdf)])
        exp_data = json.loads(r_exp.stdout)
        assert exp_data["format"] == "pdf"
        assert exp_data["verified"] is True
        assert out_pdf.read_bytes()[:5] == b"%PDF-"
        assert "entropía de un sistema aislado nunca disminuye" in _extract_pdf_text(out_pdf)
        print(f"\n  CLI Subprocess PDF: {out_pdf} ({exp_data['file_size']:,} bytes)")

        # 9. preview capture via CLI
        r_prev = self._run(["--json", "--project", str(proj), "preview", "capture", "--recipe", "compressed-pdf"])
        prev_data = json.loads(r_prev.stdout)
        assert prev_data["protocol_version"] == "preview-bundle/v1"
        assert Path(prev_data["_manifest_path"]).is_file()
