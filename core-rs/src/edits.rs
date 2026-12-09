use crate::model::{
    byte_to_char, char_len, char_slice, char_to_byte, count_words, object_hash, sha256_str,
    ApplyReport, Block, BlockDiff, CautionTouch, DiffSegment, DocPressError, EditOp, EditPlan,
    HighlightKeepSpec, PageMetrics, ENGINE_VERSION, SCHEMA_VERSION,
};
use crate::parser::parse_blocks;
use regex::Regex;
use std::collections::{BTreeMap, BTreeSet};
use std::sync::OnceLock;

fn punct_ws_regex() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"^[\s,.;:!?—–\-()]*$").unwrap())
}

fn resolve_edit_anchor(block: &Block, op: &EditOp) -> Result<(usize, usize, String), DocPressError> {
    if let (Some(a), Some(z)) = (op.start, op.end) {
        let blen = char_len(&block.text);
        if a >= z || z > blen {
            return Err(DocPressError::Validation(format!(
                "Invalid character range [{}, {}) in block {} (len {}).",
                a, z, block.id, blen
            )));
        }
        let actual = char_slice(&block.text, a, z)
            .ok_or_else(|| DocPressError::Validation(format!("Slice out of bounds in {}", block.id)))?;
        if let Some(exp) = &op.expected {
            if exp != actual {
                return Err(DocPressError::Validation(format!(
                    "Anchor mismatch in {}: expected {:?}, found {:?}.",
                    block.id, exp, actual
                )));
            }
        }
        return Ok((a, z, actual.to_string()));
    }

    if let Some(needle) = &op.match_text {
        if needle.is_empty() {
            return Err(DocPressError::Validation(format!(
                "Empty match_text in block {}.",
                block.id
            )));
        }
        let matches: Vec<usize> = block
            .text
            .match_indices(needle.as_str())
            .map(|(b_idx, _)| b_idx)
            .collect();
        if matches.is_empty() {
            return Err(DocPressError::Validation(format!(
                "match_text {:?} not found in block {}.",
                needle, block.id
            )));
        }
        let chosen_byte = if let Some(occ) = op.occurrence {
            if occ == 0 || occ > matches.len() {
                return Err(DocPressError::Validation(format!(
                    "occurrence {} out of range (found {} matches) for {:?} in block {}.",
                    occ,
                    matches.len(),
                    needle,
                    block.id
                )));
            }
            matches[occ - 1]
        } else if matches.len() == 1 {
            matches[0]
        } else {
            return Err(DocPressError::Validation(format!(
                "match_text {:?} matched {} times in block {}; specify occurrence (1-based) or start/end offsets.",
                needle,
                matches.len(),
                block.id
            )));
        };
        let a = byte_to_char(&block.text, chosen_byte);
        let z = a + char_len(needle);
        return Ok((a, z, needle.clone()));
    }

    Err(DocPressError::Validation(format!(
        "Edit in block {} must specify either (start, end, expected) or match_text.",
        block.id
    )))
}

