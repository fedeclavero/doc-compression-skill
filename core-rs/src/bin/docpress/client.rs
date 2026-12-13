#![forbid(unsafe_code)]
//! Adapted from Cli-craft 0.2 (Apache-2.0). Dispatch into the linked Rust
//! engine, without spawning another executable or requiring a local manifest.
use serde_json::{json, Value};
use std::path::Path;
use std::{collections::BTreeMap, env, io::Read};

const NAME: &str = "docpress";
type Error = (i32, String);
type Result<T> = std::result::Result<T, Error>;
fn invalid(s: &str) -> Error {
    (3, s.into())
}
fn failure(s: &str) -> Error {
    (1, s.into())
}
fn string(v: &Value) -> &str {
    v.as_str().unwrap_or_default()
}
fn text(v: &Value) -> String {
    if let Some(s) = v.as_str() {
        s.to_owned()
    } else {
        v.to_string()
    }
}
fn catalog() -> Result<Value> {
    serde_json::from_str(include_str!("../../../commands.json"))
        .map_err(|_| failure("invalid embedded catalog"))
}
fn redact(v: &mut Value) {
    match v {
        Value::Object(obj) => {
            for (k, x) in obj {
                let key = k.to_ascii_lowercase();
                if [
                    "secret",
                    "token",
                    "password",
                    "authorization",
                    "api_key",
                    "api-key",
                    "apikey",
                    "credential",
                    "cookie",
                ]
                .iter()
                .any(|s| key.contains(s))
                    || key == "key"
                {
                    *x = json!("[REDACTED]");
                } else {
                    redact(x);
                }
            }
        }
        Value::Array(a) => a.iter_mut().for_each(redact),
        _ => {}
    }
}

#[derive(Default)]
struct Options {
    flags: BTreeMap<String, String>,
    rest: Vec<String>,
    dry: bool,
    yes: bool,
    help: bool,
    describe: bool,
    fields: Option<String>,
    bytes: Option<usize>,
    page: Option<usize>,
    offset: usize,
    params: Option<String>,
    stdin: bool,
}

fn parse(args: Vec<String>) -> Result<(String, Options)> {
    let mut opts = Options::default();
    let mut cmd = vec![];
    let mut iter = args.into_iter();
    while let Some(arg) = iter.next() {
        let (key, inline) = arg
            .split_once('=')
            .map_or((arg.as_str(), None), |(k, v)| (k, Some(v)));
        let mut value = || {
            inline
                .map(String::from)
                .or_else(|| iter.next().filter(|v| !v.starts_with("--")))
                .ok_or_else(|| {
                    (
                        2,
                        format!("missing value for {key} (use = for values starting with --)"),
                    )
                })
        };
        if inline.is_some()
            && matches!(
                key,
                "--json"
                    | "--dry-run"
                    | "--yes"
                    | "--describe"
                    | "--stdin"
                    | "--no-input"
                    | "--help"
                    | "--version"
            )
        {
            return Err((2, format!("unexpected value for {key}")));
        }
        match key {
            "--" => {
                opts.rest = iter.collect();
                break;
            }
            "--json" | "--no-input" => {}
            "--dry-run" => opts.dry = true,
            "--yes" => opts.yes = true,
            "--help" | "-h" => opts.help = true,
            "--describe" => opts.describe = true,
            "--version" | "-V" => cmd.push("version".into()),
            "--fields" => opts.fields = Some(value()?),
            "--max-bytes" => {
                opts.bytes = Some(
                    value()?
                        .parse()
                        .map_err(|_| invalid("invalid byte limit"))?,
                )
            }
            "--page-size" => {
                opts.page = Some(value()?.parse().map_err(|_| invalid("invalid page size"))?)
            }
            "--offset" => opts.offset = value()?.parse().map_err(|_| invalid("invalid offset"))?,
            "--params" => opts.params = Some(value()?),
            "--stdin" => opts.stdin = true,
            _ if key.starts_with("--") => {
                if opts
                    .flags
                    .insert(key[2..].replace('_', "-"), value()?)
                    .is_some()
                {
                    return Err(invalid("duplicate option"));
                }
            }
            _ if key.starts_with('-') => return Err((2, "unknown option".into())),
            _ => cmd.push(arg),
        }
    }
    Ok((cmd.join(" "), opts))
}

