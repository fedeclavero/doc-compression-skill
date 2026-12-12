use docpress_core::{chunk, edits, extract, model, parser, render, review};
use clap::{Parser, Subcommand};
use model::{DocPressError, EditPlan, GlossaryEntry, HighlightKeepSpec, StyleManifest};
use review::ReviewDocument;
use std::collections::BTreeSet;
use std::fs;
use std::path::PathBuf;

#[derive(Parser)]
#[command(
    name = "docpress-core",
    version = model::ENGINE_VERSION,
    about = "Fast deterministic Rust engine for adaptive extractive document compression"
)]
struct Cli {
    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand)]
enum Commands {
    /// Report available system engines and format capabilities
    Capabilities,
    /// Extract source document (PDF/DOCX/EPUB/HTML/MD/TXT) into canonical Markdown + StyleManifest + assets
    Extract {
        source: PathBuf,
        #[arg(long)]
        output: PathBuf,
        #[arg(long)]
        manifest: PathBuf,
        #[arg(long)]
        assets_dir: PathBuf,
        #[arg(long, default_value_t = false)]
        ocr: bool,
        #[arg(long, default_value = "spa+eng")]
        lang: String,
        #[arg(long, default_value_t = 1000)]
        max_pages: usize,
        #[arg(long, default_value_t = 250)]
        dpi: u32,
    },
    /// Parse canonical Markdown into blocks, page map, protected spans, and caution spans
    Inspect {
        source: PathBuf,
    },
    /// Read a page, page range, block, or next uncompressed chunk with sliding context & glossary
    Chunk {
        source: PathBuf,
        #[arg(long)]
        page: Option<usize>,
        #[arg(long)]
        page_to: Option<usize>,
        #[arg(long)]
        block_id: Option<String>,
        #[arg(long, default_value_t = false)]
        next: bool,
        #[arg(long)]
        edited_blocks_json: Option<PathBuf>,
        #[arg(long)]
        glossary_json: Option<PathBuf>,
        #[arg(long, default_value_t = 1200)]
        max_words: usize,
        #[arg(long, default_value_t = 1)]
        context: usize,
    },
    /// Apply an edit plan JSON to canonical source and produce compressed output + audit metrics
    Apply {
        source: PathBuf,
        #[arg(long)]
        plan: PathBuf,
        #[arg(long)]
        output: Option<PathBuf>,
    },
    /// Compile Highlight-First keep_texts specs into a canonical EditPlan JSON
    CompileHighlights {
        source: PathBuf,
        #[arg(long)]
        highlights: PathBuf,
        #[arg(long)]
        output_plan: Option<PathBuf>,
    },
    /// Compute per-block diff segments between source and canonical plan
    Diff {
        source: PathBuf,
        #[arg(long)]
        plan: PathBuf,
    },
    /// Generate a structured semantic review template bound to current source/plan/output hashes
    ReviewTemplate {
        source: PathBuf,
        #[arg(long)]
        plan: PathBuf,
        #[arg(long)]
        output: Option<PathBuf>,
    },
    /// Validate a completed semantic review JSON against source, plan, and compressed candidate
    ValidateReview {
        source: PathBuf,
        #[arg(long)]
        plan: PathBuf,
        #[arg(long)]
        review: PathBuf,
        #[arg(long)]
        target: Option<f64>,
        #[arg(long)]
        max_words: Option<usize>,
    },
    /// Render compressed (or highlighted / side-by-side) output to PDF (default), HTML, MD, or DOCX
    Render {
        input: PathBuf,
        #[arg(long)]
        output: PathBuf,
        #[arg(long, default_value = "pdf")]
        format: String,
        #[arg(long, default_value = "original")]
        style: String,
        #[arg(long, default_value = "compressed")]
        mode: String,
        #[arg(long)]
        manifest: Option<PathBuf>,
        #[arg(long)]
        source: Option<PathBuf>,
        #[arg(long)]
        plan: Option<PathBuf>,
    },
}

