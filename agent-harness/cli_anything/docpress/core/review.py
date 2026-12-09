"""Semantic review template generation and hash-bound validation via Rust docpress-core."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from cli_anything.docpress.core.edits import sync_candidate
from cli_anything.docpress.core.session import _locked_save_json
from cli_anything.docpress.utils import docpress_backend as backend


def create_review_template(project: Dict[str, Any], output_path: Optional[str] = None) -> Dict[str, Any]:
    """Generate a review template bound to current source/plan/output SHA-256 hashes."""
    sync_candidate(project)
    work_dir = Path(project["work_dir"])
    plan_path = work_dir / "plan.json"
    out = Path(output_path).expanduser().resolve() if output_path else (work_dir / "review_template.json")
    tmpl = backend.review_template(project["canonical_path"], str(plan_path), output_json=str(out))
    return {"template_path": str(out), "template": tmpl}


def submit_review(project: Dict[str, Any], review_path: str) -> Dict[str, Any]:
    """Validate a completed review JSON in Rust and bind it to the project session."""
    sync_candidate(project)
    work_dir = Path(project["work_dir"])
    plan_path = work_dir / "plan.json"
    rev_file = Path(review_path).expanduser().resolve()
    if not rev_file.is_file():
        raise FileNotFoundError(f"Review file not found: {rev_file}")

    validated = backend.validate_review(
        project["canonical_path"],
        str(plan_path),
        str(rev_file),
        target=project.get("target_retained_percent"),
        max_words=project.get("max_words"),
    )

    with open(rev_file, "r", encoding="utf-8") as fh:
        rev_obj = json.load(fh)
    key = validated["review_sha256"][:12]
    saved_path = work_dir / f"review-{key}.json"
    _locked_save_json(str(saved_path), rev_obj)

    project["review"] = {
        **validated,
        "saved_review_path": str(saved_path),
    }
    project["stage"] = "reviewed"
    return project["review"]


def review_status(project: Dict[str, Any]) -> Dict[str, Any]:
    report = project.get("last_report") or {}
    rev = project.get("review")
    return {
        "stage": project.get("stage"),
        "reviewed": rev is not None,
        "changed_blocks": report.get("changed_blocks", []),
        "caution_touches": report.get("caution_touches", []),
        "review": rev,
    }