fn validate_edit_kind(
    source: &str,
    block: &Block,
    actual: &str,
    op: &EditOp,
) -> Result<(), DocPressError> {
    let kind = op.kind.as_str();
    let rep = op.replacement.as_str();
    match kind {
        "delete" => {
            if !rep.is_empty() {
                return Err(DocPressError::Validation(format!(
                    "Deletion in {} cannot insert replacement text.",
                    block.id
                )));
            }
        }
        "capitalization" => {
            if char_len(rep) != char_len(actual) || rep.to_lowercase() != actual.to_lowercase() {
                return Err(DocPressError::Validation(format!(
                    "Capitalization repair in {} may only change letter case ({:?} -> {:?}).",
                    block.id, actual, rep
                )));
            }
        }
        "punctuation" => {
            let combined = format!("{}{}", actual, rep);
            if !punct_ws_regex().is_match(&combined) {
                return Err(DocPressError::Validation(format!(
                    "Punctuation repair in {} may only modify punctuation or whitespace.",
                    block.id
                )));
            }
        }
        "agreement" => {
            let rep_w = count_words(rep);
            let act_w = count_words(actual);
            if !(1..=3).contains(&rep_w) || act_w != rep_w {
                return Err(DocPressError::Validation(format!(
                    "Agreement repair in {} is limited to 1-3 corresponding words ({} vs {}).",
                    block.id, act_w, rep_w
                )));
            }
        }
        "connector" => {
            let rep_w = count_words(rep);
            if !(1..=4).contains(&rep_w) {
                return Err(DocPressError::Validation(format!(
                    "Micro-connector in {} must be 1-4 words (got {} words: {:?}).",
                    block.id, rep_w, rep
                )));
            }
            if char_len(rep) > 48 {
                return Err(DocPressError::Validation(format!(
                    "Micro-connector in {} exceeds 48 characters.",
                    block.id
                )));
            }
        }
        "antecedent" => {
            let origin = op.antecedent_source.as_ref().ok_or_else(|| {
                DocPressError::Validation(format!(
                    "Antecedent repair in {} requires antecedent_source {{start, end}}.",
                    block.id
                ))
            })?;
            let src_slice = char_slice(source, origin.start, origin.end).ok_or_else(|| {
                DocPressError::Validation(format!(
                    "Antecedent source offsets [{}, {}) out of range in {}.",
                    origin.start, origin.end, block.id
                ))
            })?;
            if src_slice != rep {
                return Err(DocPressError::Validation(format!(
                    "Antecedent replacement {:?} does not match source slice {:?}.",
                    rep, src_slice
                )));
            }
            let act_w = count_words(actual);
            let rep_w = count_words(rep);
            if !(1..=3).contains(&act_w) || !(1..=12).contains(&rep_w) {
                return Err(DocPressError::Validation(format!(
                    "Antecedent repair in {} must stay local (1-3 words -> 1-12 words).",
                    block.id
                )));
            }
        }
        other => {
            return Err(DocPressError::Validation(format!(
                "Unsupported edit kind: {:?}. Allowed: delete, capitalization, punctuation, agreement, connector, antecedent.",
                other
            )));
        }
    }
    Ok(())
}

