"""Unit & core tests for cli_anything.docpress."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from cli_anything.docpress.core import edits as edits_mod
from cli_anything.docpress.core import export as export_mod
from cli_anything.docpress.core import project as proj_mod
from cli_anything.docpress.core import review as review_mod
from cli_anything.docpress.core.session import Session, _locked_save_json
from cli_anything.docpress.utils.docpress_backend import DocPressBackendError

SAMPLE_ACADEMIC_MD = """<!-- docpress:page 1 -->

# Metabolismo Celular

En primer lugar, cabe señalar que, sin lugar a dudas, la célula utiliza ATP como moneda energética fundamental en prácticamente todos los organismos vivos conocidos (Lehninger, 2021). Sin embargo, a pesar de todo lo anterior, la hidrólisis de ATP libera 30.5 kJ/mol y nunca contradice las leyes de la termodinámica.

| Ruta | Ganancia neta | Ubicación |
| --- | --- | --- |
| Glucólisis | 2 ATP | Citosol |
| Fosforilación oxidativa | 28 ATP | Mitocondria |

<!-- docpress:page 2 -->

## Regulación Enzimática

Es sumamente importante destacar que las enzimas alostéricas regulan la velocidad de las vías metabólicas en respuesta inmediata a la concentración intracelular de metabolitos clave.
"""


def _make_project(tmp_path: Path, text: str = SAMPLE_ACADEMIC_MD, **kwargs):
    src = tmp_path / "chapter.md"
    src.write_text(text, encoding="utf-8")
    proj_path = tmp_path / "chapter.json"
    proj = proj_mod.init_project(str(src), str(proj_path), **kwargs)
    return proj, proj_path, src


def _first_prose_id(proj: dict, page: int = 1) -> str:
    inv = proj_mod.inspect_document(proj)
    for b in inv["blocks"]:
        if b["kind"] == "prose" and b["page_start"] == page:
            return b["id"]
    raise AssertionError(f"No prose block on page {page}")


def _complete_review(proj: dict, tmp_path: Path) -> Path:
    tmpl_info = review_mod.create_review_template(proj, str(tmp_path / "review.json"))
    rev = tmpl_info["template"]
    inv = proj_mod.inspect_document(proj)
    block_text = {b["id"]: b["text"] for b in inv["blocks"]}
    rev["reviewer"] = "agent-verifier"
    rev["review_method"] = "agent_comparison"
    for entry in rev["blocks"]:
        entry["accepted"] = True
        for k in entry["checks"]:
            entry["checks"][k] = True
        # Quote first 30 chars of the block verbatim
        entry["source_evidence"] = block_text[entry["block_id"]].strip()[:30]
        entry["rationale"] = "Core scientific claim, citation, and units preserved verbatim."
    for k in rev["global_checks"]:
        rev["global_checks"][k] = True
    rev["comprehension_checks"] = [
        {
            "question": "¿Cuál es la moneda energética celular y cuánta energía libera su hidrólisis?",
            "source_evidence": "la célula utiliza ATP",
            "output_evidence": "la célula utiliza ATP",
            "equivalent": True,
        }
    ]
    rev_path = tmp_path / "review_done.json"
    rev_path.write_text(json.dumps(rev, ensure_ascii=False, indent=2), encoding="utf-8")
    return rev_path


class TestSessionAndLocking:
    def test_locked_save_json_atomic_roundtrip(self, tmp_path: Path):
        target = tmp_path / "state.json"
        _locked_save_json(str(target), {"v": 1, "text": "áéíóú"})
        assert json.loads(target.read_text(encoding="utf-8")) == {"v": 1, "text": "áéíóú"}
        _locked_save_json(str(target), {"v": 2})
        assert json.loads(target.read_text(encoding="utf-8")) == {"v": 2}

    def test_undo_redo_and_history(self, tmp_path: Path):
        proj, proj_path, _ = _make_project(tmp_path)
        sess = Session()
        sess.set_project(proj, str(proj_path))
        bid = _first_prose_id(proj, page=1)

        sess.snapshot("delete intro")
        edits_mod.add_delete_edit(
            proj,
            block_id=bid,
            match_text="En primer lugar, cabe señalar que, ",
            reason="Fórmula introductoria vacía",
        )
        assert len(proj["plan"]["edits"]) == 1

        u = sess.undo()
        assert u["undone"] == "delete intro"
        assert len(proj["plan"]["edits"]) == 0

        r = sess.redo()
        assert r["redone"] == "delete intro"
        assert len(proj["plan"]["edits"]) == 1
        assert len(sess.history()) == 1

    def test_undo_empty_raises(self, tmp_path: Path):
        proj, proj_path, _ = _make_project(tmp_path)
        sess = Session()
        sess.set_project(proj, str(proj_path))
        with pytest.raises(RuntimeError, match="Nothing to undo"):
            sess.undo()


class TestProjectAndChunks:
    def test_init_adaptive_by_default(self, tmp_path: Path):
        proj, _, _ = _make_project(tmp_path)
        assert proj["compression_mode"] == "adaptive"
        assert proj["target_retained_percent"] is None
        assert proj["max_words"] is None
        assert proj["inventory_summary"]["page_count"] == 2
        assert proj["inventory_summary"]["words"] > 50

    def test_init_rejects_invalid_constraints(self, tmp_path: Path):
        src = tmp_path / "doc.md"
        src.write_text("Texto de prueba.\n", encoding="utf-8")
        with pytest.raises(ValueError, match="target"):
            proj_mod.init_project(str(src), str(tmp_path / "p1.json"), target=150.0)
        with pytest.raises(ValueError, match="max_words"):
            proj_mod.init_project(str(src), str(tmp_path / "p2.json"), max_words=0)

    def test_pages_and_sliding_chunk_with_glossary(self, tmp_path: Path):
        proj, _, _ = _make_project(tmp_path)
        edits_mod.glossary_add(proj, "ATP", "Adenosín trifosfato", first_page=1)
        pages = proj_mod.list_pages(proj)
        assert pages["page_count"] == 2
        chunk = proj_mod.read_chunk(proj, page=1, context=1)
        assert chunk["page_start"] == 1
        assert len(chunk["following_context"]) >= 1
        assert any(g["term"] == "ATP" for g in chunk["relevant_glossary"])


class TestEditsAndInvariants:
    def test_delete_with_match_and_micro_connector(self, tmp_path: Path):
        proj, _, _ = _make_project(tmp_path)
        bid = _first_prose_id(proj, page=1)
        r1 = edits_mod.add_delete_edit(
            proj,
            block_id=bid,
            match_text="En primer lugar, cabe señalar que, ",
            reason="Fórmula introductoria ornamental",
        )
        assert r1["deletion_count"] == 1
        r2 = edits_mod.add_glue_edit(
            proj,
            block_id=bid,
            kind="connector",
            match_text="Sin embargo, a pesar de todo lo anterior,",
            replacement="Sin embargo,",
            reason="Micro-conector natural sin redundancia",
        )
        assert r2["micro_glue_count"] == 1
        assert r2["compressed_words"] < r2["original_words"]
        candidate = Path(proj["candidate_path"]).read_text(encoding="utf-8")
        assert "Sin embargo, la hidrólisis de ATP libera 30.5 kJ/mol" in candidate

    def test_hard_protected_citation_and_number_blocked(self, tmp_path: Path):
        proj, _, _ = _make_project(tmp_path)
        bid = _first_prose_id(proj, page=1)
        with pytest.raises(DocPressBackendError, match="hard-protected citation"):
            edits_mod.add_delete_edit(
                proj,
                block_id=bid,
                match_text="(Lehninger, 2021)",
                reason="Attempt to delete citation",
            )
        with pytest.raises(DocPressBackendError, match="hard-protected number"):
            edits_mod.add_delete_edit(
                proj,
                block_id=bid,
                match_text="30.5 kJ/mol",
                reason="Attempt to delete unit data",
            )

    def test_caution_span_allowed_with_audit_tracking(self, tmp_path: Path):
        proj, _, _ = _make_project(tmp_path)
        bid = _first_prose_id(proj, page=1)
        report = edits_mod.add_delete_edit(
            proj,
            block_id=bid,
            match_text="sin lugar a dudas, ",
            reason="Muletilla retórica sin valor lógico",
            qualifier_justification="'sin lugar a dudas' es fórmula enfática, no una restricción lógica.",
        )
        assert len(report["caution_touches"]) >= 1
        assert report["caution_touches"][0]["qualifier"].lower() == "sin"
        assert report["caution_touches"][0]["justified"] is True

    def test_ambiguous_match_requires_occurrence(self, tmp_path: Path):
        text = "La célula consume energía y la célula produce calor en exceso.\n"
        proj, _, _ = _make_project(tmp_path, text=text)
        bid = _first_prose_id(proj, page=1)
        with pytest.raises(DocPressBackendError, match="matched 2 times"):
            edits_mod.add_delete_edit(proj, block_id=bid, match_text="célula", reason="Ambiguous")

    def test_connector_rejects_long_paraphrase(self, tmp_path: Path):
        proj, _, _ = _make_project(tmp_path)
        bid = _first_prose_id(proj, page=1)
        with pytest.raises(DocPressBackendError, match="1-4 words"):
            edits_mod.add_glue_edit(
                proj,
                block_id=bid,
                kind="connector",
                match_text="En primer lugar,",
                replacement="Esta es una paráfrasis larga inventada por el modelo",
                reason="Should fail",
            )

    def test_highlight_first_workflow(self, tmp_path: Path):
        proj, _, _ = _make_project(tmp_path)
        bid2 = _first_prose_id(proj, page=2)
        report = edits_mod.apply_highlight_spec(
            proj,
            block_id=bid2,
            keep_texts=[
                "las enzimas alostéricas regulan la velocidad de las vías metabólicas",
                "en respuesta inmediata a la concentración intracelular de metabolitos clave.",
            ],
            bridges=[" "],
            reason="Conservar mecanismo enzimático sin introducción ornamental",
        )
        assert report["compressed_words"] < report["original_words"]
        candidate = Path(proj["candidate_path"]).read_text(encoding="utf-8")
        assert "Es sumamente importante destacar que" not in candidate
        assert "las enzimas alostéricas regulan la velocidad de las vías metabólicas" in candidate

    def test_reset_block_restores_original(self, tmp_path: Path):
        proj, _, _ = _make_project(tmp_path)
        bid = _first_prose_id(proj, page=1)
        edits_mod.add_delete_edit(
            proj, block_id=bid, match_text="En primer lugar, ", reason="Relleno"
        )
        res = edits_mod.reset_block(proj, bid)
        assert res["removed_edits"] == 1
        assert len(proj["plan"]["edits"]) == 0

    def test_glossary_crud(self, tmp_path: Path):
        proj, _, _ = _make_project(tmp_path)
        r = edits_mod.glossary_add(proj, "ATP", "Moneda energética", first_page=1)
        assert r["status"] == "added"
        assert len(edits_mod.glossary_search(proj, "energética")) == 1
        rm = edits_mod.glossary_remove(proj, "ATP")
        assert rm["removed"] == 1
        assert len(proj["glossary"]) == 0

    def test_diff_returns_structured_segments(self, tmp_path: Path):
        proj, _, _ = _make_project(tmp_path)
        bid = _first_prose_id(proj, page=1)
        edits_mod.add_delete_edit(
            proj, block_id=bid, match_text="En primer lugar, ", reason="Relleno"
        )
        diff_data = edits_mod.compute_diff(proj, block_id=bid)
        assert len(diff_data["blocks"]) == 1
        kinds = [s["kind"] for s in diff_data["blocks"][0]["segments"]]
        assert "delete" in kinds and "keep" in kinds


class TestReviewAndExportGuards:
    def test_review_rejects_stale_and_accepts_valid(self, tmp_path: Path):
        proj, _, _ = _make_project(tmp_path)
        bid = _first_prose_id(proj, page=1)
        edits_mod.add_delete_edit(
            proj, block_id=bid, match_text="En primer lugar, ", reason="Relleno"
        )
        rev_path = _complete_review(proj, tmp_path)
        res = review_mod.submit_review(proj, str(rev_path))
        assert res["semantic_status"] == "reviewed"
        assert res["status"] == "completed"

        # Mutate again -> old review becomes stale
        edits_mod.add_delete_edit(
            proj, block_id=bid, match_text="cabe señalar que, ", reason="Relleno"
        )
        with pytest.raises(DocPressBackendError, match="Stale review"):
            review_mod.submit_review(proj, str(rev_path))

    def test_export_blocks_unreviewed_by_default(self, tmp_path: Path):
        proj, _, _ = _make_project(tmp_path)
        bid = _first_prose_id(proj, page=1)
        edits_mod.add_delete_edit(
            proj, block_id=bid, match_text="En primer lugar, ", reason="Relleno"
        )
        with pytest.raises(RuntimeError, match="Semantic review is pending"):
            export_mod.render_output(proj, str(tmp_path / "out.md"), fmt="md")

        # Allowed explicitly with allow_unreviewed=True
        res = export_mod.render_output(
            proj, str(tmp_path / "draft.md"), fmt="md", allow_unreviewed=True
        )
        assert res["reviewed"] is False
        assert Path(res["output_path"]).is_file()

    def test_export_refuses_to_overwrite_source(self, tmp_path: Path):
        proj, _, src = _make_project(tmp_path)
        with pytest.raises(ValueError, match="Refusing to overwrite original source"):
            export_mod.render_output(proj, str(src), fmt="md", overwrite=True)
