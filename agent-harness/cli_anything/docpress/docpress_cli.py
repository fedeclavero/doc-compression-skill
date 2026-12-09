"""cli-anything-docpress — Agent-native CLI harness for DocPress.

Operates the Rust `docpress-core` engine for adaptive extractive text compression
with source-style PDF preservation, micro-connectors/agreement cohesion repairs,
highlight-first workflows, concept glossaries, hash-bound semantic review,
undo/redo sessions, and preview bundles.
"""
from __future__ import annotations

import json
import os
import shlex
import sys
from typing import Any, Dict, List, Optional

import click

from cli_anything.docpress import __version__
from cli_anything.docpress.core import edits as edits_mod
from cli_anything.docpress.core import export as export_mod
from cli_anything.docpress.core import preview as preview_mod
from cli_anything.docpress.core import project as proj_mod
from cli_anything.docpress.core import review as review_mod
from cli_anything.docpress.core.session import get_session
from cli_anything.docpress.utils import docpress_backend as backend
from cli_anything.docpress.utils.repl_skin import ReplSkin

_json_output = False
_repl_mode = False
_dry_run_mode = False


def _emit(data: Any, human_lines: Optional[List[str]] = None) -> None:
    if _json_output:
        click.echo(json.dumps(data, ensure_ascii=False, indent=2))
    elif human_lines is not None:
        for line in human_lines:
            click.echo(line)
    else:
        click.echo(json.dumps(data, ensure_ascii=False, indent=2))


def _handle_error(exc: Exception) -> None:
    status = getattr(exc, "status_tag", "error")
    code = getattr(exc, "returncode", 1)
    if _json_output:
        click.echo(json.dumps({"status": status, "error": str(exc)}, ensure_ascii=False), err=True)
    else:
        click.echo(f"Error [{status}]: {exc}", err=True)
    if not _repl_mode:
        sys.exit(code)


@click.group(invoke_without_command=True)
@click.option("--json", "use_json", is_flag=True, help="Emit machine-readable JSON output.")
@click.option("--project", "project_path", type=str, default=None, help="Path to DocPress project JSON file.")
@click.option("--dry-run", "dry_run", is_flag=True, default=False, help="Run mutation without saving session to disk.")
@click.version_option(__version__, prog_name="cli-anything-docpress")
@click.pass_context
def cli(ctx: click.Context, use_json: bool, project_path: Optional[str], dry_run: bool) -> None:
    """DocPress CLI — Adaptive extractive document compression powered by Rust docpress-core."""
    global _json_output, _dry_run_mode
    _json_output = use_json
    _dry_run_mode = dry_run

    if project_path:
        sess = get_session()
        try:
            proj = proj_mod.open_project(project_path)
            sess.set_project(proj, project_path, modified=False)
        except Exception as exc:
            _handle_error(exc)

    if ctx.invoked_subcommand is None:
        ctx.invoke(repl, project_path=project_path)


@cli.result_callback()
def auto_save_on_exit(result: Any, use_json: bool, project_path: Optional[str], dry_run: bool, **kwargs: Any) -> None:
    """Auto-save session after one-shot mutations unless --dry-run or REPL mode."""
    if _repl_mode or dry_run:
        return
    sess = get_session()
    if sess.has_project() and sess._modified and sess.project_path:
        try:
            sess.save_session()
        except Exception as exc:
            click.echo(f"Warning: Auto-save failed: {exc}", err=True)


# =============================================================================
# project group
# =============================================================================

@cli.group("project")
def project_group() -> None:
    """Initialize, inspect, open, and save DocPress compression projects."""


@project_group.command("capabilities")
def project_capabilities() -> None:
    """Report Rust backend engines and supported extraction/rendering formats."""
    try:
        caps = backend.capabilities()
        lines = [
            f"DocPress Core v{caps.get('version')}",
            "Extract: " + ", ".join(k for k, v in caps.get("extract", {}).items() if v),
            "Render:  " + ", ".join(k for k, v in caps.get("render", {}).items() if v),
        ]
        _emit(caps, lines)
    except Exception as exc:
        _handle_error(exc)


