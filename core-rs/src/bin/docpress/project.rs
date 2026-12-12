use clap::ArgMatches;
use docpress_core::{
    chunk, edits, extract,
    model::{
        sha256_str, ApplyReport, DocPressError as Error, EditOp, EditPlan, GlossaryEntry,
        HighlightKeepSpec, StyleManifest, SCHEMA_VERSION,
    },
    parser, render, review,
    review::ReviewDocument,
};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::{
    collections::BTreeSet,
    fs,
    io::Write,
    path::{Path, PathBuf},
};
use tempfile::NamedTempFile;

type Result<T> = std::result::Result<T, Error>;

#[derive(Clone, Serialize, Deserialize)]
struct Revision {
    plan: EditPlan,
    glossary: Vec<GlossaryEntry>,
    kept: BTreeSet<String>,
    review: Option<ReviewDocument>,
}

#[derive(Serialize, Deserialize)]
struct Project {
    current: Revision,
    undo: Vec<Revision>,
    redo: Vec<Revision>,
    history: Vec<String>,
    target: Option<f64>,
    max_words: Option<usize>,
}

fn arg<'a>(args: &'a ArgMatches, key: &str) -> &'a str {
    args.get_one::<String>(key).expect("manifest parameter")
}

fn number(args: &ArgMatches, key: &str) -> Result<usize> {
    arg(args, key)
        .parse()
        .map_err(|_| Error::Input(format!("Expected a nonnegative integer for {key}")))
}

fn read<T: serde::de::DeserializeOwned>(path: &Path) -> Result<T> {
    Ok(serde_json::from_slice(&fs::read(path)?)?)
}

fn json_bytes(data: &impl Serialize) -> Result<Vec<u8>> {
    Ok(serde_json::to_vec_pretty(data)?)
}

fn parent(path: &Path) -> &Path {
    path.parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or(Path::new("."))
}

pub fn save(path: &Path, bytes: &[u8], replace: bool) -> Result<()> {
    let mut file = NamedTempFile::new_in(parent(path))?;
    file.write_all(bytes)?;
    file.as_file().sync_all()?;
    if replace {
        file.persist(path)
    } else {
        file.persist_noclobber(path)
    }
    .map_err(|e| Error::Input(format!("Cannot save {}: {}", path.display(), e.error)))?;
    Ok(())
}

fn write_report(path: &Path, data: &impl Serialize) -> Result<Value> {
    save(path, &json_bytes(data)?, false)?;
    Ok(json!({"output":path}))
}

fn init(dir: &Path, args: &ArgMatches) -> Result<Value> {
    let target: f64 = arg(args, "target")
        .parse()
        .map_err(|_| Error::Input("Invalid target".into()))?;
    if !(0.0..=100.0).contains(&target) {
        return Err(Error::Input(
            "Target must be a retained percentage from 0 to 100 (0 disables it).".into(),
        ));
    }
    let limit = number(args, "max_words")?;
    let opts = extract::ExtractOptions {
        ocr: arg(args, "ocr")
            .parse()
            .map_err(|_| Error::Input("ocr must be true or false".into()))?,
        lang: arg(args, "lang").to_owned(),
        max_pages: 1000,
        dpi: 250,
    };
    if dir.symlink_metadata().is_ok() {
        return Err(Error::Input(format!(
            "{} already exists. Choose a new project directory.",
            dir.display()
        )));
    }
    let root = parent(dir).canonicalize()?.join(
        dir.file_name()
            .ok_or_else(|| Error::Input("Missing project name".into()))?,
    );
    let staging = tempfile::tempdir_in(parent(dir))?;
    let tmp = staging.path();
    let mut style = extract::extract_document(
        Path::new(arg(args, "source")),
        &tmp.join("canonical.md"),
        &tmp.join("style_manifest.json"),
        &tmp.join("assets"),
        &opts,
    )?;
    style.canonical_path = root.join("canonical.md").to_string_lossy().into_owned();
    if style.assets_dir.is_some() {
        style.assets_dir = Some(root.join("assets").to_string_lossy().into_owned());
    }
    fs::write(tmp.join("style_manifest.json"), json_bytes(&style)?)?;
    let text = fs::read_to_string(tmp.join("canonical.md"))?;
    let inv = parser::build_inventory(&text);
    if inv.words == 0 {
        return Err(Error::Extraction(
            "No readable words. Check extraction tools or retry with OCR.".into(),
        ));
    }
    let project = Project {
        current: Revision {
            plan: EditPlan {
                schema_version: SCHEMA_VERSION,
                source_sha256: inv.source_sha256.clone(),
                edits: vec![],
            },
            kept: BTreeSet::new(),
            glossary: vec![],
            review: None,
        },
        undo: vec![],
        redo: vec![],
        history: vec![],
        target: (target > 0.0).then_some(target),
        max_words: (limit > 0).then_some(limit),
    };
    fs::write(tmp.join("state.json"), json_bytes(&project)?)?;
    // On Windows rename already refuses to replace a directory.
    #[cfg(not(windows))]
    fs::create_dir(dir)?;
    fs::rename(tmp, dir)?;
    Ok(
        json!({"project":dir,"source_sha256":inv.source_sha256,"words":inv.words,"pages":inv.page_count,
        "format":style.source_format,"extraction":style.status,"warnings":style.warnings,
        "check_pages":style.pages.iter().filter(|p| p.suspicious).map(|p|p.page).collect::<Vec<_>>() }),
    )
}

