"""Project lifecycle: ingest source documents, inspect inventory, read chunks."""
from __future__ import annotations

import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from cli_anything.docpress.core.session import _locked_save_json
from cli_anything.docpress.utils import docpress_backend as backend


def init_project(
    source_path: str,
    project_path: str,
    *,
    work_dir: Optional[str] = None,
    ocr: bool = False,
    lang: str = "spa+eng",
    max_pages: int = 1000,
    dpi: int = 250,
    target: Optional[float] = None,
    max_words: Optional[int] = None,
    overwrite: bool = False,
) -> Dict[str, Any]:
    """Extract a document with Rust `docpress-core` and initialize a persistent session."""
    src = Path(source_path).expanduser().resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Source file not found: {src}")

    if target is not None and (not math.isfinite(target) or not 0 < target <= 100):
        raise ValueError("target must be finite and within (0, 100] (percent to retain).")
    if max_words is not None and max_words < 1:
        raise ValueError("max_words must be a positive integer.")

    proj_file = Path(project_path).expanduser().resolve()
    if proj_file.exists() and not overwrite:
        raise FileExistsError(f"Project file already exists: {proj_file} (pass --overwrite to replace).")

    if work_dir:
        wdir = Path(work_dir).expanduser().resolve()
    else:
        wdir = proj_file.parent / f"{proj_file.stem}.docpress"
    wdir.mkdir(parents=True, exist_ok=True)

    canonical_md = wdir / "canonical.md"
    manifest_json = wdir / "style_manifest.json"
    assets_dir = wdir / "assets"
    plan_json = wdir / "plan.json"
    glossary_json = wdir / "glossary.json"

    manifest = backend.extract(
        str(src),
        str(canonical_md),
        str(manifest_json),
        str(assets_dir),
        ocr=ocr,
        lang=lang,
        max_pages=max_pages,
        dpi=dpi,
    )
    inv = backend.inspect(str(canonical_md))

    initial_plan = {
        "schema_version": 2,
        "source_sha256": inv["source_sha256"],
        "edits": [],
    }
    _locked_save_json(str(plan_json), initial_plan)
    _locked_save_json(str(glossary_json), [])

    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    project: Dict[str, Any] = {
        "schema_version": 2,
        "engine_version": inv.get("engine_version", "1.0.0"),
        "created_at": now,
        "updated_at": now,
        "work_dir": str(wdir),
        "source_path": str(src),
        "source_format": manifest.get("source_format", src.suffix.lstrip(".")),
        "source_sha256": inv["source_sha256"],
        "canonical_path": str(canonical_md),
        "manifest_path": str(manifest_json),
        "assets_dir": str(assets_dir),
        "candidate_path": str(canonical_md),
        "stage": "prepared",
        "compression_mode": "adaptive",
        "target_retained_percent": target,
        "max_words": max_words,
        "extraction_status": manifest.get("status", "ok"),
        "extraction_warnings": manifest.get("warnings", []),
        "style_summary": {
            "page_width_pt": manifest.get("page_width_pt"),
            "page_height_pt": manifest.get("page_height_pt"),
            "body_font": manifest.get("body_style", {}).get("family"),
            "body_size_pt": manifest.get("body_style", {}).get("size_pt"),
            "assets_count": len(manifest.get("assets", [])),
        },
        "inventory_summary": {
            "words": inv["words"],
            "protected_words": inv["protected_words"],
            "compressible_words": inv["compressible_words"],
            "page_count": inv["page_count"],
            "block_count": len(inv["blocks"]),
        },
        "plan": initial_plan,
        "glossary": [],
        "last_report": None,
        "review": None,
        "exports": [],
    }
    _locked_save_json(str(proj_file), project)
    return project


def open_project(project_path: str) -> Dict[str, Any]:
    path = Path(project_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Project file not found: {path}")
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict) or "canonical_path" not in data:
        raise ValueError(f"Invalid DocPress project file: {path}")
    return data


def project_info(project: Dict[str, Any]) -> Dict[str, Any]:
    report = project.get("last_report") or {}
    return {
        "source_path": project.get("source_path"),
        "source_format": project.get("source_format"),
        "work_dir": project.get("work_dir"),
        "stage": project.get("stage"),
        "compression_mode": project.get("compression_mode", "adaptive"),
        "target_retained_percent": project.get("target_retained_percent"),
        "max_words": project.get("max_words"),
        "style_summary": project.get("style_summary", {}),
        "inventory_summary": project.get("inventory_summary", {}),
        "edit_count": len(project.get("plan", {}).get("edits", [])),
        "glossary_count": len(project.get("glossary", [])),
        "original_words": report.get("original_words", project.get("inventory_summary", {}).get("words", 0)),
        "compressed_words": report.get("compressed_words", project.get("inventory_summary", {}).get("words", 0)),
        "retained_percent": report.get("retained_percent", 100.0),
        "reduction_percent": report.get("reduction_percent", 0.0),
        "reviewed": project.get("review") is not None,
    }


def list_pages(project: Dict[str, Any]) -> Dict[str, Any]:
    inv = backend.inspect(project["canonical_path"])
    edited_blocks = {e["block_id"] for e in project.get("plan", {}).get("edits", [])}
    pages = []
    for p in inv.get("pages", []):
        bids = p.get("block_ids", [])
        edited_in_page = sum(1 for b in bids if b in edited_blocks)
        pages.append(
            {
                "page": p["page"],
                "blocks": len(bids),
                "edited_blocks": edited_in_page,
                "word_count": p["word_count"],
                "compressible_words": p["compressible_words"],
            }
        )
    return {
        "page_count": inv["page_count"],
        "total_words": inv["words"],
        "compressible_words": inv["compressible_words"],
        "pages": pages,
    }


def read_chunk(
    project: Dict[str, Any],
    *,
    page: Optional[int] = None,
    page_to: Optional[int] = None,
    block_id: Optional[str] = None,
    next_uncompressed: bool = False,
    max_words: int = 1200,
    context: int = 1,
) -> Dict[str, Any]:
    work_dir = Path(project["work_dir"])
    edited_path = work_dir / ".edited_blocks.json"
    glossary_path = work_dir / "glossary.json"
    edited_ids = sorted({e["block_id"] for e in project.get("plan", {}).get("edits", [])})
    _locked_save_json(str(edited_path), edited_ids)
    _locked_save_json(str(glossary_path), project.get("glossary", []))
    return backend.chunk(
        project["canonical_path"],
        page=page,
        page_to=page_to,
        block_id=block_id,
        next_uncompressed=next_uncompressed,
        edited_blocks_json=str(edited_path),
        glossary_json=str(glossary_path),
        max_words=max_words,
        context=context,
    )


def inspect_document(project: Dict[str, Any]) -> Dict[str, Any]:
    return backend.inspect(project["canonical_path"])