@project_group.command("init")
@click.argument("source_path", type=str)
@click.option("-o", "--output", "project_path", required=True, type=str, help="Path for new project JSON file.")
@click.option("--work-dir", type=str, default=None, help="Directory for extracted canonical text, style manifest, and assets.")
@click.option("--ocr", is_flag=True, default=False, help="Enable OCR fallback for scanned PDF pages.")
@click.option("--lang", type=str, default="spa+eng", help="OCR language pack (default: spa+eng).")
@click.option("--target", type=float, default=None, help="Optional explicit target retained percent (0-100]. Adaptive by default.")
@click.option("--max-words", type=int, default=None, help="Optional explicit maximum word count.")
@click.option("--overwrite", is_flag=True, default=False, help="Overwrite existing project JSON file.")
def project_init(
    source_path: str,
    project_path: str,
    work_dir: Optional[str],
    ocr: bool,
    lang: str,
    target: Optional[float],
    max_words: Optional[int],
    overwrite: bool,
) -> None:
    """Extract a document (PDF/DOCX/EPUB/HTML/MD/TXT) and start an adaptive compression project."""
    try:
        proj = proj_mod.init_project(
            source_path,
            project_path,
            work_dir=work_dir,
            ocr=ocr,
            lang=lang,
            target=target,
            max_words=max_words,
            overwrite=overwrite,
        )
        sess = get_session()
        sess.set_project(proj, project_path, modified=False)
        info = proj_mod.project_info(proj)
        info["project_path"] = sess.project_path
        lines = [
            f"Initialized DocPress project: {sess.project_path}",
            f"Source: {info['source_path']} ({info['source_format']})",
            f"Pages: {info['inventory_summary'].get('page_count')} | Words: {info['inventory_summary'].get('words')} "
            f"(compressible: {info['inventory_summary'].get('compressible_words')})",
            f"Style: {info['style_summary'].get('body_font')} @ {info['style_summary'].get('body_size_pt')}pt "
            f"| Assets: {info['style_summary'].get('assets_count')}",
        ]
        _emit(info, lines)
    except Exception as exc:
        _handle_error(exc)


@project_group.command("open")
@click.argument("project_path", type=str)
def project_open(project_path: str) -> None:
    """Open an existing DocPress project JSON into the active session."""
    try:
        proj = proj_mod.open_project(project_path)
        sess = get_session()
        sess.set_project(proj, project_path, modified=False)
        info = proj_mod.project_info(proj)
        info["project_path"] = sess.project_path
        _emit(info, [f"Opened project: {sess.project_path} (stage={info['stage']}, edits={info['edit_count']})"])
    except Exception as exc:
        _handle_error(exc)


@project_group.command("info")
def project_info_cmd() -> None:
    """Show metadata, word metrics, style summary, and review state."""
    try:
        proj = get_session().require_project()
        info = proj_mod.project_info(proj)
        lines = [
            f"Source:   {info['source_path']} ({info['source_format']})",
            f"Stage:    {info['stage']} | Mode: {info['compression_mode']} | Reviewed: {info['reviewed']}",
            f"Words:    {info['original_words']} -> {info['compressed_words']} "
            f"({info['retained_percent']}% retained, -{info['reduction_percent']}%)",
            f"Edits:    {info['edit_count']} | Glossary terms: {info['glossary_count']}",
        ]
        _emit(info, lines)
    except Exception as exc:
        _handle_error(exc)


@project_group.command("save")
@click.option("-o", "--output", "target_path", type=str, default=None, help="Optional destination path.")
def project_save(target_path: Optional[str]) -> None:
    """Explicitly save the active project session to disk."""
    try:
        saved = get_session().save_session(target_path)
        _emit({"status": "ok", "project_path": saved}, [f"Saved project: {saved}"])
    except Exception as exc:
        _handle_error(exc)


# =============================================================================
# chunk group (page- and block-level reading with context & glossary)
# =============================================================================

@cli.group("chunk")
def chunk_group() -> None:
    """Read pages, blocks, and sliding context windows for adaptive agent compression."""


@chunk_group.command("pages")
def chunk_pages() -> None:
    """List all pages with block counts, word counts, and editing progress."""
    try:
        proj = get_session().require_project()
        data = proj_mod.list_pages(proj)
        lines = [f"Total pages: {data['page_count']} | Words: {data['total_words']} (compressible: {data['compressible_words']})"]
        for p in data["pages"]:
            lines.append(
                f"  Page {p['page']:>3}: {p['word_count']:>4} words ({p['compressible_words']:>4} compressible) | "
                f"blocks={p['blocks']} edited={p['edited_blocks']}"
            )
        _emit(data, lines)
    except Exception as exc:
        _handle_error(exc)