fn merge(rev: &mut Revision, incoming: Vec<EditOp>, blocks: &BTreeSet<String>) {
    rev.plan.edits.retain(|op| !blocks.contains(&op.block_id));
    rev.kept.retain(|id| !blocks.contains(id));
    rev.plan.edits.extend(incoming);
}

fn edit(name: &str, args: &ArgMatches, rev: &mut Revision, text: &str) -> Result<()> {
    match name {
        "keep" | "reset" => {
            let id = arg(args, "block");
            if !parser::parse_blocks(text)
                .iter()
                .any(|b| b.id == id && !b.protected)
            {
                return Err(Error::Input(format!("Unknown or protected block {id}")));
            }
            if name == "keep" {
                if rev.plan.edits.iter().any(|op| op.block_id == id) {
                    return Err(Error::Input(
                        "Reset existing edits before marking a block as kept".into(),
                    ));
                }
                rev.kept.insert(id.into());
                return Ok(());
            }
            rev.kept.remove(id);
            rev.plan.edits.retain(|op| op.block_id != id);
        }
        "delete" => {
            let id = arg(args, "block");
            let n = number(args, "occurrence")?;
            let justification = arg(args, "justification");
            rev.kept.remove(id);
            rev.plan.edits.push(EditOp {
                block_id: id.into(),
                kind: "delete".into(),
                match_text: Some(arg(args, "match").into()),
                occurrence: (n > 0).then_some(n),
                reason: arg(args, "reason").into(),
                qualifier_justification: (!justification.is_empty()).then(|| justification.into()),
                start: None,
                end: None,
                expected: None,
                antecedent_source: None,
                replacement: String::new(),
            });
        }
        "apply" => {
            let raw: Value = read(Path::new(arg(args, "plan")))?;
            let ops: Vec<EditOp> = if raw.is_array() {
                serde_json::from_value(raw)?
            } else {
                let plan: EditPlan = serde_json::from_value(raw)?;
                edits::apply_plan(text, &plan)?;
                plan.edits
            };
            if arg(args, "policy") == "replace" {
                rev.plan.edits.clear();
            }
            let ids = ops.iter().map(|op| op.block_id.clone()).collect();
            merge(rev, ops, &ids);
        }
        "highlight" => {
            let specs: Vec<HighlightKeepSpec> = read(Path::new(arg(args, "highlights")))?;
            let plan = edits::compile_highlights(text, &specs)?;
            let ids = specs.iter().map(|s| s.block_id.clone()).collect();
            merge(rev, plan.edits, &ids);
        }
        _ => unreachable!(),
    }
    rev.plan = edits::apply_plan(text, &rev.plan)?.1.canonical_plan;
    rev.review = None;
    Ok(())
}

