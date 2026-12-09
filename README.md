<p align="center">
  <img src="assets/banner.svg" alt="DocPress (cli-anything-docpress) — Adaptive extractive document compression CLI in Rust for AI coding agents" width="100%" />
</p>

<p align="center">
  <a href="README.md"><strong>English</strong></a> ·
  <a href="README.es.md">Español</a> ·
  <a href="llms.txt">llms.txt</a> ·
  <a href="skills/cli-anything-docpress/SKILL.md">Agent SKILL.md</a> ·
  <a href="agent-harness/DOCPRESS.md">Architecture SOP</a> ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

<p align="center">
  <img alt="Version 5.0.0" src="https://img.shields.io/badge/version-5.0.0-247c68?style=flat-square" />
  <img alt="Rust Engine" src="https://img.shields.io/badge/engine-Rust_docpress--core-dea584?style=flat-square" />
  <img alt="CLI-Anything Harness" src="https://img.shields.io/badge/CLI--Anything-PEP_420-182e29?style=flat-square" />
  <img alt="Zero API Keys" src="https://img.shields.io/badge/API_keys-zero-0b7a75?style=flat-square" />
  <img alt="License MIT" src="https://img.shields.io/badge/license-MIT-49635b?style=flat-square" />
</p>

# DocPress (`cli-anything-docpress`) — Adaptive Extractive Document Compression CLI for AI Agents

**DocPress (`cli-anything-docpress`) is an open-source, zero-API-key CLI and agent skill built in Rust (`docpress-core`) with the CLI-Anything methodology for shortening textbooks, academic papers, PDFs, books, and study material without paraphrasing.** Instead of generating third-person abstractive summaries (*"this chapter is about..."*), DocPress models how humans actually study: the calling coding agent reads each page in context, highlights essential ideas, prunes ornamental adjectives and filler, adds minimal micro-connectors for natural cohesion, verifies semantic fidelity via SHA-256-bound reviews, and renders a **compressed PDF that preserves the original PDF's fonts, sizes, margins, images, tables, and callout boxes**.

> **Evolves and supersedes `doc-compression` v4.0.0.** Version 5.0.0 replaces the standalone Python scripts with a compiled Rust backend (`docpress-core`), a stateful CLI-Anything harness (`cli-anything-docpress`), native DOCX/EPUB extraction, Highlight-First compilation, bounded micro-glue cohesion, cross-page concept glossaries, and source-style PDF preservation.

---

## Why Extractive Compression Beats Abstractive Summarization for Studying

Traditional LLM summarizers compress a 100-page textbook into bullet points by rewriting the author's prose. That workflow loses definitions, subtle negations (*"does not imply causation"*), edge-case qualifiers, exact figures, and the logical structure needed to pass exams or conduct research.

DocPress solves this with **adaptive extractive compression**:

| Capability | Traditional AI Summarizer | `doc-compression` v4 (Python) | **DocPress v5 (`cli-anything-docpress`, Rust)** |
|---|---|---|---|
| **Compression style** | Abstractive rewrite ("book report") | Strict literal deletion | **Adaptive deletion + Highlight-First + bounded micro-glue cohesion** |
| **Core engine** | External LLM API | Pure Python regex scripts | **Compiled Rust (`docpress-core`) with exact Unicode scalar offsets** |
| **API keys required** | Yes (OpenAI / Anthropic / etc.) | None (agent is the brain) | **Zero API keys (any coding agent is the brain)** |
| **Input formats** | Plain text / partial PDF | TXT, MD, text PDF | **6 formats: PDF (layout + images + optional OCR), DOCX, EPUB, HTML, MD, TXT** |
| **Output formats** | Markdown / chat text | MD, HTML, plain LibreOffice PDF | **4 formats: Source-style PDF (default), HTML, MD, DOCX** |
| **Visual style preservation** | None | Hardcoded generic serif | **`--style original` mirrors source fonts, sizes, colors, margins, images & tables (+ optional `--style apa`)** |
| **Study & audit views** | None | JSON audit only | **3 modes: `compressed`, `highlighted` (study marker view), `side-by-side`** |
| **100+ page book support** | Truncated / context drift | Manual chunking | **Sliding-window `chunk next` + persistent cross-page `glossary` + locked sessions & `undo`/`redo`** |
| **Verified test coverage** | N/A | Unit tests | **27/27 passing tests (3 Rust unit + 24 Python/E2E/installed subprocess tests)** |

