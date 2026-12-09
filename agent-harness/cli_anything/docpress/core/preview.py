"""CLI-Anything `preview-bundle/v1` producer for DocPress visual & diff checkpoints."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from cli_anything.docpress import __version__
from cli_anything.docpress.core.export import render_output
from cli_anything.docpress.utils import preview_bundle as pb

SOFTWARE = "docpress"

RECIPES = [
    {
        "name": "compressed-pdf",
        "description": "Render current compressed candidate PDF (source style) and rasterize page previews",
        "mode": "compressed",
        "default_style": "original",
    },
    {
        "name": "highlighted-study",
        "description": "Render original document with highlighted kept spans & pruned noise for visual audit",
        "mode": "highlighted",
        "default_style": "original",
    },
    {
        "name": "side-by-side",
        "description": "Render original vs. compressed two-column comparison HTML/PDF bundle",
        "mode": "side-by-side",
        "default_style": "clean",
    },
]


def preview_recipes() -> Dict[str, Any]:
    return {"software": SOFTWARE, "protocol_version": pb.PROTOCOL_VERSION, "recipes": RECIPES}


def _rasterize_pdf(pdf_path: Path, artifacts_dir: Path, max_pages: int = 3) -> List[Path]:
    pdftoppm = shutil.which("pdftoppm")
    if not pdftoppm:
        return []
    prefix = artifacts_dir / "page"
    subprocess.run(
        [pdftoppm, "-png", "-r", "120", "-f", "1", "-l", str(max_pages), str(pdf_path), str(prefix)],
        capture_output=True,
        check=False,
    )
    return sorted(artifacts_dir.glob("page-*.png"))


def capture_preview(
    project: Dict[str, Any],
    *,
    project_path: Optional[str] = None,
    recipe: str = "compressed-pdf",
    style: str = "original",
    max_pages: int = 3,
    force: bool = False,
) -> Dict[str, Any]:
    recipe_map = {r["name"]: r for r in RECIPES}
    if recipe not in recipe_map:
        raise ValueError(f"Unknown preview recipe: {recipe}. Available: {', '.join(recipe_map)}")
    rec = recipe_map[recipe]

    fingerprint = pb.fingerprint_data(
        {
            "source_sha256": project.get("source_sha256"),
            "plan": project.get("plan", {}),
            "style": style,
            "recipe": recipe,
        }
    )
    prep = pb.prepare_bundle(
        software=SOFTWARE,
        recipe=recipe,
        bundle_kind="static",
        source_fingerprint=fingerprint,
        options={"style": style, "max_pages": max_pages},
        harness_version=__version__,
        project_path=project_path,
        force=force,
    )
    if prep["cached"]:
        return prep["manifest"]

    artifacts_dir = Path(prep["artifacts_dir"])
    bundle_dir = prep["bundle_dir"]
    pdf_path = artifacts_dir / f"{recipe}.pdf"
    html_path = artifacts_dir / f"{recipe}.html"

    render_res = render_output(
        project,
        str(pdf_path),
        fmt="pdf",
        style=style,
        mode=rec["mode"],
        allow_unreviewed=True,
        overwrite=True,
        write_audit=False,
    )
    render_output(
        project,
        str(html_path),
        fmt="html",
        style=style,
        mode=rec["mode"],
        allow_unreviewed=True,
        overwrite=True,
        write_audit=False,
    )

    artifacts = [
        pb.artifact_record(bundle_dir, str(pdf_path), "preview-pdf", "primary", "document", f"{recipe} PDF"),
        pb.artifact_record(bundle_dir, str(html_path), "preview-html", "secondary", "document", f"{recipe} HTML"),
    ]
    for idx, png in enumerate(_rasterize_pdf(pdf_path, artifacts_dir, max_pages=max_pages), start=1):
        artifacts.append(
            pb.artifact_record(bundle_dir, str(png), f"page-{idx}", "image", "image", f"Page {idx} preview")
        )

    report = project.get("last_report") or {}
    summary = {
        "recipe": recipe,
        "style": style,
        "mode": rec["mode"],
        "original_words": report.get("original_words", project.get("inventory_summary", {}).get("words", 0)),
        "compressed_words": report.get("compressed_words", project.get("inventory_summary", {}).get("words", 0)),
        "retained_percent": report.get("retained_percent", 100.0),
        "page_count": render_res.get("page_count"),
        "verified": render_res.get("verified"),
    }

    return pb.finalize_bundle(
        bundle_dir=bundle_dir,
        bundle_id=prep["bundle_id"],
        bundle_kind="static",
        software=SOFTWARE,
        recipe=recipe,
        source={"project_path": project_path, "source_path": project.get("source_path"), "fingerprint": fingerprint},
        artifacts=artifacts,
        summary=summary,
        cache_key=prep["cache_key"],
        generator={"name": "cli-anything-docpress", "version": __version__, "backend": "docpress-core"},
        metrics=summary,
    )


def diff_preview(
    project: Dict[str, Any],
    *,
    project_path: Optional[str] = None,
    style: str = "original",
    force: bool = False,
) -> Dict[str, Any]:
    return capture_preview(
        project,
        project_path=project_path,
        recipe="highlighted-study",
        style=style,
        force=force,
    )


def latest_preview(
    *,
    project_path: Optional[str] = None,
    recipe: Optional[str] = None,
) -> Dict[str, Any]:
    found = pb.find_latest_manifest(SOFTWARE, recipe=recipe, project_path=project_path)
    if not found:
        return {"status": "empty", "software": SOFTWARE, "recipe": recipe, "bundle": None}
    return found