@chunk_group.command("read")
@click.option("--page", type=int, default=None, help="Start page number (1-based).")
@click.option("--page-to", type=int, default=None, help="End page number (inclusive).")
@click.option("--block-id", type=str, default=None, help="Read a specific block by ID.")
@click.option("--context", type=int, default=1, help="Number of surrounding context blocks.")
@click.option("--max-words", type=int, default=1200, help="Word budget for chunk reading.")
def chunk_read(
    page: Optional[int],
    page_to: Optional[int],
    block_id: Optional[str],
    context: int,
    max_words: int,
) -> None:
    """Read a page, page range, or block with preceding/following context and glossary."""
    try:
        proj = get_session().require_project()
        data = proj_mod.read_chunk(
            proj,
            page=page,
            page_to=page_to,
            block_id=block_id,
            next_uncompressed=False,
            max_words=max_words,
            context=context,
        )
        lines = [
            f"Chunk pages {data['page_start']}-{data['page_end']} / {data['total_pages']} "
            f"({data['target_block_count']} blocks, {data['target_words']} words)"
        ]
        for b in data["blocks"]:
            tag = "PROTECTED" if b["protected"] else "EDITABLE"
            lines.append(f"  [{b['id']}] p.{b['page_start']} ({b['kind']}, {tag}, {b['word_count']}w): {b['text'].strip()[:120]}")
        _emit(data, lines)
    except Exception as exc:
        _handle_error(exc)


@chunk_group.command("next")
@click.option("--max-words", type=int, default=1200, help="Target word budget per chunk.")
@click.option("--context", type=int, default=1, help="Number of surrounding context blocks.")
def chunk_next(max_words: int, context: int) -> None:
    """Return the next uncompressed chunk of the document with sliding context and glossary."""
    try:
        proj = get_session().require_project()
        data = proj_mod.read_chunk(
            proj,
            next_uncompressed=True,
            max_words=max_words,
            context=context,
        )
        lines = [
            f"Next chunk: pages {data['page_start']}-{data['page_end']} "
            f"({data['target_block_count']} blocks, {data['target_words']} words, "
            f"{data['remaining_uncompressed_blocks']} remaining editable blocks)"
        ]
        for b in data["blocks"]:
            tag = "PROTECTED" if b["protected"] else "EDITABLE"
            lines.append(f"  [{b['id']}] p.{b['page_start']} ({b['kind']}, {tag}, {b['word_count']}w): {b['text'].strip()[:120]}")
        _emit(data, lines)
    except Exception as exc:
        _handle_error(exc)


@chunk_group.command("inspect")
def chunk_inspect() -> None:
    """Return full structural inventory (all blocks, hard_protected_spans, caution_spans)."""
    try:
        proj = get_session().require_project()
        inv = proj_mod.inspect_document(proj)
        lines = [
            f"Blocks: {len(inv['blocks'])} | Words: {inv['words']} | Protected: {inv['protected_words']} | "
            f"Compressible: {inv['compressible_words']}"
        ]
        _emit(inv, lines)
    except Exception as exc:
        _handle_error(exc)


# =============================================================================
# glossary group (persistent concept ledger across 100+ page books)
# =============================================================================

@cli.group("glossary")
def glossary_group() -> None:
    """Track key concepts and definitions across pages to protect cross-chapter dependencies."""


@glossary_group.command("add")
@click.option("--term", required=True, type=str, help="Concept or technical term.")
@click.option("--definition", required=True, type=str, help="Concise definition from the source.")
@click.option("--page", "first_page", type=int, default=1, help="Page where term is defined.")
@click.option("--block-id", type=str, default=None, help="Source block ID.")
def glossary_add_cmd(term: str, definition: str, first_page: int, block_id: Optional[str]) -> None:
    """Add or update a concept in the document glossary ledger."""
    try:
        sess = get_session()
        proj = sess.require_project()
        sess.snapshot(f"glossary add {term}")
        res = edits_mod.glossary_add(proj, term, definition, first_page=first_page, block_id=block_id)
        _emit(res, [f"Glossary {res['status']}: {term} (p.{first_page})"])
    except Exception as exc:
        _handle_error(exc)


@glossary_group.command("list")
def glossary_list_cmd() -> None:
    """List all tracked glossary terms."""
    try:
        proj = get_session().require_project()
        entries = proj.get("glossary", [])
        lines = [f"Glossary ({len(entries)} terms):"] + [
            f"  - {g['term']} (p.{g.get('first_page', 1)}): {g['definition']}" for g in entries
        ]
        _emit({"count": len(entries), "entries": entries}, lines)
    except Exception as exc:
        _handle_error(exc)