---

## Key Capabilities & Engineering Guarantees

1. **Agent-as-the-Brain Architecture (Zero API Keys):** Works natively with **Claude Code**, **OpenAI Codex**, **Google Antigravity**, **Cursor**, **OpenCode**, and any terminal-capable coding agent via deterministic `--json` responses and exit codes (`0` = ok, `1` = integrity block, `2` = input/backend error).
2. **Human-Study Highlighting & Micro-Glue Cohesion:**
   - **Exact substring anchoring (`--match`):** Agents never have to hand-count Unicode character offsets; Rust resolves and canonicalizes exact scalar offsets and rejects ambiguous matches.
   - **Highlight-First mode (`edit highlight --keep ...`):** Agents select the essential phrases to keep; Rust compiles all surrounding cuts and bridges automatically.
   - **Bounded micro-glue (`edit glue`):** Supports `connector` (1–4 words), `agreement` (1–3 words), `capitalization`, `punctuation`, and local `antecedent` resolution—capped per block so paraphrasing is mechanically impossible.
3. **Two-Tier Semantic Protection:**
   - **Hard-protected spans (cannot be broken):** direct quotations, citations `(Author, 2021)`, numbers with units (`30.5 kJ/mol`, `42%`), inline math/code/links, headings, tables, formulas, code fences, images, callouts, and bibliographies.
   - **Caution qualifiers (`caution_spans`):** logical qualifiers and negations (`no`, `never`, `nunca`, `sin`, `only`, `solo`, `except`, `unless`, `always`) are tracked in `caution_touches` so rhetorical filler (*"sin lugar a dudas"*) can be removed with explicit justification while accidental negation drops are flagged before delivery.
