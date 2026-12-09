use regex::Regex;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::sync::OnceLock;
use thiserror::Error;

pub const ENGINE_VERSION: &str = "1.0.0";
pub const SCHEMA_VERSION: u32 = 2;

#[derive(Debug, Error)]
pub enum DocPressError {
    #[error("input error: {0}")]
    Input(String),
    #[error("validation error: {0}")]
    Validation(String),
    #[error("extraction error: {0}")]
    Extraction(String),
    #[error("render error: {0}")]
    Render(String),
    #[error("io error: {0}")]
    Io(#[from] std::io::Error),
    #[error("json error: {0}")]
    Json(#[from] serde_json::Error),
}

impl DocPressError {
    pub fn exit_code(&self) -> i32 {
        match self {
            DocPressError::Validation(_) => 1,
            _ => 2,
        }
    }

    pub fn status_tag(&self) -> &'static str {
        match self {
            DocPressError::Validation(_) => "blocked_integrity",
            DocPressError::Extraction(_) => "extraction_error",
            DocPressError::Render(_) => "render_error",
            _ => "input_error",
        }
    }
}

pub fn sha256_bytes(data: &[u8]) -> String {
    let mut hasher = Sha256::new();
    hasher.update(data);
    let digest = hasher.finalize();
    let mut out = String::with_capacity(64);
    for b in digest {
        use std::fmt::Write;
        let _ = write!(&mut out, "{:02x}", b);
    }
    out
}

pub fn sha256_str(text: &str) -> String {
    sha256_bytes(text.as_bytes())
}

/// Canonical deterministic JSON serialization with sorted keys (recursive) for hashing.
pub fn canonical_json_value(v: &serde_json::Value) -> serde_json::Value {
    match v {
        serde_json::Value::Object(map) => {
            let mut sorted = BTreeMap::new();
            for (k, val) in map {
                sorted.insert(k.clone(), canonical_json_value(val));
            }
            let mut out = serde_json::Map::new();
            for (k, val) in sorted {
                out.insert(k, val);
            }
            serde_json::Value::Object(out)
        }
        serde_json::Value::Array(arr) => {
            serde_json::Value::Array(arr.iter().map(canonical_json_value).collect())
        }
        other => other.clone(),
    }
}

pub fn object_hash<T: Serialize>(value: &T) -> Result<String, DocPressError> {
    let v = serde_json::to_value(value)?;
    let canon = canonical_json_value(&v);
    let compact = serde_json::to_string(&canon)?;
    Ok(sha256_str(&compact))
}

pub fn word_regex() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"[\p{L}\p{N}]+(?:[-'’][\p{L}\p{N}]+)*").unwrap())
}

pub fn count_words(text: &str) -> usize {
    word_regex().find_iter(text).count()
}

pub fn char_len(text: &str) -> usize {
    text.chars().count()
}

/// Convert a Unicode scalar-value (`char`) offset into a UTF-8 byte offset.
pub fn char_to_byte(text: &str, char_idx: usize) -> Option<usize> {
    if char_idx == 0 {
        return Some(0);
    }
    let mut count = 0usize;
    for (byte_idx, _) in text.char_indices() {
        if count == char_idx {
            return Some(byte_idx);
        }
        count += 1;
    }
    if count == char_idx {
        Some(text.len())
    } else {
        None
    }
}

/// Convert a UTF-8 byte offset into a Unicode scalar-value (`char`) offset.
pub fn byte_to_char(text: &str, byte_idx: usize) -> usize {
    text[..byte_idx.min(text.len())].chars().count()
}

