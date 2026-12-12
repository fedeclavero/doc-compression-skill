use crate::model::{object_hash, ApplyReport, DocPressError, SCHEMA_VERSION};
use crate::parser::parse_blocks;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};

pub const BLOCK_CHECKS: [&str; 4] = [
    "claims_and_definitions",
    "conditions_and_attribution",
    "examples_and_dependencies",
    "grammar_and_cohesion",
];

pub const GLOBAL_CHECKS: [&str; 4] = [
    "coverage",
    "argument_order",
    "cross_references",
    "reading_comprehension",
];

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BlockReviewEntry {
    pub block_id: String,
    pub accepted: bool,
    pub checks: BTreeMap<String, bool>,
    pub source_evidence: String,
    pub rationale: String,
    #[serde(default)]
    pub caution_qualifiers_touched: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ComprehensionCheck {
    pub question: String,
    pub source_evidence: String,
    pub output_evidence: String,
    pub equivalent: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ReviewDocument {
    pub schema_version: u32,
    pub source_sha256: String,
    pub output_sha256: String,
    pub plan_sha256: String,
    pub reviewer: String,
    pub review_method: String,
    pub blocks: Vec<BlockReviewEntry>,
    pub global_checks: BTreeMap<String, bool>,
    pub comprehension_checks: Vec<ComprehensionCheck>,
    #[serde(default)]
    pub limitations: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ValidatedReviewResult {
    pub semantic_status: String,
    pub review_method: String,
    pub reviewer: String,
    pub review_sha256: String,
    pub limitations: Vec<String>,
    pub assurance: String,
    pub constraint_status: String,
    pub target_retained_percent: Option<f64>,
    pub max_words: Option<usize>,
    pub status: String,
}

pub fn generate_review_template(report: &ApplyReport) -> ReviewDocument {
    let mut cautions_by_block: BTreeMap<String, Vec<String>> = BTreeMap::new();
    for ct in &report.caution_touches {
        cautions_by_block
            .entry(ct.block_id.clone())
            .or_default()
            .push(ct.qualifier.clone());
    }

    let blocks = report
        .changed_blocks
        .iter()
        .map(|bid| {
            let mut checks = BTreeMap::new();
            for c in BLOCK_CHECKS {
                checks.insert(c.to_string(), false);
            }
            BlockReviewEntry {
                block_id: bid.clone(),
                accepted: false,
                checks,
                source_evidence: String::new(),
                rationale: String::new(),
                caution_qualifiers_touched: cautions_by_block.remove(bid).unwrap_or_default(),
            }
        })
        .collect();

    let mut global_checks = BTreeMap::new();
    for c in GLOBAL_CHECKS {
        global_checks.insert(c.to_string(), false);
    }

    ReviewDocument {
        schema_version: SCHEMA_VERSION,
        source_sha256: report.source_sha256.clone(),
        output_sha256: report.output_sha256.clone(),
        plan_sha256: report.plan_sha256.clone(),
        reviewer: String::new(),
        review_method: "agent_comparison".to_string(),
        blocks,
        global_checks,
        comprehension_checks: Vec::new(),
        limitations: Vec::new(),
    }
}

pub fn validate_review(
    source: &str,
    output: &str,
    report: &ApplyReport,
    review: &ReviewDocument,
    target_retained_percent: Option<f64>,
    max_words: Option<usize>,
) -> Result<ValidatedReviewResult, DocPressError> {
    if review.schema_version != SCHEMA_VERSION && review.schema_version != 1 {
        return Err(DocPressError::Validation(format!(
            "Unsupported review schema_version: {}.",
            review.schema_version
        )));
    }
    if review.source_sha256 != report.source_sha256 {
        return Err(DocPressError::Validation(
            "Stale review: source_sha256 differs.".to_string(),
        ));
    }
    if review.output_sha256 != report.output_sha256 {
        return Err(DocPressError::Validation(
            "Stale review: output_sha256 differs. Review the current candidate.".to_string(),
        ));
    }
    if review.plan_sha256 != report.plan_sha256 {
        return Err(DocPressError::Validation(
            "Stale review: plan_sha256 differs. Review the current candidate.".to_string(),
        ));
    }
    if review.reviewer.trim().is_empty() {
        return Err(DocPressError::Validation(
            "Review must identify its reviewer.".to_string(),
        ));
    }
    if !matches!(
        review.review_method.as_str(),
        "agent_comparison" | "independent_agent" | "human"
    ) {
        return Err(DocPressError::Validation(format!(
            "Unknown review_method: {:?}.",
            review.review_method
        )));
    }

    let mut seen_ids: Vec<String> = review.blocks.iter().map(|e| e.block_id.clone()).collect();
    let unique_ids: BTreeSet<String> = seen_ids.iter().cloned().collect();
    seen_ids.sort();
    let mut expected_ids = report.changed_blocks.clone();
    expected_ids.sort();
    if seen_ids != expected_ids || unique_ids.len() != seen_ids.len() {
        return Err(DocPressError::Validation(
            "Review must cover every changed block exactly once.".to_string(),
        ));
    }

    let block_map: BTreeMap<String, String> = parse_blocks(source)
        .into_iter()
        .map(|b| (b.id, b.text))
        .collect();

    for entry in &review.blocks {
        if !entry.accepted {
            return Err(DocPressError::Validation(format!(
                "Block {} is not marked accepted in review.",
                entry.block_id
            )));
        }
        for c in BLOCK_CHECKS {
            if entry.checks.get(c).copied() != Some(true) {
                return Err(DocPressError::Validation(format!(
                    "Unresolved review check {:?} in block {}.",
                    c, entry.block_id
                )));
            }
        }
        let btext = block_map.get(&entry.block_id).ok_or_else(|| {
            DocPressError::Validation(format!("Unknown block {} in review.", entry.block_id))
        })?;
        if entry.source_evidence.trim().is_empty() || !btext.contains(entry.source_evidence.as_str())
        {
            return Err(DocPressError::Validation(format!(
                "source_evidence in {} must quote the original source block verbatim.",
                entry.block_id
            )));
        }
        if entry.rationale.trim().is_empty() {
            return Err(DocPressError::Validation(format!(
                "Review rationale is required for block {}.",
                entry.block_id
            )));
        }
    }

    for gc in GLOBAL_CHECKS {
        if review.global_checks.get(gc).copied() != Some(true) {
            return Err(DocPressError::Validation(format!(
                "Global check {:?} must be verified true.",
                gc
            )));
        }
    }

    if review.comprehension_checks.is_empty() {
        return Err(DocPressError::Validation(
            "At least one source-grounded comprehension check is required.".to_string(),
        ));
    }

    for q in &review.comprehension_checks {
        if q.question.trim().is_empty() {
            return Err(DocPressError::Validation(
                "Comprehension check requires a non-empty question.".to_string(),
            ));
        }
        if q.source_evidence.trim().is_empty() || !source.contains(q.source_evidence.as_str()) {
            return Err(DocPressError::Validation(
                "Comprehension source_evidence must quote the original source verbatim.".to_string(),
            ));
        }
        if q.output_evidence.trim().is_empty() || !output.contains(q.output_evidence.as_str()) {
            return Err(DocPressError::Validation(
                "Comprehension output_evidence must quote the compressed output verbatim.".to_string(),
            ));
        }
        if !q.equivalent {
            return Err(DocPressError::Validation(
                "Comprehension check flagged a semantic loss; restore the affected fragment."
                    .to_string(),
            ));
        }
    }

    let constraint_status = if max_words.is_some_and(|n| report.compressed_words > n)
        || target_retained_percent.is_some_and(|t| report.retained_percent > t)
    {
        "unmet".to_string()
    } else if max_words.is_some() || target_retained_percent.is_some() {
        "met".to_string()
    } else {
        "not_requested".to_string()
    };
    let status = if constraint_status == "unmet" {
        "completed_with_constraint_unmet".to_string()
    } else {
        "completed".to_string()
    };

    Ok(ValidatedReviewResult {
        semantic_status: "reviewed".to_string(),
        review_method: review.review_method.clone(),
        reviewer: review.reviewer.clone(),
        review_sha256: object_hash(review)?,
        limitations: review.limitations.clone(),
        assurance: "Provenance and structural invariants checked mechanically in Rust; semantic fidelity and natural cohesion assessed by the named reviewer.".to_string(),
        constraint_status,
        target_retained_percent,
        max_words,
        status,
    })
}
