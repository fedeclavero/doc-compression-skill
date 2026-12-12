use crate::model::{
    char_len, sha256_bytes, sha256_str, DocPressError, ExtractedAsset, ExtractionPageInfo,
    FontStyle, StyleManifest,
};
use quick_xml::events::Event;
use quick_xml::Reader;
use regex::Regex;
use std::collections::HashMap;
use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::OnceLock;
use zip::ZipArchive;

#[derive(Debug, Clone)]
pub struct ExtractOptions {
    pub ocr: bool,
    pub lang: String,
    pub max_pages: usize,
    pub dpi: u32,
}

impl Default for ExtractOptions {
    fn default() -> Self {
        Self {
            ocr: false,
            lang: "spa+eng".to_string(),
            max_pages: 1000,
            dpi: 250,
        }
    }
}

pub fn which_bin(name: &str) -> Option<PathBuf> {
    #[cfg(windows)]
    let name = {
        if name == "msedge" {
            for base in ["ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"] {
                if let Some(dir) = std::env::var_os(base) {
                    let edge = PathBuf::from(dir).join("Microsoft/Edge/Application/msedge.exe");
                    if edge.is_file() { return Some(edge); }
                }
            }
        }
        let folder = match name {
            "tesseract" => "ocr",
            "pandoc" => "pandoc",
            _ => "poppler/Library/bin",
        };
        let file = format!("{name}.exe");
        let bundled = std::env::current_exe().ok()?.parent()?.join("tools").join(folder).join(&file);
        if bundled.is_file() { return Some(bundled); }
        file
    };
    let path_var = std::env::var_os("PATH")?;
    for dir in std::env::split_paths(&path_var) {
        let candidate = dir.join(&name);
        if candidate.is_file() {
            return Some(candidate);
        }
    }
    None
}

pub fn probe_capabilities() -> serde_json::Value {
    let bins = [
        "pdfinfo",
        "pdftohtml",
        "pdftotext",
        "pdftoppm",
        "pdfimages",
        "tesseract",
        "google-chrome",
        "chromium",
        "libreoffice",
        "gs",
        "msedge",
        "pandoc",
    ];
    let mut engines = serde_json::Map::new();
    for b in bins {
        engines.insert(
            b.to_string(),
            match which_bin(b) {
                Some(p) => serde_json::Value::String(p.to_string_lossy().to_string()),
                None => serde_json::Value::Null,
            },
        );
    }
    let has_pdf_extract = which_bin("pdfinfo").is_some()
        && (which_bin("pdftohtml").is_some() || which_bin("pdftotext").is_some());
    let has_pdf_render = which_bin("msedge").is_some()
        || which_bin("google-chrome").is_some()
        || which_bin("chromium").is_some()
        || which_bin("libreoffice").is_some();
    let has_ocr = which_bin("pdftoppm").is_some() && which_bin("tesseract").is_some();

    serde_json::json!({
        "status": "ok",
        "engine": "docpress-core",
        "version": crate::model::ENGINE_VERSION,
        "engines": engines,
        "extract": {
            "pdf": has_pdf_extract,
            "pdf_style_and_images": which_bin("pdftohtml").is_some(),
            "docx": true,
            "epub": true,
            "html": true,
            "md": true,
            "txt": true,
            "ocr": has_ocr
        },
        "render": {
            "pdf": has_pdf_render,
            "html": true,
            "md": true,
            "docx": which_bin("libreoffice").is_some() || which_bin("pandoc").is_some()
        }
    })
}

fn quality_issues(text: &str) -> (bool, Vec<String>) {
    let visible: Vec<char> = text.chars().filter(|c| !c.is_whitespace()).collect();
    let bad = text
        .chars()
        .filter(|&c| c == '\u{fffd}' || ((c as u32) < 32 && !matches!(c, '\t' | '\n' | '\r')))
        .count();
    let mut issues = Vec::new();
    if visible.len() < 40 {
        issues.push("sparse_or_empty_text".to_string());
    }
    if bad > 0 {
        issues.push("replacement_or_control_characters".to_string());
    }
    if !visible.is_empty() {
        let alnum = visible.iter().filter(|c| c.is_alphanumeric()).count();
        if (alnum as f64) / (visible.len() as f64) < 0.45 {
            issues.push("low_alphanumeric_ratio".to_string());
        }
    }
    (!issues.is_empty(), issues)
}

/// Clean PDF subset font name like "AAAAAA+DejaVuSerif-Bold" into a usable CSS font stack.
pub fn normalize_font_family(raw: &str) -> (String, bool, bool) {
    static SUBSET_RE: OnceLock<Regex> = OnceLock::new();
    let re = SUBSET_RE.get_or_init(|| Regex::new(r"^[A-Z]{6}\+").unwrap());
    let cleaned = re.replace(raw.trim(), "").to_string();
    let lower = cleaned.to_lowercase();
    let bold = lower.contains("bold") || lower.contains("black") || lower.contains("semibold");
    let italic = lower.contains("italic") || lower.contains("oblique");

    let base = cleaned
        .split('-')
        .next()
        .unwrap_or(&cleaned)
        .replace("PSMT", "")
        .replace("MT", "")
        .trim()
        .to_string();

    let stack = if lower.contains("times") {
        format!("\"{}\", \"Liberation Serif\", \"DejaVu Serif\", Times, serif", base)
    } else if lower.contains("georgia") || lower.contains("garamond") || lower.contains("palatino") || lower.contains("cambria") || lower.contains("serif") {
        format!("\"{}\", \"DejaVu Serif\", Georgia, serif", base)
    } else if lower.contains("arial") || lower.contains("helvetica") || lower.contains("calibri") || lower.contains("lato") || lower.contains("inter") || lower.contains("roboto") || lower.contains("sans") {
        format!("\"{}\", \"Liberation Sans\", \"DejaVu Sans\", Arial, sans-serif", base)
    } else if lower.contains("mono") || lower.contains("courier") || lower.contains("consolas") {
        format!("\"{}\", \"DejaVu Sans Mono\", monospace", base)
    } else if base.is_empty() {
        "\"DejaVu Serif\", Georgia, serif".to_string()
    } else {
        format!("\"{}\", \"DejaVu Serif\", serif", base)
    };
    (stack, bold, italic)
}

