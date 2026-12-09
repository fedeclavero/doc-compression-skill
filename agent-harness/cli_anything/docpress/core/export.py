"""Document rendering and audit export via Rust docpress-core.

Default format: PDF.
Default style: `original` (mirrors source PDF/DOCX fonts, sizes, margins, images, boxes, tables).
Optional explicit styles: `apa` (APA 7th edition), `clean`.
Modes: `compressed` (default), `highlighted`, `side-by-side`.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from cli_anything.docpress.core.edits import sync_candidate
from cli_anything.docpress.core.session import _locked_save_json
from cli_anything.docpress.utils import docpress_backend as backend


def render_output(
    project: Dict[str, Any],
    output_path: str,
    *,
    fmt: Optional[str] = None,
    style: str = "original",
    mode: str = "compressed",
    allow_unreviewed: bool = False,
    overwrite: bool = False,
    write_audit: bool = True,
) -> Dict[str, Any]:
    if style not in ("original", "apa", "clean"):
        raise ValueError("style must be one of: original, apa, clean.")
    if mode not in ("compressed", "highlighted", "side-by-side"):
        raise ValueError("mode must be one of: compressed, highlighted, side-by-side.")

    out = Path(output_path).expanduser().resolve()
    src = Path(project["source_path"]).expanduser().resolve()
    if out == src:
        raise ValueError("Refusing to overwrite original source document; choose a new output path.")
    if out.exists() and not overwrite:
        raise FileExistsError(f"Output already exists: {out} (choose a new versioned filename or pass --overwrite).")

    resolved_fmt = (fmt or out.suffix.lstrip(".") or "pdf").lower()
    if resolved_fmt not in ("pdf", "html", "htm", "md", "markdown", "docx"):
        raise ValueError(f"Unsupported format: {resolved_fmt}. Use: pdf, html, md, docx.")

    # Ensure candidate is synced with current plan
    if project.get("plan", {}).get("edits"):
        # Re-sync only if candidate file missing or last_report missing
        if not project.get("last_report") or not Path(project.get("candidate_path", "")).is_file():
            sync_candidate(project)

    has_edits = len(project.get("plan", {}).get("edits", [])) > 0
    is_reviewed = project.get("review") is not None
    if has_edits and not is_reviewed and mode == "compressed" and not allow_unreviewed:
        raise RuntimeError(
            "Semantic review is pending before final compressed export. "
            "Run `review template` + `review submit`, or pass `--allow-unreviewed` for a draft export."
        )

    work_dir = Path(project["work_dir"])
    plan_path = work_dir / "plan.json"
    _locked_save_json(str(plan_path), project["plan"])

    input_md = project.get("candidate_path") or project["canonical_path"]
    result = backend.render(
        input_md,
        str(out),
        fmt=resolved_fmt,
        style=style,
        mode=mode,
        manifest=project.get("manifest_path"),
        source_md=project["canonical_path"],
        plan_json=str(plan_path),
    )

    audit_path = None
    if write_audit:
        audit_file = Path(str(out) + ".audit.json")
        audit_payload = build_audit_payload(project, result)
        _locked_save_json(str(audit_file), audit_payload)
        audit_path = str(audit_file)

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "output_path": result["output_path"],
        "format": result["format"],
        "style": style,
        "mode": mode,
        "reviewed": is_reviewed,
        "audit_path": audit_path,
        "file_size": result["file_size"],
        "page_count": result.get("page_count"),
    }
    project.setdefault("exports", []).append(record)
    if is_reviewed and mode == "compressed":
        project["stage"] = "finalized"

    return {
        **result,
        "reviewed": is_reviewed,
        "audit_path": audit_path,
    }


def build_audit_payload(project: Dict[str, Any], render_result: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "schema_version": 2,
        "engine_version": project.get("engine_version", "1.0.0"),
        "source_path": project.get("source_path"),
        "source_format": project.get("source_format"),
        "source_sha256": project.get("source_sha256"),
        "compression_mode": project.get("compression_mode", "adaptive"),
        "target_retained_percent": project.get("target_retained_percent"),
        "max_words": project.get("max_words"),
        "style_summary": project.get("style_summary"),
        "report": project.get("last_report"),
        "review": project.get("review"),
        "glossary_count": len(project.get("glossary", [])),
        "render": render_result,
    }


def export_audit(project: Dict[str, Any], output_path: str) -> Dict[str, Any]:
    out = Path(output_path).expanduser().resolve()
    payload = build_audit_payload(project)
    _locked_save_json(str(out), payload)
    return {"status": "ok", "audit_path": str(out), "payload": payload}