@glossary_group.command("search")
@click.argument("query", type=str)
def glossary_search_cmd(query: str) -> None:
    """Search glossary entries by term or definition substring."""
    try:
        proj = get_session().require_project()
        matches = edits_mod.glossary_search(proj, query)
        lines = [f"Matches for '{query}': {len(matches)}"] + [
            f"  - {g['term']} (p.{g.get('first_page', 1)}): {g['definition']}" for g in matches
        ]
        _emit({"query": query, "matches": matches}, lines)
    except Exception as exc:
        _handle_error(exc)


@glossary_group.command("remove")
@click.argument("term", type=str)
def glossary_remove_cmd(term: str) -> None:
    """Remove a term from the glossary."""
    try:
        sess = get_session()
        proj = sess.require_project()
        sess.snapshot(f"glossary remove {term}")
        res = edits_mod.glossary_remove(proj, term)
        _emit(res, [f"Glossary remove '{term}': {res['status']}"])
    except Exception as exc:
        _handle_error(exc)


# =============================================================================
# edit group (delete, micro-glue connectors/agreement, highlight-first, plan, diff)
# =============================================================================

@cli.group("edit")
def edit_group() -> None:
    """Apply anchored deletions, micro-glue cohesion repairs, and highlight-first selections."""


@edit_group.command("delete")
@click.option("--block", "block_id", required=True, type=str, help="Target block ID (e.g. b00003).")
@click.option("--match", "match_text", type=str, default=None, help="Exact substring to delete inside the block.")
@click.option("--occurrence", type=int, default=None, help="1-based occurrence index when --match appears multiple times.")
@click.option("--start", type=int, default=None, help="Start Unicode char offset inside block.")
@click.option("--end", type=int, default=None, help="End Unicode char offset inside block.")
@click.option("--expected", type=str, default=None, help="Expected source slice for start/end anchoring.")
@click.option("--reason", required=True, type=str, help="Concrete reason why this fragment is noise/redundancy.")
@click.option("--qualifier-justification", type=str, default=None, help="Explicit justification if deletion touches a caution qualifier.")
def edit_delete_cmd(
    block_id: str,
    match_text: Optional[str],
    occurrence: Optional[int],
    start: Optional[int],
    end: Optional[int],
    expected: Optional[str],
    reason: str,
    qualifier_justification: Optional[str],
) -> None:
    """Delete a decorative/redundant span while preserving meaning and protected spans."""
    try:
        sess = get_session()
        proj = sess.require_project()
        sess.snapshot(f"edit delete {block_id}")
        report = edits_mod.add_delete_edit(
            proj,
            block_id=block_id,
            reason=reason,
            match_text=match_text,
            occurrence=occurrence,
            start=start,
            end=end,
            expected=expected,
            qualifier_justification=qualifier_justification,
        )
        lines = [
            f"Deleted span in {block_id} | Words: {report['original_words']} -> {report['compressed_words']} "
            f"({report['retained_percent']}% retained)"
        ]
        _emit(report, lines)
    except Exception as exc:
        _handle_error(exc)