/// Compile a human-study Highlight-First specification (keep_texts + optional micro-glue bridges)
/// into canonical anchored EditOps against the intact source block.
pub fn compile_highlights(
    source: &str,
    specs: &[HighlightKeepSpec],
) -> Result<EditPlan, DocPressError> {
    let blocks: BTreeMap<String, Block> = parse_blocks(source)
        .into_iter()
        .map(|b| (b.id.clone(), b))
        .collect();
    let mut edits: Vec<EditOp> = Vec::new();

    for spec in specs {
        let block = blocks.get(&spec.block_id).ok_or_else(|| {
            DocPressError::Validation(format!("Unknown block_id in highlight spec: {}", spec.block_id))
        })?;
        if block.protected {
            return Err(DocPressError::Validation(format!(
                "Block {} ({}) is protected and cannot be pruned via highlights.",
                block.id, block.kind
            )));
        }
        if spec.keep_texts.is_empty() {
            return Err(DocPressError::Validation(format!(
                "Highlight spec for {} must keep at least one span.",
                block.id
            )));
        }
        if !spec.bridges.is_empty() && spec.bridges.len() != spec.keep_texts.len().saturating_sub(1) {
            return Err(DocPressError::Validation(format!(
                "bridges length ({}) must be 0 or keep_texts.len() - 1 ({}) in {}.",
                spec.bridges.len(),
                spec.keep_texts.len().saturating_sub(1),
                block.id
            )));
        }

        // Preserve trailing newline(s) of the block so block boundaries remain intact.
        let trailing_newlines = block.text.chars().rev().take_while(|&c| c == '\n').count();
        let body_char_end = char_len(&block.text) - trailing_newlines;

        let mut kept_ranges: Vec<(usize, usize)> = Vec::with_capacity(spec.keep_texts.len());
        let mut cursor_byte = 0usize;
        let body_byte_end = char_to_byte(&block.text, body_char_end).unwrap_or(block.text.len());

        for needle in &spec.keep_texts {
            if needle.is_empty() {
                return Err(DocPressError::Validation(format!(
                    "Empty keep_text in highlight spec for {}.",
                    block.id
                )));
            }
            let search_slice = &block.text[cursor_byte..body_byte_end];
            let rel_b = search_slice.find(needle.as_str()).ok_or_else(|| {
                DocPressError::Validation(format!(
                    "Highlight keep_text {:?} not found in reading order in block {}.",
                    needle, block.id
                ))
            })?;
            let abs_b_start = cursor_byte + rel_b;
            let abs_b_end = abs_b_start + needle.len();
            let c_start = byte_to_char(&block.text, abs_b_start);
            let c_end = byte_to_char(&block.text, abs_b_end);
            kept_ranges.push((c_start, c_end));
            cursor_byte = abs_b_end;
        }

        // Delete leading gap before first kept span
        if kept_ranges[0].0 > 0 {
            let gap = char_slice(&block.text, 0, kept_ranges[0].0).unwrap().to_string();
            edits.push(EditOp {
                block_id: block.id.clone(),
                start: Some(0),
                end: Some(kept_ranges[0].0),
                expected: Some(gap),
                match_text: None,
                occurrence: None,
                kind: "delete".to_string(),
                replacement: String::new(),
                reason: spec.reason.clone(),
                antecedent_source: None,
                qualifier_justification: None,
            });
        }

        // Delete/bridge gaps between consecutive kept spans
        for idx in 0..kept_ranges.len().saturating_sub(1) {
            let gap_start = kept_ranges[idx].1;
            let gap_end = kept_ranges[idx + 1].0;
            if gap_start >= gap_end {
                continue;
            }
            let gap = char_slice(&block.text, gap_start, gap_end).unwrap().to_string();
            let bridge = spec
                .bridges
                .get(idx)
                .map(|s| s.as_str())
                .unwrap_or(" ");
            let (kind, rep) = if bridge.is_empty() {
                ("delete".to_string(), String::new())
            } else if punct_ws_regex().is_match(bridge) && punct_ws_regex().is_match(&gap) {
                ("punctuation".to_string(), bridge.to_string())
            } else if count_words(bridge) == 0 {
                // Pure whitespace/punctuation join across deleted words -> delete everything except a single space/punct
                // Keep minimal leading/trailing space if present inside gap, else use connector?
                // Even cleaner: if gap contains words and bridge is just " ", delete the words while leaving one space if possible.
                if bridge == " " && gap.starts_with(' ') && char_len(&gap) > 1 {
                    let sub_start = gap_start + 1;
                    let sub_gap = char_slice(&block.text, sub_start, gap_end).unwrap().to_string();
                    edits.push(EditOp {
                        block_id: block.id.clone(),
                        start: Some(sub_start),
                        end: Some(gap_end),
                        expected: Some(sub_gap),
                        match_text: None,
                        occurrence: None,
                        kind: "delete".to_string(),
                        replacement: String::new(),
                        reason: spec.reason.clone(),
                        antecedent_source: None,
                        qualifier_justification: None,
                    });
                    continue;
                } else if bridge == " " && gap.ends_with(' ') && char_len(&gap) > 1 {
                    let sub_end = gap_end - 1;
                    let sub_gap = char_slice(&block.text, gap_start, sub_end).unwrap().to_string();
                    edits.push(EditOp {
                        block_id: block.id.clone(),
                        start: Some(gap_start),
                        end: Some(sub_end),
                        expected: Some(sub_gap),
                        match_text: None,
                        occurrence: None,
                        kind: "delete".to_string(),
                        replacement: String::new(),
                        reason: spec.reason.clone(),
                        antecedent_source: None,
                        qualifier_justification: None,
                    });
                    continue;
                } else {
                    ("delete".to_string(), String::new())
                }
            } else {
                ("connector".to_string(), bridge.to_string())
            };

            edits.push(EditOp {
                block_id: block.id.clone(),
                start: Some(gap_start),
                end: Some(gap_end),
                expected: Some(gap),
                match_text: None,
                occurrence: None,
                kind,
                replacement: rep,
                reason: spec.reason.clone(),
                antecedent_source: None,
                qualifier_justification: None,
            });
        }

        // Delete trailing gap after last kept span (before trailing newlines)
        let last_end = kept_ranges.last().unwrap().1;
        if last_end < body_char_end {
            let gap = char_slice(&block.text, last_end, body_char_end)
                .unwrap()
                .to_string();
            edits.push(EditOp {
                block_id: block.id.clone(),
                start: Some(last_end),
                end: Some(body_char_end),
                expected: Some(gap),
                match_text: None,
                occurrence: None,
                kind: "delete".to_string(),
                replacement: String::new(),
                reason: spec.reason.clone(),
                antecedent_source: None,
                qualifier_justification: None,
            });
        }
    }

    Ok(EditPlan {
        schema_version: SCHEMA_VERSION,
        source_sha256: sha256_str(source),
        edits,
    })
}