pub fn char_slice(text: &str, start_char: usize, end_char: usize) -> Option<&str> {
    if start_char > end_char {
        return None;
    }
    let b_start = char_to_byte(text, start_char)?;
    let b_end = char_to_byte(text, end_char)?;
    Some(&text[b_start..b_end])
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct Span {
    pub start: usize,
    pub end: usize,
    pub kind: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub text: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Block {
    pub id: String,
    pub start: usize,
    pub end: usize,
    pub page_start: usize,
    pub page_end: usize,
    pub kind: String,
    pub text: String,
    pub level: u8,
    pub word_count: usize,
    pub protected: bool,
    #[serde(default)]
    pub hard_protected_spans: Vec<Span>,
    #[serde(default)]
    pub caution_spans: Vec<Span>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PageSummary {
    pub page: usize,
    pub block_ids: Vec<String>,
    pub word_count: usize,
    pub compressible_words: usize,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DocumentInventory {
    pub schema_version: u32,
    pub engine_version: String,
    pub source_sha256: String,
    pub words: usize,
    pub protected_words: usize,
    pub compressible_words: usize,
    pub page_count: usize,
    pub pages: Vec<PageSummary>,
    pub blocks: Vec<Block>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FontStyle {
    pub family: String,
    pub size_pt: f64,
    pub color: String,
    pub bold: bool,
    pub italic: bool,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub line_height: Option<f64>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ExtractedAsset {
    pub id: String,
    pub page: usize,
    pub rel_path: String,
    pub width_pt: f64,
    pub height_pt: f64,
    #[serde(default)]
    pub caption: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ExtractionPageInfo {
    pub page: usize,
    pub method: String,
    pub status: String,
    pub characters: usize,
    pub suspicious: bool,
    pub issues: Vec<String>,
    pub start_char: usize,
    pub end_char: usize,
    #[serde(default)]
    pub headers_stripped: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StyleManifest {
    pub schema_version: u32,
    pub source_format: String,
    pub source_path: String,
    pub source_sha256: String,
    pub canonical_path: String,
    pub canonical_sha256: String,
    pub title: Option<String>,
    pub author: Option<String>,
    pub page_width_pt: f64,
    pub page_height_pt: f64,
    pub margin_top_pt: f64,
    pub margin_right_pt: f64,
    pub margin_bottom_pt: f64,
    pub margin_left_pt: f64,
    pub columns: u8,
    pub text_align: String,
    pub body_style: FontStyle,
    pub heading_styles: BTreeMap<String, FontStyle>,
    pub assets_dir: Option<String>,
    pub assets: Vec<ExtractedAsset>,
    pub pages: Vec<ExtractionPageInfo>,
    pub status: String,
    pub warnings: Vec<String>,
}

impl Default for StyleManifest {
    fn default() -> Self {
        let mut headings = BTreeMap::new();
        headings.insert(
            "h1".to_string(),
            FontStyle {
                family: "DejaVu Serif, Georgia, serif".to_string(),
                size_pt: 18.0,
                color: "#111111".to_string(),
                bold: true,
                italic: false,
                line_height: Some(1.25),
            },
        );
        headings.insert(
            "h2".to_string(),
            FontStyle {
                family: "DejaVu Serif, Georgia, serif".to_string(),
                size_pt: 14.5,
                color: "#1a1a1a".to_string(),
                bold: true,
                italic: false,
                line_height: Some(1.3),
            },
        );
        headings.insert(
            "h3".to_string(),
            FontStyle {
                family: "DejaVu Serif, Georgia, serif".to_string(),
                size_pt: 12.5,
                color: "#222222".to_string(),
                bold: true,
                italic: false,
                line_height: Some(1.35),
            },
        );
        Self {
            schema_version: SCHEMA_VERSION,
            source_format: "md".to_string(),
            source_path: String::new(),
            source_sha256: String::new(),
            canonical_path: String::new(),
            canonical_sha256: String::new(),
            title: None,
            author: None,
            page_width_pt: 595.28,  // A4
            page_height_pt: 841.89, // A4
            margin_top_pt: 62.0,
            margin_right_pt: 56.0,
            margin_bottom_pt: 62.0,
            margin_left_pt: 56.0,
            columns: 1,
            text_align: "left".to_string(),
            body_style: FontStyle {
                family: "DejaVu Serif, Georgia, serif".to_string(),
                size_pt: 11.0,
                color: "#1a1a1a".to_string(),
                bold: false,
                italic: false,
                line_height: Some(1.42),
            },
            heading_styles: headings,
            assets_dir: None,
            assets: Vec::new(),
            pages: Vec::new(),
            status: "ok".to_string(),
            warnings: Vec::new(),
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AntecedentSource {
    pub start: usize,
    pub end: usize,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct EditOp {
    pub block_id: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub start: Option<usize>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub end: Option<usize>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub expected: Option<String>,
    /// Alternative ergonomic anchor: exact substring inside block_id (resolved by Rust).
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub match_text: Option<String>,
    /// 1-based occurrence index when match_text appears multiple times in the block.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub occurrence: Option<usize>,
    #[serde(default = "default_edit_kind")]
    pub kind: String,
    #[serde(default)]
    pub replacement: String,
    pub reason: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub antecedent_source: Option<AntecedentSource>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub qualifier_justification: Option<String>,
}

fn default_edit_kind() -> String {
    "delete".to_string()
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct EditPlan {
    pub schema_version: u32,
    pub source_sha256: String,
    pub edits: Vec<EditOp>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HighlightKeepSpec {
    pub block_id: String,
    /// Exact substrings or [start, end] spans to KEEP (the highlighted parts).
    pub keep_texts: Vec<String>,
    /// Optional micro-glue bridges inserted between consecutive kept spans (len = keep_texts.len() - 1 or empty).
    #[serde(default)]
    pub bridges: Vec<String>,
    pub reason: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct GlossaryEntry {
    pub term: String,
    pub definition: String,
    #[serde(default)]
    pub first_page: usize,
    #[serde(default)]
    pub block_id: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CautionTouch {
    pub block_id: String,
    pub page: usize,
    pub qualifier: String,
    pub edit_kind: String,
    pub edit_reason: String,
    pub justified: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PageMetrics {
    pub page: usize,
    pub original_words: usize,
    pub compressed_words: usize,
    pub retained_percent: f64,
    pub edit_count: usize,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ApplyReport {
    pub schema_version: u32,
    pub engine_version: String,
    pub source_sha256: String,
    pub output_sha256: String,
    pub plan_sha256: String,
    pub provenance: String,
    pub semantic_status: String,
    pub changed_blocks: Vec<String>,
    pub edit_count: usize,
    pub deletion_count: usize,
    pub micro_glue_count: usize,
    pub micro_glue_words: usize,
    pub original_words: usize,
    pub compressed_words: usize,
    pub retained_percent: f64,
    pub reduction_percent: f64,
    pub literal_retained_percent: f64,
    pub caution_touches: Vec<CautionTouch>,
    pub page_metrics: Vec<PageMetrics>,
    pub canonical_plan: EditPlan,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DiffSegment {
    pub kind: String, // "keep" | "delete" | "micro_glue" | "protected"
    pub text: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub original: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub edit_kind: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub reason: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BlockDiff {
    pub block_id: String,
    pub page: usize,
    pub kind: String,
    pub changed: bool,
    pub original_words: usize,
    pub compressed_words: usize,
    pub segments: Vec<DiffSegment>,
}