@edit_group.command("glue")
@click.option("--block", "block_id", required=True, type=str, help="Target block ID.")
@click.option(
    "--kind",
    required=True,
    type=click.Choice(["connector", "agreement", "capitalization", "punctuation", "antecedent"]),
    help="Cohesion repair kind.",
)
@click.option("--match", "match_text", type=str, default=None, help="Exact substring to replace inside the block.")
@click.option("--occurrence", type=int, default=None, help="1-based occurrence index.")
@click.option("--start", type=int, default=None, help="Start Unicode char offset inside block.")
@click.option("--end", type=int, default=None, help="End Unicode char offset inside block.")
@click.option("--expected", type=str, default=None, help="Expected source slice.")
@click.option("--replacement", required=True, type=str, help="Minimal replacement text (no paraphrasing).")
@click.option("--reason", required=True, type=str, help="Cohesion/grammar rationale.")
@click.option("--antecedent-start", type=int, default=None, help="Absolute source start offset (for antecedent kind).")
@click.option("--antecedent-end", type=int, default=None, help="Absolute source end offset (for antecedent kind).")
@click.option("--qualifier-justification", type=str, default=None, help="Justification if touching a caution qualifier.")
def edit_glue_cmd(
    block_id: str,
    kind: str,
    match_text: Optional[str],
    occurrence: Optional[int],
    start: Optional[int],
    end: Optional[int],
    expected: Optional[str],
    replacement: str,
    reason: str,
    antecedent_start: Optional[int],
    antecedent_end: Optional[int],
    qualifier_justification: Optional[str],
) -> None:
    """Apply a bounded micro-connector, agreement, capitalization, punctuation, or antecedent cohesion repair."""
    try:
        sess = get_session()
        proj = sess.require_project()
        sess.snapshot(f"edit glue ({kind}) {block_id}")
        report = edits_mod.add_glue_edit(
            proj,
            block_id=block_id,
            kind=kind,
            replacement=replacement,
            reason=reason,
            match_text=match_text,
            occurrence=occurrence,
            start=start,
            end=end,
            expected=expected,
            antecedent_start=antecedent_start,
            antecedent_end=antecedent_end,
            qualifier_justification=qualifier_justification,
        )
        lines = [
            f"Applied {kind} glue in {block_id} | Literal retained: {report['literal_retained_percent']}% "
            f"| Words: {report['original_words']} -> {report['compressed_words']}"
        ]
        _emit(report, lines)
    except Exception as exc:
        _handle_error(exc)


@edit_group.command("highlight")
@click.option("--block", "block_id", required=True, type=str, help="Target block ID.")
@click.option("--keep", "keep_texts", required=True, multiple=True, help="Exact highlighted span to KEEP (repeatable in reading order).")
@click.option("--bridge", "bridges", multiple=True, help="Optional micro-connector/space bridge between consecutive --keep spans.")
@click.option("--reason", required=True, type=str, help="Why the kept highlights capture the complete idea.")
def edit_highlight_cmd(block_id: str, keep_texts: tuple[str, ...], bridges: tuple[str, ...], reason: str) -> None:
    """Highlight-First study mode: specify the essential spans to KEEP; Rust prunes the rest."""
    try:
        sess = get_session()
        proj = sess.require_project()
        sess.snapshot(f"edit highlight {block_id}")
        report = edits_mod.apply_highlight_spec(
            proj,
            block_id=block_id,
            keep_texts=list(keep_texts),
            bridges=list(bridges) if bridges else None,
            reason=reason,
        )
        lines = [
            f"Compiled highlights for {block_id} | Words: {report['original_words']} -> {report['compressed_words']} "
            f"({report['retained_percent']}% retained)"
        ]
        _emit(report, lines)
    except Exception as exc:
        _handle_error(exc)


@edit_group.command("apply-plan")
@click.argument("plan_file", type=str)
@click.option("--replace", is_flag=True, default=False, help="Replace entire plan instead of merging touched blocks.")
def edit_apply_plan_cmd(plan_file: str, replace: bool) -> None:
    """Apply a batch JSON EditPlan (or list of edits) for a page or chapter via Rust."""
    try:
        sess = get_session()
        proj = sess.require_project()
        sess.snapshot(f"edit apply-plan {os.path.basename(plan_file)}")
        report = edits_mod.apply_plan_file(proj, plan_file, merge=not replace)
        lines = [
            f"Applied batch plan: {report['edit_count']} edits ({report['deletion_count']} deletions, "
            f"{report['micro_glue_count']} micro-glue) | {report['original_words']} -> {report['compressed_words']} words "
            f"({report['retained_percent']}% retained)"
        ]
        _emit(report, lines)
    except Exception as exc:
        _handle_error(exc)


@edit_group.command("reset-block")
@click.argument("block_id", type=str)
def edit_reset_block_cmd(block_id: str) -> None:
    """Restore a block to its untouched original text."""
    try:
        sess = get_session()
        proj = sess.require_project()
        sess.snapshot(f"edit reset-block {block_id}")
        res = edits_mod.reset_block(proj, block_id)
        _emit(res, [f"Reset {block_id}: removed {res['removed_edits']} edits."])
    except Exception as exc:
        _handle_error(exc)