fn run_cmd_stdout(bin: &str, args: &[String]) -> Result<String, DocPressError> {
    let exe = which_bin(bin).ok_or_else(|| DocPressError::Extraction(format!("Missing {bin}")))?;
    let mut cmd = Command::new(&exe);
    if bin == "tesseract" {
        let data = exe.with_file_name("tessdata");
        if data.is_dir() { cmd.env("TESSDATA_PREFIX", data); }
    }
    let output = cmd.args(args).output().map_err(|e| {
        DocPressError::Extraction(format!("Failed to execute {}: {}", bin, e))
    })?;
    if !output.status.success() {
        let stderr = String::from_utf8_lossy(&output.stderr);
        return Err(DocPressError::Extraction(format!(
            "{} exited with {}: {}",
            bin,
            output.status,
            stderr.trim()
        )));
    }
    Ok(String::from_utf8_lossy(&output.stdout).to_string())
}

#[derive(Debug, Clone)]
struct XmlFontSpec {
    family: String,
    size_px: f64,
    color: String,
}

#[derive(Debug, Clone)]
struct XmlTextRun {
    top: f64,
    left: f64,
    width: f64,
    height: f64,
    font_id: String,
    bold: bool,
    italic: bool,
    text: String,
}

#[derive(Debug, Clone)]
struct XmlImage {
    top: f64,
    left: f64,
    width: f64,
    height: f64,
    src: String,
}

#[derive(Debug, Clone)]
struct XmlPage {
    number: usize,
    width_px: f64,
    height_px: f64,
    fonts: HashMap<String, XmlFontSpec>,
    runs: Vec<XmlTextRun>,
    images: Vec<XmlImage>,
}

fn parse_pdftohtml_xml(xml_text: &str) -> Result<Vec<XmlPage>, DocPressError> {
    let mut reader = Reader::from_str(xml_text);
    reader.config_mut().trim_text(false);
    let mut buf = Vec::new();
    let mut pages: Vec<XmlPage> = Vec::new();
    let mut current_page: Option<XmlPage> = None;
    let mut current_run: Option<XmlTextRun> = None;
    let mut in_text = false;

    loop {
        match reader.read_event_into(&mut buf) {
            Ok(Event::Start(e)) => {
                let name = String::from_utf8_lossy(e.name().as_ref()).to_string();
                match name.as_str() {
                    "page" => {
                        let mut num = pages.len() + 1;
                        let mut w = 892.0;
                        let mut h = 1262.0;
                        for attr in e.attributes().flatten() {
                            let k = String::from_utf8_lossy(attr.key.as_ref());
                            let v = attr.unescape_value().unwrap_or_default();
                            match k.as_ref() {
                                "number" => num = v.parse().unwrap_or(num),
                                "width" => w = v.parse().unwrap_or(w),
                                "height" => h = v.parse().unwrap_or(h),
                                _ => {}
                            }
                        }
                        current_page = Some(XmlPage {
                            number: num,
                            width_px: w,
                            height_px: h,
                            fonts: HashMap::new(),
                            runs: Vec::new(),
                            images: Vec::new(),
                        });
                    }
                    "text" => {
                        let mut top = 0.0;
                        let mut left = 0.0;
                        let mut width = 0.0;
                        let mut height = 16.0;
                        let mut font_id = String::new();
                        for attr in e.attributes().flatten() {
                            let k = String::from_utf8_lossy(attr.key.as_ref());
                            let v = attr.unescape_value().unwrap_or_default();
                            match k.as_ref() {
                                "top" => top = v.parse().unwrap_or(0.0),
                                "left" => left = v.parse().unwrap_or(0.0),
                                "width" => width = v.parse().unwrap_or(0.0),
                                "height" => height = v.parse().unwrap_or(16.0),
                                "font" => font_id = v.to_string(),
                                _ => {}
                            }
                        }
                        in_text = true;
                        current_run = Some(XmlTextRun {
                            top,
                            left,
                            width,
                            height,
                            font_id,
                            bold: false,
                            italic: false,
                            text: String::new(),
                        });
                    }
                    "b" if in_text => {
                        if let Some(r) = current_run.as_mut() {
                            r.bold = true;
                        }
                    }
                    "i" if in_text => {
                        if let Some(r) = current_run.as_mut() {
                            r.italic = true;
                        }
                    }
                    _ => {}
                }
            }
            Ok(Event::Empty(e)) => {
                let name = String::from_utf8_lossy(e.name().as_ref()).to_string();
                match name.as_str() {
                    "fontspec" => {
                        let mut id = String::new();
                        let mut size = 16.0;
                        let mut family = String::new();
                        let mut color = "#111111".to_string();
                        for attr in e.attributes().flatten() {
                            let k = String::from_utf8_lossy(attr.key.as_ref());
                            let v = attr.unescape_value().unwrap_or_default();
                            match k.as_ref() {
                                "id" => id = v.to_string(),
                                "size" => size = v.parse().unwrap_or(16.0),
                                "family" => family = v.to_string(),
                                "color" => color = v.to_string(),
                                _ => {}
                            }
                        }
                        if let Some(pg) = current_page.as_mut() {
                            pg.fonts.insert(
                                id,
                                XmlFontSpec {
                                    family,
                                    size_px: size,
                                    color,
                                },
                            );
                        }
                    }
                    "image" => {
                        let mut top = 0.0;
                        let mut left = 0.0;
                        let mut width = 0.0;
                        let mut height = 0.0;
                        let mut src = String::new();
                        for attr in e.attributes().flatten() {
                            let k = String::from_utf8_lossy(attr.key.as_ref());
                            let v = attr.unescape_value().unwrap_or_default();
                            match k.as_ref() {
                                "top" => top = v.parse().unwrap_or(0.0),
                                "left" => left = v.parse().unwrap_or(0.0),
                                "width" => width = v.parse().unwrap_or(0.0),
                                "height" => height = v.parse().unwrap_or(0.0),
                                "src" => src = v.to_string(),
                                _ => {}
                            }
                        }
                        if !src.is_empty() {
                            if let Some(pg) = current_page.as_mut() {
                                pg.images.push(XmlImage {
                                    top,
                                    left,
                                    width,
                                    height,
                                    src,
                                });
                            }
                        }
                    }
                    _ => {}
                }
            }
            Ok(Event::Text(t)) if in_text => {
                if let Some(r) = current_run.as_mut() {
                    if let Ok(s) = t.unescape() {
                        r.text.push_str(&s);
                    }
                }
            }
            Ok(Event::End(e)) => {
                let name = String::from_utf8_lossy(e.name().as_ref()).to_string();
                match name.as_str() {
                    "text" => {
                        in_text = false;
                        if let (Some(pg), Some(r)) = (current_page.as_mut(), current_run.take()) {
                            if !r.text.trim().is_empty() {
                                pg.runs.push(r);
                            }
                        }
                    }
                    "page" => {
                        if let Some(pg) = current_page.take() {
                            pages.push(pg);
                        }
                    }
                    _ => {}
                }
            }
            Ok(Event::Eof) => break,
            Err(e) => {
                return Err(DocPressError::Extraction(format!(
                    "Failed parsing pdftohtml XML: {}",
                    e
                )));
            }
            _ => {}
        }
        buf.clear();
    }

    Ok(pages)
}

