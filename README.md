# DocPress · Shorten documents with your AI agent

[Español](README.es.md) · [Website](https://fedeclavero.github.io/doc-compression-skill/) · [Windows x64 ZIP](https://github.com/fedeclavero/doc-compression-skill/releases/download/v6.0.0/DocPress-Windows-x64.zip) · [Commands](https://fedeclavero.github.io/doc-compression-skill/commands/)

<img src="site/assets/press.webp" align="right" width="36%" alt="A hand press turns a stack of pages into a slim book">

DocPress is an agent skill and a Rust CLI for **extractive document compression**. Your agent reads a chapter and chooses which phrases to cut. DocPress checks the edits against the original, shows a comparison and saves the shorter copy with a JSON audit.

Use it to cut repetition in a textbook, paper or study guide. The goal is fewer words. The file itself may be larger.

## Give this prompt to your agent

Use a chat with terminal access on your computer. Copy the whole line.

```text
Read https://fedeclavero.github.io/doc-compression-skill/get-started.md and set up DocPress with Cli-craft on my computer. Run the sample and reply in English.
```

[Read the agent instructions](get-started.md) · [Copy a prompt in your browser’s language](https://fedeclavero.github.io/doc-compression-skill/install/)

## Try it on Windows

1. [Download DocPress for Windows x64](https://github.com/fedeclavero/doc-compression-skill/releases/download/v6.0.0/DocPress-Windows-x64.zip). The [release](https://github.com/fedeclavero/doc-compression-skill/releases/tag/v6.0.0) includes a SHA-256 checksum.
2. Right-click the ZIP and select **Extract All**. Open **Start DocPress.cmd**. The demo edits a sample in a temporary folder. Keep the folder together.
3. Tell your agent where you extracted it. Try asking “Use DocPress on chapter.pdf. Remove repetition, keep the definitions and citations, and show me the changes before exporting a new PDF.”

The ZIP includes DocPress, Cli-craft, Poppler, Pandoc and Tesseract with English and Spanish OCR. PDF export uses Microsoft Edge. You can skip installing Python, Rust, Word and LibreOffice. The package is unsigned, so Windows may display a warning. Use a local NTFS folder.

For Linux and WSL, see the [source installation guide](get-started.md#linux-and-wsl).

## What gets removed?

> The catalog~~, as we have already mentioned,~~ contains 42 maps from the nineteenth century.

Five words disappear. The count and the date stay. [Reproduce the edit](https://fedeclavero.github.io/doc-compression-skill/example/) using the [source](site/example/chapter.md), [edit plan](site/example/plan.json) and [review](site/example/review.json). The result applies to one sentence. Dense material may need every word.

![Source pages, exact edits and a reviewed copy](site/assets/workflow.webp)

| Step | What to check |
| --- | --- |
| Extract | PDF, DOCX, EPUB, HTML, Markdown or plain text. Compare suspicious pages and OCR with the source. |
| Edit | Keep essential passages. Explain each deletion. Inspect changes to definitions, examples, conditions and citations. |
| Review | The reviewer compares both versions and records evidence. DocPress checks the source, plan and output hashes. |
| Export | Save a fresh PDF, DOCX, HTML or Markdown file and its audit. Check layout, tables and images. |

DocPress runs locally without an API key. Your agent may send passages to its model provider. Keep working folders and audit files private. The review checks cannot guarantee that a shorter text preserves the argument.

## Use the CLI

Start in a new folder containing a copy of your input. This example uses the direct CLI for extraction and Cli-craft for the first passage.

```sh
docpress setup
cli-craft app validate --manifest docpress.json --json
docpress init --source chapter.pdf
cli-craft app run --manifest docpress.json --command next --full --json
```

[SKILL.md](skills/docpress/SKILL.md) describes the editing and review process. [docpress.json](core-rs/docpress.json) defines all 28 typed commands. Cli-craft checks parameters and paths, runs DocPress directly and verifies PDF and DOCX signatures. Parse the JSON string in the result’s `stdout` field.

```mermaid
flowchart LR
    A[Agent and SKILL.md] --> B[Cli-craft]
    M[docpress.json] --> B
    B --> C[DocPress Rust CLI]
    C --> D[Workspace and diff]
    D --> E{Review edited text}
    E -->|Revise| A
    E -->|Accept| F[Short copy and audit]
```

### Moving from v5

The Rust executable replaces the CLI-Anything Python harness for new projects. Keep existing v5 workspaces and finish them with the old CLI if needed. To try a migration, initialize a **new** workspace from the same source and apply a copy of the old schema 2 plan with `docpress apply --plan plan.json`. Compare source hashes first. Review the changes again. Session history stays in v5.

[Release notes](CHANGELOG.md) · [Integration tests](tests/test_craft.py) · [Build the website](site/README.md) · [MIT license](LICENSE) · [Bundled tools](windows/NOTICE.txt)