fn input(op: &Value, opts: &Options) -> Result<Value> {
    if op["passthrough"] != true && !opts.rest.is_empty() {
        return Err(invalid("unexpected trailing arguments"));
    }
    if (opts.stdin as usize + opts.params.is_some() as usize + (!opts.flags.is_empty()) as usize)
        > 1
    {
        return Err(invalid("choose flags, --params or --stdin"));
    }
    let mut params = if opts.stdin {
        let mut data = Vec::new();
        std::io::stdin()
            .take(16777217)
            .read_to_end(&mut data)
            .map_err(|_| failure("stdin read failed"))?;
        if data.len() > 16777216 {
            return Err(invalid("stdin exceeds 16 MiB"));
        }
        serde_json::from_slice(&data).map_err(|_| invalid("expected JSON on stdin"))?
    } else if let Some(s) = &opts.params {
        serde_json::from_str(s).map_err(|_| invalid("expected JSON parameters"))?
    } else {
        json!({})
    };
    if !params.is_object() {
        return Err(invalid("expected a JSON object"));
    }
    for (flag, raw) in &opts.flags {
        let key = op["flags"]
            .get(flag)
            .and_then(Value::as_str)
            .ok_or_else(|| (2, format!("unknown option --{flag}")))?;
        let ty = &op["input_schema"]["properties"][key]["type"];
        params[key] =
            if ty == "string" || ty.as_array().is_some_and(|a| a.contains(&json!("string"))) {
                json!(raw)
            } else if ty.is_null() {
                serde_json::from_str(raw).unwrap_or_else(|_| json!(raw))
            } else {
                serde_json::from_str(raw).map_err(|_| invalid(&format!("--{flag} expects {ty}")))?
            };
    }
    if let Some(defaults) = op["defaults"].as_object() {
        for (k, v) in defaults {
            if params.get(k).is_none() {
                params[k] = v.clone();
            }
        }
    }
    // The app manifest contains only scalar inputs. Preserve their JSON types
    // until validation is complete, then bind to the existing engine arguments.
    let props = &op["input_schema"]["properties"];
    for (key, value) in params.as_object().unwrap() {
        let p = &props[key];
        let valid = match string(&p["type"]) {
            "integer" => value.is_u64(),
            "number" => value.is_number(),
            "string" => value.is_string(),
            "boolean" => value.is_boolean(),
            _ => false,
        };
        if !valid
            || p["enum"]
                .as_array()
                .is_some_and(|choices| !choices.contains(value))
        {
            return Err(invalid(
                "invalid parameter or value. Check docpress schema COMMAND",
            ));
        }
    }
    for key in op["input_schema"]["required"].as_array().unwrap() {
        if params.get(string(key)).is_none() {
            return Err(invalid(&format!("missing --{}", string(key))));
        }
    }
    if let Some(target) = params["target"].as_f64() {
        if !(0.0..=100.0).contains(&target) {
            return Err(invalid("target must be between 0 and 100"));
        }
    }
    for key in op["paths"].as_array().unwrap() {
        if let Some(value) = params.get(string(key)) {
            let name = string(value);
            if name.is_empty()
                || name.chars().any(char::is_control)
                || Path::new(name)
                    .components()
                    .any(|c| matches!(c, std::path::Component::ParentDir))
            {
                return Err(invalid("unsafe file path"));
            }
        }
    }
    Ok(params)
}
fn descriptor(op: &Value) -> Value {
    json!({"command":op["command"],"summary":op["summary"],"input_schema":op["input_schema"],"flags":op["flags"],"destructive":op["destructive"]==true,"passthrough":op["passthrough"]==true})
}

