#![forbid(unsafe_code)]
mod client;
mod project;

use clap::{Arg, ArgMatches, Command};
use docpress_core::{extract, model::DocPressError as Error};
use serde_json::{json, Value};
use std::path::Path;

const MANIFEST: &str = include_str!("../../../docpress.json");

// Keep the executable's flags and the Cli-craft contract in one place.
fn command(manifest: &Value) -> Command {
    let mut root = Command::new("docpress")
        .version("6.1.0")
        .about("DocPress · Extractive editing and review")
        .after_help("Use docpress schema [COMMAND] for typed flags. All 28 operations support --params JSON, --stdin, --dry-run, --fields and --max-bytes.")
        .arg(
            Arg::new("json")
                .long("json")
                .global(true)
                .action(clap::ArgAction::SetTrue)
                .help("JSON output (default for operations)"),
        )
        .subcommand(
            Command::new("setup")
                .about("Create docpress.json in this workspace without replacing existing files"),
        )
        .subcommand(Command::new("manifest").about("Print the embedded Cli-craft app manifest"));
    for (name, spec) in manifest["commands"].as_object().unwrap() {
        let mut cmd =
            Command::new(name.clone()).about(spec["summary"].as_str().unwrap().to_owned());
        for (key, param) in spec["params"].as_object().unwrap() {
            let mut arg = Arg::new(key.clone())
                .long(key.replace('_', "-"))
                .value_name(param["type"].as_str().unwrap().to_owned())
                .required(param["required"] == true);
            if let Some(default) = param["default"].as_str() {
                arg = arg.default_value(default.to_owned());
            }
            if let Some(choices) = param["allowed"].as_array() {
                let values = choices
                    .iter()
                    .map(|v| v.as_str().unwrap().to_owned())
                    .collect::<Vec<_>>();
                arg = arg.value_parser(clap::builder::PossibleValuesParser::new(values));
            }
            cmd = cmd.arg(arg);
        }
        root = root.subcommand(cmd);
    }
    root
}

fn run(name: &str, args: &ArgMatches, manifest: &Value) -> Result<Value, Error> {
    match name {
        "manifest" => Ok(manifest.clone()),
        "setup" => {
            let path = Path::new("docpress.json");
            if path.exists() {
                if std::fs::read(path)? != MANIFEST.as_bytes() {
                    return Err(Error::Input("docpress.json differs. Use a new workspace or compare with 'docpress manifest'.".into()));
                }
            } else {
                project::save(path, MANIFEST.as_bytes(), false)?;
            }
            Ok(json!({"manifest":path,"binary":"docpress","version":"6.1.0"}))
        }
        "capabilities" => Ok(extract::probe_capabilities()),
        _ => project::run(name, args),
    }
}

fn main() {
    let manifest: Value = serde_json::from_str(MANIFEST).unwrap();
    let args: Vec<_> = std::env::args().skip(1).collect();
    let first = args
        .iter()
        .find(|arg| arg.as_str() != "--json")
        .map(String::as_str);
    if !matches!(
        first,
        None | Some("setup" | "manifest" | "help" | "-V" | "--version")
    ) {
        client::main();
        return;
    }
    let mut cmd = command(&manifest);
    let args = cmd.get_matches_mut();
    let Some((name, sub)) = args.subcommand() else {
        cmd.print_help().unwrap();
        return;
    };
    match run(name, sub, &manifest) {
        Ok(value) => println!("{value}"),
        Err(err) => {
            eprintln!(
                "{}",
                json!({"status":err.status_tag(),"error":err.to_string()})
            );
            std::process::exit(err.exit_code());
        }
    }
}