fn run() -> Result<serde_json::Value, DocPressError> {
    let cli = Cli::parse();
    match cli.command {
        Commands::Capabilities => Ok(extract::probe_capabilities()),
        Commands::Extract {
            source,
            output,
            manifest,
            assets_dir,
            ocr,
            lang,
            max_pages,
            dpi,
        } => {
            let opts = extract::ExtractOptions {
                ocr,
                lang,
                max_pages,
                dpi,
            };
            let m = extract::extract_document(&source, &output, &manifest, &assets_dir, &opts)?;
            Ok(serde_json::to_value(m)?)
        }
        Commands::Inspect { source } => {
            let text = fs::read_to_string(&source)?;
            let inv = parser::build_inventory(&text);
            Ok(serde_json::to_value(inv)?)
        }
        Commands::Chunk {
            source,
            page,
            page_to,
            block_id,
            next,
            edited_blocks_json,
            glossary_json,
            max_words,
            context,
        } => {
            let text = fs::read_to_string(&source)?;
            let edited: BTreeSet<String> = if let Some(p) = edited_blocks_json {
                let raw = fs::read_to_string(p)?;
                serde_json::from_str(&raw)?
            } else {
                BTreeSet::new()
            };
            let glossary: Vec<GlossaryEntry> = if let Some(p) = glossary_json {
                let raw = fs::read_to_string(p)?;
                serde_json::from_str(&raw)?
            } else {
                Vec::new()
            };
            let res = chunk::read_chunk(
                &text,
                page,
                page_to,
                block_id.as_deref(),
                next,
                &edited,
                max_words,
                context,
                &glossary,
            )?;
            Ok(serde_json::to_value(res)?)
        }
        Commands::Apply {
            source,
            plan,
            output,
        } => {
            let src_text = fs::read_to_string(&source)?;
            let plan_raw = fs::read_to_string(&plan)?;
            let edit_plan: EditPlan = serde_json::from_str(&plan_raw)?;
            let (compressed, report) = edits::apply_plan(&src_text, &edit_plan)?;
            if let Some(out_path) = output {
                if let Some(parent) = out_path.parent() {
                    if !parent.as_os_str().is_empty() {
                        fs::create_dir_all(parent)?;
                    }
                }
                fs::write(&out_path, compressed.as_bytes())?;
            }
            Ok(serde_json::to_value(report)?)
        }
        Commands::CompileHighlights {
            source,
            highlights,
            output_plan,
        } => {
            let src_text = fs::read_to_string(&source)?;
            let raw = fs::read_to_string(&highlights)?;
            let specs: Vec<HighlightKeepSpec> = serde_json::from_str(&raw)?;
            let plan = edits::compile_highlights(&src_text, &specs)?;
            if let Some(out_path) = output_plan {
                fs::write(&out_path, format!("{}\n", serde_json::to_string_pretty(&plan)?))?;
            }
            Ok(serde_json::to_value(plan)?)
        }
        Commands::Diff { source, plan } => {
            let src_text = fs::read_to_string(&source)?;
            let plan_raw = fs::read_to_string(&plan)?;
            let edit_plan: EditPlan = serde_json::from_str(&plan_raw)?;
            let (_, report) = edits::apply_plan(&src_text, &edit_plan)?;
            let diffs = edits::build_block_diffs(&src_text, &report.canonical_plan);
            Ok(serde_json::json!({
                "source_sha256": report.source_sha256,
                "plan_sha256": report.plan_sha256,
                "original_words": report.original_words,
                "compressed_words": report.compressed_words,
                "retained_percent": report.retained_percent,
                "reduction_percent": report.reduction_percent,
                "blocks": diffs
            }))
        }
        Commands::ReviewTemplate {
            source,
            plan,
            output,
        } => {
            let src_text = fs::read_to_string(&source)?;
            let plan_raw = fs::read_to_string(&plan)?;
            let edit_plan: EditPlan = serde_json::from_str(&plan_raw)?;
            let (_, report) = edits::apply_plan(&src_text, &edit_plan)?;
            let tmpl = review::generate_review_template(&report);
            if let Some(out_path) = output {
                fs::write(&out_path, format!("{}\n", serde_json::to_string_pretty(&tmpl)?))?;
            }
            Ok(serde_json::to_value(tmpl)?)
        }
        Commands::ValidateReview {
            source,
            plan,
            review,
            target,
            max_words,
        } => {
            let src_text = fs::read_to_string(&source)?;
            let plan_raw = fs::read_to_string(&plan)?;
            let edit_plan: EditPlan = serde_json::from_str(&plan_raw)?;
            let (compressed, report) = edits::apply_plan(&src_text, &edit_plan)?;
            let rev_raw = fs::read_to_string(&review)?;
            let rev_doc: ReviewDocument = serde_json::from_str(&rev_raw)?;
            let res = review::validate_review(
                &src_text,
                &compressed,
                &report,
                &rev_doc,
                target,
                max_words,
            )?;
            Ok(serde_json::to_value(res)?)
        }
        Commands::Render {
            input,
            output,
            format,
            style,
            mode,
            manifest,
            source,
            plan,
        } => {
            let compressed_md = fs::read_to_string(&input)?;
            let style_manifest: StyleManifest = if let Some(mp) = manifest {
                serde_json::from_str(&fs::read_to_string(mp)?)?
            } else {
                StyleManifest::default()
            };
            let src_md = if let Some(sp) = source {
                Some(fs::read_to_string(sp)?)
            } else {
                None
            };
            let canonical_plan = if let (Some(src), Some(pp)) = (src_md.as_deref(), plan) {
                let raw_plan: EditPlan = serde_json::from_str(&fs::read_to_string(pp)?)?;
                let (_, report) = edits::apply_plan(src, &raw_plan)?;
                Some(report.canonical_plan)
            } else {
                None
            };
            let res = render::render_document(
                &compressed_md,
                src_md.as_deref(),
                canonical_plan.as_ref(),
                &style_manifest,
                &output,
                &format,
                &style,
                &mode,
            )?;
            Ok(serde_json::to_value(res)?)
        }
    }
}

