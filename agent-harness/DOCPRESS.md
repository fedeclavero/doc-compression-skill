> Historical v5 harness. For DocPress 6, follow [the Cli-craft skill](../skills/docpress/SKILL.md).

# DOCPRESS.md — Architecture & Agent SOP

## 1. Purpose & Philosophy

**DocPress** (`cli-anything-docpress`) is an agent-native CLI harness backed by the Rust engine **`docpress-core`**. It evolves the `doc-compression` skill into a fast, deterministic, zero-API-key tool for **adaptive extractive document compression**.

Unlike traditional abstractive summarizers (which rewrite books in third-person "this chapter is about..."), DocPress models how humans study long textbooks and academic materials:
1. Read each page/chunk with surrounding context and a running concept glossary.
2. Identify the essential clauses and arguments ("highlight") and prune decorative adjectives, filler phrases, and redundancies.
3. Maintain natural coherence and grammatical cohesion via bounded **micro-glue** repairs (`connector`, `agreement`, `capitalization`, `punctuation`, `antecedent`) without paraphrasing or inventing facts.
4. Keep compression **adaptive by default** (dense passages remain intact; verbose passages compress naturally; explicit `--target` or `--max-words` is honored only when requested and never forces semantic loss).
5. Preserve the **source PDF's original visual style** by default (typography, sizes, colors, margins, images, tables, callout boxes), with explicit opt-in presets such as `--style apa` (APA 7th edition).

The **calling coding agent is always the brain** — zero API keys, zero embedded LLMs.

## 2. Architecture

```text
Coding Agent (Claude Code / Codex / Antigravity / Cursor / OpenCode)
   │  one-shot JSON commands or ReplSkin REPL
   ▼
cli-anything-docpress (Python Click harness, PEP 420 cli_anything.docpress)
   ├── core/session.py   -> locked atomic JSON saves (fcntl.flock), undo/redo, auto-save + --dry-run
   ├── core/project.py   -> document ingest, page listing, chunk/context reading
   ├── core/edits.py     -> delete, micro-glue, highlight-first, batch plan, diff, concept glossary
   ├── core/review.py    -> SHA-256 hash-bound semantic & comprehension review
   ├── core/export.py    -> PDF (default, source-style) / HTML / MD / DOCX + .audit.json
   ├── core/preview.py   -> CLI-Anything preview-bundle/v1 producer
   └── utils/docpress_backend.py (hard dependency wrapper)
          │ subprocess JSON RPC
          ▼
docpress-core (compiled Rust binary, core-rs/)
   ├── extract.rs  -> PDF (pdfinfo + pdftohtml -xml + images + OCR), native Rust DOCX/EPUB/HTML/MD/TXT + StyleManifest inference
   ├── parser.rs   -> Unicode scalar-exact block parser + hard_protected_spans + caution_spans
   ├── chunk.rs    -> sliding-window page/block reader + glossary matching
   ├── edits.rs    -> anchored edit engine + substring match resolution + Highlight-First compiler + micro-glue budget + structural invariants
   ├── review.rs   -> hash-bound semantic/comprehension validator
   └── render.rs   -> CSS Paged Media (@page) builder + Google Chrome headless / LibreOffice PDF & DOCX renderer + programmatic PDF verification
```

## 3. Data Model & Session State

Every project consists of:
- `<name>.json`: persistent session file (locked atomic writes) containing `plan`, `glossary`, `last_report`, `review`, `exports`, and undo/redo history.
- `<name>.docpress/`: workspace directory containing:
  - `canonical.md`: immutable extracted canonical UTF-8 source with `<!-- docpress:page N -->` markers.
  - `style_manifest.json`: extracted page dimensions, margins, fonts, sizes, colors, heading hierarchy, and image assets.
  - `assets/`: extracted source images placed at their original anchors.
  - `plan.json`: canonical anchored edit plan with exact Unicode offsets.
  - `candidate.md` & `candidate-<hash>.md`: versioned compressed candidates.
  - `review-<hash>.json`: immutable validated semantic review records.

## 4. Safety & Integrity Invariants (Enforced in Rust)

1. **Zero API keys**: all semantic reasoning belongs to the host agent; Rust guarantees provenance.
2. **Hard-protected spans**: direct quotes, inline code/links/math/images, citations, numbers with units, list markers, and non-prose structural blocks (headings, tables, formulas, code fences, figures, callouts, bibliography/references) cannot be silently broken.
3. **Caution spans**: logical qualifiers and negations (`no`, `nunca`, `solo`, `excepto`, `siempre`, `only`, `unless`, `never`, etc.) are flagged in `caution_touches` and surfaced in review so filler like *"sin lugar a dudas"* can be removed with justification while accidental negation drops are caught.
4. **Micro-glue budget**: bounded `connector` (1–4 words) and `agreement` (1–3 words) repairs are capped per block so paraphrasing cannot masquerade as cohesion glue.
5. **Non-destructive outputs**: source files are never overwritten; every final export can emit a companion `.audit.json`.

## 5. Agent Workflow SOP

```bash
# 1. Initialize project from PDF, DOCX, EPUB, HTML, MD, or TXT
cli-anything-docpress --json project init book.pdf -o book.json

# 2. Read incrementally (page by page or next chunk with context + glossary)
cli-anything-docpress --json --project book.json chunk next --max-words 1200 --context 1

# 3. Record key concepts defined on early pages
cli-anything-docpress --json --project book.json glossary add --term "ATP" --definition "Moneda energética celular" --page 1

# 4. Compress adaptively using deletions + micro-glue OR highlight-first OR batch JSON plan
cli-anything-docpress --json --project book.json edit delete --block b00003 --match "En primer lugar, cabe señalar que " --reason "Fórmula introductoria sin aporte"
cli-anything-docpress --json --project book.json edit glue --block b00003 --kind connector --match "Sin embargo, a pesar de todo lo anterior," --replacement "Sin embargo," --reason "Micro-conector conciso"
# Or Highlight-First:
cli-anything-docpress --json --project book.json edit highlight --block b00005 --keep "las mitocondrias generan ATP" --keep "en células eucariotas." --bridge " " --reason "Conservar núcleo funcional"

# 5. Inspect diff and generate/submit hash-bound semantic review
cli-anything-docpress --json --project book.json edit diff
cli-anything-docpress --json --project book.json review template -o review.json
# (Agent fills review.json with verbatim source_evidence, rationale, and comprehension_checks)
cli-anything-docpress --json --project book.json review submit review.json

# 6. Export final PDF preserving original PDF style (or --style apa if requested)
cli-anything-docpress --json --project book.json export render book_study.pdf
# Optional highlighted-original study view:
cli-anything-docpress --json --project book.json export render book_highlighted.pdf --mode highlighted
```