@edit_group.command("list")
@click.option("--block", "block_id", type=str, default=None, help="Filter edits by block ID.")
def edit_list_cmd(block_id: Optional[str]) -> None:
    """List active canonical edits in the project plan."""
    try:
        proj = get_session().require_project()
        all_edits = proj.get("plan", {}).get("edits", [])
        if block_id:
            all_edits = [e for e in all_edits if e["block_id"] == block_id]
        lines = [f"Active edits ({len(all_edits)}):"]
        for i, e in enumerate(all_edits, 1):
            lines.append(
                f"  {i:>3}. [{e['block_id']}] {e['kind']} ({e.get('start')}..{e.get('end')}): "
                f"{e.get('expected', '')!r} -> {e.get('replacement', '')!r} | {e.get('reason')}"
            )
        _emit({"count": len(all_edits), "edits": all_edits}, lines)
    except Exception as exc:
        _handle_error(exc)


@edit_group.command("diff")
@click.option("--block", "block_id", type=str, default=None, help="Filter diff to a single block.")
def edit_diff_cmd(block_id: Optional[str]) -> None:
    """Show exact kept/deleted/micro-glue diff segments against the intact source."""
    try:
        proj = get_session().require_project()
        data = edits_mod.compute_diff(proj, block_id=block_id)
        lines = [
            f"Diff: {data['original_words']} -> {data['compressed_words']} words "
            f"({data['retained_percent']}% retained, -{data['reduction_percent']}%)"
        ]
        for b in data.get("blocks", []):
            if not b["changed"]:
                continue
            rendered = []
            for s in b["segments"]:
                if s["kind"] == "delete":
                    rendered.append(f"[-{s['text']}-]")
                elif s["kind"] == "micro_glue":
                    rendered.append(f"[+{s['text']}+]")
                else:
                    rendered.append(s["text"])
            lines.append(f"  [{b['block_id']}] p.{b['page']} ({b['original_words']}->{b['compressed_words']}w): " + "".join(rendered).strip())
        _emit(data, lines)
    except Exception as exc:
        _handle_error(exc)


# =============================================================================
# review group (semantic & comprehension audit bound by SHA-256)
# =============================================================================

@cli.group("review")
def review_group() -> None:
    """Generate and validate hash-bound semantic & comprehension reviews."""


@review_group.command("template")
@click.option("-o", "--output", "output_path", type=str, default=None, help="Destination path for review template JSON.")
def review_template_cmd(output_path: Optional[str]) -> None:
    """Generate a review template bound to current source, plan, and candidate hashes."""
    try:
        proj = get_session().require_project()
        res = review_mod.create_review_template(proj, output_path=output_path)
        _emit(res, [f"Review template written: {res['template_path']} ({len(res['template']['blocks'])} changed blocks)"])
    except Exception as exc:
        _handle_error(exc)


@review_group.command("submit")
@click.argument("review_path", type=str)
def review_submit_cmd(review_path: str) -> None:
    """Validate and bind a completed semantic review JSON via Rust docpress-core."""
    try:
        sess = get_session()
        proj = sess.require_project()
        sess.snapshot("review submit")
        res = review_mod.submit_review(proj, review_path)
        _emit(res, [f"Review validated ({res['review_method']} by {res['reviewer']}): status={res['status']}"])
    except Exception as exc:
        _handle_error(exc)


@review_group.command("status")
def review_status_cmd() -> None:
    """Show current review state and any caution qualifiers touched by edits."""
    try:
        proj = get_session().require_project()
        res = review_mod.review_status(proj)
        _emit(
            res,
            [
                f"Stage: {res['stage']} | Reviewed: {res['reviewed']} | "
                f"Changed blocks: {len(res['changed_blocks'])} | Caution touches: {len(res['caution_touches'])}"
            ],
        )
    except Exception as exc:
        _handle_error(exc)


# =============================================================================
# export group (Default: PDF with original source style preserved!)
# =============================================================================

@cli.group("export")
def export_group() -> None:
    """Render compressed or highlighted study documents (default: PDF preserving source style)."""


