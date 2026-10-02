# Discovery baseline and publication notes

This is a dated observation, not a ranking forecast. The baseline below was measured before v4 publication. The GitHub About description and additional topics were updated for v4 on 2026-10-01; existing topics were preserved.

## Scope and v4 coordination

The bilingual READMEs describe the requested v4 contract: adaptive extractive compression by identified fragments, no forced default ratio, agent-led semantic review, script checks for provenance and supported structure, native extraction before optional lightweight/adaptive Tesseract OCR, and Markdown/PDF delivery subject to installed capabilities.

At initial inspection, commit `1a168e351112734ae289764ab42bb52726314547` declared version `3.0.0` and a default retention target of 70%. The v4 implementation now uses Python >=3.10, standard-library core scripts, an anchored-edit workflow and hash-bound block/comprehension review. The bilingual READMEs describe that implemented contract and link a reviewed example. Additional readers are not bundled; every generated PDF requires visual review. Validation scope is recorded in [validation-v4.md](validation-v4.md).

The discovery contribution was developed separately from the core implementation. Final integration added an original SVG banner and linked the reviewed example; source-backed descriptions and installation instructions remain the primary discovery material.

## Observed baseline — 2026-10-01, approximately 15:16–15:20 UTC

Environment: Linux, Node/npm through `npx`; `npx --yes skills@latest --version` returned **1.7.0**. The first three queries and remote listing used `@latest`, resolved to that version; the last two searches explicitly used `@1.7.0`. Results below concern `fedeclavero/doc-compression-skill@doc-compression` only.

| Query passed to `skills find` | Observed target result |
| --- | --- |
| `doc-compression` | Present, 20th of 20 displayed results. |
| `text compression` | Absent from 20 displayed results. |
| `compresión` | Absent from 20 displayed results. |
| `doc-compression --owner fedeclavero` | Present; sole displayed result. |
| `extractive compression` | Absent from 20 displayed results. |

The two matching searches displayed **6 installs** for this skill. This is a CLI-reported snapshot, not independently audited adoption, unique users or evidence of quality. Other projects' counts are deliberately omitted. The first result for the broad `doc-compression` query was `mattpocock/skills@grill-with-docs`, illustrating that the query is not an exact-name-only lookup.

All five commands exited successfully. A missing result only means absence from the returned list, not absence from the entire index. The inspected upstream client requests 20 results and sorts returned entries by installs; this does not expose the server's matching algorithm. A low position in this output is not a measured Google ranking or semantic-quality score.

