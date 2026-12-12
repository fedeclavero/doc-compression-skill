use crate::model::{Block, DocPressError, GlossaryEntry};
use crate::parser::parse_blocks;
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ChunkResponse {
    pub page_start: usize,
    pub page_end: usize,
    pub total_pages: usize,
    pub target_block_count: usize,
    pub target_words: usize,
    pub preceding_context: Vec<Block>,
    pub blocks: Vec<Block>,
    pub following_context: Vec<Block>,
    pub relevant_glossary: Vec<GlossaryEntry>,
    pub remaining_uncompressed_blocks: usize,
}

fn visible_blocks(blocks: Vec<Block>) -> Vec<Block> {
    blocks
        .into_iter()
        .filter(|b| !matches!(b.kind.as_str(), "spacing" | "page_marker"))
        .collect()
}

fn match_glossary(blocks: &[Block], glossary: &[GlossaryEntry]) -> Vec<GlossaryEntry> {
    let combined: String = blocks
        .iter()
        .map(|b| b.text.to_lowercase())
        .collect::<Vec<_>>()
        .join("\n");
    glossary
        .iter()
        .filter(|g| !g.term.trim().is_empty() && combined.contains(&g.term.to_lowercase()))
        .cloned()
        .collect()
}

pub fn read_chunk(
    source: &str,
    page_from: Option<usize>,
    page_to: Option<usize>,
    block_id: Option<&str>,
    next_uncompressed: bool,
    already_edited_blocks: &BTreeSet<String>,
    max_words: usize,
    context_blocks: usize,
    glossary: &[GlossaryEntry],
) -> Result<ChunkResponse, DocPressError> {
    let all = visible_blocks(parse_blocks(source));
    if all.is_empty() {
        return Err(DocPressError::Input("Document has no readable blocks.".to_string()));
    }
    let total_pages = all.iter().map(|b| b.page_end).max().unwrap_or(1);

    let (start_idx, end_idx) = if let Some(bid) = block_id {
        let pos = all
            .iter()
            .position(|b| b.id == bid)
            .ok_or_else(|| DocPressError::Input(format!("Block {} not found.", bid)))?;
        (pos, pos + 1)
    } else if next_uncompressed {
        // Find first compressible block that has not yet been edited
        let first = all
            .iter()
            .position(|b| !b.protected && !already_edited_blocks.contains(&b.id));
        match first {
            Some(start) => {
                // Include preceding heading if immediately before this block on the same page
                let mut s = start;
                if s > 0 && all[s - 1].kind == "heading" && all[s - 1].page_start == all[s].page_start {
                    s -= 1;
                }
                let mut e = s;
                let mut words_acc = 0usize;
                let target_budget = max_words.max(200);
                while e < all.len() {
                    let bw = all[e].word_count;
                    if e > start && words_acc + bw > target_budget {
                        break;
                    }
                    words_acc += bw;
                    e += 1;
                }
                (s, e)
            }
            None => (all.len(), all.len()),
        }
    } else {
        let p_from = page_from.unwrap_or(1);
        let p_to = page_to.unwrap_or(p_from);
        let indices: Vec<usize> = all
            .iter()
            .enumerate()
            .filter(|(_, b)| b.page_start <= p_to && b.page_end >= p_from)
            .map(|(i, _)| i)
            .collect();
        if indices.is_empty() {
            return Err(DocPressError::Input(format!(
                "No blocks found for pages {}..={} (total pages: {}).",
                p_from, p_to, total_pages
            )));
        }
        (indices[0], indices[indices.len() - 1] + 1)
    };

    let target = all[start_idx..end_idx].to_vec();
    let prev_start = start_idx.saturating_sub(context_blocks);
    let preceding = all[prev_start..start_idx].to_vec();
    let next_end = (end_idx + context_blocks).min(all.len());
    let following = all[end_idx..next_end].to_vec();

    let relevant_glossary = match_glossary(&target, glossary);
    let remaining_uncompressed_blocks = all
        .iter()
        .filter(|b| !b.protected && !already_edited_blocks.contains(&b.id))
        .count();

    let page_start = target.first().map(|b| b.page_start).unwrap_or(1);
    let page_end = target.last().map(|b| b.page_end).unwrap_or(page_start);
    let target_words: usize = target.iter().map(|b| b.word_count).sum();

    Ok(ChunkResponse {
        page_start,
        page_end,
        total_pages,
        target_block_count: target.len(),
        target_words,
        preceding_context: preceding,
        blocks: target,
        following_context: following,
        relevant_glossary,
        remaining_uncompressed_blocks,
    })
}