4. **Always Adaptive by Default:** No rigid `light`/`dense` presets. Dense passages (theorems, definitions, legal clauses) remain untouched while verbose prose compresses naturally. Optional `--target <pct>` and `--max-words <N>` are evaluated honestly without ever forcing loss of meaning.
5. **Source-Style PDF Delivery (Default):** Extracts a `style_manifest.json` from source PDFs (via Poppler `pdftohtml -xml` + `pdfinfo`) and DOCX files (`word/styles.xml`), then renders compressed study PDFs via CSS Paged Media (`@page`) + Google Chrome headless (or LibreOffice fallback), programmatically verified with `%PDF-` magic bytes, `pdfinfo`, and `pdftotext`.
6. **Stateful CLI-Anything Harness:** Built to the [HKUDS CLI-Anything](https://github.com/HKUDS/CLI-Anything) specification with PEP 420 namespace packaging (`cli_anything.docpress`), `ReplSkin` default REPL, exclusive `fcntl.flock` atomic JSON saves, one-shot auto-save + `--dry-run`, full `session undo`/`redo`, and `preview-bundle/v1` visual snapshots.

---

## Architecture

```text
Coding Agent (Claude Code / Codex / Antigravity / Cursor / OpenCode)
   │  one-shot --json commands or interactive ReplSkin REPL
   ▼
cli-anything-docpress (Python Click harness, PEP 420 cli_anything.docpress)
   ├── core/project.py   -> ingest, page map, sliding chunk + context reader
   ├── core/edits.py     -> delete, micro-glue, highlight-first, batch plan, diff, glossary
   ├── core/review.py    -> SHA-256 hash-bound semantic & comprehension review
   ├── core/export.py    -> PDF (default original style / APA 7th / clean), HTML, MD, DOCX
   ├── core/preview.py   -> preview-bundle/v1 producer (PDF + HTML + PNG page rasters)
   └── core/session.py   -> locked atomic JSON saves, auto-save + --dry-run, undo/redo
          │ subprocess JSON RPC
          ▼
docpress-core (compiled Rust binary, core-rs/)
   ├── extract.rs  -> PDF (pdfinfo + pdftohtml -xml + assets + optional OCR), native DOCX/EPUB/HTML/MD/TXT
   ├── parser.rs   -> Unicode scalar-exact block parser + hard_protected & caution_spans
   ├── chunk.rs    -> sliding-window reader + cross-page glossary matcher
   ├── edits.rs    -> anchored edit engine + Highlight-First compiler + micro-glue budget
   ├── review.rs   -> hash-bound semantic & comprehension validator
   └── render.rs   -> CSS Paged Media (@page) builder + Chrome headless / LibreOffice renderer + PDF verifier
```

---

## Installation

### 1. Install the Agent Skill (via `skills.sh`)

```bash
npx skills add fedeclavero/doc-compression-skill --skill cli-anything-docpress
```

### 2. Build & Install the Rust Backend (`docpress-core`)

Requires Rust 1.75+ (`cargo`), `poppler-utils` (`pdfinfo`, `pdftohtml`, `pdftotext`, `pdftoppm`), and Google Chrome / Chromium or LibreOffice for PDF rendering:

```bash
git clone https://github.com/fedeclavero/doc-compression-skill.git
cd doc-compression-skill/core-rs
cargo build --release
mkdir -p ~/.local/bin
ln -sf "$(pwd)/target/release/docpress-core" ~/.local/bin/docpress-core
```

### 3. Install the CLI-Anything Harness (`cli-anything-docpress`)

```bash
cd ../agent-harness
pip install -e .
cli-anything-docpress --json project capabilities
```

---

## Quick Start: End-to-End Study Workflow

```bash
# 1. Ingest a textbook PDF, DOCX, EPUB, HTML, Markdown, or TXT file
cli-anything-docpress --json project init chapter.pdf -o chapter.json

# 2. Read incrementally with sliding context and active glossary terms
cli-anything-docpress --json --project chapter.json chunk next --max-words 1200 --context 1

# 3. Record key definitions for cross-chapter continuity
cli-anything-docpress --json --project chapter.json glossary add \
  --term "ATP" \
  --definition "Primary cellular energy carrier (hydrolysis releases 30.5 kJ/mol)" \
  --page 1

# 4. Compress adaptively via deletions + micro-connectors OR Highlight-First mode
cli-anything-docpress --json --project chapter.json edit delete \
  --block b00003 \
  --match "First of all, it is worth noting that, without a doubt, " \
  --reason "Ornamental introductory filler" \
  --qualifier-justification "'without a doubt' is rhetorical emphasis, not a logical constraint"

cli-anything-docpress --json --project chapter.json edit glue \
  --block b00003 \
  --kind connector \
  --match "However, despite everything mentioned above," \
  --replacement "However," \
  --reason "Concise micro-connector preserving contrast"

# Or Highlight-First study mode:
cli-anything-docpress --json --project chapter.json edit highlight \
  --block b00005 \
  --keep "allosteric enzymes regulate metabolic pathway velocity" \
  --keep "in response to intracellular metabolite concentrations." \
  --bridge " " \
  --reason "Retain core regulatory mechanism verbatim"

# 5. Inspect diff and complete SHA-256-bound semantic review
cli-anything-docpress --json --project chapter.json edit diff
cli-anything-docpress --json --project chapter.json review template -o review.json
# (Agent verifies changed blocks, quotes verbatim source_evidence, adds comprehension_checks)
cli-anything-docpress --json --project chapter.json review submit review.json

# 6. Export compressed PDF preserving the original PDF's visual style (default)
cli-anything-docpress --json --project chapter.json export render chapter_study.pdf

# Optional exports: APA 7th edition PDF or Highlighted-Original study audit PDF
cli-anything-docpress --json --project chapter.json export render chapter_apa.pdf --style apa
cli-anything-docpress --json --project chapter.json export render chapter_highlighted.pdf --mode highlighted
```

### Example Prompts for Coding Agents

> Use `cli-anything-docpress` to compress `biochemistry_ch1.pdf` adaptively for studying. Keep all definitions, formulas, figures, tables, and citations intact; remove filler and maintain natural flow with minimal micro-connectors. Deliver a PDF matching the original document's layout and typography.

> Comprimí `apunte_civil.pdf` con `cli-anything-docpress` sin reescribir ni perder ideas originales. Mantené el estilo visual del PDF original y entregame además una versión `--mode highlighted` para ver qué se recortó.

---

## Command Groups Reference

| Group | Subcommands | Purpose |
|---|---|---|
| `project` | `capabilities`, `init`, `open`, `info`, `save` | Ingest documents, inspect engine support, manage sessions |
| `chunk` | `pages`, `next`, `read`, `inspect` | Read 100+ page books incrementally with context and span metadata |
| `glossary` | `add`, `list`, `search`, `remove` | Track key definitions across chapters so later cuts stay coherent |
| `edit` | `delete`, `glue`, `highlight`, `apply-plan`, `reset-block`, `list`, `diff` | Apply anchored cuts, bounded micro-glue, or Highlight-First selections |
| `review` | `template`, `submit`, `status` | Generate and validate SHA-256-bound semantic & comprehension reviews |
| `export` | `render`, `audit` | Render `pdf` (default), `html`, `md`, `docx` in `original`, `apa`, or `clean` style |
| `preview` | `recipes`, `capture`, `diff`, `latest` | Publish truthful `preview-bundle/v1` snapshots (PDF + HTML + PNG rasters) |
| `session` | `status`, `undo`, `redo`, `history` | Manage undo/redo stacks and session history |
| `repl` | *(default when called with no args)* | Interactive `ReplSkin` terminal session |

---

## Testing & Verification

Run both the Rust unit suite and the full CLI-Anything unit + true-backend E2E + installed subprocess suite:

```bash
# 1. Rust unit tests (3/3 passing)
cd core-rs && cargo test

# 2. Python unit + E2E + installed CLI subprocess tests (24/24 passing)
cd ../agent-harness
CLI_ANYTHING_FORCE_INSTALLED=1 pytest cli_anything/docpress/tests/ -v -s
```

See [TEST.md](agent-harness/cli_anything/docpress/tests/TEST.md) for the full test plan, realistic workflow scenarios, and verified test output.

---

## Frequently Asked Questions (FAQ)

### How is DocPress different from asking ChatGPT or Claude to "summarize this PDF"?
Standard LLM prompts perform **abstractive summarization**: they rewrite the text in third person, compress unevenly, drop subtle qualifiers/negations, and strip the document's layout and visuals. DocPress performs **adaptive extractive compression**: it preserves the author's original ideas, order, citations, numbers, tables, formulas, and images, prunes only verifiable filler/redundancy with SHA-256 provenance, and exports a PDF matching the source document's original typography and layout.

### Does DocPress require an OpenAI, Anthropic, or Gemini API key?
No. DocPress uses **zero API keys** and embeds no LLM. The coding agent invoking `cli-anything-docpress` (Claude Code, Codex, Antigravity, Cursor, OpenCode, etc.) performs all semantic judgment while the Rust `docpress-core` engine enforces deterministic offsets, structural protection, micro-glue caps, review hashes, and PDF rendering.

### Does it preserve the original PDF fonts, sizes, images, and tables?
Yes. By default (`--style original`), `docpress-core` inspects the source PDF with Poppler (`pdftohtml -xml` + `pdfinfo`) to build a `StyleManifest` capturing page dimensions, margins, body/heading fonts, sizes, colors, and embedded image assets, then reconstructs the compressed PDF using CSS Paged Media (`@page`) rendered through headless Chrome (with LibreOffice fallback). You can also explicitly opt into `--style apa` (APA 7th edition) or `--style clean`.

### How does DocPress handle 100+ page textbooks without hitting LLM context limits?
DocPress persists resumable, file-locked sessions (`<project>.json`) and exposes `chunk next --max-words 1200 --context 1` to stream pages/blocks incrementally with read-only preceding/following context plus automatic cross-page `glossary` matching so concepts defined on page 5 are never orphaned on page 80.

### Can DocPress break grammar when deleting words?
Pure deletion often breaks gender/number agreement or transitions—especially in Spanish and Romance languages. DocPress solves this with bounded **micro-glue repairs** (`edit glue --kind connector|agreement|capitalization|punctuation|antecedent`) capped per block so sentences read naturally while mechanically preventing paraphrasing.

### What if a PDF is scanned (image-only)?
Pass `--ocr --lang spa+eng` to `project init` (requires `tesseract` and `pdftoppm` installed on the host). Run `cli-anything-docpress --json project capabilities` to check whether OCR and PDF engines are active on your machine.

---

## License

MIT License — see [LICENSE](LICENSE). Built with [Rust](https://www.rust-lang.org/) and the [CLI-Anything](https://github.com/HKUDS/CLI-Anything) harness methodology.