fn extract_pdf(
    source: &Path,
    output_md: &Path,
    assets_dir: &Path,
    opts: &ExtractOptions,
) -> Result<StyleManifest, DocPressError> {
    let pdfinfo_out = run_cmd_stdout("pdfinfo", &[source.to_string_lossy().to_string()])?;
    let pages_re = Regex::new(r"(?m)^Pages:\s+(\d+)").unwrap();
    let size_re = Regex::new(r"(?m)^Page size:\s+([\d.]+)\s+x\s+([\d.]+)\s+pts").unwrap();
    let title_re = Regex::new(r"(?m)^Title:\s+(.+)$").unwrap();
    let author_re = Regex::new(r"(?m)^Author:\s+(.+)$").unwrap();

    let page_count: usize = pages_re
        .captures(&pdfinfo_out)
        .and_then(|c| c[1].parse().ok())
        .ok_or_else(|| DocPressError::Extraction("pdfinfo did not report page count".to_string()))?;
    if page_count == 0 || page_count > opts.max_pages {
        return Err(DocPressError::Extraction(format!(
            "PDF page count {} out of allowed bounds 1..={}",
            page_count, opts.max_pages
        )));
    }

    let (page_w_pt, page_h_pt) = size_re
        .captures(&pdfinfo_out)
        .map(|c| {
            (
                c[1].parse::<f64>().unwrap_or(595.28),
                c[2].parse::<f64>().unwrap_or(841.89),
            )
        })
        .unwrap_or((595.28, 841.89));

    let title = title_re
        .captures(&pdfinfo_out)
        .map(|c| c[1].trim().to_string())
        .filter(|s| !s.is_empty());
    let author = author_re
        .captures(&pdfinfo_out)
        .map(|c| c[1].trim().to_string())
        .filter(|s| !s.is_empty());

    // Create temp dir for pdftohtml -xml (so it writes XML + extracted images cleanly)
    let tmp_dir = std::env::temp_dir().join(format!(
        "docpress-xml-{}-{}",
        std::process::id(),
        sha256_str(&source.to_string_lossy())[..8].to_string()
    ));
    let _ = fs::remove_dir_all(&tmp_dir);
    fs::create_dir_all(&tmp_dir)?;
    let xml_prefix = tmp_dir.join("doc");

    let mut xml_pages: Vec<XmlPage> = Vec::new();
    let mut warnings: Vec<String> = Vec::new();

    if let Some(converter) = which_bin("pdftohtml") {
        let status = Command::new(converter)
            .args([
                "-xml",
                "-nodrm",
                source.to_string_lossy().as_ref(),
                xml_prefix.to_string_lossy().as_ref(),
            ])
            .output();
        let xml_file = tmp_dir.join("doc.xml");
        if let Ok(out) = status {
            if out.status.success() && xml_file.is_file() {
                if let Ok(xml_str) = fs::read_to_string(&xml_file) {
                    match parse_pdftohtml_xml(&xml_str) {
                        Ok(parsed) => xml_pages = parsed,
                        Err(e) => warnings.push(format!("XML parse fallback: {}", e)),
                    }
                }
            }
        }
    }

    // Build global font table & scale factor from XML pages
    let mut all_fonts: HashMap<String, XmlFontSpec> = HashMap::new();
    let mut scale = 1.5_f64;
    if let Some(first_pg) = xml_pages.first() {
        if first_pg.width_px > 10.0 && page_w_pt > 10.0 {
            scale = first_pg.width_px / page_w_pt;
        }
    }
    let mut font_char_weight: HashMap<String, usize> = HashMap::new();
    let mut lefts: Vec<f64> = Vec::new();
    let mut rights: Vec<f64> = Vec::new();
    let mut tops: Vec<f64> = Vec::new();
    let mut bottoms: Vec<f64> = Vec::new();
    let mut line_gaps: Vec<f64> = Vec::new();

    for pg in &xml_pages {
        for (fid, spec) in &pg.fonts {
            all_fonts.insert(fid.clone(), spec.clone());
        }
        for (idx, run) in pg.runs.iter().enumerate() {
            *font_char_weight.entry(run.font_id.clone()).or_insert(0) += run.text.chars().count();
            lefts.push(run.left / scale);
            rights.push((pg.width_px - (run.left + run.width)).max(0.0) / scale);
            tops.push(run.top / scale);
            bottoms.push((pg.height_px - (run.top + run.height)).max(0.0) / scale);
            if idx > 0 {
                let prev = &pg.runs[idx - 1];
                let dy = (run.top - prev.top) / scale;
                if dy > 6.0 && dy < 32.0 {
                    line_gaps.push(dy);
                }
            }
        }
    }

    // Infer dominant body font
    let body_font_id = font_char_weight
        .iter()
        .max_by_key(|(_, &w)| w)
        .map(|(k, _)| k.clone());

    let mut manifest = StyleManifest::default();
    manifest.source_format = "pdf".to_string();
    manifest.source_path = source.canonicalize()?.to_string_lossy().to_string();
    manifest.source_sha256 = sha256_bytes(&fs::read(source)?);
    manifest.title = title;
    manifest.author = author;
    manifest.page_width_pt = (page_w_pt * 100.0).round() / 100.0;
    manifest.page_height_pt = (page_h_pt * 100.0).round() / 100.0;

    if let Some(ref bfid) = body_font_id {
        if let Some(spec) = all_fonts.get(bfid) {
            let (family, bold, italic) = normalize_font_family(&spec.family);
            let size_pt = ((spec.size_px / scale) * 10.0).round() / 10.0;
            let median_gap = if !line_gaps.is_empty() {
                line_gaps.sort_by(|a, b| a.partial_cmp(b).unwrap());
                line_gaps[line_gaps.len() / 2]
            } else {
                size_pt * 1.38
            };
            let lh = ((median_gap / size_pt.max(6.0)).clamp(1.15, 2.0) * 100.0).round() / 100.0;
            manifest.body_style = FontStyle {
                family,
                size_pt: size_pt.clamp(8.0, 18.0),
                color: spec.color.clone(),
                bold,
                italic,
                line_height: Some(lh),
            };
        }
    }

    // Infer heading font clusters larger than body font
    let body_sz = manifest.body_style.size_pt;
    let mut larger_fonts: Vec<(f64, &XmlFontSpec)> = all_fonts
        .values()
        .filter(|s| (s.size_px / scale) > body_sz + 1.2)
        .map(|s| (((s.size_px / scale) * 10.0).round() / 10.0, s))
        .collect();
    larger_fonts.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap());
    larger_fonts.dedup_by(|a, b| (a.0 - b.0).abs() < 0.8);

    for (idx, (sz, spec)) in larger_fonts.iter().take(3).enumerate() {
        let (family, bold, italic) = normalize_font_family(&spec.family);
        manifest.heading_styles.insert(
            format!("h{}", idx + 1),
            FontStyle {
                family,
                size_pt: (*sz).clamp(body_sz + 1.0, 36.0),
                color: spec.color.clone(),
                bold: bold || true,
                italic,
                line_height: Some(1.25),
            },
        );
    }

    // Estimate page margins using 5th percentile
    let percentile_5 = |v: &mut Vec<f64>, fallback: f64| -> f64 {
        if v.is_empty() {
            return fallback;
        }
        v.sort_by(|a, b| a.partial_cmp(b).unwrap());
        let idx = ((v.len() as f64) * 0.05) as usize;
        (v[idx.min(v.len() - 1)].clamp(24.0, 110.0) * 10.0).round() / 10.0
    };
    manifest.margin_left_pt = percentile_5(&mut lefts, 56.0);
    manifest.margin_right_pt = percentile_5(&mut rights, 56.0);
    manifest.margin_top_pt = percentile_5(&mut tops, 60.0);
    manifest.margin_bottom_pt = percentile_5(&mut bottoms, 60.0);

    // Detect repeating headers/footers across >=3 pages
    let mut edge_freq: HashMap<String, usize> = HashMap::new();
    for pg in &xml_pages {
        let top_band = pg.height_px * 0.09;
        let bot_band = pg.height_px * 0.91;
        for run in &pg.runs {
            let t = run.text.trim();
            if t.is_empty() || t.len() > 100 {
                continue;
            }
            if run.top < top_band || run.top > bot_band {
                *edge_freq.entry(t.to_string()).or_insert(0) += 1;
            }
        }
    }
    let repeating_edges: std::collections::HashSet<String> = edge_freq
        .into_iter()
        .filter(|(_, count)| *count >= 3)
        .map(|(text, _)| text)
        .collect();
    let bare_page_num_re = Regex::new(r"^(?:pág\.?\s*|page\s*)?\d{1,4}(?:\s*/\s*\d{1,4})?$").unwrap();

    fs::create_dir_all(assets_dir)?;
    manifest.assets_dir = Some(assets_dir.canonicalize()?.to_string_lossy().to_string());

    let mut canonical_parts: Vec<String> = Vec::new();
    let mut offset_char = 0usize;
    let mut extracted_assets: Vec<ExtractedAsset> = Vec::new();
    let mut page_infos: Vec<ExtractionPageInfo> = Vec::new();

    for page_num in 1..=page_count {
        let xml_pg = xml_pages.iter().find(|p| p.number == page_num);
        let mut page_lines_md: Vec<String> = Vec::new();
        let mut stripped: Vec<String> = Vec::new();
        let mut method = "pdftohtml_xml".to_string();

        if let Some(pg) = xml_pg {
            // Merge text runs and images ordered by vertical `top`, then `left`
            #[derive(Debug)]
            enum PageItem<'a> {
                Run(&'a XmlTextRun),
                Img(&'a XmlImage),
            }
            let mut items: Vec<(f64, f64, PageItem)> = Vec::new();
            let top_band = pg.height_px * 0.09;
            let bot_band = pg.height_px * 0.91;
            for r in &pg.runs {
                let t = r.text.trim();
                if (r.top < top_band || r.top > bot_band)
                    && (repeating_edges.contains(t) || bare_page_num_re.is_match(&t.to_lowercase()))
                {
                    stripped.push(t.to_string());
                    continue;
                }
                items.push((r.top, r.left, PageItem::Run(r)));
            }
            for im in &pg.images {
                // Skip tiny decorative 1px rules/icons
                if im.width >= 36.0 && im.height >= 36.0 {
                    items.push((im.top, im.left, PageItem::Img(im)));
                }
            }
            items.sort_by(|a, b| {
                if (a.0 - b.0).abs() < 4.5 {
                    a.1.partial_cmp(&b.1).unwrap()
                } else {
                    a.0.partial_cmp(&b.0).unwrap()
                }
            });

            // Group lines into headings, paragraphs, and anchored images
            let mut cur_para = String::new();
            let mut prev_top: Option<f64> = None;
            let mut prev_height: f64 = 18.0;
            let mut prev_is_heading = false;
            let mut img_counter = 0usize;

            let flush_para = |para: &mut String, out: &mut Vec<String>| {
                let trimmed = para.trim();
                if !trimmed.is_empty() {
                    out.push(trimmed.to_string());
                }
                para.clear();
            };

            for (_, _, item) in items {
                match item {
                    PageItem::Img(im) => {
                        flush_para(&mut cur_para, &mut page_lines_md);
                        prev_top = None;
                        prev_is_heading = false;
                        let src_path = Path::new(&im.src);
                        let resolved_src = if src_path.is_absolute() {
                            src_path.to_path_buf()
                        } else {
                            tmp_dir.join(src_path)
                        };
                        if resolved_src.is_file() {
                            img_counter += 1;
                            let ext = resolved_src
                                .extension()
                                .and_then(|e| e.to_str())
                                .unwrap_or("png");
                            let fname = format!("page-{:03}-img-{:02}.{}", page_num, img_counter, ext);
                            let dest = assets_dir.join(&fname);
                            let _ = fs::copy(&resolved_src, &dest);
                            let rel_path = format!("assets/{}", fname);
                            let asset_id = format!("img-p{}-{}", page_num, img_counter);
                            extracted_assets.push(ExtractedAsset {
                                id: asset_id,
                                page: page_num,
                                rel_path: rel_path.clone(),
                                width_pt: ((im.width / scale) * 10.0).round() / 10.0,
                                height_pt: ((im.height / scale) * 10.0).round() / 10.0,
                                caption: None,
                            });
                            page_lines_md.push(format!("![Figura p.{}]({})", page_num, rel_path));
                        }
                    }
                    PageItem::Run(run) => {
                        let spec_sz_pt = all_fonts
                            .get(&run.font_id)
                            .map(|s| s.size_px / scale)
                            .unwrap_or(body_sz);
                        let is_h1 = spec_sz_pt >= body_sz + 4.0;
                        let is_h2 = !is_h1 && spec_sz_pt >= body_sz + 1.8;
                        let is_h3 = !is_h1
                            && !is_h2
                            && run.bold
                            && run.text.trim().len() <= 90
                            && !run.text.trim().ends_with('.');
                        let is_heading = is_h1 || is_h2 || is_h3;

                        let txt = run.text.trim();
                        if txt.is_empty() {
                            continue;
                        }

                        if is_heading {
                            if !prev_is_heading || prev_top.map(|pt| (run.top - pt).abs() > prev_height * 1.8).unwrap_or(true) {
                                flush_para(&mut cur_para, &mut page_lines_md);
                                let hashes = if is_h1 { "#" } else if is_h2 { "##" } else { "###" };
                                cur_para.push_str(hashes);
                                cur_para.push(' ');
                                cur_para.push_str(txt);
                            } else {
                                cur_para.push(' ');
                                cur_para.push_str(txt);
                            }
                            prev_is_heading = true;
                            prev_top = Some(run.top);
                            prev_height = run.height.max(12.0);
                        } else {
                            if prev_is_heading {
                                flush_para(&mut cur_para, &mut page_lines_md);
                                prev_is_heading = false;
                            }
                            let same_line = prev_top.map(|pt| (run.top - pt).abs() < 4.5).unwrap_or(false);
                            let big_gap = prev_top
                                .map(|pt| (run.top - pt) > prev_height * 1.58)
                                .unwrap_or(false);
                            let looks_list = txt.starts_with("• ")
                                || txt.starts_with("- ")
                                || txt.starts_with("– ");

                            if big_gap || looks_list {
                                flush_para(&mut cur_para, &mut page_lines_md);
                            }
                            if !cur_para.is_empty() {
                                if !same_line && cur_para.ends_with('-') && !cur_para.ends_with(" -") {
                                    // De-hyphenate wrapped word cleanly
                                    cur_para.pop();
                                } else {
                                    cur_para.push(' ');
                                }
                            }
                            let cleaned_item = if let Some(rest) = txt.strip_prefix("• ") {
                                format!("- {}", rest)
                            } else {
                                txt.to_string()
                            };
                            cur_para.push_str(&cleaned_item);
                            prev_top = Some(run.top);
                            prev_height = run.height.max(12.0);
                        }
                    }
                }
            }
            flush_para(&mut cur_para, &mut page_lines_md);
        }

        let mut page_text = page_lines_md.join("\n\n");
        let (mut suspicious, mut issues) = quality_issues(&page_text);

        // Fallback to pdftotext if XML was empty/sparse
        if page_text.trim().len() < 30 && which_bin("pdftotext").is_some() {
            if let Ok(native) = run_cmd_stdout(
                "pdftotext",
                &[
                    "-f".to_string(),
                    page_num.to_string(),
                    "-l".to_string(),
                    page_num.to_string(),
                    "-layout".to_string(),
                    "-enc".to_string(),
                    "UTF-8".to_string(),
                    "-nopgbrk".to_string(),
                    source.to_string_lossy().to_string(),
                    "-".to_string(),
                ],
            ) {
                if native.trim().len() > page_text.trim().len() {
                    page_text = native.trim().to_string();
                    method = "pdftotext".to_string();
                    let q = quality_issues(&page_text);
                    suspicious = q.0;
                    issues = q.1;
                }
            }
        }

        // Optional OCR fallback for scanned pages
        if suspicious && opts.ocr && which_bin("pdftoppm").is_some() && which_bin("tesseract").is_some() {
            let img_prefix = tmp_dir.join(format!("ocr-p{}", page_num));
            let ppm_ok = Command::new(which_bin("pdftoppm").ok_or_else(|| DocPressError::Extraction("Missing pdftoppm".into()))?)
                .args([
                    "-f",
                    &page_num.to_string(),
                    "-l",
                    &page_num.to_string(),
                    "-singlefile",
                    "-r",
                    &opts.dpi.to_string(),
                    "-png",
                    source.to_string_lossy().as_ref(),
                    img_prefix.to_string_lossy().as_ref(),
                ])
                .status()
                .map(|s| s.success())
                .unwrap_or(false);
            if ppm_ok {
                let png_path = format!("{}.png", img_prefix.to_string_lossy());
                if let Ok(ocr_text) = run_cmd_stdout(
                    "tesseract",
                    &[
                        png_path,
                        "stdout".to_string(),
                        "-l".to_string(),
                        opts.lang.clone(),
                        "--psm".to_string(),
                        "3".to_string(),
                    ],
                ) {
                    if !ocr_text.trim().is_empty() {
                        page_text = ocr_text.trim().to_string();
                        method = "ocr".to_string();
                        issues.push("ocr_requires_source_review".to_string());
                        suspicious = true;
                    }
                }
            }
        }

        let marker = format!("<!-- docpress:page {} -->\n\n{}", page_num, page_text);
        let start_c = offset_char;
        let end_c = start_c + char_len(&marker);
        offset_char = end_c + 2; // "\n\n" joiner
        canonical_parts.push(marker);

        page_infos.push(ExtractionPageInfo {
            page: page_num,
            method,
            status: if suspicious {
                "review_required".to_string()
            } else {
                "ok".to_string()
            },
            characters: char_len(&page_text),
            suspicious,
            issues,
            start_char: start_c,
            end_char: end_c,
            headers_stripped: stripped,
        });
    }

    let _ = fs::remove_dir_all(&tmp_dir);

    let canonical = canonical_parts.join("\n\n") + "\n";
    fs::write(output_md, canonical.as_bytes())?;

    manifest.canonical_path = output_md.canonicalize()?.to_string_lossy().to_string();
    manifest.canonical_sha256 = sha256_str(&canonical);
    manifest.assets = extracted_assets;
    manifest.status = if page_infos.iter().any(|p| p.status == "review_required") {
        "review_required".to_string()
    } else {
        "ok".to_string()
    };
    manifest.pages = page_infos;
    manifest.warnings = warnings;
    Ok(manifest)
}