fn execute(cmd: &str, opts: &Options) -> Result<Option<Value>> {
    let data = catalog()?;
    let ops = data["commands"]
        .as_array()
        .ok_or_else(|| failure("missing commands"))?;
    let schema = cmd == "schema" || cmd.starts_with("schema ") || opts.describe;
    let path = cmd
        .strip_prefix("schema ")
        .unwrap_or(if cmd == "schema" { "" } else { cmd });
    if path == "version" {
        return Ok(Some(
            json!({"name":NAME,"version":"6.1.0","schema_version":"1"}),
        ));
    }
    if path.is_empty() || opts.help {
        let list: Vec<_> = ops
            .iter()
            .filter(|op| {
                let name = string(&op["command"]);
                path.is_empty() || name == path || name.starts_with(&format!("{path} "))
            })
            .collect();
        if list.is_empty() {
            return Err((2, "unknown command".into()));
        }
        if schema && path.is_empty() {
            let items:Vec<_>=list.iter().map(|op|json!({"command":op["command"],"summary":op["summary"],"destructive":op["destructive"]==true})).collect();
            return Ok(Some(json!(items)));
        }
        println!(
            "{NAME} <command> [options]\n  schema [command]    Inspect commands and typed flags\n  version             Show version\n  setup | manifest    Optional legacy manifest"
        );
        for op in list {
            println!("  {:20} {}", string(&op["command"]), string(&op["summary"]));
            if path == string(&op["command"]) {
                if let Some(flags) = op["flags"].as_object() {
                    for (f, key) in flags {
                        let k = string(key);
                        let required = op["input_schema"]["required"]
                            .as_array()
                            .is_some_and(|r| r.contains(key));
                        println!(
                            "    --{f} <{}> {}",
                            text(&op["input_schema"]["properties"][k]["type"]),
                            if required { "required" } else { "" }
                        );
                    }
                }
                if op["passthrough"] == true {
                    println!("    -- <backend arguments>");
                }
            }
        }
        println!(
            "Options: --json --describe --params JSON --stdin --dry-run --yes --fields a,b --page-size N --offset N --max-bytes N"
        );
        return Ok(None);
    }
    let op = ops
        .iter()
        .find(|o| o["command"] == path)
        .ok_or_else(|| (2, format!("unknown command, run {NAME} schema")))?;
    if schema {
        return Ok(Some(descriptor(op)));
    }
    let params = input(op, opts)?;
    if op["destructive"] == true && !opts.dry && !opts.yes {
        return Err(invalid("destructive command requires --yes"));
    }
    if opts.dry {
        let mut plan =
            json!({"dry_run":true,"command":path,"backend":data["backend"],"params":params});
        redact(&mut plan);
        return Ok(Some(plan));
    }
    let manifest: Value =
        serde_json::from_str(super::MANIFEST).map_err(|_| failure("invalid embedded manifest"))?;
    let mut argv = vec![NAME.to_owned(), path.to_owned()];
    for (key, v) in params.as_object().unwrap() {
        argv.push(format!("--{}={}", key.replace('_', "-"), text(v)));
    }
    let matches = super::command(&manifest)
        .try_get_matches_from(argv)
        .map_err(|_| invalid("invalid arguments. Run docpress schema COMMAND"))?;
    let sub = matches
        .subcommand_matches(path)
        .ok_or_else(|| failure("command not found"))?;
    let mut result =
        super::run(path, sub, &manifest).map_err(|e| (e.exit_code(), e.to_string()))?;
    if let Some(verify) = op["verify_output"].as_object() {
        let file = string(&params[string(&verify["param"])]);
        let bytes = check_file(file, string(&verify["expected_magic"]))?;
        if env::args_os()
            .next()
            .as_deref()
            .and_then(|arg| Path::new(arg).file_stem())
            .is_some_and(|n| n.eq_ignore_ascii_case("docpress-cli"))
        {
            result = json!({"path":file,"bytes":bytes,"result":result});
        } else if let Some(obj) = result.as_object_mut() {
            obj.insert("bytes".into(), json!(bytes));
            obj.insert("path".into(), json!(file));
        }
    }
    Ok(Some(result))
}
fn output(mut v: Value, opts: &Options) -> Result<String> {
    if let Some(a) = v.as_array_mut() {
        let size = opts.page.unwrap_or(a.len());
        *a = std::mem::take(a)
            .into_iter()
            .skip(opts.offset)
            .take(size)
            .collect();
    }
    if let Some(fields) = &opts.fields {
        let project = |item: &mut Value| -> Result<()> {
            let obj = item
                .as_object_mut()
                .ok_or_else(|| invalid("field selection needs an object"))?;
            if fields.split(',').any(|f| !obj.contains_key(f)) {
                return Err(invalid("unknown field"));
            }
            obj.retain(|k, _| fields.split(',').any(|f| f == k));
            Ok(())
        };
        if let Some(a) = v.as_array_mut() {
            for x in a {
                project(x)?
            }
        } else {
            project(&mut v)?
        }
    }
    let out = v.to_string();
    if opts.bytes.is_some_and(|n| out.len() > n) {
        return Ok(json!({"truncated":true,"bytes":out.len(),"hint":"narrow --fields or increase --max-bytes"}).to_string());
    }
    Ok(out)
}
fn start() -> Result<()> {
    let (cmd, opts) = parse(env::args().skip(1).collect())?;
    if let Some(v) = execute(&cmd, &opts)? {
        use std::io::Write;
        let _ = writeln!(std::io::stdout().lock(), "{}", output(v, &opts)?);
    }
    Ok(())
}
pub(super) fn main() {
    if let Err((code, message)) = start() {
        eprintln!(
            "{}",
            json!({"ok":false,"error":{"code":code,"message":message,"retryable":code==5,"recovery_hint":format!("{NAME} schema")}})
        );
        std::process::exit(code)
    }
}