fn main() {
    match run() {
        Ok(val) => {
            println!("{}", serde_json::to_string_pretty(&val).unwrap());
        }
        Err(err) => {
            let payload = serde_json::json!({
                "status": err.status_tag(),
                "error": err.to_string()
            });
            eprintln!("{}", serde_json::to_string(&payload).unwrap());
            std::process::exit(err.exit_code());
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use docpress_core::model::{sha256_str, EditOp, HighlightKeepSpec, SCHEMA_VERSION};

    #[test]
    fn test_parse_and_protected_spans() {
        let doc = "<!-- docpress:page 1 -->\n\n# Metabolismo Celular\n\nEn primer lugar, cabe señalar que la célula usa ATP (Lehninger, 2021) para transferir 30.5 kJ/mol y nunca pierde energía total.\n";
        let inv = parser::build_inventory(doc);
        assert_eq!(inv.page_count, 1);
        let prose = inv.blocks.iter().find(|b| b.kind == "prose").unwrap();
        assert!(!prose.protected);
        assert!(prose.hard_protected_spans.iter().any(|s| s.kind == "citation"));
        assert!(prose.hard_protected_spans.iter().any(|s| s.kind == "number"));
        assert!(prose.caution_spans.iter().any(|s| s.text.as_deref() == Some("nunca")));
    }

    #[test]
    fn test_match_text_and_micro_connector() {
        let doc = "# Título\n\nEn primer lugar, cabe señalar que la fotosíntesis convierte luz solar en energía química. Sin embargo, a pesar de todo lo anterior, depende del agua disponible.\n";
        let inv = parser::build_inventory(doc);
        let prose = inv.blocks.iter().find(|b| b.kind == "prose").unwrap();
        let plan = EditPlan {
            schema_version: SCHEMA_VERSION,
            source_sha256: sha256_str(doc),
            edits: vec![
                EditOp {
                    block_id: prose.id.clone(),
                    start: None,
                    end: None,
                    expected: None,
                    match_text: Some("En primer lugar, cabe señalar que la ".to_string()),
                    occurrence: None,
                    kind: "delete".to_string(),
                    replacement: String::new(),
                    reason: "Relleno introductorio sin aporte informativo".to_string(),
                    antecedent_source: None,
                    qualifier_justification: None,
                },
                EditOp {
                    block_id: prose.id.clone(),
                    start: None,
                    end: None,
                    expected: None,
                    match_text: Some("f".to_string()),
                    occurrence: Some(1),
                    kind: "capitalization".to_string(),
                    replacement: "F".to_string(),
                    reason: "Mayúscula inicial tras eliminar relleno".to_string(),
                    antecedent_source: None,
                    qualifier_justification: None,
                },
                EditOp {
                    block_id: prose.id.clone(),
                    start: None,
                    end: None,
                    expected: None,
                    match_text: Some("Sin embargo, a pesar de todo lo anterior,".to_string()),
                    occurrence: None,
                    kind: "connector".to_string(),
                    replacement: "Sin embargo,".to_string(),
                    reason: "Micro-conector conciso conservando contraste".to_string(),
                    antecedent_source: None,
                    qualifier_justification: None,
                },
            ],
        };
        let (out, report) = edits::apply_plan(doc, &plan).unwrap();
        assert!(out.contains("Fotosíntesis convierte luz solar en energía química. Sin embargo, depende del agua disponible."));
        assert!(report.compressed_words < report.original_words);
        assert_eq!(report.deletion_count, 1);
        assert_eq!(report.micro_glue_count, 2);
    }

    #[test]
    fn test_highlight_first_compiler() {
        let doc = "Es sumamente importante destacar que las mitocondrias generan ATP mediante fosforilación oxidativa en casi todas las células eucariotas.\n";
        let inv = parser::build_inventory(doc);
        let prose = inv.blocks.iter().find(|b| b.kind == "prose").unwrap();
        let specs = vec![HighlightKeepSpec {
            block_id: prose.id.clone(),
            keep_texts: vec![
                "las mitocondrias generan ATP mediante fosforilación oxidativa".to_string(),
                "en casi todas las células eucariotas.".to_string(),
            ],
            bridges: vec![" ".to_string()],
            reason: "Conservar núcleo funcional sin fórmula introductoria".to_string(),
        }];
        let plan = edits::compile_highlights(doc, &specs).unwrap();
        let (out, report) = edits::apply_plan(doc, &plan).unwrap();
        assert_eq!(
            out.trim(),
            "las mitocondrias generan ATP mediante fosforilación oxidativa en casi todas las células eucariotas."
        );
        assert!(report.retained_percent < 85.0);
    }
}