@export_group.command("render")
@click.argument("output_path", type=str)
@click.option(
    "--format",
    "fmt",
    type=click.Choice(["pdf", "html", "md", "docx"]),
    default=None,
    help="Output format (defaults to extension or PDF).",
)
@click.option(
    "--style",
    type=click.Choice(["original", "apa", "clean"]),
    default="original",
    show_default=True,
    help="Visual style: 'original' preserves source PDF/DOCX fonts, sizes, margins, images & tables; 'apa' applies APA 7th edition.",
)
@click.option(
    "--mode",
    type=click.Choice(["compressed", "highlighted", "side-by-side"]),
    default="compressed",
    show_default=True,
    help="Content view: compressed (default), highlighted (original with kept spans highlighted), or side-by-side.",
)
@click.option("--allow-unreviewed", is_flag=True, default=False, help="Allow exporting compressed output before semantic review (marked unreviewed in audit).")
@click.option("--overwrite", is_flag=True, default=False, help="Overwrite destination if it exists.")
@click.option("--no-audit", is_flag=True, default=False, help="Skip writing companion .audit.json file.")
def export_render_cmd(
    output_path: str,
    fmt: Optional[str],
    style: str,
    mode: str,
    allow_unreviewed: bool,
    overwrite: bool,
    no_audit: bool,
) -> None:
    """Render the study document to PDF (default), HTML, Markdown, or DOCX."""
    try:
        sess = get_session()
        proj = sess.require_project()
        sess.snapshot(f"export render {os.path.basename(output_path)}")
        res = export_mod.render_output(
            proj,
            output_path,
            fmt=fmt,
            style=style,
            mode=mode,
            allow_unreviewed=allow_unreviewed,
            overwrite=overwrite,
            write_audit=not no_audit,
        )
        lines = [
            f"Rendered {res['format'].upper()} ({res['style']}/{res['mode']}): {res['output_path']}",
            f"Engine: {res['engine']} | Size: {res['file_size']:,} bytes | Pages: {res.get('page_count')} | Verified: {res['verified']}",
        ]
        if res.get("audit_path"):
            lines.append(f"Audit:  {res['audit_path']}")
        _emit(res, lines)
    except Exception as exc:
        _handle_error(exc)


@export_group.command("audit")
@click.argument("output_path", type=str)
def export_audit_cmd(output_path: str) -> None:
    """Export the full provenance, compression metrics, and review audit JSON."""
    try:
        proj = get_session().require_project()
        res = export_mod.export_audit(proj, output_path)
        _emit(res, [f"Exported audit report: {res['audit_path']}"])
    except Exception as exc:
        _handle_error(exc)


# =============================================================================
# preview group (CLI-Anything preview-bundle/v1 producer)
# =============================================================================

@cli.group("preview")
def preview_group() -> None:
    """Publish truthful preview-bundle/v1 snapshots (compressed PDF, highlighted study view, side-by-side)."""


@preview_group.command("recipes")
def preview_recipes_cmd() -> None:
    """List supported preview recipes."""
    data = preview_mod.preview_recipes()
    lines = ["Preview recipes:"] + [f"  - {r['name']}: {r['description']}" for r in data["recipes"]]
    _emit(data, lines)


@preview_group.command("capture")
@click.option("--recipe", type=click.Choice(["compressed-pdf", "highlighted-study", "side-by-side"]), default="compressed-pdf", show_default=True)
@click.option("--style", type=click.Choice(["original", "apa", "clean"]), default="original", show_default=True)
@click.option("--max-pages", type=int, default=3, show_default=True)
@click.option("--force", is_flag=True, default=False)
def preview_capture_cmd(recipe: str, style: str, max_pages: int, force: bool) -> None:
    """Render and publish a preview-bundle/v1 snapshot."""
    try:
        sess = get_session()
        proj = sess.require_project()
        res = preview_mod.capture_preview(
            proj,
            project_path=sess.project_path,
            recipe=recipe,
            style=style,
            max_pages=max_pages,
            force=force,
        )
        _emit(res, [f"Preview bundle published ({recipe}): {res.get('_bundle_dir')}"])
    except Exception as exc:
        _handle_error(exc)


@preview_group.command("diff")
@click.option("--style", type=click.Choice(["original", "apa", "clean"]), default="original", show_default=True)
@click.option("--force", is_flag=True, default=False)
def preview_diff_cmd(style: str, force: bool) -> None:
    """Publish a highlighted-study visual diff preview bundle."""
    try:
        sess = get_session()
        proj = sess.require_project()
        res = preview_mod.diff_preview(proj, project_path=sess.project_path, style=style, force=force)
        _emit(res, [f"Diff preview bundle published: {res.get('_bundle_dir')}"])
    except Exception as exc:
        _handle_error(exc)


@preview_group.command("latest")
@click.option("--recipe", type=str, default=None)
def preview_latest_cmd(recipe: Optional[str]) -> None:
    """Return the latest published preview bundle without rendering."""
    try:
        sess = get_session()
        res = preview_mod.latest_preview(project_path=sess.project_path, recipe=recipe)
        _emit(res, [f"Latest preview: {res.get('_bundle_dir', 'none')}"])
    except Exception as exc:
        _handle_error(exc)