pub fn apply_plan(source: &str, plan: &EditPlan) -> Result<(String, ApplyReport), DocPressError> {
    let source_hash = sha256_str(source);
    if plan.schema_version != SCHEMA_VERSION && plan.schema_version != 1 {
        return Err(DocPressError::Validation(format!(
            "Unsupported plan schema_version: {}. Expected {}.",
            plan.schema_version, SCHEMA_VERSION
        )));
    }
    if plan.source_sha256 != source_hash {
        return Err(DocPressError::Validation(
            "Plan source_sha256 mismatch. Rebuild the plan from this exact source.".to_string(),
        ));
    }

    let parsed_blocks = parse_blocks(source);
    let block_map: BTreeMap<String, &Block> = parsed_blocks
        .iter()
        .map(|b| (b.id.clone(), b))
        .collect();

    struct ResolvedChange {
        abs_start: usize,
        abs_end: usize,
        block_id: String,
        replacement: String,
        kind: String,
        canonical_op: EditOp,
    }

    let mut changes: Vec<ResolvedChange> = Vec::with_capacity(plan.edits.len());
    let mut changed_ids: BTreeSet<String> = BTreeSet::new();
    let mut caution_touches: Vec<CautionTouch> = Vec::new();
    let mut block_glue_words: BTreeMap<String, usize> = BTreeMap::new();
    let mut block_removed_words: BTreeMap<String, usize> = BTreeMap::new();
    let mut page_edit_counts: BTreeMap<usize, usize> = BTreeMap::new();

    for op in &plan.edits {
        let block = block_map.get(&op.block_id).ok_or_else(|| {
            DocPressError::Validation(format!("Unknown block_id in edit: {}", op.block_id))
        })?;
        if op.reason.trim().is_empty() {
            return Err(DocPressError::Validation(format!(
                "Every edit needs a concrete reason (block {}).",
                block.id
            )));
        }

        let (a, z, actual) = resolve_edit_anchor(block, op)?;

        // Check hard_protected spans (never allowed to overlap)
        for span in &block.hard_protected_spans {
            if a < span.end && span.start < z {
                return Err(DocPressError::Validation(format!(
                    "Edit in {} overlaps hard-protected {} span ({:?}); preserve original fragment.",
                    block.id,
                    span.kind,
                    span.text.as_deref().unwrap_or("")
                )));
            }
        }

        validate_edit_kind(source, block, &actual, op)?;

        // Track caution spans (negations / qualifiers)
        for cspan in &block.caution_spans {
            if a < cspan.end && cspan.start < z {
                let justified = op
                    .qualifier_justification
                    .as_deref()
                    .map(|s| !s.trim().is_empty())
                    .unwrap_or(false);
                caution_touches.push(CautionTouch {
                    block_id: block.id.clone(),
                    page: block.page_start,
                    qualifier: cspan.text.clone().unwrap_or_default(),
                    edit_kind: op.kind.clone(),
                    edit_reason: op.reason.clone(),
                    justified,
                });
            }
        }

        let rep_words = count_words(&op.replacement);
        let act_words = count_words(&actual);
        if op.kind != "delete" {
            *block_glue_words.entry(block.id.clone()).or_insert(0) += rep_words;
        }
        *block_removed_words.entry(block.id.clone()).or_insert(0) += act_words;
        *page_edit_counts.entry(block.page_start).or_insert(0) += 1;

        let canonical_op = EditOp {
            block_id: block.id.clone(),
            start: Some(a),
            end: Some(z),
            expected: Some(actual),
            match_text: None,
            occurrence: None,
            kind: op.kind.clone(),
            replacement: op.replacement.clone(),
            reason: op.reason.clone(),
            antecedent_source: op.antecedent_source.clone(),
            qualifier_justification: op.qualifier_justification.clone(),
        };

        changes.push(ResolvedChange {
            abs_start: block.start + a,
            abs_end: block.start + z,
            block_id: block.id.clone(),
            replacement: op.replacement.clone(),
            kind: op.kind.clone(),
            canonical_op,
        });
        changed_ids.insert(block.id.clone());
    }

    changes.sort_by_key(|c| (c.abs_start, c.abs_end));
    for pair in changes.windows(2) {
        if pair[0].abs_end > pair[1].abs_start {
            return Err(DocPressError::Validation(format!(
                "Overlapping edits detected in {} (offsets [{}, {}) and [{}, {})). All offsets refer to the unchanged source.",
                pair[0].block_id, pair[0].abs_start, pair[0].abs_end, pair[1].abs_start, pair[1].abs_end
            )));
        }
    }

    // Apply edits onto source using exact char-to-byte conversions
    let mut output = String::with_capacity(source.len());
    let mut cursor_char = 0usize;
    for ch in &changes {
        let seg = char_slice(source, cursor_char, ch.abs_start).ok_or_else(|| {
            DocPressError::Validation("Internal offset error while applying edits.".to_string())
        })?;
        output.push_str(seg);
        output.push_str(&ch.replacement);
        cursor_char = ch.abs_end;
    }
    if let Some(tail) = char_slice(source, cursor_char, char_len(source)) {
        output.push_str(tail);
    }

    let orig_words = count_words(source);
    let comp_words = count_words(&output);
    if comp_words == 0 {
        return Err(DocPressError::Validation(
            "Compressed output has no readable words.".to_string(),
        ));
    }
    if comp_words > orig_words {
        return Err(DocPressError::Validation(format!(
            "Compressed output grew ({} -> {} words). Restore the original passage instead.",
            orig_words, comp_words
        )));
    }

    // Enforce per-block micro-glue budget (prevents paraphrasing disguised as connectors/agreement)
    let mut total_micro_glue_words = 0usize;
    for (bid, glue_w) in &block_glue_words {
        total_micro_glue_words += *glue_w;
        if let Some(block) = block_map.get(bid) {
            let rem_w = block_removed_words.get(bid).copied().unwrap_or(0);
            let approx_surviving = block.word_count.saturating_sub(rem_w) + glue_w;
            let budget = ((approx_surviving as f64) * 0.12).ceil() as usize;
            let cap = budget.max(6);
            if *glue_w > cap {
                return Err(DocPressError::Validation(format!(
                    "Micro-glue budget exceeded in {} ({} inserted words > cap {} for {} surviving words). Avoid paraphrasing; keep the author's wording.",
                    bid, glue_w, cap, approx_surviving
                )));
            }
        }
    }

    // Structural preservation invariant: protected non-spacing blocks must survive unchanged
    let orig_struct: Vec<(String, String)> = parsed_blocks
        .iter()
        .filter(|b| b.protected && b.kind != "spacing")
        .map(|b| (b.kind.clone(), b.text.clone()))
        .collect();
    let result_blocks = parse_blocks(&output);
    let res_struct: Vec<(String, String)> = result_blocks
        .iter()
        .filter(|b| b.protected && b.kind != "spacing")
        .map(|b| (b.kind.clone(), b.text.clone()))
        .collect();
    if orig_struct != res_struct {
        return Err(DocPressError::Validation(
            "Edits altered protected document structure (heading, table, formula, code, figure, page marker, or reference). Restore the affected boundary.".to_string(),
        ));
    }

    // Per-page metrics
    let mut orig_page_words: BTreeMap<usize, usize> = BTreeMap::new();
    for b in &parsed_blocks {
        if b.kind != "page_marker" {
            *orig_page_words.entry(b.page_start).or_insert(0) += b.word_count;
        }
    }
    let mut comp_page_words: BTreeMap<usize, usize> = BTreeMap::new();
    for b in &result_blocks {
        if b.kind != "page_marker" {
            *comp_page_words.entry(b.page_start).or_insert(0) += b.word_count;
        }
    }
    let mut page_metrics = Vec::new();
    for (page, ow) in orig_page_words {
        let cw = comp_page_words.get(&page).copied().unwrap_or(0);
        let ret = if ow > 0 {
            ((cw as f64 / ow as f64) * 10000.0).round() / 100.0
        } else {
            100.0
        };
        page_metrics.push(PageMetrics {
            page,
            original_words: ow,
            compressed_words: cw,
            retained_percent: ret,
            edit_count: page_edit_counts.get(&page).copied().unwrap_or(0),
        });
    }

    let canonical_plan = EditPlan {
        schema_version: SCHEMA_VERSION,
        source_sha256: source_hash.clone(),
        edits: changes.iter().map(|c| c.canonical_op.clone()).collect(),
    };
    let plan_hash = object_hash(&canonical_plan)?;
    let output_hash = sha256_str(&output);

    let deletion_count = changes.iter().filter(|c| c.kind == "delete").count();
    let micro_glue_count = changes.len() - deletion_count;
    let retained_percent = ((comp_words as f64 / orig_words as f64) * 10000.0).round() / 100.0;
    let reduction_percent = ((100.0 - retained_percent) * 100.0).round() / 100.0;
    let literal_words = comp_words.saturating_sub(total_micro_glue_words);
    let literal_retained_percent = if comp_words > 0 {
        ((literal_words as f64 / comp_words as f64) * 10000.0).round() / 100.0
    } else {
        100.0
    };

    let report = ApplyReport {
        schema_version: SCHEMA_VERSION,
        engine_version: ENGINE_VERSION.to_string(),
        source_sha256: source_hash,
        output_sha256: output_hash,
        plan_sha256: plan_hash,
        provenance: "verified_anchored_edits".to_string(),
        semantic_status: if changes.is_empty() {
            "unchanged".to_string()
        } else {
            "review_required".to_string()
        },
        changed_blocks: changed_ids.into_iter().collect(),
        edit_count: changes.len(),
        deletion_count,
        micro_glue_count,
        micro_glue_words: total_micro_glue_words,
        original_words: orig_words,
        compressed_words: comp_words,
        retained_percent,
        reduction_percent,
        literal_retained_percent,
        caution_touches,
        page_metrics,
        canonical_plan,
    };

    Ok((output, report))
}