fn check_file(path: &str, kind: &str) -> Result<u64> {
    let file = std::fs::File::open(path).map_err(|_| failure("missing output file"))?;
    let size = file
        .metadata()
        .map_err(|_| failure("missing output metadata"))?
        .len();
    let mut head = vec![];
    file.take(512)
        .read_to_end(&mut head)
        .map_err(|_| failure("unreadable output"))?;
    let valid = match kind {
        "png" => head.starts_with(b"\x89PNG\r\n\x1a\n"),
        "pdf" => head.starts_with(b"%PDF-"),
        "zip" => head.starts_with(b"PK\x03\x04"),
        "jpeg" | "jpg" => head.starts_with(b"\xff\xd8\xff"),
        "gif" => head.starts_with(b"GIF8"),
        "svg" => String::from_utf8_lossy(&head).contains("<svg"),
        "webp" => head.starts_with(b"RIFF") && head.get(8..12) == Some(b"WEBP"),
        "blend" => head.starts_with(b"ADAPTER"),
        _ => false,
    };
    if !valid {
        return Err(failure("unexpected output format"));
    }
    Ok(size)
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn every_command_has_a_valid_contract() {
        let data = catalog().unwrap();
        let ops = data["commands"].as_array().unwrap();
        assert!(!ops.is_empty());
        for op in ops {
            let cmd = string(&op["command"]);
            assert_eq!(
                execute(&format!("schema {cmd}"), &Options::default())
                    .unwrap()
                    .unwrap()["command"],
                cmd
            );
            let mut opts = Options::default();
            opts.flags.insert("unknown!flag".into(), "x".into());
            assert!(input(op, &opts).is_err());
        }
    }
    #[test]
    fn fields_and_secrets() {
        let mut v = json!([{"token":"secret","id":1}]);
        redact(&mut v);
        assert_eq!(v[0]["token"], "[REDACTED]");
        assert_eq!(
            output(
                v,
                &Options {
                    fields: Some("id".into()),
                    ..Default::default()
                }
            )
            .unwrap(),
            r#"[{"id":1}]"#
        );
    }
}