# =============================================================================
# session group (undo / redo / history / status)
# =============================================================================

@cli.group("session")
def session_group() -> None:
    """Inspect session state, undo/redo edits, and view action history."""


@session_group.command("status")
def session_status_cmd() -> None:
    """Show active session path, dirty flag, and undo/redo depth."""
    st = get_session().status()
    _emit(
        st,
        [
            f"Project: {st.get('project_path')} | Stage: {st.get('stage')} | Modified: {st.get('modified')}",
            f"Edits: {st.get('edit_count', 0)} | Undo: {st.get('undo_depth')} | Redo: {st.get('redo_depth')}",
        ],
    )


@session_group.command("undo")
def session_undo_cmd() -> None:
    """Undo the last edit, highlight, glossary, or review mutation."""
    try:
        res = get_session().undo()
        proj = get_session().require_project()
        edits_mod.sync_candidate(proj)
        _emit(res, [f"Undone: {res['undone']} (undo={res['undo_depth']}, redo={res['redo_depth']})"])
    except Exception as exc:
        _handle_error(exc)


@session_group.command("redo")
def session_redo_cmd() -> None:
    """Redo a previously undone mutation."""
    try:
        res = get_session().redo()
        proj = get_session().require_project()
        edits_mod.sync_candidate(proj)
        _emit(res, [f"Redone: {res['redone']} (undo={res['undo_depth']}, redo={res['redo_depth']})"])
    except Exception as exc:
        _handle_error(exc)


@session_group.command("history")
def session_history_cmd() -> None:
    """Show mutation history log for the active session."""
    hist = get_session().history()
    lines = [f"History ({len(hist)} actions):"] + [f"  {h['timestamp']} — {h['action']}" for h in hist]
    _emit({"count": len(hist), "history": hist}, lines)


# =============================================================================
# Interactive REPL (default behavior when invoked with no subcommand)
# =============================================================================

REPL_COMMANDS = {
    "project init <src> -o <proj.json>": "Extract document & initialize project",
    "project info": "Show document, style & compression metrics",
    "chunk pages / chunk next / chunk read --page N": "Read pages with context & glossary",
    "glossary add --term T --definition D": "Track definitions across pages",
    "edit delete --block B --match '...' --reason '...'": "Prune decorative/redundant spans",
    "edit glue --block B --kind connector --match '...' --replacement '...' --reason '...'": "Micro-connector / agreement repair",
    "edit highlight --block B --keep '...' --reason '...'": "Highlight-First study mode",
    "edit diff": "Show kept/deleted/micro-glue diff",
    "review template / review submit <file>": "Generate & validate semantic review",
    "export render <out.pdf> [--style original|apa|clean] [--mode compressed|highlighted]": "Render PDF/HTML/MD/DOCX",
    "preview capture / preview diff": "Publish preview-bundle/v1 snapshots",
    "session undo / session redo / project save": "Undo, redo, and save session",
    "quit / exit": "Exit the REPL",
}


@cli.command("repl")
@click.option("--project", "project_path", type=str, default=None, help="Optional project file to load.")
def repl(project_path: Optional[str]) -> None:
    """Start interactive DocPress REPL session."""
    global _repl_mode
    _repl_mode = True
    skin = ReplSkin("docpress", version=__version__)
    skin.print_banner()

    sess = get_session()
    if project_path and not sess.has_project():
        try:
            proj = proj_mod.open_project(project_path)
            sess.set_project(proj, project_path, modified=False)
            skin.success(f"Loaded project: {project_path}")
        except Exception as exc:
            skin.error(str(exc))

    pt_session = skin.create_prompt_session()
    while True:
        proj_name = os.path.basename(sess.project_path) if sess.project_path else ""
        try:
            line = skin.get_input(pt_session, project_name=proj_name, modified=sess._modified)
        except (EOFError, KeyboardInterrupt):
            skin.print_goodbye()
            break

        raw = line.strip()
        if not raw:
            continue
        if raw in ("quit", "exit", "q"):
            skin.print_goodbye()
            break
        if raw in ("help", "?"):
            skin.help(REPL_COMMANDS)
            continue

        try:
            args = shlex.split(raw)
        except ValueError as exc:
            skin.error(f"Parse error: {exc}")
            continue

        try:
            cli.main(args=args, standalone_mode=False)
        except click.ClickException as exc:
            skin.error(exc.format_message())
        except SystemExit:
            pass
        except Exception as exc:
            skin.error(str(exc))


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
