---
name: cli-anything-docpress
description: >-
  Adaptive extractive document compression CLI (Rust docpress-core backend) for
  studying textbooks, academic papers, chapters, books, and general reading
  material without paraphrasing or losing original ideas. Use for "compress this
  PDF/book/chapter", "comprimí este PDF/texto", "resumí para estudiar sin perder
  ideas", "acortá sin reescribir", "resaltá lo importante y armá el texto", or
  any request to make study material shorter while preserving coherence, natural
  cohesion, and the original PDF visual style (fonts, sizes, images, tables,
  boxes). Evolves and supersedes doc-compression. Zero API keys; the calling
  coding agent is always the brain.
---

# cli-anything-docpress

Agent-native CLI harness for **DocPress** (`docpress-core` in Rust): adaptive extractive document compression with natural micro-glue cohesion and source-style PDF preservation.

**Core principle:** The calling coding agent is **always the brain** (zero API keys, zero embedded LLMs). The agent reads each page/chunk with context, decides what is essential vs. ornamental, and submits traceable edits; the Rust backend guarantees Unicode-exact provenance, protects structural elements, enforces micro-glue budgets, validates hash-bound semantic reviews, and renders high-fidelity PDFs preserving the original document's visual style.

## Editorial & Compression Contract

1. **Extractive, never abstractive:** Do NOT write third-person book reports ("this chapter explains..."). Model human study highlighting: keep the author's ideas, arguments, and voice while pruning decorative adjectives, rhetorical filler, tangents, and redundancies.
2. **Natural cohesion via micro-glue:** Deletions may be paired with bounded micro-glue repairs (`connector` 1–4 words, `agreement` 1–3 words, `capitalization`, `punctuation`, `antecedent`) so the compressed text reads naturally without paraphrasing or inventing content.
3. **Always adaptive (no preset modes):** Do NOT force a uniform percentage across pages. Dense passages (definitions, theorems, proofs, legal articles) may remain nearly intact; verbose passages compress naturally. Only apply `--target <pct>` or `--max-words <N>` if the user explicitly requests a target — and never sacrifice meaning to hit a number.
4. **Protect meaning & structure:**
   - **Hard-protected by Rust:** direct quotes, citations, numbers with units, inline math/code/links, headings, tables, formulas, code fences, figures/images, callouts, and bibliography/references.
   - **Caution qualifiers:** logical negations and qualifiers (`no`, `nunca`, `solo`, `excepto`, `siempre`, `only`, `unless`, `never`, etc.) are audited in `caution_touches`. Filler like *"sin lugar a dudas"* can be removed with `--qualifier-justification`; true logical constraints must never be dropped.
5. **Default delivery = PDF preserving original style:** Unless the user specifies another format or style, deliver a **PDF** rendered with `--style original` (reproducing the source PDF/DOCX typography, sizes, colors, margins, images, tables, and boxes). Offer `--style apa` (APA 7th edition) or `--mode highlighted` (original text with kept spans highlighted) only when requested or clearly helpful.
6. **Non-destructive:** Never overwrite the original file; always write to new versioned output paths with companion `.audit.json`.

## Prerequisites & Installation

- **CLI binary:** `cli-anything-docpress` (installed at `~/.local/bin/cli-anything-docpress`)
- **Rust engine:** `docpress-core` (installed at `~/.local/bin/docpress-core`, source at `/home/fede/Proyectos/docpress/core-rs`)
- **System tools:** `poppler-utils` (`pdfinfo`, `pdftohtml`, `pdftotext`, `pdftoppm`), `google-chrome`/`chromium`, `libreoffice`

Check engine readiness:

```bash
cli-anything-docpress --json project capabilities
```

## Command Groups

Always pass `--json` before subcommands for machine-readable output, and `--project <file.json>` for one-shot stateful operations (mutations auto-save atomically unless `--dry-run` is passed).

### `project` — Project lifecycle & capabilities
| Command | Purpose |
|---|---|
| `project capabilities` | Report Rust backend and installed PDF/DOCX/OCR engines |
| `project init <src> -o <proj.json> [--target N] [--max-words N] [--ocr]` | Extract source (`PDF/DOCX/EPUB/HTML/MD/TXT`), infer `StyleManifest`, extract images, create session |
| `project open <proj.json>` | Open existing session in REPL |
| `project info` | Show source format, style summary, word metrics, edit count, review status |
| `project save [-o <path>]` | Explicitly save session JSON |

### `chunk` — Page/block reading with sliding context
| Command | Purpose |
|---|---|
| `chunk pages` | List all pages with word counts, compressible words, and edit progress |
| `chunk next [--max-words 1200] [--context 1]` | Fetch the next uncompressed chunk with preceding/following context & matching glossary entries |
| `chunk read [--page N] [--page-to M] [--block-id ID] [--context 1]` | Read specific pages or block with context |
| `chunk inspect` | Return full structural inventory (`blocks`, `hard_protected_spans`, `caution_spans`) |

### `glossary` — Cross-page concept ledger (essential for 100+ page books)
| Command | Purpose |
|---|---|
| `glossary add --term T --definition D [--page N] [--block-id B]` | Record a key concept/definition so later pages see it automatically in `chunk next` |
| `glossary list` | List all tracked concepts |
| `glossary search <query>` | Search recorded definitions |
| `glossary remove <term>` | Remove a glossary entry |