The [skill detail URL](https://skills.sh/fedeclavero/doc-compression-skill/doc-compression) was emitted by the CLI. The web-reading tool could not open that page during this check; that is not evidence of an HTTP 404 or a broken listing. The skills.sh homepage, docs, CLI reference and FAQ were readable. General web search indexing, traffic, query volumes and keyword difficulty were not measured.

### Installation check

Executed:

```bash
npx --yes skills@latest add fedeclavero/doc-compression-skill --list
```

Result: repository cloned for inspection, **one available skill**, named `doc-compression`; CLI suggested `--skill <name>` for selection. Despite an initial generic “installing non-interactively” status line, this was a listing operation. No actual installation or end-to-end agent run was used as a discovery test.

Published installation syntax:

```bash
npx skills add fedeclavero/doc-compression-skill --skill doc-compression
```

This obtains the contents of the remote default branch. The README also gives `npx skills add . --skill doc-compression` for this checkout. These forms are documented upstream; the remote source and skill name were confirmed with `--list`.

### Reproduce later

```bash
DISABLE_TELEMETRY=1 npx --yes skills@1.7.0 --version
DISABLE_TELEMETRY=1 npx --yes skills@1.7.0 find doc-compression
DISABLE_TELEMETRY=1 npx --yes skills@1.7.0 find 'text compression'
DISABLE_TELEMETRY=1 npx --yes skills@1.7.0 find 'compresión'
DISABLE_TELEMETRY=1 npx --yes skills@1.7.0 find doc-compression --owner fedeclavero
DISABLE_TELEMETRY=1 npx --yes skills@1.7.0 find 'extractive compression'
DISABLE_TELEMETRY=1 npx --yes skills@1.7.0 add fedeclavero/doc-compression-skill --list
```

Pinning the client does not freeze the remote search index. Record UTC time, CLI version, displayed result count and target presence each time. The initial `@latest` checks used default telemetry; the two explicitly pinned searches disabled it. Future measurement commands above disable it throughout. Do not repeat installations to manufacture popularity.

## Primary sources consulted

Accessed 2026-10-01; upstream pages and `main` may change.

| Source | What it supports / limits |
| --- | --- |
| [Skills CLI repository](https://github.com/vercel-labs/skills) | GitHub and local sources, named skill selection, listing and installation options. |
| [Upstream search client](https://github.com/vercel-labs/skills/blob/main/src/find.ts) | `find` parses query words and `--owner`, requests `/api/search` with `limit=20`, then sorts by installs. This is client behavior, not a disclosure of backend ranking factors. |
| [skills.sh overview](https://skills.sh/docs) | Directory and leaderboard purpose; install telemetry is used for the leaderboard. It also explicitly declines to guarantee every skill's quality/security. |
| [skills.sh CLI reference](https://skills.sh/docs/cli) | `npx` usage and `DISABLE_TELEMETRY=1`. |
| [skills.sh FAQ](https://skills.sh/docs/faq) | Describes automatic leaderboard inclusion through installation telemetry. It gives no promise of placement, discovery for a particular keyword, or indexing latency. |
| [GitHub topics documentation](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/classifying-your-repository-with-topics) | Topics classify repositories for browsing/search. Names use lowercase letters, numbers and hyphens, at most 50 characters each and 20 per repository. |

## Critical use of local skills

Read `/home/fede/.agents/skills/find-skills/SKILL.md` and `/home/fede/.agents/skills/seo-geo/SKILL.md`.

From **find-skills**, retain actual query testing, alternative terms, source inspection and a concrete install command. Do not use its arbitrary star/install thresholds as a quality gate or repeat its sample popularity counts as current facts. Popularity does not establish semantic correctness or safety.

From **seo-geo**, retain clear first-paragraph positioning, useful headings, direct examples, bilingual language and source-backed claims. Do not repeat its visibility multipliers, schema boosts, bot recommendations or search-provider assertions without independent validation. Those claims were not needed or verified here. GitHub controls the hosting HTML and crawler policy: a README edit is not an implementation of site-level metadata, robots.txt or JSON-LD. No claims about AI citations or ranking improvements follow from these edits.

## Organic positioning

Lead with **adaptive extractive text compression** and explain the operation immediately: remove redundant document wording while retaining selected source passages. Spanish counterpart: **compresión textual extractiva adaptativa**. Useful reader vocabulary includes “shorten without rewriting”, “compress a chapter”, “acortar sin reescribir” and “eliminar repeticiones”. These are task descriptions, not measured high-volume keywords.

Use one complete README per language with reciprocal links. Keep installation prominent, explain conditional format support, and use a source/output example that visibly preserves uncertainty and negation. Avoid unrelated trending terms, keyword stuffing, synthetic testimonials, unverified badges and blanket “meaning preserved” claims.

Discovery depends on several different surfaces: GitHub repository text/topics, the skills.sh directory and search service, and an agent's local skill description. The v4 update improves reader-facing documentation, the local skill description and GitHub About/topics while keeping all claims aligned with implemented behavior. No evidence here shows that README keywords alone determine `skills find` matching.

## GitHub About and topics

**About applied (English):**

> Adaptive extractive text compression for AI agents. Shorten academic documents without paraphrasing, with traceable edits, semantic review and optional lightweight OCR.

**Alternative Spanish description:**

> Compresión textual extractiva adaptativa para agentes: acorta documentos sin reescribir, con fragmentos rastreables y revisión semántica del agente.

**Relevant topics:**

`agent-skills`, `text-compression`, `extractive-compression`, `document-processing`, `markdown`, `pdf`, `academic-writing`

The optional OCR path is implemented and documented, and `ocr` was added alongside `extractive-compression`, `markdown`, `pdf` and `academic-writing`. Avoid topics that imply universal format support or a tested integration matrix. GitHub topics may help classification; no position or traffic increase is promised.

## Handoff and follow-up

1. Core contributor verifies that both language versions match final v4 behavior, especially fragment provenance, semantic review, OCR routing and actual output support.
2. The publication updates README/release status and GitHub metadata; the baseline remains explicitly dated.
3. Future search measurements should record observations separately from hypotheses about their causes; no immediate reindexing or ranking change is asserted.
4. Recheck the directory detail page with an independent reader if it remains inaccessible. A CLI hit and an unreadable page are separate observations.
5. Evaluate usefulness through real document cases and reported failure modes. Installation counts can describe discovery activity but cannot validate compression quality.