fn metrics(p: &Project, r: &ApplyReport) -> Value {
    json!({"words":r.original_words,"compressed_words":r.compressed_words,"retained_percent":r.retained_percent,
        "edit_count":r.edit_count,"kept":p.current.kept.len(),"glossary_count":p.current.glossary.len(),
        "source_sha256":r.source_sha256,"plan_sha256":r.plan_sha256,"output_sha256":r.output_sha256,
        "reviewed":p.current.review.is_some(),"caution_touches":r.caution_touches,
        "target":p.target,"max_words":p.max_words})
}

fn render_export(
    dir: &Path,
    name: &str,
    args: &ArgMatches,
    source: &str,
    candidate: &str,
    report: &ApplyReport,
    audit: &mut Value,
) -> Result<Value> {
    let draft = name == "draft-pdf";
    let format = if draft {
        "pdf"
    } else {
        name.trim_start_matches("export-")
    };
    let (style, mode) = if format == "md" {
        ("original", "compressed")
    } else if draft {
        (arg(args, "style"), "compressed")
    } else {
        (arg(args, "style"), arg(args, "mode"))
    };
    if !draft && mode == "compressed" && report.edit_count > 0 && audit["review"].is_null() {
        return Err(Error::Validation(
            "Submit a completed review before compressed export. Use draft-pdf for inspection."
                .into(),
        ));
    }
    let out = Path::new(arg(args, "output"));
    let sidecar = PathBuf::from(format!("{}.audit.json", out.display()));
    if out.symlink_metadata().is_ok() || sidecar.symlink_metadata().is_ok() {
        return Err(Error::Input(
            "Output or audit already exists. Use a new filename.".into(),
        ));
    }
    let mut manifest: StyleManifest = read(&dir.join("style_manifest.json"))?;
    if manifest.canonical_sha256 != report.source_sha256 {
        return Err(Error::Validation(
            "Style manifest belongs to a different source".into(),
        ));
    }
    manifest.assets_dir = Some(dir.join("assets").to_string_lossy().into_owned());
    let tmp = tempfile::tempdir_in(parent(out))?;
    let staged = tmp.path().join(format!("document.{format}"));
    let mut result = render::render_document(
        candidate,
        Some(source),
        Some(&report.canonical_plan),
        &manifest,
        &staged,
        format,
        style,
        mode,
    )?;
    if !result.verified {
        return Err(Error::Render("Output verification failed".into()));
    }
    result.output_path = out.to_string_lossy().into_owned();
    audit["render"] = json!(&result);
    audit["draft"] = json!(draft);
    let bytes = json_bytes(audit)?;
    // Link only a finished file. Never replace an existing output or audit.
    fs::hard_link(&staged, out)?;
    if let Err(e) = save(&sidecar, &bytes, false) {
        let _ = fs::remove_file(out);
        return Err(e);
    }
    Ok(json!({"render":result,"audit":sidecar,"draft":draft,"reviewed":!audit["review"].is_null()}))
}