fn extract_docx(
    source: &Path,
    output_md: &Path,
    assets_dir: &Path,
) -> Result<StyleManifest, DocPressError> {
    let raw_bytes = fs::read(source)?;
    let file = fs::File::open(source)?;
    let mut archive = ZipArchive::new(file)
        .map_err(|e| DocPressError::Extraction(format!("Invalid DOCX archive: {}", e)))?;

    let mut manifest = StyleManifest::default();
    manifest.source_format = "docx".to_string();
    manifest.source_path = source.canonicalize()?.to_string_lossy().to_string();
    manifest.source_sha256 = sha256_bytes(&raw_bytes);

    // Extract font/size defaults from word/styles.xml if present
    if let Ok(mut styles_file) = archive.by_name("word/styles.xml") {
        let mut xml = String::new();
        let _ = styles_file.read_to_string(&mut xml);
        let font_re = Regex::new(r#"w:ascii="([^"]+)""#).unwrap();
        let sz_re = Regex::new(r#"<w:sz\s+w:val="(\d+)""#).unwrap();
        if let Some(cap) = font_re.captures(&xml) {
            let (stack, _, _) = normalize_font_family(&cap[1]);
            manifest.body_style.family = stack;
        }
        if let Some(cap) = sz_re.captures(&xml) {
            if let Ok(half_pt) = cap[1].parse::<f64>() {
                manifest.body_style.size_pt = (half_pt / 2.0).clamp(9.0, 16.0);
            }
        }
    }

    // Extract media images
    fs::create_dir_all(assets_dir)?;
    let mut assets = Vec::new();
    for i in 0..archive.len() {
        if let Ok(mut entry) = archive.by_index(i) {
            let name = entry.name().to_string();
            if name.starts_with("word/media/") && !name.ends_with('/') {
                if let Some(fname) = Path::new(&name).file_name() {
                    let dest = assets_dir.join(fname);
                    let mut buf = Vec::new();
                    if entry.read_to_end(&mut buf).is_ok() {
                        let _ = fs::write(&dest, &buf);
                        assets.push(ExtractedAsset {
                            id: format!("docx-img-{}", assets.len() + 1),
                            page: 1,
                            rel_path: format!("assets/{}", fname.to_string_lossy()),
                            width_pt: 320.0,
                            height_pt: 200.0,
                            caption: None,
                        });
                    }
                }
            }
        }
    }
    manifest.assets_dir = Some(assets_dir.canonicalize()?.to_string_lossy().to_string());
    manifest.assets = assets;

    // Parse word/document.xml
    let mut doc_xml = String::new();
    archive
        .by_name("word/document.xml")
        .map_err(|e| DocPressError::Extraction(format!("Missing word/document.xml: {}", e)))?
        .read_to_string(&mut doc_xml)?;

    let mut reader = Reader::from_str(&doc_xml);
    let mut buf = Vec::new();
    let mut blocks: Vec<String> = Vec::new();
    let mut cur_para = String::new();
    let mut cur_heading_level: u8 = 0;
    let mut in_table = false;
    let mut cur_table_rows: Vec<Vec<String>> = Vec::new();
    let mut cur_row: Vec<String> = Vec::new();
    let mut cur_cell = String::new();
    let mut in_text = false;

    loop {
        match reader.read_event_into(&mut buf) {
            Ok(Event::Start(e)) => {
                let local = String::from_utf8_lossy(e.local_name().as_ref()).to_string();
                match local.as_str() {
                    "tbl" => {
                        in_table = true;
                        cur_table_rows.clear();
                    }
                    "tr" if in_table => cur_row.clear(),
                    "tc" if in_table => cur_cell.clear(),
                    "p" if !in_table => {
                        cur_para.clear();
                        cur_heading_level = 0;
                    }
                    "t" => in_text = true,
                    _ => {}
                }
            }
            Ok(Event::Empty(e)) => {
                let local = String::from_utf8_lossy(e.local_name().as_ref()).to_string();
                if local == "pStyle" && !in_table {
                    for attr in e.attributes().flatten() {
                        if attr.key.local_name().as_ref() == b"val" {
                            let val = attr.unescape_value().unwrap_or_default().to_lowercase();
                            if val.contains("heading1") || val.contains("titulo1") || val == "title" {
                                cur_heading_level = 1;
                            } else if val.contains("heading2") || val.contains("titulo2") {
                                cur_heading_level = 2;
                            } else if val.contains("heading3") || val.contains("titulo3") {
                                cur_heading_level = 3;
                            }
                        }
                    }
                } else if local == "pgSz" {
                    for attr in e.attributes().flatten() {
                        let k = attr.key.local_name();
                        let v = attr.unescape_value().unwrap_or_default();
                        if let Ok(twips) = v.parse::<f64>() {
                            if k.as_ref() == b"w" {
                                manifest.page_width_pt = ((twips / 20.0) * 10.0).round() / 10.0;
                            } else if k.as_ref() == b"h" {
                                manifest.page_height_pt = ((twips / 20.0) * 10.0).round() / 10.0;
                            }
                        }
                    }
                } else if local == "pgMar" {
                    for attr in e.attributes().flatten() {
                        let k = attr.key.local_name();
                        let v = attr.unescape_value().unwrap_or_default();
                        if let Ok(twips) = v.parse::<f64>() {
                            let pt = ((twips / 20.0) * 10.0).round() / 10.0;
                            match k.as_ref() {
                                b"top" => manifest.margin_top_pt = pt,
                                b"right" => manifest.margin_right_pt = pt,
                                b"bottom" => manifest.margin_bottom_pt = pt,
                                b"left" => manifest.margin_left_pt = pt,
                                _ => {}
                            }
                        }
                    }
                }
            }
            Ok(Event::Text(t)) if in_text => {
                if let Ok(s) = t.unescape() {
                    if in_table {
                        cur_cell.push_str(&s);
                    } else {
                        cur_para.push_str(&s);
                    }
                }
            }
            Ok(Event::End(e)) => {
                let local = String::from_utf8_lossy(e.local_name().as_ref()).to_string();
                match local.as_str() {
                    "t" => in_text = false,
                    "tc" if in_table => {
                        cur_row.push(cur_cell.trim().replace('|', "\\|"));
                        cur_cell.clear();
                    }
                    "tr" if in_table => {
                        if !cur_row.is_empty() {
                            cur_table_rows.push(cur_row.clone());
                        }
                        cur_row.clear();
                    }
                    "tbl" if in_table => {
                        in_table = false;
                        if !cur_table_rows.is_empty() {
                            let cols = cur_table_rows[0].len();
                            let mut md_tbl = Vec::new();
                            md_tbl.push(format!("| {} |", cur_table_rows[0].join(" | ")));
                            md_tbl.push(format!("| {} |", vec!["---"; cols].join(" | ")));
                            for row in cur_table_rows.iter().skip(1) {
                                let mut padded = row.clone();
                                padded.resize(cols, String::new());
                                md_tbl.push(format!("| {} |", padded.join(" | ")));
                            }
                            blocks.push(md_tbl.join("\n"));
                        }
                    }
                    "p" if !in_table => {
                        let trimmed = cur_para.trim();
                        if !trimmed.is_empty() {
                            if cur_heading_level > 0 {
                                blocks.push(format!(
                                    "{} {}",
                                    "#".repeat(cur_heading_level as usize),
                                    trimmed
                                ));
                            } else {
                                blocks.push(trimmed.to_string());
                            }
                        }
                        cur_para.clear();
                    }
                    _ => {}
                }
            }
            Ok(Event::Eof) => break,
            Err(e) => {
                return Err(DocPressError::Extraction(format!(
                    "DOCX XML parse error: {}",
                    e
                )));
            }
            _ => {}
        }
        buf.clear();
    }

    let canonical = format!("<!-- docpress:page 1 -->\n\n{}\n", blocks.join("\n\n"));
    fs::write(output_md, canonical.as_bytes())?;
    let (suspicious, issues) = quality_issues(&canonical);
    manifest.canonical_path = output_md.canonicalize()?.to_string_lossy().to_string();
    manifest.canonical_sha256 = sha256_str(&canonical);
    manifest.pages = vec![ExtractionPageInfo {
        page: 1,
        method: "docx_xml".to_string(),
        status: if suspicious { "review_required" } else { "ok" }.to_string(),
        characters: char_len(&canonical),
        suspicious,
        issues,
        start_char: 0,
        end_char: char_len(&canonical),
        headers_stripped: vec![],
    }];
    Ok(manifest)
}

fn strip_html_to_markdown(html: &str) -> String {
    let script_re = Regex::new(r"(?is)<(?:script|style)[^>]*>.*?</(?:script|style)>").unwrap();
    let cleaned = script_re.replace_all(html, "");
    let mut out = cleaned.to_string();
    for (pat, rep) in [
        (r"(?is)<h1[^>]*>(.*?)</h1>", "\n\n# $1\n\n"),
        (r"(?is)<h2[^>]*>(.*?)</h2>", "\n\n## $1\n\n"),
        (r"(?is)<h3[^>]*>(.*?)</h3>", "\n\n### $1\n\n"),
        (r"(?is)<li[^>]*>(.*?)</li>", "\n- $1"),
        (r"(?is)<p[^>]*>(.*?)</p>", "\n\n$1\n\n"),
        (r"(?is)<br\s*/?>", "\n"),
        (r"(?is)<[^>]+>", ""),
    ] {
        let re = Regex::new(pat).unwrap();
        out = re.replace_all(&out, rep).to_string();
    }
    out = out
        .replace("&nbsp;", " ")
        .replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", "\"")
        .replace("&#39;", "'");
    let multi_nl = Regex::new(r"\n{3,}").unwrap();
    multi_nl.replace_all(out.trim(), "\n\n").to_string()
}

fn extract_epub(
    source: &Path,
    output_md: &Path,
    assets_dir: &Path,
) -> Result<StyleManifest, DocPressError> {
    let raw_bytes = fs::read(source)?;
    let file = fs::File::open(source)?;
    let mut archive = ZipArchive::new(file)
        .map_err(|e| DocPressError::Extraction(format!("Invalid EPUB archive: {}", e)))?;

    let mut manifest = StyleManifest::default();
    manifest.source_format = "epub".to_string();
    manifest.source_path = source.canonicalize()?.to_string_lossy().to_string();
    manifest.source_sha256 = sha256_bytes(&raw_bytes);
    fs::create_dir_all(assets_dir)?;
    manifest.assets_dir = Some(assets_dir.canonicalize()?.to_string_lossy().to_string());

    let mut html_entries: Vec<String> = Vec::new();
    for i in 0..archive.len() {
        if let Ok(entry) = archive.by_index(i) {
            let name = entry.name().to_string();
            let low = name.to_lowercase();
            if (low.ends_with(".xhtml") || low.ends_with(".html") || low.ends_with(".htm"))
                && !low.contains("nav.")
                && !low.contains("toc.")
            {
                html_entries.push(name);
            }
        }
    }
    html_entries.sort();

    let mut parts = Vec::new();
    let mut pages = Vec::new();
    let mut offset = 0usize;
    for (idx, name) in html_entries.iter().enumerate() {
        let mut content = String::new();
        if let Ok(mut f) = archive.by_name(name) {
            let _ = f.read_to_string(&mut content);
        }
        let md = strip_html_to_markdown(&content);
        if md.trim().is_empty() {
            continue;
        }
        let pnum = idx + 1;
        let section = format!("<!-- docpress:page {} -->\n\n{}", pnum, md);
        let end = offset + char_len(&section);
        let (suspicious, issues) = quality_issues(&md);
        pages.push(ExtractionPageInfo {
            page: pnum,
            method: "epub_xhtml".to_string(),
            status: if suspicious { "review_required" } else { "ok" }.to_string(),
            characters: char_len(&md),
            suspicious,
            issues,
            start_char: offset,
            end_char: end,
            headers_stripped: vec![],
        });
        offset = end + 2;
        parts.push(section);
    }

    let canonical = parts.join("\n\n") + "\n";
    fs::write(output_md, canonical.as_bytes())?;
    manifest.canonical_path = output_md.canonicalize()?.to_string_lossy().to_string();
    manifest.canonical_sha256 = sha256_str(&canonical);
    manifest.pages = pages;
    Ok(manifest)
}

pub fn extract_document(
    source: &Path,
    output_md: &Path,
    manifest_out: &Path,
    assets_dir: &Path,
    opts: &ExtractOptions,
) -> Result<StyleManifest, DocPressError> {
    if !source.is_file() {
        return Err(DocPressError::Input(format!(
            "Source file not found: {}",
            source.display()
        )));
    }
    if let Some(parent) = output_md.parent() {
        fs::create_dir_all(parent)?;
    }

    let ext = source
        .extension()
        .and_then(|e| e.to_str())
        .unwrap_or("")
        .to_lowercase();

    let manifest = match ext.as_str() {
        "pdf" => extract_pdf(source, output_md, assets_dir, opts)?,
        "docx" => extract_docx(source, output_md, assets_dir)?,
        "epub" => extract_epub(source, output_md, assets_dir)?,
        "html" | "htm" => {
            let raw = fs::read_to_string(source)?;
            let md = strip_html_to_markdown(&raw);
            let canonical = format!("<!-- docpress:page 1 -->\n\n{}\n", md);
            fs::write(output_md, canonical.as_bytes())?;
            let mut m = StyleManifest::default();
            m.source_format = "html".to_string();
            m.source_path = source.canonicalize()?.to_string_lossy().to_string();
            m.source_sha256 = sha256_str(&raw);
            m.canonical_path = output_md.canonicalize()?.to_string_lossy().to_string();
            m.canonical_sha256 = sha256_str(&canonical);
            let (suspicious, issues) = quality_issues(&md);
            m.pages = vec![ExtractionPageInfo {
                page: 1,
                method: "html".to_string(),
                status: if suspicious { "review_required" } else { "ok" }.to_string(),
                characters: char_len(&md),
                suspicious,
                issues,
                start_char: 0,
                end_char: char_len(&canonical),
                headers_stripped: vec![],
            }];
            m
        }
        "md" | "markdown" | "txt" | "" => {
            let raw = fs::read_to_string(source)?;
            let stripped = raw.strip_prefix('\u{feff}').unwrap_or(&raw).to_string();
            if stripped.contains('\0') {
                return Err(DocPressError::Input(
                    "NUL byte detected in text source; check file format.".to_string(),
                ));
            }
            fs::write(output_md, stripped.as_bytes())?;
            let mut m = StyleManifest::default();
            m.source_format = if ext == "txt" { "txt" } else { "md" }.to_string();
            m.source_path = source.canonicalize()?.to_string_lossy().to_string();
            m.source_sha256 = sha256_str(&stripped);
            m.canonical_path = output_md.canonicalize()?.to_string_lossy().to_string();
            m.canonical_sha256 = sha256_str(&stripped);
            let (suspicious, issues) = quality_issues(&stripped);
            m.pages = vec![ExtractionPageInfo {
                page: 1,
                method: "native_text".to_string(),
                status: if suspicious { "review_required" } else { "ok" }.to_string(),
                characters: char_len(&stripped),
                suspicious,
                issues,
                start_char: 0,
                end_char: char_len(&stripped),
                headers_stripped: vec![],
            }];
            m
        }
        other => {
            return Err(DocPressError::Input(format!(
                "Unsupported source extension '.{}'; supported: pdf, docx, epub, html, md, txt.",
                other
            )));
        }
    };

    let json = serde_json::to_string_pretty(&manifest)?;
    fs::write(manifest_out, format!("{}\n", json))?;
    Ok(manifest)
}
