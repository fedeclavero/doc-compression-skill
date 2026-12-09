use crate::model::{
    byte_to_char, char_len, count_words, sha256_str, word_regex, Block, DocumentInventory,
    PageSummary, Span, ENGINE_VERSION, SCHEMA_VERSION,
};
use regex::Regex;
use std::collections::BTreeMap;
use std::sync::OnceLock;

struct Patterns {
    heading: Regex,
    page_marker: Regex,
    reference: Regex,
    fence: Regex,
    table_line: Regex,
    table_delim: Regex,
    setext_delim: Regex,
    quote_or_note: Regex,
    list_item: Regex,
    figure_line: Regex,
    formula_inline_block: Regex,
    warning_line: Regex,
    callout_start: Regex,
    number: Regex,
    quotes: Regex,
    inline_protected: Regex,
    citation: Regex,
    caution_qualifier: Regex,
}

fn patterns() -> &'static Patterns {
    static PATS: OnceLock<Patterns> = OnceLock::new();
    PATS.get_or_init(|| Patterns {
        heading: Regex::new(r"^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$").unwrap(),
        page_marker: Regex::new(r"^\s*<!--\s*docpress:page\s+(\d+)\s*-->\s*$").unwrap(),
        reference: Regex::new(
            r"(?i)^(referencias|bibliografía|bibliografia|obras citadas|references|bibliography|works cited)\s*:?$",
        )
        .unwrap(),
        fence: Regex::new(r"^ {0,3}(`{3,}|~{3,})").unwrap(),
        table_line: Regex::new(r"^\s*\|.*\|\s*$").unwrap(),
        table_delim: Regex::new(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$").unwrap(),
        setext_delim: Regex::new(r"^ {0,3}(?:={3,}|-{3,})\s*$").unwrap(),
        quote_or_note: Regex::new(r"^\s*(?:>|\[\^[^\]]+\]:|\[[^\]]+\]:)").unwrap(),
        list_item: Regex::new(r"^(\s*(?:\d+[.)]|[-+*])\s+)").unwrap(),
        figure_line: Regex::new(r"(?i)^(?:figura|figure|tabla|table|cuadro|gráfico|grafico)\s+\d").unwrap(),
        formula_inline_block: Regex::new(r"(?:\$\$|\\\[|\\\]|\\begin\{|[\p{L}\p{N}]\s*[=<>≤≥≈≠]\s*[\p{L}\p{N}])").unwrap(),
        warning_line: Regex::new(r"(?i)^(?:advertencia|precaución|precaucion|warning|caution|nota importante|deprecated)\b").unwrap(),
        callout_start: Regex::new(r"^:::\s*callout\b").unwrap(),
        number: Regex::new(
            r"(?i)(?:^|[^\p{L}\p{N}_])([+−-]?\d+(?:[.,:/–−-]\d+)*(?:\s?(?:%|‰|°[CF]?|mg|kg|g|km|cm|mm|ms|s|mL|ml|L|Hz|kPa|MHz|GHz|KB|MB|GB|TB|USD|EUR|ARS))?)(?:$|[^\p{L}\p{N}_])",
        )
        .unwrap(),
        quotes: Regex::new(r#""[^"\n]+"|“[^”\n]+”|«[^»\n]+»|‘[^’\n]+’"#).unwrap(),
        inline_protected: Regex::new(
            r"`[^`\n]+`|!?\[[^\]\n]*\]\([^\n)]*\)|\[\^[^\]]+\]|\[[0-9,– -]+\]|https?://[^\s<>]+|\$[^$\n]+\$|\\\(.+?\\\)",
        )
        .unwrap(),
        citation: Regex::new(r"\([^()\n]*(?:\b\d{4}[a-z]?\b|et al\.)[^()\n]*\)").unwrap(),
        caution_qualifier: Regex::new(
            r"(?i)\b(?:no|not|never|nunca|jamás|jamas|sin|without|solo|sólo|únicamente|unicamente|only|excepto|salvo|except|unless|podría|podrían|puede|pueden|may|might|could|sugiere|sugieren|suggests|suggest|aproximadamente|approximately|todos|todas|all|ningún|ninguna|ninguno|none|siempre|always|algunos|algunas|some|nunca|jamás)\b",
        )
        .unwrap(),
    })
}

fn split_lines_keepends(text: &str) -> Vec<&str> {
    let mut lines = Vec::new();
    let mut start = 0usize;
    for (idx, ch) in text.char_indices() {
        if ch == '\n' {
            lines.push(&text[start..=idx]);
            start = idx + 1;
        }
    }
    if start < text.len() {
        lines.push(&text[start..]);
    }
    lines
}

fn classify_line(line: &str) -> (&'static str, u8) {
    let p = patterns();
    let s = line.trim();
    if p.page_marker.is_match(line) {
        return ("page_marker", 0);
    }
    if let Some(cap) = p.heading.captures(line) {
        let lvl = cap.get(1).map(|m| m.as_str().len() as u8).unwrap_or(1);
        return ("heading", lvl);
    }
    if !s.is_empty() && p.reference.is_match(s) {
        return ("heading", 1);
    }
    if s.chars().count() >= 5
        && s.chars().any(|c| c.is_alphabetic())
        && s.chars().all(|c| !c.is_lowercase())
        && s.split_whitespace().count() <= 12
    {
        return ("heading", 1);
    }
    if p.callout_start.is_match(s) {
        return ("callout", 0);
    }
    if p.table_line.is_match(line) || p.table_delim.is_match(line) {
        return ("table", 0);
    }
    if p.quote_or_note.is_match(line) {
        return ("quote_or_note", 0);
    }
    if p.list_item.is_match(line) {
        return ("list", 0);
    }
    if line.starts_with("    ") || line.starts_with('\t') {
        return ("preformatted", 0);
    }
    if p.figure_line.is_match(s) || s.starts_with("![") {
        return ("figure", 0);
    }
    if s.starts_with("<!--") || s.starts_with('<') {
        return ("markup", 0);
    }
    if p.formula_inline_block.is_match(s) {
        return ("formula", 0);
    }
    if p.warning_line.is_match(s) {
        return ("warning", 0);
    }
    ("prose", 0)
}

pub fn is_block_protected(kind: &str) -> bool {
    !matches!(kind, "prose" | "list")
}

pub fn compute_block_spans(kind: &str, text: &str) -> (Vec<Span>, Vec<Span>) {
    let p = patterns();
    if is_block_protected(kind) {
        let len = char_len(text);
        let hard = if len > 0 {
            vec![Span {
                start: 0,
                end: len,
                kind: kind.to_string(),
                text: None,
            }]
        } else {
            vec![]
        };
        return (hard, vec![]);
    }

    let mut hard = Vec::new();

    // For list blocks, protect every line's list marker prefix ("- ", "1. ", etc.)
    if kind == "list" {
        let mut line_char_offset = 0usize;
        for line in split_lines_keepends(text) {
            if let Some(m) = p.list_item.find(line) {
                let s = line_char_offset + byte_to_char(line, m.start());
                let e = line_char_offset + byte_to_char(line, m.end());
                hard.push(Span {
                    start: s,
                    end: e,
                    kind: "list_marker".to_string(),
                    text: Some(m.as_str().to_string()),
                });
            }
            line_char_offset += char_len(line);
        }
    }

    for (span_kind, re) in [
        ("quote", &p.quotes),
        ("inline", &p.inline_protected),
        ("citation", &p.citation),
    ] {
        for m in re.find_iter(text) {
            hard.push(Span {
                start: byte_to_char(text, m.start()),
                end: byte_to_char(text, m.end()),
                kind: span_kind.to_string(),
                text: Some(m.as_str().to_string()),
            });
        }
    }

    for cap in p.number.captures_iter(text) {
        if let Some(m) = cap.get(1) {
            hard.push(Span {
                start: byte_to_char(text, m.start()),
                end: byte_to_char(text, m.end()),
                kind: "number".to_string(),
                text: Some(m.as_str().to_string()),
            });
        }
    }

    hard.sort_by_key(|s| (s.start, s.end));

    let mut caution = Vec::new();
    for m in p.caution_qualifier.find_iter(text) {
        caution.push(Span {
            start: byte_to_char(text, m.start()),
            end: byte_to_char(text, m.end()),
            kind: "qualifier".to_string(),
            text: Some(m.as_str().to_string()),
        });
    }
    caution.sort_by_key(|s| (s.start, s.end));

    (hard, caution)
}

pub fn parse_blocks(text: &str) -> Vec<Block> {
    let p = patterns();
    let lines = split_lines_keepends(text);
    let mut byte_offsets = Vec::with_capacity(lines.len());
    let mut char_offsets = Vec::with_capacity(lines.len());
    let mut bpos = 0usize;
    let mut cpos = 0usize;
    for line in &lines {
        byte_offsets.push(bpos);
        char_offsets.push(cpos);
        bpos += line.len();
        cpos += char_len(line);
    }

    let mut result: Vec<Block> = Vec::new();
    let mut i = 0usize;
    let mut current_page = 1usize;
    let mut reference_level: u8 = 0;

    while i < lines.len() {
        let start_i = i;
        let line = lines[i];
        let trimmed = line.trim();
        let page_start = current_page;
        let mut kind: &str;
        let mut level: u8 = 0;

        if let Some(cap) = p.page_marker.captures(line) {
            if let Ok(pg) = cap[1].parse::<usize>() {
                current_page = pg.max(1);
            }
            kind = "page_marker";
            i += 1;
        } else if trimmed.is_empty() {
            kind = "spacing";
            i += 1;
        } else if i == 0 && trimmed == "---" {
            i += 1;
            while i < lines.len() && !matches!(lines[i].trim(), "---" | "...") {
                i += 1;
            }
            i = (i + 1).min(lines.len());
            kind = "frontmatter";
        } else if let Some(cap) = p.fence.captures(line) {
            let marker = cap[1].to_string();
            let marker_ch = marker.chars().next().unwrap();
            i += 1;
            while i < lines.len() {
                let closing = lines[i].trim();
                i += 1;
                if closing.len() >= marker.len() && closing.chars().all(|c| c == marker_ch) {
                    break;
                }
            }
            kind = "code";
        } else if p.callout_start.is_match(trimmed) {
            i += 1;
            while i < lines.len() {
                let c = lines[i].trim();
                i += 1;
                if c == ":::" {
                    break;
                }
            }
            kind = "callout";
        } else if trimmed == "$$" || trimmed == r"\[" {
            let closer = if trimmed == "$$" { "$$" } else { r"\]" };
            i += 1;
            while i < lines.len() && lines[i].trim() != closer {
                i += 1;
            }
            i = (i + 1).min(lines.len());
            kind = "formula";
        } else if i + 1 < lines.len()
            && line.contains('|')
            && p.table_delim.is_match(lines[i + 1])
        {
            kind = "table";
            i += 2;
            while i < lines.len() && !lines[i].trim().is_empty() && lines[i].contains('|') {
                i += 1;
            }
        } else if i + 1 < lines.len() && p.setext_delim.is_match(lines[i + 1]) {
            kind = "heading";
            level = if lines[i + 1].contains('=') { 1 } else { 2 };
            i += 2;
        } else {
            let (k, l) = classify_line(line);
            kind = k;
            level = l;
            i += 1;
            if kind != "heading" && kind != "figure" {
                while i < lines.len() && !lines[i].trim().is_empty() {
                    if p.page_marker.is_match(lines[i])
                        || p.fence.is_match(lines[i])
                        || p.heading.is_match(lines[i])
                        || p.callout_start.is_match(lines[i].trim())
                    {
                        break;
                    }
                    let (next_kind, _) = classify_line(lines[i]);
                    if next_kind == "heading"
                        || next_kind == "figure"
                        || (kind == "prose" && next_kind != "prose")
                        || (kind == "list" && !matches!(next_kind, "list" | "prose"))
                    {
                        break;
                    }
                    if i + 1 < lines.len() && p.setext_delim.is_match(lines[i + 1]) {
                        break;
                    }
                    i += 1;
                }
            }
        }

        let b_start = byte_offsets[start_i];
        let b_end = if i < lines.len() {
            byte_offsets[i]
        } else {
            text.len()
        };
        let c_start = char_offsets[start_i];
        let c_end = if i < lines.len() {
            char_offsets[i]
        } else {
            cpos
        };
        let raw = &text[b_start..b_end];

        if kind == "heading" {
            if reference_level > 0 && level <= reference_level {
                reference_level = 0;
            }
            let title = p
                .heading
                .captures(line)
                .and_then(|cap| cap.get(2))
                .map(|m| m.as_str().trim())
                .unwrap_or_else(|| line.trim());
            if p.reference.is_match(title) {
                reference_level = level.max(1);
            }
        } else if reference_level > 0 && !matches!(kind, "spacing" | "page_marker") {
            kind = "reference";
        }

        let (hard_protected_spans, caution_spans) = compute_block_spans(kind, raw);
        let page_end = current_page;
        let id = format!("b{:05}", result.len() + 1);
        result.push(Block {
            id,
            start: c_start,
            end: c_end,
            page_start: if kind == "page_marker" {
                current_page
            } else {
                page_start
            },
            page_end,
            kind: kind.to_string(),
            text: raw.to_string(),
            level,
            word_count: if kind == "page_marker" {
                0
            } else {
                count_words(raw)
            },
            protected: is_block_protected(kind),
            hard_protected_spans,
            caution_spans,
        });
    }

    result
}

pub fn union_intervals(mut spans: Vec<(usize, usize)>) -> Vec<(usize, usize)> {
    spans.sort_unstable();
    let mut merged: Vec<(usize, usize)> = Vec::new();
    for (s, e) in spans {
        if let Some(last) = merged.last_mut() {
            if s <= last.1 {
                if e > last.1 {
                    last.1 = e;
                }
                continue;
            }
        }
        merged.push((s, e));
    }
    merged
}

pub fn build_inventory(text: &str) -> DocumentInventory {
    let blocks = parse_blocks(text);
    let mut total_words = 0usize;
    let mut protected_words = 0usize;
    let mut page_map: BTreeMap<usize, (Vec<String>, usize, usize)> = BTreeMap::new();

    for b in &blocks {
        if b.kind == "page_marker" {
            page_map.entry(b.page_start).or_insert((Vec::new(), 0, 0));
            continue;
        }
        let bw = b.word_count;
        total_words += bw;

        let b_protected = if b.protected {
            bw
        } else {
            let intervals = union_intervals(
                b.hard_protected_spans
                    .iter()
                    .map(|s| (s.start, s.end))
                    .collect(),
            );
            let mut pcount = 0usize;
            for m in word_regex().find_iter(&b.text) {
                let ws = byte_to_char(&b.text, m.start());
                let we = byte_to_char(&b.text, m.end());
                if intervals.iter().any(|&(a, z)| ws < z && a < we) {
                    pcount += 1;
                }
            }
            pcount
        };
        protected_words += b_protected;

        let entry = page_map
            .entry(b.page_start)
            .or_insert((Vec::new(), 0, 0));
        if b.kind != "spacing" {
            entry.0.push(b.id.clone());
        }
        entry.1 += bw;
        entry.2 += bw.saturating_sub(b_protected);
    }

    let pages: Vec<PageSummary> = page_map
        .into_iter()
        .map(|(page, (block_ids, word_count, compressible_words))| PageSummary {
            page,
            block_ids,
            word_count,
            compressible_words,
        })
        .collect();

    DocumentInventory {
        schema_version: SCHEMA_VERSION,
        engine_version: ENGINE_VERSION.to_string(),
        source_sha256: sha256_str(text),
        words: total_words,
        protected_words,
        compressible_words: total_words.saturating_sub(protected_words),
        page_count: pages.len().max(1),
        pages,
        blocks,
    }
}
