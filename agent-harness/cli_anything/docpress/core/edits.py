"""Edit, Highlight-First, Diff, and Concept Glossary operations via Rust docpress-core."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from cli_anything.docpress.core.session import _locked_save_json
from cli_anything.docpress.utils import docpress_backend as backend


def sync_candidate(project: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and apply project['plan'] via Rust `docpress-core apply`, updating candidate.md."""
    work_dir = Path(project["work_dir"])
    plan_path = work_dir / "plan.json"
    _locked_save_json(str(plan_path), project["plan"])

    candidate_path = work_dir / "candidate.md"
    report = backend.apply(
        project["canonical_path"],
        str(plan_path),
        output_md=str(candidate_path),
    )

    # Canonicalize plan with exact Unicode offsets resolved by Rust
    project["plan"] = report["canonical_plan"]
    _locked_save_json(str(plan_path), project["plan"])

    key = report["plan_sha256"][:12]
    versioned_candidate = work_dir / f"candidate-{key}.md"
    if not versioned_candidate.exists():
        versioned_candidate.write_text(candidate_path.read_text(encoding="utf-8"), encoding="utf-8")

    project["candidate_path"] = str(candidate_path)
    project["last_report"] = {k: v for k, v in report.items() if k != "canonical_plan"}
    # Any edit invalidates prior semantic review
    project["review"] = None
    project["stage"] = "review_required" if report["edit_count"] > 0 else "prepared"
    return project["last_report"]


def add_delete_edit(
    project: Dict[str, Any],
    *,
    block_id: str,
    reason: str,
    match_text: Optional[str] = None,
    occurrence: Optional[int] = None,
    start: Optional[int] = None,
    end: Optional[int] = None,
    expected: Optional[str] = None,
    qualifier_justification: Optional[str] = None,
) -> Dict[str, Any]:
    op: Dict[str, Any] = {
        "block_id": block_id,
        "kind": "delete",
        "replacement": "",
        "reason": reason,
    }
    if start is not None and end is not None:
        op["start"] = start
        op["end"] = end
        if expected is not None:
            op["expected"] = expected
    elif match_text is not None:
        op["match_text"] = match_text
        if occurrence is not None:
            op["occurrence"] = occurrence
    else:
        raise ValueError("Provide either --match or both --start and --end.")
    if qualifier_justification:
        op["qualifier_justification"] = qualifier_justification

    prev_edits = list(project["plan"]["edits"])
    project["plan"]["edits"] = prev_edits + [op]
    try:
        return sync_candidate(project)
    except Exception:
        project["plan"]["edits"] = prev_edits
        raise


def add_glue_edit(
    project: Dict[str, Any],
    *,
    block_id: str,
    kind: str,
    replacement: str,
    reason: str,
    match_text: Optional[str] = None,
    occurrence: Optional[int] = None,
    start: Optional[int] = None,
    end: Optional[int] = None,
    expected: Optional[str] = None,
    antecedent_start: Optional[int] = None,
    antecedent_end: Optional[int] = None,
    qualifier_justification: Optional[str] = None,
) -> Dict[str, Any]:
    if kind not in ("connector", "agreement", "capitalization", "punctuation", "antecedent"):
        raise ValueError(
            "Invalid micro-glue kind. Use: connector, agreement, capitalization, punctuation, antecedent."
        )
    op: Dict[str, Any] = {
        "block_id": block_id,
        "kind": kind,
        "replacement": replacement,
        "reason": reason,
    }
    if start is not None and end is not None:
        op["start"] = start
        op["end"] = end
        if expected is not None:
            op["expected"] = expected
    elif match_text is not None:
        op["match_text"] = match_text
        if occurrence is not None:
            op["occurrence"] = occurrence
    else:
        raise ValueError("Provide either --match or both --start and --end.")

    if kind == "antecedent":
        if antecedent_start is None or antecedent_end is None:
            raise ValueError("antecedent kind requires --antecedent-start and --antecedent-end.")
        op["antecedent_source"] = {"start": antecedent_start, "end": antecedent_end}
    if qualifier_justification:
        op["qualifier_justification"] = qualifier_justification

    prev_edits = list(project["plan"]["edits"])
    project["plan"]["edits"] = prev_edits + [op]
    try:
        return sync_candidate(project)
    except Exception:
        project["plan"]["edits"] = prev_edits
        raise


