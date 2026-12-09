"""Hard-dependency backend wrapper invoking the Rust `docpress-core` binary."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional


class DocPressBackendError(RuntimeError):
    """Raised when the Rust `docpress-core` engine fails or is unavailable."""

    def __init__(self, message: str, status_tag: str = "backend_error", returncode: int = 1):
        super().__init__(message)
        self.status_tag = status_tag
        self.returncode = returncode


def find_docpress_core() -> str:
    """Locate the compiled Rust `docpress-core` binary.

    Search order:
    1. `DOCPRESS_CORE_BIN` environment variable
    2. `docpress-core` on `PATH`
    3. Local release binary relative to the repo (`core-rs/target/release/docpress-core`)
    """
    env_bin = os.environ.get("DOCPRESS_CORE_BIN", "").strip()
    if env_bin and os.path.isfile(env_bin) and os.access(env_bin, os.X_OK):
        return os.path.abspath(env_bin)

    which_path = shutil.which("docpress-core")
    if which_path:
        return which_path

    repo_root = Path(__file__).resolve().parents[4]
    local_release = repo_root / "core-rs" / "target" / "release" / "docpress-core"
    if local_release.is_file() and os.access(local_release, os.X_OK):
        return str(local_release)

    raise DocPressBackendError(
        "Rust backend `docpress-core` is not installed or not in PATH.\n"
        "Build and install it with:\n"
        "  cd /home/fede/Proyectos/docpress/core-rs && cargo build --release\n"
        "  ln -sf /home/fede/Proyectos/docpress/core-rs/target/release/docpress-core ~/.local/bin/docpress-core",
        status_tag="missing_backend",
        returncode=2,
    )


def run_core(args: List[str], timeout: int = 120) -> Dict[str, Any]:
    """Execute `docpress-core <args>` and return parsed JSON output."""
    binary = find_docpress_core()
    try:
        proc = subprocess.run(
            [binary, *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise DocPressBackendError(
            f"docpress-core timed out after {timeout}s: {' '.join(args)}",
            status_tag="timeout",
            returncode=2,
        ) from exc

    if proc.returncode != 0:
        err_text = (proc.stderr or proc.stdout or "").strip()
        status_tag = "blocked_integrity" if proc.returncode == 1 else "backend_error"
        message = err_text or f"docpress-core exited with code {proc.returncode}"
        try:
            parsed_err = json.loads(err_text)
            if isinstance(parsed_err, dict):
                status_tag = str(parsed_err.get("status", status_tag))
                message = str(parsed_err.get("error", message))
        except json.JSONDecodeError:
            pass
        raise DocPressBackendError(message, status_tag=status_tag, returncode=proc.returncode)

    stdout = proc.stdout.strip()
    if not stdout:
        return {"status": "ok"}
    try:
        return json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise DocPressBackendError(
            f"Invalid JSON from docpress-core: {stdout[:300]}",
            status_tag="protocol_error",
            returncode=2,
        ) from exc


def capabilities() -> Dict[str, Any]:
    return run_core(["capabilities"])


def extract(
    source: str,
    output_md: str,
    manifest: str,
    assets_dir: str,
    *,
    ocr: bool = False,
    lang: str = "spa+eng",
    max_pages: int = 1000,
    dpi: int = 250,
) -> Dict[str, Any]:
    args = [
        "extract",
        source,
        "--output",
        output_md,
        "--manifest",
        manifest,
        "--assets-dir",
        assets_dir,
        "--lang",
        lang,
        "--max-pages",
        str(max_pages),
        "--dpi",
        str(dpi),
    ]
    if ocr:
        args.append("--ocr")
    return run_core(args, timeout=300)


def inspect(source_md: str) -> Dict[str, Any]:
    return run_core(["inspect", source_md])


def chunk(
    source_md: str,
    *,
    page: Optional[int] = None,
    page_to: Optional[int] = None,
    block_id: Optional[str] = None,
    next_uncompressed: bool = False,
    edited_blocks_json: Optional[str] = None,
    glossary_json: Optional[str] = None,
    max_words: int = 1200,
    context: int = 1,
) -> Dict[str, Any]:
    args = ["chunk", source_md, "--max-words", str(max_words), "--context", str(context)]
    if page is not None:
        args.extend(["--page", str(page)])
    if page_to is not None:
        args.extend(["--page-to", str(page_to)])
    if block_id is not None:
        args.extend(["--block-id", block_id])
    if next_uncompressed:
        args.append("--next")
    if edited_blocks_json:
        args.extend(["--edited-blocks-json", edited_blocks_json])
    if glossary_json:
        args.extend(["--glossary-json", glossary_json])
    return run_core(args)


def apply(source_md: str, plan_json: str, output_md: Optional[str] = None) -> Dict[str, Any]:
    args = ["apply", source_md, "--plan", plan_json]
    if output_md:
        args.extend(["--output", output_md])
    return run_core(args)


def compile_highlights(
    source_md: str,
    highlights_json: str,
    output_plan: Optional[str] = None,
) -> Dict[str, Any]:
    args = ["compile-highlights", source_md, "--highlights", highlights_json]
    if output_plan:
        args.extend(["--output-plan", output_plan])
    return run_core(args)


def diff(source_md: str, plan_json: str) -> Dict[str, Any]:
    return run_core(["diff", source_md, "--plan", plan_json])


def review_template(
    source_md: str,
    plan_json: str,
    output_json: Optional[str] = None,
) -> Dict[str, Any]:
    args = ["review-template", source_md, "--plan", plan_json]
    if output_json:
        args.extend(["--output", output_json])
    return run_core(args)


def validate_review(
    source_md: str,
    plan_json: str,
    review_json: str,
    *,
    target: Optional[float] = None,
    max_words: Optional[int] = None,
) -> Dict[str, Any]:
    args = ["validate-review", source_md, "--plan", plan_json, "--review", review_json]
    if target is not None:
        args.extend(["--target", str(target)])
    if max_words is not None:
        args.extend(["--max-words", str(max_words)])
    return run_core(args)


def render(
    input_md: str,
    output_path: str,
    *,
    fmt: str = "pdf",
    style: str = "original",
    mode: str = "compressed",
    manifest: Optional[str] = None,
    source_md: Optional[str] = None,
    plan_json: Optional[str] = None,
) -> Dict[str, Any]:
    args = [
        "render",
        input_md,
        "--output",
        output_path,
        "--format",
        fmt,
        "--style",
        style,
        "--mode",
        mode,
    ]
    if manifest:
        args.extend(["--manifest", manifest])
    if source_md:
        args.extend(["--source", source_md])
    if plan_json:
        args.extend(["--plan", plan_json])
    return run_core(args, timeout=180)