/// Build per-block diff segments for audit diffs, highlighted-original export, and side-by-side comparison.
pub fn build_block_diffs(source: &str, canonical_plan: &EditPlan) -> Vec<BlockDiff> {
    let blocks = parse_blocks(source);
    let mut edits_by_block: BTreeMap<&str, Vec<&EditOp>> = BTreeMap::new();
    for op in &canonical_plan.edits {
        edits_by_block.entry(&op.block_id).or_default().push(op);
    }

    let mut diffs = Vec::new();
    for block in blocks {
        if matches!(block.kind.as_str(), "spacing" | "page_marker") {
            continue;
        }
        let mut ops = edits_by_block
            .remove(block.id.as_str())
            .unwrap_or_default();
        ops.sort_by_key(|op| (op.start.unwrap_or(0), op.end.unwrap_or(0)));

        if ops.is_empty() {
            diffs.push(BlockDiff {
                block_id: block.id,
                page: block.page_start,
                kind: block.kind.clone(),
                changed: false,
                original_words: block.word_count,
                compressed_words: block.word_count,
                segments: vec![DiffSegment {
                    kind: if block.protected {
                        "protected".to_string()
                    } else {
                        "keep".to_string()
                    },
                    text: block.text,
                    original: None,
                    edit_kind: None,
                    reason: None,
                }],
            });
            continue;
        }

        let mut segments = Vec::new();
        let mut cursor = 0usize;
        let mut comp_text = String::new();
        for op in ops {
            let a = op.start.unwrap_or(0);
            let z = op.end.unwrap_or(a);
            if a > cursor {
                if let Some(kept) = char_slice(&block.text, cursor, a) {
                    comp_text.push_str(kept);
                    segments.push(DiffSegment {
                        kind: "keep".to_string(),
                        text: kept.to_string(),
                        original: None,
                        edit_kind: None,
                        reason: None,
                    });
                }
            }
            let orig_seg = char_slice(&block.text, a, z).unwrap_or("").to_string();
            if op.kind == "delete" {
                segments.push(DiffSegment {
                    kind: "delete".to_string(),
                    text: orig_seg,
                    original: None,
                    edit_kind: Some("delete".to_string()),
                    reason: Some(op.reason.clone()),
                });
            } else {
                comp_text.push_str(&op.replacement);
                segments.push(DiffSegment {
                    kind: "micro_glue".to_string(),
                    text: op.replacement.clone(),
                    original: Some(orig_seg),
                    edit_kind: Some(op.kind.clone()),
                    reason: Some(op.reason.clone()),
                });
            }
            cursor = z;
        }
        let blen = char_len(&block.text);
        if cursor < blen {
            if let Some(tail) = char_slice(&block.text, cursor, blen) {
                comp_text.push_str(tail);
                segments.push(DiffSegment {
                    kind: "keep".to_string(),
                    text: tail.to_string(),
                    original: None,
                    edit_kind: None,
                    reason: None,
                });
            }
        }

        diffs.push(BlockDiff {
            block_id: block.id,
            page: block.page_start,
            kind: block.kind,
            changed: true,
            original_words: block.word_count,
            compressed_words: count_words(&comp_text),
            segments,
        });
    }

    diffs
}