def apply_highlight_spec(
    project: Dict[str, Any],
    *,
    block_id: str,
    keep_texts: List[str],
    bridges: Optional[List[str]] = None,
    reason: str = "Human-study highlight selection preserving core ideas",
    replace_block_edits: bool = True,
) -> Dict[str, Any]:
    """Highlight-First workflow: keep highlighted spans and compile deletions/bridges via Rust."""
    work_dir = Path(project["work_dir"])
    hl_path = work_dir / ".highlights_tmp.json"
    specs = [
        {
            "block_id": block_id,
            "keep_texts": keep_texts,
            "bridges": bridges or [],
            "reason": reason,
        }
    ]
    _locked_save_json(str(hl_path), specs)
    compiled_plan = backend.compile_highlights(project["canonical_path"], str(hl_path))

    prev_edits = list(project["plan"]["edits"])
    base_edits = [e for e in prev_edits if e["block_id"] != block_id] if replace_block_edits else prev_edits
    project["plan"]["edits"] = base_edits + compiled_plan["edits"]
    try:
        return sync_candidate(project)
    except Exception:
        project["plan"]["edits"] = prev_edits
        raise


def apply_plan_file(
    project: Dict[str, Any],
    plan_file: str,
    *,
    merge: bool = True,
) -> Dict[str, Any]:
    """Load an external EditPlan JSON (or list of EditOps) and apply via Rust."""
    with open(plan_file, "r", encoding="utf-8") as fh:
        raw = json.load(fh)
    if isinstance(raw, list):
        incoming_edits = raw
    elif isinstance(raw, dict) and isinstance(raw.get("edits"), list):
        incoming_edits = raw["edits"]
    else:
        raise ValueError("Plan file must be a JSON EditPlan object with `edits` or a JSON list of edits.")

    prev_edits = list(project["plan"]["edits"])
    if merge:
        touched_blocks = {e["block_id"] for e in incoming_edits if isinstance(e, dict) and "block_id" in e}
        kept = [e for e in prev_edits if e["block_id"] not in touched_blocks]
        project["plan"]["edits"] = kept + incoming_edits
    else:
        project["plan"]["edits"] = incoming_edits

    try:
        return sync_candidate(project)
    except Exception:
        project["plan"]["edits"] = prev_edits
        raise


def reset_block(project: Dict[str, Any], block_id: str) -> Dict[str, Any]:
    prev_edits = list(project["plan"]["edits"])
    remaining = [e for e in prev_edits if e["block_id"] != block_id]
    if len(remaining) == len(prev_edits):
        return {
            "status": "unchanged",
            "block_id": block_id,
            "removed_edits": 0,
        }
    project["plan"]["edits"] = remaining
    report = sync_candidate(project)
    return {
        "status": "ok",
        "block_id": block_id,
        "removed_edits": len(prev_edits) - len(remaining),
        "report": report,
    }


def compute_diff(project: Dict[str, Any], block_id: Optional[str] = None) -> Dict[str, Any]:
    work_dir = Path(project["work_dir"])
    plan_path = work_dir / "plan.json"
    _locked_save_json(str(plan_path), project["plan"])
    data = backend.diff(project["canonical_path"], str(plan_path))
    if block_id:
        data["blocks"] = [b for b in data.get("blocks", []) if b["block_id"] == block_id]
    return data


# --- Concept Glossary Ledger ---

def glossary_add(
    project: Dict[str, Any],
    term: str,
    definition: str,
    *,
    first_page: int = 1,
    block_id: Optional[str] = None,
) -> Dict[str, Any]:
    if not term.strip() or not definition.strip():
        raise ValueError("term and definition must be non-empty.")
    glossary = project.setdefault("glossary", [])
    norm = term.strip().lower()
    entry = {
        "term": term.strip(),
        "definition": definition.strip(),
        "first_page": first_page,
        "block_id": block_id,
    }
    for i, existing in enumerate(glossary):
        if existing["term"].strip().lower() == norm:
            glossary[i] = entry
            return {"status": "updated", "entry": entry, "count": len(glossary)}
    glossary.append(entry)
    return {"status": "added", "entry": entry, "count": len(glossary)}


def glossary_remove(project: Dict[str, Any], term: str) -> Dict[str, Any]:
    glossary = project.setdefault("glossary", [])
    norm = term.strip().lower()
    new_list = [g for g in glossary if g["term"].strip().lower() != norm]
    removed = len(glossary) - len(new_list)
    project["glossary"] = new_list
    return {"status": "ok" if removed else "not_found", "removed": removed, "count": len(new_list)}


def glossary_search(project: Dict[str, Any], query: str) -> List[Dict[str, Any]]:
    q = query.strip().lower()
    return [
        g
        for g in project.get("glossary", [])
        if q in g["term"].lower() or q in g["definition"].lower()
    ]
