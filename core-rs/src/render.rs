use crate::edits::build_block_diffs;
use crate::extract::which_bin;
use crate::model::{BlockDiff, DocPressError, EditPlan, StyleManifest};
use base64::Engine;
use regex::Regex;
use serde::{Deserialize, Serialize};
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::OnceLock;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RenderResult {
    pub status: String,
    pub output_path: String,
    pub format: String,
    pub style: String,
    pub mode: String,
    pub engine: String,
    pub file_size: u64,
    pub page_count: Option<usize>,
    pub verified: bool,
    pub warnings: Vec<String>,
}

fn html_escape(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for ch in s.chars() {
        match ch {
            '&' => out.push_str("&amp;"),
            '<' => out.push_str("&lt;"),
            '>' => out.push_str("&gt;"),
            '"' => out.push_str("&quot;"),
            '\'' => out.push_str("&#39;"),
            _ => out.push(ch),
        }
    }
    out
}

fn mime_for_ext(path: &Path) -> &'static str {
    match path
        .extension()
        .and_then(|e| e.to_str())
        .unwrap_or("")
        .to_lowercase()
        .as_str()
    {
        "png" => "image/png",
        "jpg" | "jpeg" => "image/jpeg",
        "webp" => "image/webp",
        "gif" => "image/gif",
        "svg" => "image/svg+xml",
        _ => "application/octet-stream",
    }
}

fn resolve_image_data_uri(rel_or_abs: &str, assets_root: Option<&Path>) -> Option<String> {
    let p = Path::new(rel_or_abs);
    let candidate = if p.is_absolute() && p.is_file() {
        p.to_path_buf()
    } else if let Some(root) = assets_root {
        let direct = root.join(rel_or_abs);
        if direct.is_file() {
            direct
        } else if let Some(stripped) = rel_or_abs.strip_prefix("assets/") {
            let under = root.join(stripped);
            if under.is_file() {
                under
            } else {
                root.parent()?.join(rel_or_abs)
            }
        } else {
            root.parent()?.join(rel_or_abs)
        }
    } else {
        return None;
    };
    let bytes = fs::read(&candidate).ok()?;
    let b64 = base64::engine::general_purpose::STANDARD.encode(bytes);
    Some(format!("data:{};base64,{}", mime_for_ext(&candidate), b64))
}

fn render_inline(text: &str, assets_root: Option<&Path>) -> String {
    static IMG_RE: OnceLock<Regex> = OnceLock::new();
    static BOLD_RE: OnceLock<Regex> = OnceLock::new();
    static ITALIC_RE: OnceLock<Regex> = OnceLock::new();
    static CODE_RE: OnceLock<Regex> = OnceLock::new();
    static LINK_RE: OnceLock<Regex> = OnceLock::new();

    let img_re = IMG_RE.get_or_init(|| Regex::new(r"!\[([^\]]*)\]\(([^)\s]+)\)").unwrap());
    let bold_re = BOLD_RE.get_or_init(|| Regex::new(r"\*\*([^*\n]+)\*\*").unwrap());
    let italic_re = ITALIC_RE.get_or_init(|| Regex::new(r"(?m)(?:^|[^*])\*([^*\n]+)\*").unwrap());
    let code_re = CODE_RE.get_or_init(|| Regex::new(r"`([^`\n]+)`").unwrap());
    let link_re = LINK_RE.get_or_init(|| Regex::new(r"\[([^\]]+)\]\((https?://[^)\s]+)\)").unwrap());

    // Handle standalone or inline image
    if let Some(cap) = img_re.captures(text.trim()) {
        if cap.get(0).unwrap().as_str() == text.trim() {
            let alt = html_escape(&cap[1]);
            let src = &cap[2];
            if let Some(uri) = resolve_image_data_uri(src, assets_root) {
                return format!(
                    "<figure class=\"dp-figure\"><img src=\"{}\" alt=\"{}\" /><figcaption>{}</figcaption></figure>",
                    uri, alt, alt
                );
            }
            return format!("<figure class=\"dp-figure\"><figcaption>[Imagen: {}]</figcaption></figure>", alt);
        }
    }

    let mut escaped = html_escape(text);
    escaped = code_re
        .replace_all(&escaped, "<code>$1</code>")
        .to_string();
    escaped = bold_re
        .replace_all(&escaped, "<strong>$1</strong>")
        .to_string();
    escaped = link_re
        .replace_all(&escaped, "<span class=\"dp-link\">$1 ($2)</span>")
        .to_string();
    // Simple italic replacement avoiding clobbering leading char
    let _ = italic_re;
    escaped
}

