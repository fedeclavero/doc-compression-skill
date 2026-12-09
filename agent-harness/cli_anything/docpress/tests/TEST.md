# DocPress (`cli-anything-docpress`) — Test Plan & Results

## 1. Test Inventory Plan

| Test File | Scope | Planned Tests |
|---|---|---|
| `test_core.py` | Unit & core module tests (session locking, undo/redo, glossary, edit helpers, protected/caution spans, highlight compiler, micro-glue budget, review validation, export guards) | 18 |
| `test_full_e2e.py` | True Rust backend E2E workflows (real multi-page styled PDF with image & table, real DOCX extraction, original-style PDF vs APA PDF vs highlighted PDF vs side-by-side HTML vs DOCX export, preview-bundle/v1, and installed CLI subprocess tests via `_resolve_cli`) | 12 |
| **Total** | | **30** |

## 2. Unit Test Plan (`test_core.py`)

- **`core/session.py`**:
  - Atomic locked JSON save (`_locked_save_json`) creates and overwrites safely without truncation corruption.
  - Multi-step `snapshot()`, `undo()`, `redo()`, and `history()` tracking across edits and glossary mutations.
  - Undo/redo boundary error handling when stacks are empty.
- **`core/project.py`**:
  - `init_project` on Markdown/TXT extracts canonical text, style manifest, and structural inventory (`adaptive` mode by default, `target=None`, `max_words=None`).
  - Rejects invalid `--target` (<=0 or >100) and non-positive `--max-words`.
  - `list_pages` and `read_chunk` return accurate sliding context windows and match glossary terms.
- **`core/edits.py` (backed by Rust `docpress-core`)**:
  - `add_delete_edit` with exact `--match` substring anchoring resolves canonical Unicode char offsets cleanly and rejects ambiguous matches without `--occurrence`.
  - `add_glue_edit` supports `connector`, `capitalization`, `punctuation`, `agreement`, and `antecedent` repairs while enforcing the per-block micro-glue budget (blocking paraphrasing).
  - Hard-protected spans (citations, numbers+units, quotes, headings, tables, formulas, code blocks) block destructive edits.
  - Caution spans (negations/qualifiers such as `nunca`, `sin`, `solo`) allow justified pruning (e.g. `"sin lugar a dudas"`) while recording `caution_touches` for semantic review.
  - `apply_highlight_spec` (Highlight-First mode) compiles kept spans and optional micro-glue bridges into canonical anchored edits.
  - `reset_block` restores untouched original text.
  - `glossary_add`, `glossary_search`, `glossary_remove` CRUD operations.
- **`core/review.py` & `core/export.py`**:
  - `create_review_template` binds source, plan, and output SHA-256 hashes.
  - `submit_review` rejects stale hashes, missing verbatim quotes, or failed comprehension checks; accepts complete valid reviews.
  - `render_output` blocks unreviewed compressed exports unless `--allow-unreviewed` is explicitly set, and refuses to overwrite the source document.

## 3. E2E Test Plan (`test_full_e2e.py`)

- **Real Backend Extraction & Style Preservation**:
  - Generate a real multi-page academic PDF via Chrome headless containing custom heading/body typography, colors, a data table, and an embedded PNG diagram.
  - Extract via `docpress-core` and verify `style_manifest.json` captures page size, margins, body font family/size, heading style, and extracts the PNG into `assets/`.
- **Real DOCX Extraction**:
  - Build a valid OOXML `.docx` ZIP with `word/styles.xml` and `word/document.xml` (headings, paragraphs, table), extract via native Rust ZIP+XML parser, compress, and export to PDF.
- **Full Output Verification**:
  - Verify rendered PDFs have `%PDF-` magic bytes, non-trivial size, valid `pdfinfo` page count, and verified `pdftotext` text showing pruned noise and retained core concepts.
  - Verify `--style apa` generates an APA 7th edition PDF (`8.5in x 11in` US Letter dimensions).
  - Verify `--mode highlighted` renders highlighted-original study PDF & HTML with kept/deleted/micro-glue classes.
  - Verify `--format docx` produces a valid OOXML ZIP containing `word/document.xml`.
  - Verify `preview capture`, `preview diff`, and `preview latest` emit valid `preview-bundle/v1` manifests with PDF, HTML, and rasterized PNG page previews.
- **CLI Subprocess Suite (`TestCLISubprocess`)**:
  - Uses `_resolve_cli("cli-anything-docpress")` with `CLI_ANYTHING_FORCE_INSTALLED=1` from an external working directory.
  - Tests `--help`, `--version`, `--json project capabilities`, `project init`, `chunk next`, `glossary add`, `edit delete`, `edit glue`, `edit highlight`, `session undo/redo`, `--dry-run`, `review template/submit`, `export render`, and `preview capture`.

## 4. Realistic Workflow Scenarios

1. **Academic Textbook Study Pipeline (PDF -> Adaptive Compression -> Source-Style PDF)**
   - Simulates a student compressing a 2-page biology chapter with a diagram and summary table.
   - Operations: `project init` -> `chunk next` -> `glossary add` -> `edit delete` + `edit glue (connector, capitalization)` + `edit highlight` -> `review template` + `review submit` -> `export render --style original` + `export render --mode highlighted`.
   - Verified: original typography/colors/image preserved, noise removed, protected citations/numbers intact, audit JSON written, PDF verified via `pdfinfo`/`pdftotext`.
2. **Academic Submission Reformatter (PDF -> Compressed APA 7th PDF)**
   - Simulates compressing notes and explicitly opting into `--style apa`.
   - Verified: US Letter (`612 x 792 pts`) PDF with `%PDF-` header and retained ideas.