### `edit` — Deletions, micro-glue cohesion, Highlight-First, batch plans & diffs
| Command | Purpose |
|---|---|
| `edit delete --block B --match "..." [--occurrence K] --reason "..." [--qualifier-justification "..."]` | Prune ornamental/redundant span (exact substring or `--start/--end` Unicode offsets) |
| `edit glue --block B --kind connector\|agreement\|capitalization\|punctuation\|antecedent --match "..." --replacement "..." --reason "..."` | Minimal bounded cohesion repair maintaining natural flow |
| `edit highlight --block B --keep "..." [--keep "..."] [--bridge " "] --reason "..."` | Highlight-First study mode: specify kept spans; Rust compiles canonical deletions & bridges |
| `edit apply-plan <plan.json> [--replace]` | Apply a batch JSON plan for a whole page or chapter |
| `edit reset-block <block_id>` | Restore a block to its untouched original text |
| `edit list [--block B]` | List active canonical edits |
| `edit diff [--block B]` | Show exact kept/deleted/micro-glue diff segments |

### `review` — Hash-bound semantic & comprehension review
| Command | Purpose |
|---|---|
| `review template [-o review.json]` | Generate review template bound to current source/plan/output SHA-256 hashes |
| `review submit <review.json>` | Validate verbatim source evidence, block checks, global checks, and comprehension equivalence in Rust |
| `review status` | Inspect review state and touched `caution_touches` |

### `export` — Rendering & provenance audit
| Command | Purpose |
|---|---|
| `export render <out.pdf> [--format pdf\|html\|md\|docx] [--style original\|apa\|clean] [--mode compressed\|highlighted\|side-by-side] [--allow-unreviewed]` | Render final study document (default: **PDF** with `--style original` and `--mode compressed`) + companion `.audit.json` |
| `export audit <out.audit.json>` | Export standalone provenance & metrics audit JSON |

### `preview` — Visual checkpoints (`preview-bundle/v1`)
Producer commands (called by agents):
- `cli-anything-docpress --json --project p.json preview recipes`
- `cli-anything-docpress --json --project p.json preview capture --recipe compressed-pdf|highlighted-study|side-by-side [--style original|apa|clean]`
- `cli-anything-docpress --json --project p.json preview diff`
- `cli-anything-docpress --json --project p.json preview latest [--recipe ...]`

Consumer commands (read-only human inspection via `cli-hub`, never a render path):
- `cli-hub previews inspect <bundle_dir>`
- `cli-hub previews open <bundle_dir>`

### `session` — Undo, redo, and history
| Command | Purpose |
|---|---|
| `session status` | Inspect project path, stage, dirty flag, undo/redo depth |
| `session undo` | Undo last mutation and resync candidate |
| `session redo` | Redo undone mutation and resync candidate |
| `session history` | View timestamped action log |

## Standard End-to-End Agent Workflow

```bash
# 1. Ingest document (PDF, DOCX, EPUB, HTML, MD, or TXT)
cli-anything-docpress --json project init "/abs/path/chapter.pdf" -o "/abs/path/chapter.json"

# 2. Loop page/chunk by chunk until remaining_uncompressed_blocks == 0
cli-anything-docpress --json --project "/abs/path/chapter.json" chunk next --max-words 1200 --context 1

# 3. Track key terms introduced on early pages
cli-anything-docpress --json --project "/abs/path/chapter.json" glossary add \
  --term "Fosforilación oxidativa" \
  --definition "Síntesis mitocondrial de ATP acoplada al transporte de electrones" \
  --page 1

# 4. Compress adaptively (single edits, Highlight-First, or batch apply-plan)
cli-anything-docpress --json --project "/abs/path/chapter.json" edit delete \
  --block b00003 \
  --match "En primer lugar, cabe señalar que, " \
  --reason "Fórmula introductoria ornamental sin carga informativa"

cli-anything-docpress --json --project "/abs/path/chapter.json" edit glue \
  --block b00003 \
  --kind connector \
  --match "Sin embargo, a pesar de todo lo anterior," \
  --replacement "Sin embargo," \
  --reason "Micro-conector conciso conservando relación de contraste"

# Or Highlight-First mode (keep only highlighted essential spans):
cli-anything-docpress --json --project "/abs/path/chapter.json" edit highlight \
  --block b00005 \
  --keep "las enzimas alostéricas regulan la velocidad de las vías metabólicas" \
  --keep "en respuesta a la concentración intracelular de metabolitos clave." \
  --bridge " " \
  --reason "Conservar núcleo conceptual eliminando adornos"

# 5. Inspect diff and perform mandatory hash-bound semantic review
cli-anything-docpress --json --project "/abs/path/chapter.json" edit diff
cli-anything-docpress --json --project "/abs/path/chapter.json" review template -o "/abs/path/review.json"
# Fill review.json with verbatim source_evidence, rationale, and comprehension_checks, then:
cli-anything-docpress --json --project "/abs/path/chapter.json" review submit "/abs/path/review.json"

# 6. Deliver final PDF preserving original source style (default)
cli-anything-docpress --json --project "/abs/path/chapter.json" export render "/abs/path/chapter_compressed.pdf"

# Optional: APA 7th edition or Highlighted-Original study audit PDF
cli-anything-docpress --json --project "/abs/path/chapter.json" export render "/abs/path/chapter_apa.pdf" --style apa
cli-anything-docpress --json --project "/abs/path/chapter.json" export render "/abs/path/chapter_highlighted.pdf" --mode highlighted
```

## Notes for AI Agents

- Always pass `--json` and inspect return codes (`0` = ok, `1` = integrity/validation block, `2` = input/backend error).
- Prefer `--match` (with `--occurrence` if repeated) or `edit highlight --keep` over manual Unicode offset counting — Rust resolves and canonicalizes exact character offsets deterministically.
- Never fill `review.json` booleans mechanically: verify each changed block, every `caution_touches` item, and write genuine source-grounded `comprehension_checks`.
- If a block is already dense (formulas, definitions, compact prose), leaving it untouched is valid and preferred.
- Use `--dry-run` to test speculative edits without mutating the saved session file.