fn markdown_to_body_html(markdown: &str, assets_root: Option<&Path>) -> String {
    let lines: Vec<&str> = markdown.lines().collect();
    let mut out = String::new();
    let mut i = 0usize;

    let heading_re = Regex::new(r"^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$").unwrap();
    let page_marker_re = Regex::new(r"^\s*<!--\s*docpress:page\s+(\d+)\s*-->\s*$").unwrap();
    let fence_re = Regex::new(r"^ {0,3}(`{3,}|~{3,})").unwrap();
    let list_ul_re = Regex::new(r"^\s*[-+*]\s+(.+)$").unwrap();
    let list_ol_re = Regex::new(r"^\s*(\d+[.)])\s+(.+)$").unwrap();
    let table_delim_re = Regex::new(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$").unwrap();
    let img_only_re = Regex::new(r"^!\[([^\]]*)\]\(([^)\s]+)\)$").unwrap();

    while i < lines.len() {
        let line = lines[i];
        let trimmed = line.trim();

        if trimmed.is_empty() {
            i += 1;
            continue;
        }
        if page_marker_re.is_match(line) {
            i += 1;
            continue;
        }
        if let Some(cap) = img_only_re.captures(trimmed) {
            let alt = html_escape(&cap[1]);
            let src = &cap[2];
            if let Some(uri) = resolve_image_data_uri(src, assets_root) {
                out.push_str(&format!(
                    "<figure class=\"dp-figure\"><img src=\"{}\" alt=\"{}\" /><figcaption>{}</figcaption></figure>\n",
                    uri, alt, alt
                ));
            } else {
                out.push_str(&format!(
                    "<figure class=\"dp-figure\"><figcaption>[Imagen: {}]</figcaption></figure>\n",
                    alt
                ));
            }
            i += 1;
            continue;
        }
        if trimmed.starts_with("::: callout") {
            i += 1;
            let mut inner = Vec::new();
            while i < lines.len() && lines[i].trim() != ":::" {
                inner.push(lines[i]);
                i += 1;
            }
            i += 1;
            let inner_html = markdown_to_body_html(&inner.join("\n"), assets_root);
            out.push_str(&format!("<aside class=\"dp-callout\">{}</aside>\n", inner_html));
            continue;
        }
        if let Some(cap) = fence_re.captures(line) {
            let marker = &cap[1];
            let mch = marker.chars().next().unwrap();
            i += 1;
            let mut code_lines = Vec::new();
            while i < lines.len() {
                let c = lines[i].trim();
                if c.len() >= marker.len() && c.chars().all(|ch| ch == mch) {
                    i += 1;
                    break;
                }
                code_lines.push(lines[i]);
                i += 1;
            }
            out.push_str(&format!(
                "<pre><code>{}</code></pre>\n",
                html_escape(&code_lines.join("\n"))
            ));
            continue;
        }
        if let Some(cap) = heading_re.captures(line) {
            let lvl = cap[1].len().min(6);
            out.push_str(&format!(
                "<h{lvl}>{}</h{lvl}>\n",
                render_inline(&cap[2], assets_root)
            ));
            i += 1;
            continue;
        }
        if line.starts_with('>') {
            let mut quoted = Vec::new();
            while i < lines.len() && lines[i].starts_with('>') {
                quoted.push(lines[i].trim_start_matches('>').trim_start());
                i += 1;
            }
            out.push_str(&format!(
                "<blockquote>{}</blockquote>\n",
                markdown_to_body_html(&quoted.join("\n"), assets_root)
            ));
            continue;
        }
        if i + 1 < lines.len() && line.contains('|') && table_delim_re.is_match(lines[i + 1]) {
            let parse_row = |row: &str| -> Vec<String> {
                let t = row.trim().trim_matches('|');
                t.split('|').map(|c| c.trim().to_string()).collect()
            };
            let headers = parse_row(line);
            i += 2;
            let mut body_rows = Vec::new();
            while i < lines.len() && !lines[i].trim().is_empty() && lines[i].contains('|') {
                body_rows.push(parse_row(lines[i]));
                i += 1;
            }
            out.push_str("<table><thead><tr>");
            for h in &headers {
                out.push_str(&format!("<th>{}</th>", render_inline(h, assets_root)));
            }
            out.push_str("</tr></thead><tbody>");
            for r in &body_rows {
                out.push_str("<tr>");
                for cell in r {
                    out.push_str(&format!("<td>{}</td>", render_inline(cell, assets_root)));
                }
                out.push_str("</tr>");
            }
            out.push_str("</tbody></table>\n");
            continue;
        }
        if list_ul_re.is_match(line) {
            out.push_str("<ul>");
            while i < lines.len() {
                if let Some(cap) = list_ul_re.captures(lines[i]) {
                    out.push_str(&format!("<li>{}</li>", render_inline(&cap[1], assets_root)));
                    i += 1;
                } else {
                    break;
                }
            }
            out.push_str("</ul>\n");
            continue;
        }
        if list_ol_re.is_match(line) {
            out.push_str("<ol>");
            while i < lines.len() {
                if let Some(cap) = list_ol_re.captures(lines[i]) {
                    out.push_str(&format!("<li>{}</li>", render_inline(&cap[2], assets_root)));
                    i += 1;
                } else {
                    break;
                }
            }
            out.push_str("</ol>\n");
            continue;
        }

        // Paragraph accumulation
        let mut para = vec![line.trim()];
        i += 1;
        while i < lines.len() && !lines[i].trim().is_empty() {
            let nxt = lines[i];
            if page_marker_re.is_match(nxt)
                || heading_re.is_match(nxt)
                || fence_re.is_match(nxt)
                || list_ul_re.is_match(nxt)
                || list_ol_re.is_match(nxt)
                || img_only_re.is_match(nxt.trim())
                || nxt.starts_with('>')
                || nxt.trim().starts_with("::: callout")
            {
                break;
            }
            para.push(nxt.trim());
            i += 1;
        }
        out.push_str(&format!(
            "<p>{}</p>\n",
            render_inline(&para.join(" "), assets_root)
        ));
    }

    out
}

fn build_css(style: &str, manifest: &StyleManifest, mode: &str) -> String {
    let base_extra = match mode {
        "highlighted" => r#"
.dp-keep { background: #fff3a1; padding: 0 1px; border-radius: 2px; }
.dp-del { color: #8c8c8c; text-decoration: line-through; font-size: 0.94em; }
.dp-glue { background: #dff4e3; border-bottom: 1px dashed #2d7a46; padding: 0 2px; border-radius: 2px; }
.dp-legend { font-family: "DejaVu Sans", sans-serif; font-size: 8.5pt; color: #444; border: 1px solid #d5d5d5; background: #fafafa; padding: 8px 12px; margin-bottom: 16px; border-radius: 4px; }
"#,
        "side-by-side" => r#"
.dp-sbs-table { width: 100%; border-collapse: collapse; table-layout: fixed; }
.dp-sbs-table th { background: #f2f4f7; font-family: "DejaVu Sans", sans-serif; font-size: 9pt; padding: 6px 8px; border: 1px solid #d0d5dd; text-align: left; }
.dp-sbs-table td { vertical-align: top; padding: 8px 10px; border: 1px solid #e2e6ec; font-size: 9.5pt; line-height: 1.4; word-wrap: break-word; }
.dp-meta { font-family: "DejaVu Sans", sans-serif; font-size: 7.5pt; color: #667085; margin-bottom: 4px; }
"#,
        _ => "",
    };

    match style {
        "apa" => format!(
            r#"@page {{
  size: 8.5in 11in;
  margin: 1in;
}}
body {{
  font-family: "Times New Roman", "Liberation Serif", "DejaVu Serif", serif;
  font-size: 12pt;
  line-height: 2.0;
  color: #000000;
  text-align: left;
}}
p {{ text-indent: 0.5in; margin: 0 0 0.2em 0; }}
h1 {{ font-size: 12pt; font-weight: bold; text-align: center; margin: 1em 0 0.5em 0; text-indent: 0; }}
h2 {{ font-size: 12pt; font-weight: bold; text-align: left; margin: 1em 0 0.4em 0; text-indent: 0; }}
h3 {{ font-size: 12pt; font-weight: bold; font-style: italic; text-align: left; margin: 0.8em 0 0.3em 0; text-indent: 0; }}
table {{ border-collapse: collapse; width: 100%; margin: 1em 0; font-size: 10.5pt; line-height: 1.35; border-top: 1.5pt solid #000; border-bottom: 1.5pt solid #000; }}
thead th {{ border-bottom: 1pt solid #000; padding: 6px 8px; text-align: left; font-weight: bold; }}
td {{ padding: 5px 8px; text-align: left; }}
blockquote {{ margin: 0.5em 0 0.5em 0.5in; }}
pre {{ background: #f6f6f6; padding: 8px 10px; font-family: "DejaVu Sans Mono", monospace; font-size: 9.5pt; line-height: 1.35; white-space: pre-wrap; }}
.dp-callout {{ border: 1px solid #333; padding: 10px 14px; margin: 1em 0; background: #fcfcfc; }}
.dp-figure {{ text-align: center; margin: 1em 0; page-break-inside: avoid; }}
.dp-figure img {{ max-width: 90%; height: auto; }}
.dp-figure figcaption {{ font-size: 10pt; font-style: italic; margin-top: 4px; }}
{base_extra}
"#
        ),
        "clean" => format!(
            r#"@page {{
  size: A4;
  margin: 22mm 20mm;
}}
body {{
  font-family: "DejaVu Serif", Georgia, serif;
  font-size: 10.8pt;
  line-height: 1.48;
  color: #1a1c1e;
}}
h1 {{ font-family: "DejaVu Sans", sans-serif; font-size: 17pt; color: #111827; margin: 0.9em 0 0.45em 0; page-break-after: avoid; }}
h2 {{ font-family: "DejaVu Sans", sans-serif; font-size: 13.5pt; color: #1f2937; margin: 0.85em 0 0.35em 0; page-break-after: avoid; }}
h3 {{ font-family: "DejaVu Sans", sans-serif; font-size: 11.5pt; color: #374151; margin: 0.7em 0 0.3em 0; page-break-after: avoid; }}
p {{ margin: 0 0 0.65em 0; }}
table {{ border-collapse: collapse; width: 100%; margin: 0.9em 0; font-size: 9.5pt; }}
th, td {{ border: 1px solid #cbd5e1; padding: 5px 8px; text-align: left; }}
thead th {{ background: #f1f5f9; font-weight: bold; }}
blockquote {{ border-left: 3px solid #94a3b8; margin: 0.7em 0; padding: 0.2em 0 0.2em 1em; color: #334155; }}
pre {{ background: #f8fafc; border: 1px solid #e2e8f0; padding: 8px 10px; font-family: "DejaVu Sans Mono", monospace; font-size: 9pt; white-space: pre-wrap; }}
.dp-callout {{ border: 1px solid #cbd5e1; border-left: 4px solid #334155; background: #f8fafc; padding: 10px 14px; margin: 0.9em 0; page-break-inside: avoid; }}
.dp-figure {{ text-align: center; margin: 0.9em 0; page-break-inside: avoid; }}
.dp-figure img {{ max-width: 92%; height: auto; }}
.dp-figure figcaption {{ font-size: 9pt; color: #475569; margin-top: 4px; }}
{base_extra}
"#
        ),
        // Default: "original" -> faithfully mirrors source PDF/DOCX style_manifest!
        _ => {
            let h1 = manifest
                .heading_styles
                .get("h1")
                .cloned()
                .unwrap_or_else(|| StyleManifest::default().heading_styles["h1"].clone());
            let h2 = manifest
                .heading_styles
                .get("h2")
                .cloned()
                .unwrap_or_else(|| StyleManifest::default().heading_styles["h2"].clone());
            let h3 = manifest
                .heading_styles
                .get("h3")
                .cloned()
                .unwrap_or_else(|| StyleManifest::default().heading_styles["h3"].clone());
            let lh = manifest.body_style.line_height.unwrap_or(1.4);
            format!(
                r#"@page {{
  size: {pw}pt {ph}pt;
  margin: {mt}pt {mr}pt {mb}pt {ml}pt;
}}
body {{
  font-family: {bf};
  font-size: {bs}pt;
  line-height: {lh};
  color: {bc};
  text-align: {align};
}}
h1 {{ font-family: {h1f}; font-size: {h1s}pt; color: {h1c}; font-weight: {h1w}; margin: 0.8em 0 0.4em 0; page-break-after: avoid; }}
h2 {{ font-family: {h2f}; font-size: {h2s}pt; color: {h2c}; font-weight: {h2w}; margin: 0.75em 0 0.35em 0; page-break-after: avoid; }}
h3 {{ font-family: {h3f}; font-size: {h3s}pt; color: {h3c}; font-weight: {h3w}; margin: 0.65em 0 0.25em 0; page-break-after: avoid; }}
p {{ margin: 0 0 0.6em 0; }}
ul, ol {{ margin: 0.35em 0 0.65em 0; padding-left: 1.5em; }}
li {{ margin: 0.18em 0; }}
table {{ border-collapse: collapse; width: 100%; margin: 0.8em 0; font-size: 0.92em; page-break-inside: avoid; }}
th, td {{ border: 1px solid #999; padding: 4px 7px; text-align: left; }}
thead th {{ background: #f3f3f3; font-weight: bold; }}
blockquote {{ border-left: 3px solid #666; margin: 0.6em 0; padding: 0.15em 0 0.15em 0.9em; }}
pre {{ background: #f5f5f5; border: 1px solid #ddd; padding: 8px 10px; font-family: "DejaVu Sans Mono", monospace; font-size: 0.88em; white-space: pre-wrap; }}
.dp-callout {{ border: 1px solid #777; background: #fafafa; padding: 9px 12px; margin: 0.8em 0; page-break-inside: avoid; }}
.dp-figure {{ text-align: center; margin: 0.85em 0; page-break-inside: avoid; }}
.dp-figure img {{ max-width: 95%; height: auto; }}
.dp-figure figcaption {{ font-size: 0.88em; color: #444; margin-top: 4px; }}
{base_extra}
"#,
                pw = manifest.page_width_pt,
                ph = manifest.page_height_pt,
                mt = manifest.margin_top_pt,
                mr = manifest.margin_right_pt,
                mb = manifest.margin_bottom_pt,
                ml = manifest.margin_left_pt,
                bf = manifest.body_style.family,
                bs = manifest.body_style.size_pt,
                lh = lh,
                bc = manifest.body_style.color,
                align = manifest.text_align,
                h1f = h1.family,
                h1s = h1.size_pt,
                h1c = h1.color,
                h1w = if h1.bold { "bold" } else { "normal" },
                h2f = h2.family,
                h2s = h2.size_pt,
                h2c = h2.color,
                h2w = if h2.bold { "bold" } else { "normal" },
                h3f = h3.family,
                h3s = h3.size_pt,
                h3c = h3.color,
                h3w = if h3.bold { "bold" } else { "normal" },
                base_extra = base_extra
            )
        }
    }
}

fn render_highlighted_body(diffs: &[BlockDiff], assets_root: Option<&Path>) -> String {
    let mut out = String::from(
        "<div class=\"dp-legend\"><strong>Vista de estudio (original resaltado):</strong> \
        <span class=\"dp-keep\">Conservado (resaltado)</span> &nbsp;|&nbsp; \
        <span class=\"dp-del\">Recortado (ruido/adorno)</span> &nbsp;|&nbsp; \
        <span class=\"dp-glue\">Micro-conector / concordancia</span></div>\n",
    );
    for b in diffs {
        if !b.changed {
            let raw = b
                .segments
                .iter()
                .map(|s| s.text.as_str())
                .collect::<String>();
            out.push_str(&markdown_to_body_html(&raw, assets_root));
            continue;
        }
        out.push_str("<p>");
        for seg in &b.segments {
            match seg.kind.as_str() {
                "keep" => {
                    out.push_str(&format!(
                        "<span class=\"dp-keep\">{}</span>",
                        html_escape(&seg.text)
                    ));
                }
                "delete" => {
                    out.push_str(&format!(
                        "<span class=\"dp-del\">{}</span>",
                        html_escape(&seg.text)
                    ));
                }
                "micro_glue" => {
                    out.push_str(&format!(
                        "<span class=\"dp-glue\" title=\"{}\">{}</span>",
                        html_escape(seg.reason.as_deref().unwrap_or("micro-glue")),
                        html_escape(&seg.text)
                    ));
                }
                _ => out.push_str(&html_escape(&seg.text)),
            }
        }
        out.push_str("</p>\n");
    }
    out
}

fn render_side_by_side_body(diffs: &[BlockDiff]) -> String {
    let mut out = String::from(
        "<table class=\"dp-sbs-table\"><thead><tr><th>Original</th><th>Comprimido</th></tr></thead><tbody>\n",
    );
    for b in diffs {
        let mut orig = String::new();
        let mut comp = String::new();
        for seg in &b.segments {
            match seg.kind.as_str() {
                "delete" => orig.push_str(&seg.text),
                "micro_glue" => {
                    if let Some(o) = &seg.original {
                        orig.push_str(o);
                    }
                    comp.push_str(&seg.text);
                }
                _ => {
                    orig.push_str(&seg.text);
                    comp.push_str(&seg.text);
                }
            }
        }
        out.push_str(&format!(
            "<tr><td><div class=\"dp-meta\">{} · p.{} · {} palabras</div>{}</td>\
            <td><div class=\"dp-meta\">{} · p.{} · {} palabras</div>{}</td></tr>\n",
            html_escape(&b.block_id),
            b.page,
            b.original_words,
            html_escape(orig.trim()),
            html_escape(&b.block_id),
            b.page,
            b.compressed_words,
            html_escape(comp.trim())
        ));
    }
    out.push_str("</tbody></table>\n");
    out
}

fn build_html_document(
    compressed_md: &str,
    source_md: Option<&str>,
    plan: Option<&EditPlan>,
    manifest: &StyleManifest,
    style: &str,
    mode: &str,
) -> String {
    let assets_root = manifest.assets_dir.as_deref().map(Path::new);
    let body = match mode {
        "highlighted" => {
            if let (Some(src), Some(pl)) = (source_md, plan) {
                let diffs = build_block_diffs(src, pl);
                render_highlighted_body(&diffs, assets_root)
            } else {
                markdown_to_body_html(compressed_md, assets_root)
            }
        }
        "side-by-side" => {
            if let (Some(src), Some(pl)) = (source_md, plan) {
                let diffs = build_block_diffs(src, pl);
                render_side_by_side_body(&diffs)
            } else {
                markdown_to_body_html(compressed_md, assets_root)
            }
        }
        _ => markdown_to_body_html(compressed_md, assets_root),
    };
    let css = build_css(style, manifest, mode);
    let title = html_escape(manifest.title.as_deref().unwrap_or("DocPress Study Document"));
    format!(
        "<!doctype html>\n<html lang=\"es\">\n<head>\n<meta charset=\"utf-8\" />\n<title>{title}</title>\n<style>\n{css}\n</style>\n</head>\n<body>\n{body}\n</body>\n</html>\n"
    )
}

fn render_html_to_pdf(html_path: &Path, pdf_out: &Path) -> Result<String, DocPressError> {
    if let Some(chrome) = which_bin("msedge").or_else(|| which_bin("google-chrome")).or_else(|| which_bin("chromium")) {
        let abs_html = html_path.canonicalize()?;
        let abs_pdf = if pdf_out.is_absolute() {
            pdf_out.to_path_buf()
        } else {
            std::env::current_dir()?.join(pdf_out)
        };
        if let Some(parent) = abs_pdf.parent() {
            fs::create_dir_all(parent)?;
        }
        let profile = tempfile::tempdir()?;
        let normal = |path: &Path| path.to_string_lossy().trim_start_matches(r"\\?\").to_owned();
        let file = normal(&abs_html).replace('\\', "/").replace('%', "%25")
            .replace(' ', "%20").replace('#', "%23").replace('?', "%3F");
        let status = Command::new(&chrome)
            .args([
                "--headless=new",
                "--no-first-run",
                "--disable-extensions",
                "--disable-background-networking",
                "--disable-gpu",
                "--no-pdf-header-footer",
                &format!("--user-data-dir={}", normal(profile.path())),
                &format!("--print-to-pdf={}", normal(&abs_pdf)),
                &format!("file:///{}", file.trim_start_matches('/')),
            ])
            .output()
            .map_err(|e| DocPressError::Render(format!("Chrome failed: {}", e)))?;
        if status.status.success() && abs_pdf.is_file() && fs::metadata(&abs_pdf)?.len() > 100 {
            return Ok(format!("{}-headless", chrome.file_stem().unwrap_or_default().to_string_lossy()));
        }
    }

    if let Some(lo) = which_bin("libreoffice") {
        let tmp_dir = std::env::temp_dir().join(format!("docpress-lo-{}", std::process::id()));
        let _ = fs::remove_dir_all(&tmp_dir);
        fs::create_dir_all(&tmp_dir)?;
        let profile_uri = format!("file://{}", tmp_dir.join("profile").to_string_lossy());
        let status = Command::new(&lo)
            .args([
                &format!("-env:UserInstallation={}", profile_uri),
                "--headless",
                "--convert-to",
                "pdf:writer_pdf_Export",
                "--outdir",
                tmp_dir.to_string_lossy().as_ref(),
                html_path.to_string_lossy().as_ref(),
            ])
            .output()
            .map_err(|e| DocPressError::Render(format!("LibreOffice failed: {}", e)))?;
        let stem = html_path
            .file_stem()
            .and_then(|s| s.to_str())
            .unwrap_or("document");
        let produced = tmp_dir.join(format!("{}.pdf", stem));
        if status.status.success() && produced.is_file() {
            if let Some(parent) = pdf_out.parent() {
                fs::create_dir_all(parent)?;
            }
            fs::copy(&produced, pdf_out)?;
            let _ = fs::remove_dir_all(&tmp_dir);
            return Ok("libreoffice-headless".to_string());
        }
        let _ = fs::remove_dir_all(&tmp_dir);
    }

    Err(DocPressError::Render(
        "No PDF render engine available (need Edge, google-chrome, chromium, or libreoffice).".to_string(),
    ))
}

fn verify_pdf(pdf_path: &Path) -> Result<(bool, Option<usize>, Vec<String>), DocPressError> {
    let bytes = fs::read(pdf_path)?;
    if bytes.len() < 5 || &bytes[..5] != b"%PDF-" {
        return Err(DocPressError::Render(
            "Rendered file does not have valid %PDF- magic header.".to_string(),
        ));
    }
    let mut warnings = Vec::new();
    let mut page_count = None;
    if let Some(pdfinfo) = which_bin("pdfinfo") {
        if let Ok(out) = Command::new(pdfinfo)
            .arg(pdf_path.to_string_lossy().as_ref())
            .output()
        {
            if out.status.success() {
                let s = String::from_utf8_lossy(&out.stdout);
                let re = Regex::new(r"(?m)^Pages:\s+(\d+)").unwrap();
                if let Some(cap) = re.captures(&s) {
                    page_count = cap[1].parse::<usize>().ok();
                }
            }
        }
    }
    let mut verified = true;
    if let Some(pdftotext) = which_bin("pdftotext") {
        if let Ok(out) = Command::new(pdftotext)
            .args([
                "-enc",
                "UTF-8",
                pdf_path.to_string_lossy().as_ref(),
                "-",
            ])
            .output()
        {
            if out.status.success() {
                let txt = String::from_utf8_lossy(&out.stdout);
                if txt.trim().is_empty() {
                    verified = false;
                    warnings.push("Rendered PDF has no extractable text layer.".to_string());
                }
            }
        }
    }
    Ok((verified, page_count, warnings))
}

pub fn render_document(
    compressed_md: &str,
    source_md: Option<&str>,
    plan: Option<&EditPlan>,
    manifest: &StyleManifest,
    output_path: &Path,
    format: &str,
    style: &str,
    mode: &str,
) -> Result<RenderResult, DocPressError> {
    if let Some(parent) = output_path.parent() {
        if !parent.as_os_str().is_empty() {
            fs::create_dir_all(parent)?;
        }
    }

    let fmt = format.to_lowercase();
    match fmt.as_str() {
        "md" | "markdown" => {
            // Strip internal docpress page markers for clean Markdown export
            let marker_re = Regex::new(r"(?m)^\s*<!--\s*docpress:page\s+\d+\s*-->\s*\n*").unwrap();
            let clean = marker_re.replace_all(compressed_md, "").to_string();
            fs::write(output_path, clean.as_bytes())?;
            let meta = fs::metadata(output_path)?;
            Ok(RenderResult {
                status: "ok".to_string(),
                output_path: output_path.canonicalize()?.to_string_lossy().to_string(),
                format: "md".to_string(),
                style: style.to_string(),
                mode: mode.to_string(),
                engine: "docpress-core-native".to_string(),
                file_size: meta.len(),
                page_count: None,
                verified: true,
                warnings: vec![],
            })
        }
        "html" | "htm" => {
            let html = build_html_document(compressed_md, source_md, plan, manifest, style, mode);
            fs::write(output_path, html.as_bytes())?;
            let meta = fs::metadata(output_path)?;
            Ok(RenderResult {
                status: "ok".to_string(),
                output_path: output_path.canonicalize()?.to_string_lossy().to_string(),
                format: "html".to_string(),
                style: style.to_string(),
                mode: mode.to_string(),
                engine: "docpress-core-native".to_string(),
                file_size: meta.len(),
                page_count: None,
                verified: true,
                warnings: vec![],
            })
        }
        "pdf" => {
            let html = build_html_document(compressed_md, source_md, plan, manifest, style, mode);
            let tmp_dir = std::env::temp_dir().join(format!(
                "docpress-render-{}-{}",
                std::process::id(),
                crate::model::sha256_str(&output_path.to_string_lossy())[..8].to_string()
            ));
            let _ = fs::remove_dir_all(&tmp_dir);
            fs::create_dir_all(&tmp_dir)?;
            let tmp_html: PathBuf = tmp_dir.join("document.html");
            fs::write(&tmp_html, html.as_bytes())?;
            let engine = render_html_to_pdf(&tmp_html, output_path)?;
            let _ = fs::remove_dir_all(&tmp_dir);
            let (verified, page_count, warnings) = verify_pdf(output_path)?;
            let meta = fs::metadata(output_path)?;
            Ok(RenderResult {
                status: "ok".to_string(),
                output_path: output_path.canonicalize()?.to_string_lossy().to_string(),
                format: "pdf".to_string(),
                style: style.to_string(),
                mode: mode.to_string(),
                engine,
                file_size: meta.len(),
                page_count,
                verified,
                warnings,
            })
        }
        "docx" => {
            if let Some(pandoc) = which_bin("pandoc") {
                let tmp = tempfile::tempdir()?;
                let source = tmp.path().join("document.html");
                fs::write(&source, build_html_document(compressed_md, source_md, plan, manifest, style, mode))?;
                let result = Command::new(pandoc).args(["--sandbox", "--from=html", "--to=docx", "-o"])
                    .arg(output_path).arg(source).output()?;
                if !result.status.success() {
                    return Err(DocPressError::Render(String::from_utf8_lossy(&result.stderr).into_owned()));
                }
                let mut archive = zip::ZipArchive::new(fs::File::open(output_path)?)
                    .map_err(|e| DocPressError::Render(e.to_string()))?;
                let verified = archive.by_name("word/document.xml").is_ok();
                return Ok(RenderResult {
                    status: "ok".into(),
                    output_path: output_path.display().to_string(),
                    format: "docx".into(),
                    style: style.into(),
                    mode: mode.into(),
                    engine: "pandoc".into(),
                    file_size: fs::metadata(output_path)?.len(),
                    page_count: None,
                    verified,
                    warnings: vec![],
                });
            }
            let lo = which_bin("libreoffice").ok_or_else(|| {
                DocPressError::Render("Pandoc or LibreOffice is required to render DOCX.".to_string())
            })?;
            let html = build_html_document(compressed_md, source_md, plan, manifest, style, mode);
            let tmp_dir = std::env::temp_dir().join(format!("docpress-docx-{}", std::process::id()));
            let _ = fs::remove_dir_all(&tmp_dir);
            fs::create_dir_all(&tmp_dir)?;
            let tmp_html = tmp_dir.join("document.html");
            fs::write(&tmp_html, html.as_bytes())?;
            let profile_uri = format!("file://{}", tmp_dir.join("profile").to_string_lossy());
            let status = Command::new(&lo)
                .args([
                    &format!("-env:UserInstallation={}", profile_uri),
                    "--headless",
                    "--infilter=HTML (StarWriter)",
                    "--convert-to",
                    "docx:MS Word 2007 XML",
                    "--outdir",
                    tmp_dir.to_string_lossy().as_ref(),
                    tmp_html.to_string_lossy().as_ref(),
                ])
                .output()
                .map_err(|e| DocPressError::Render(format!("LibreOffice DOCX failed: {}", e)))?;
            let produced = tmp_dir.join("document.docx");
            if !status.status.success() || !produced.is_file() {
                let _ = fs::remove_dir_all(&tmp_dir);
                return Err(DocPressError::Render(
                    "LibreOffice failed to produce DOCX output.".to_string(),
                ));
            }
            fs::copy(&produced, output_path)?;
            let _ = fs::remove_dir_all(&tmp_dir);
            let meta = fs::metadata(output_path)?;
            Ok(RenderResult {
                status: "ok".to_string(),
                output_path: output_path.canonicalize()?.to_string_lossy().to_string(),
                format: "docx".to_string(),
                style: style.to_string(),
                mode: mode.to_string(),
                engine: "libreoffice-headless".to_string(),
                file_size: meta.len(),
                page_count: None,
                verified: true,
                warnings: vec![],
            })
        }
        other => Err(DocPressError::Input(format!(
            "Unsupported render format {:?}; supported: pdf, html, md, docx.",
            other
        ))),
    }
}
