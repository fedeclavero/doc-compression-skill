# cli-anything-docpress

Agent-native CLI for **DocPress** — adaptive extractive document compression with source-style PDF preservation, powered by the Rust `docpress-core` engine.

## Features

- **Rust Core (`docpress-core`)**: millisecond Unicode-exact parsing, span anchoring, structural invariant verification, and multi-format extraction (`PDF`, `DOCX`, `EPUB`, `HTML`, `MD`, `TXT`).
- **Agent-as-the-Brain (Zero API Keys)**: designed for any coding agent (Claude Code, Codex, Antigravity, Cursor, OpenCode) via deterministic `--json` output, incremental `chunk next` reading with sliding context, and a persistent cross-page `glossary`.
- **Natural Cohesion**: supports both exact span deletions, **Highlight-First** (`edit highlight --keep ...`), and bounded micro-glue repairs (`connector`, `agreement`, `capitalization`, `punctuation`, `antecedent`) that maintain original naturalness without paraphrasing.
- **Adaptive by Default**: no arbitrary compression presets (`light`/`dense`); the AI adapts per passage while optionally honoring explicit `--target` or `--max-words` constraints.
- **Original-Style PDF Delivery**: defaults to rendering **PDF** matching the source PDF/DOCX's extracted fonts, sizes, margins, colors, images, tables, and callout boxes (`--style original`), with optional `--style apa` (APA 7th edition) and `--mode highlighted` / `--mode side-by-side`.
- **Stateful CLI-Anything Harness**: locked JSON sessions, auto-save + `--dry-run`, full `undo`/`redo`, `ReplSkin` interactive REPL, and `preview-bundle/v1` snapshots.

## Prerequisites

1. **Rust backend (`docpress-core`)**:
   ```bash
   cd /home/fede/Proyectos/docpress/core-rs
   cargo build --release
   ln -sf /home/fede/Proyectos/docpress/core-rs/target/release/docpress-core ~/.local/bin/docpress-core
   ```
2. **System PDF utilities** (Ubuntu/Debian):
   ```bash
   sudo apt install poppler-utils libreoffice
   # Plus Google Chrome or Chromium for high-fidelity CSS Paged Media PDF rendering
   ```

## Installation

```bash
cd /home/fede/Proyectos/docpress/agent-harness
pip install -e .
which cli-anything-docpress
```

## Quick Usage

```bash
# Check available engines
cli-anything-docpress --json project capabilities

# Start interactive REPL
cli-anything-docpress

# One-shot agent pipeline
cli-anything-docpress --json project init chapter.pdf -o chapter.json
cli-anything-docpress --json --project chapter.json chunk next --max-words 1200
cli-anything-docpress --json --project chapter.json edit delete --block b00003 --match "En primer lugar, " --reason "Relleno introductorio"
cli-anything-docpress --json --project chapter.json review template -o review.json
cli-anything-docpress --json --project chapter.json review submit review.json
cli-anything-docpress --json --project chapter.json export render chapter_compressed.pdf
```

## Preview Protocol (`preview-bundle/v1`)

DocPress publishes visual preview bundles (PDF + HTML + rasterized PNG pages):

- **Producer (agent)**:
  ```bash
  cli-anything-docpress --json --project chapter.json preview recipes
  cli-anything-docpress --json --project chapter.json preview capture --recipe compressed-pdf
  cli-anything-docpress --json --project chapter.json preview diff
  cli-anything-docpress --json --project chapter.json preview latest
  ```
- **Consumer (human / viewer)**:
  ```bash
  cli-hub previews inspect <bundle_dir>
  cli-hub previews open <bundle_dir>
  ```

## Running Tests

```bash
cd /home/fede/Proyectos/docpress/agent-harness
CLI_ANYTHING_FORCE_INSTALLED=1 python3 -m pytest cli_anything/docpress/tests/ -v -s
```