pub fn run(name: &str, args: &ArgMatches) -> Result<Value> {
    let dir = Path::new(arg(args, "project"));
    if name == "init" {
        return init(dir, args);
    }
    let path = dir.join("state.json");
    // This inode is immutable across atomic state replacements.
    let mut lock = fs::File::open(dir.join("canonical.md"))?;
    lock.lock()?;
    let mut source = String::new();
    std::io::Read::read_to_string(&mut lock, &mut source)?;
    let mut p: Project = read(&path)?;
    if sha256_str(&source) != p.current.plan.source_sha256 {
        return Err(Error::Validation(
            "Canonical text changed. Re-import the source into a fresh workspace.".into(),
        ));
    }
    let current = &p.current;
    match name {
        "next" | "page" | "block" => {
            let mut done = current.kept.clone();
            done.extend(current.plan.edits.iter().map(|op| op.block_id.clone()));
            let page = if name == "page" {
                Some(number(args, "page")?)
            } else {
                None
            };
            let block = (name == "block").then(|| arg(args, "block"));
            let words = if name == "next" {
                number(args, "words")?
            } else {
                1200
            };
            let ctx = number(args, "context")?;
            if ctx > 50 {
                return Err(Error::Input("Context must be between 0 and 50".into()));
            }
            return Ok(json!(chunk::read_chunk(
                &source,
                page,
                None,
                block,
                name == "next",
                &done,
                words,
                ctx,
                &current.glossary
            )?));
        }
        "history" => {
            return Ok(json!({"history":p.history,"undo":p.undo.len(),"redo":p.redo.len()}))
        }
        "pages" => return Ok(json!(parser::build_inventory(&source).pages)),
        "inspect" => {
            return write_report(
                Path::new(arg(args, "output")),
                &parser::build_inventory(&source),
            )
        }
        "glossary" => {
            let query = arg(args, "query").to_lowercase();
            return Ok(json!(current
                .glossary
                .iter()
                .filter(|g| g.term.to_lowercase().contains(&query)
                    || g.definition.to_lowercase().contains(&query))
                .collect::<Vec<_>>()));
        }
        _ => {}
    }
    let mut new = current.clone();
    match name {
        "glossary-add" | "glossary-remove" => {
            let term = arg(args, "term").trim();
            let before = new.glossary.len();
            new.glossary
                .retain(|g| g.term.to_lowercase() != term.to_lowercase());
            if name == "glossary-add" {
                let definition = arg(args, "definition").trim();
                if term.is_empty() || definition.is_empty() {
                    return Err(Error::Input("Term and definition are required".into()));
                }
                new.glossary.push(GlossaryEntry {
                    term: term.into(),
                    definition: definition.into(),
                    first_page: number(args, "page")?,
                    block_id: None,
                });
            } else if before == new.glossary.len() {
                return Err(Error::Input("Unknown glossary term".into()));
            }
        }
        "undo" => {
            new = p
                .undo
                .pop()
                .ok_or_else(|| Error::Input("Nothing to undo".into()))?
        }
        "redo" => {
            new = p
                .redo
                .pop()
                .ok_or_else(|| Error::Input("Nothing to redo".into()))?
        }
        "keep" | "delete" | "apply" | "highlight" | "reset" => edit(name, args, &mut new, &source)?,
        "review-submit" => new.review = Some(read(Path::new(arg(args, "review")))?),
        _ => {}
    }
    let (candidate, report) = edits::apply_plan(&source, &new.plan)?;
    let checked = new
        .review
        .as_ref()
        .map(|r| review::validate_review(&source, &candidate, &report, r, p.target, p.max_words))
        .transpose()?;
    match name {
        "info" => return Ok(metrics(&p, &report)),
        "diff" => {
            let id = arg(args, "block");
            let blocks: Vec<_> = edits::build_block_diffs(&source, &report.canonical_plan)
                .into_iter()
                .filter(|b| {
                    if id == "all" {
                        b.changed
                    } else {
                        b.block_id == id
                    }
                })
                .collect();
            if blocks.is_empty() && id != "all" {
                return Err(Error::Input("No matching block".into()));
            }
            return Ok(json!({"blocks":blocks,"caution_touches":report.caution_touches}));
        }
        "review-template" => {
            return write_report(
                Path::new(arg(args, "output")),
                &review::generate_review_template(&report),
            )
        }
        "audit" | "export-pdf" | "draft-pdf" | "export-docx" | "export-md" | "export-html" => {
            let mut audit = json!({"report":report,"review":checked,"evidence":new.review,"glossary":new.glossary,"kept":new.kept,"target":p.target,"max_words":p.max_words});
            if checked.is_some() {
                audit["report"]["semantic_status"] = json!("reviewed");
            }
            if name == "audit" {
                return write_report(Path::new(arg(args, "output")), &audit);
            }
            return render_export(dir, name, args, &source, &candidate, &report, &mut audit);
        }
        _ => {}
    }
    let old = std::mem::replace(&mut p.current, new);
    if name == "undo" {
        p.redo.push(old);
    } else {
        if name != "redo" {
            p.redo.clear();
        }
        p.undo.push(old);
        if p.undo.len() > 30 {
            p.undo.remove(0);
        }
    }
    p.history.push(name.to_owned());
    if p.history.len() > 100 {
        p.history.remove(0);
    }
    save(&path, &json_bytes(&p)?, true)?;
    Ok(metrics(&p, &report))
}