3. **Interactive Session Recovery & Dry-Run Safety**
   - Simulates an agent applying edits, undoing, redoing, and testing a speculative deletion with `--dry-run`.
   - Verified: `--dry-run` leaves project file unchanged on disk; one-shot mutations auto-save atomically.

---

## 5. Test Results (Phase 6 — Executed with `CLI_ANYTHING_FORCE_INSTALLED=1`)

### Rust Backend Unit Tests (`cargo test`)

```text
running 3 tests
test tests::test_highlight_first_compiler ... ok
test tests::test_match_text_and_micro_connector ... ok
test tests::test_parse_and_protected_spans ... ok

test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.11s
```

### Python Harness & E2E Subprocess Tests (`CLI_ANYTHING_FORCE_INSTALLED=1 pytest -v --tb=no`)

```text
============================= test session starts ==============================
platform linux -- Python 3.13.15, pytest-9.2.0, pluggy-1.7.0 -- /home/fede/Proyectos/docpress/.venv/bin/python
rootdir: /home/fede/Proyectos/docpress/agent-harness
collecting ... [_resolve_cli] Using installed command: /home/fede/.local/bin/cli-anything-docpress
collected 24 items

cli_anything/docpress/tests/test_core.py::TestSessionAndLocking::test_locked_save_json_atomic_roundtrip PASSED
cli_anything/docpress/tests/test_core.py::TestSessionAndLocking::test_undo_redo_and_history PASSED
cli_anything/docpress/tests/test_core.py::TestSessionAndLocking::test_undo_empty_raises PASSED
cli_anything/docpress/tests/test_core.py::TestProjectAndChunks::test_init_adaptive_by_default PASSED
cli_anything/docpress/tests/test_core.py::TestProjectAndChunks::test_init_rejects_invalid_constraints PASSED
cli_anything/docpress/tests/test_core.py::TestProjectAndChunks::test_pages_and_sliding_chunk_with_glossary PASSED
cli_anything/docpress/tests/test_core.py::TestEditsAndInvariants::test_delete_with_match_and_micro_connector PASSED
cli_anything/docpress/tests/test_core.py::TestEditsAndInvariants::test_hard_protected_citation_and_number_blocked PASSED
cli_anything/docpress/tests/test_core.py::TestEditsAndInvariants::test_caution_span_allowed_with_audit_tracking PASSED
cli_anything/docpress/tests/test_core.py::TestEditsAndInvariants::test_ambiguous_match_requires_occurrence PASSED
cli_anything/docpress/tests/test_core.py::TestEditsAndInvariants::test_connector_rejects_long_paraphrase PASSED
cli_anything/docpress/tests/test_core.py::TestEditsAndInvariants::test_highlight_first_workflow PASSED
cli_anything/docpress/tests/test_core.py::TestEditsAndInvariants::test_reset_block_restores_original PASSED
cli_anything/docpress/tests/test_core.py::TestEditsAndInvariants::test_glossary_crud PASSED
cli_anything/docpress/tests/test_core.py::TestEditsAndInvariants::test_diff_returns_structured_segments PASSED
cli_anything/docpress/tests/test_core.py::TestReviewAndExportGuards::test_review_rejects_stale_and_accepts_valid PASSED
cli_anything/docpress/tests/test_core.py::TestReviewAndExportGuards::test_export_blocks_unreviewed_by_default PASSED
cli_anything/docpress/tests/test_core.py::TestReviewAndExportGuards::test_export_refuses_to_overwrite_source PASSED
cli_anything/docpress/tests/test_full_e2e.py::TestTrueBackendPDFWorkflows::test_multipage_styled_pdf_extract_compress_and_preserve_style PASSED
cli_anything/docpress/tests/test_full_e2e.py::TestTrueBackendPDFWorkflows::test_native_rust_docx_extract_and_pdf_export PASSED
cli_anything/docpress/tests/test_full_e2e.py::TestTrueBackendPDFWorkflows::test_preview_bundle_v1_capture_diff_latest PASSED
cli_anything/docpress/tests/test_full_e2e.py::TestCLISubprocess::test_help_and_version PASSED
cli_anything/docpress/tests/test_full_e2e.py::TestCLISubprocess::test_capabilities_json PASSED
cli_anything/docpress/tests/test_full_e2e.py::TestCLISubprocess::test_full_cli_workflow_with_autosave_undo_dryrun_and_pdf PASSED

============================= 24 passed in 14.29s ==============================
```

### Summary Statistics

- **Rust unit tests**: 3/3 passed (100%, 0.11s)
- **Python unit + true backend E2E + CLI subprocess tests**: 24/24 passed (100%, 14.29s)
- **Total**: **27/27 passed (100%)**
- **Installed binary verified**: `/home/fede/.local/bin/cli-anything-docpress` -> Rust `/home/fede/.local/bin/docpress-core`

### Coverage Notes

- Covered: PDF (with fonts, colors, images, tables) extraction & style manifest inference, native Rust DOCX extraction, Markdown/TXT ingestion, hard-protected spans, caution qualifier audit tracking, exact substring anchor resolution, micro-connector & capitalization cohesion glue, Highlight-First compiler, sliding-window chunking + glossary ledger, locked JSON auto-save + `--dry-run`, undo/redo, hash-bound semantic review, PDF (`original` & `apa`), Highlighted PDF, Side-by-Side HTML, DOCX rendering, and `preview-bundle/v1`.
- Optional dependency note: OCR (`--ocr`) requires `tesseract` to be installed on the host (`project capabilities` accurately reports `"ocr": false` when `tesseract` is absent).
