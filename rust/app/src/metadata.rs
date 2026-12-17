//! Native CLI boundary for probraw.metadata_viewer.inspect_file_metadata.
//! The C2PA reader is separate from both ExifTool and ProbRAW Proof. Never infer
//! that a C2PA manifest is absent, valid or invalid from either of those reports.
#![forbid(unsafe_code)]
use crate::{cli, tools::external_tool_path};
use chrono::{DateTime, Utc};
use proof_rs::port::{existing_proof_sidecar_path, verify_probraw_proof};
use qa_rs::port::{dump, dump_unicode, os_error, read_json};
use serde_json::{Value, json};
use std::{
    ffi::OsString,
    fs,
    io::{self, Read},
    path::{Component, Path, PathBuf},
    process::{Command, ExitCode, Stdio},
    time::Duration,
};
use wait_timeout::ChildExt;

const EOL: &str = if cfg!(windows) { "\r\n" } else { "\n" };

fn normalized(s: &str) -> PathBuf {
    let path = Path::new(s)
        .components()
        .filter(|c| *c != Component::CurDir)
        .collect::<PathBuf>();
    if path.as_os_str().is_empty() {
        ".".into()
    } else {
        path
    }
}

fn parse(args: &[OsString]) -> Option<(PathBuf, Option<PathBuf>, bool)> {
    let mut path = None;
    let mut output = None;
    let mut skip = false;
    let mut options = true;
    let mut it = args.iter();
    while let Some(arg) = it.next() {
        let s = arg.to_str()?;
        if options && s == "--" {
            options = false;
            continue;
        }
        if options && s == "--no-c2pa" {
            skip = true;
            continue;
        }
        if options && (s == "--out" || s.starts_with("--out=")) {
            let name = if let Some(v) = s.strip_prefix("--out=") {
                v
            } else {
                let value = it.next()?.to_str()?;
                if value.starts_with('-') && value != "-" {
                    return None;
                }
                value
            };
            output = (!name.is_empty()).then(|| normalized(name));
            continue;
        }
        if options && s.starts_with('-') && s != "-" {
            return None;
        }
        if path.replace(normalized(s)).is_some() {
            return None;
        }
    }
    Some((path?, output, skip))
}

fn file_payload(path: &Path, metadata: &fs::Metadata) -> Option<Value> {
    // datetime.fromtimestamp first rounds to the nearest microsecond.
    let time: DateTime<Utc> = metadata.modified().ok()?.into();
    let t = time.timestamp() as f64 + f64::from(time.timestamp_subsec_nanos()) / 1e9;
    let seconds = t.floor() as i64 + i64::from(((t - t.floor()) * 1e6).round_ties_even() == 1e6);
    let utc = DateTime::from_timestamp(seconds, 0)?
        .format("%Y-%m-%dT%H:%M:%SZ")
        .to_string();
    let ext = path
        .extension()
        .and_then(|e| e.to_str())
        .filter(|e| !e.is_empty())
        .map(|s| format!(".{}", s.to_lowercase()))
        .unwrap_or_default();
    Some(
        json!({"path":path,"basename":path.file_name().unwrap_or_default().to_str()?,"extension":ext,"size_bytes":metadata.len(),"modified_utc":utc}),
    )
}

use crate::cli::input_message as message;

fn proof(path: &Path) -> Option<Result<Value, String>> {
    let side = if path
        .extension()
        .is_some_and(|s| s.eq_ignore_ascii_case("json"))
    {
        path.to_owned()
    } else {
        existing_proof_sidecar_path(path.to_owned()).ok()?
    };
    if !side.try_exists().ok()? {
        return Some(Ok(json!({"status":"absent","proof_path":side})));
    }
    let raw = match read_json(&side) {
        Ok(data) => data,
        Err(e) => {
            return Some(Ok(
                json!({"status":"error","proof_path":side,"reason":format!("JSON no valido: {}",message(&e)?)}),
            ));
        }
    };
    if let Some(reason) = invalid_structure(&raw) {
        return Some(Err(reason));
    }
    inspect_proof(path, side, raw).map(Ok)
}

// Python catches JSON decoding failures inside read_probraw_proof_metadata.
// A valid JSON value of the wrong type fails later, at the command boundary.
fn invalid_structure(raw: &Value) -> Option<String> {
    let class = match raw {
        Value::Object(_) => {
            return match &raw["schema"] {
                Value::Array(_) => Some("unhashable type: 'list'".into()),
                Value::Object(_) => Some("unhashable type: 'dict'".into()),
                _ => None,
            };
        }
        Value::Array(_) => "list",
        Value::Null => "NoneType",
        Value::String(_) => "str",
        Value::Bool(_) => "bool",
        Value::Number(n) if n.is_f64() => "float",
        Value::Number(_) => "int",
    };
    Some(format!("'{class}' object has no attribute 'get'"))
}

fn inspect_proof(path: &Path, side: PathBuf, raw: Value) -> Option<Value> {
    if !matches!(
        raw["schema"].as_str(),
        Some(
            "org.probatia.probraw.proof.v1"
                | "org.probatia.nexoraw.proof.v1"
                | "org.probatia.iccraw.proof.v1"
        )
    ) {
        return Some(json!({"status":"not_probraw_proof","proof_path":side}));
    }
    let output = (side != path).then(|| path.to_owned());
    match verify_probraw_proof(side.clone(), output, None, None) {
        Ok(report) => Some(report),
        Err(e) => {
            let status = if e.starts_with("probraw.provenance.probraw_proof.ProbRawProofError: ") {
                "invalid"
            } else {
                "error"
            };
            Some(json!({"status":status,"proof_path":side,"reason":message(&e)?,"proof":raw}))
        }
    }
}

fn exif_failure(status: &str, reason: &str) -> Value {
    json!({"status":status,"reason":reason,"groups":{},"exif":{},"gps":{},"all":{}})
}

fn exif_report(output: &str, successful: bool) -> Option<Value> {
    if !successful {
        let text = output
            .trim_matches(|c: char| c.is_whitespace() || ('\u{001c}'..='\u{001f}').contains(&c));
        let index = text.char_indices().rev().nth(999).map_or(0, |(i, _)| i);
        return Some(exif_failure("error", &text[index..]));
    }
    let data: Value = match serde_json::from_str(output) {
        Ok(v) => v,
        Err(_) => {
            // The merged directory summary can start with a valid JSON
            // number followed by text. Python reports the next token.
            let mut docs = serde_json::Deserializer::from_str(output).into_iter::<Value>();
            if let Some(Ok(_)) = docs.next() {
                let rest = output
                    .get(docs.byte_offset()..)?
                    .trim_start_matches([' ', '\t', '\n', '\r']);
                let prefix = output.get(..output.len() - rest.len())?;
                let line = prefix.matches('\n').count() + 1;
                let column = prefix.rsplit('\n').next()?.chars().count() + 1;
                let offset = prefix.chars().count();
                return Some(exif_failure(
                    "error",
                    &format!(
                        "JSON exiftool no valido: Extra data: line {line} column {column} (char {offset})"
                    ),
                ));
            }
            // Perl startup warnings may precede ExifTool's JSON in the merged
            // stream. Match the reference's JSONDecodeError and keep no tags.
            let rest = output.trim_start_matches([' ', '\t', '\n', '\r']);
            if rest.starts_with(['{', '[', '"', '-'])
                || rest.starts_with(|c: char| c.is_ascii_digit())
            {
                return None;
            }
            let prefix = output.get(..output.len() - rest.len())?;
            let line = prefix.matches('\n').count() + 1;
            let column = prefix.rsplit('\n').next()?.chars().count() + 1;
            let offset = prefix.chars().count();
            let reason = format!(
                "JSON exiftool no valido: Expecting value: line {line} column {column} (char {offset})"
            );
            return Some(exif_failure("error", &reason));
        }
    };
    let raw = data
        .get(0)
        .filter(|v| v.is_object())
        .cloned()
        .unwrap_or_else(|| json!({}));
    let split = metadata_rs::port::exif_groups(raw.clone()).ok()?;
    Some(
        json!({"status":"ok","tool":"exiftool","groups":split["groups"],"exif":split["exif"],"gps":split["gps"],"all":raw}),
    )
}

fn exif(path: &Path) -> Option<Value> {
    let Some(tool) = external_tool_path("exiftool") else {
        return Some(exif_failure("unavailable", "exiftool no esta disponible"));
    };
    // Match stderr=STDOUT. Separate streams lose the original order of warnings.
    let (reader, writer) = io::pipe().ok()?;
    let mut command = Command::new(tool);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000);
    }
    let mut child = command
        .args(["-json", "-G", "-a", "-n", "--"])
        .arg(path)
        .stdin(Stdio::null())
        .stdout(writer.try_clone().ok()?)
        .stderr(writer)
        .spawn()
        .ok()?;
    drop(command);
    let drain = std::thread::spawn(move || {
        let mut bytes = Vec::new();
        reader
            .take(64 * 1024 * 1024 + 1)
            .read_to_end(&mut bytes)
            .ok()?;
        if bytes.len() > 64 * 1024 * 1024 {
            return None;
        }
        String::from_utf8(bytes).ok()
    });
    let status = match child.wait_timeout(Duration::from_secs(30)) {
        Ok(Some(s)) => s,
        result => {
            let _ = child.kill();
            let _ = child.wait();
            return result
                .ok()
                .map(|_| exif_failure("error", "exiftool agoto el tiempo de lectura"));
        }
    };
    let output = drain
        .join()
        .ok()??
        .replace("\r\n", "\n")
        .replace('\r', "\n");
    exif_report(&output, status.success())
}

fn write_error(path: &Path, e: io::Error) -> ExitCode {
    let detail =
        message(&os_error(path, io::Error::from(e.kind()))).unwrap_or_else(|| e.to_string());
    cli::error(&detail)
}

// The SDK emits action parameters from an unordered map. Even two Python
// reads of one signed file can disagree on their byte order. Do not sort or
// rewrite the store, including inactive manifests reported by the SDK.
fn c2pa_report(read: Result<Value, String>) -> Option<Value> {
    let store = match read {
        Err(reason) => {
            return Some(
                json!({"status":"absent_or_invalid","reason":reason,"manifest_store":null}),
            );
        }
        Ok(store) => store,
    };
    let active = metadata_rs::port::active_manifest(store.clone()).ok()?;
    let mut labels = Vec::new();
    if let Some(assertions) = active.get("assertions") {
        for item in assertions.as_array()? {
            if let Some(label) = item.get("label")
                && !label.is_null()
                && !label.as_str()?.is_empty()
            {
                labels.push(label);
            }
        }
    }
    let mut validation = json!([]);
    for source in [&store, &active] {
        let status = &source["validation_status"];
        if !status.is_null() && !status.as_array()?.is_empty() {
            validation = status.clone();
            break;
        }
    }
    Some(
        json!({"status":"ok","active_manifest_id":store["active_manifest"],
        "validation_status":validation,"signature_info":active["signature_info"],
        "assertion_labels":labels,"manifest_store":store}),
    )
}

/// Arguments follow the subcommand. None delegates before creating output.
pub fn run(args: &[OsString]) -> Option<ExitCode> {
    let (path, out, skip) = parse(args)?;
    if !path.try_exists().ok()? {
        return Some(cli::error(&format!(
            "Archivo no encontrado: {}",
            path.display()
        )));
    }
    let metadata = path.metadata().ok()?;
    if !metadata.is_file() && !metadata.is_dir() {
        return None;
    }
    let file = file_payload(&path, &metadata)?;
    let exif = exif(&path)?;
    // ExifTool reports FileAccessDate. Reading a JSON proof first can change it.
    let proof = match proof(&path)? {
        Ok(report) => report,
        Err(reason) => return Some(cli::error(&reason)),
    };
    let c2pa = if skip {
        json!({"status":"skipped"})
    } else {
        c2pa_report(crate::c2pa::read_manifest_store(&path)?)?
    };
    let payload = json!({"file":file,"exif_gps":exif,"probraw_proof":proof,"c2pa":c2pa});
    if let Some(dest) = out {
        let parent = dest.parent()?;
        if let Err(e) = fs::create_dir_all(parent) {
            return Some(write_error(parent, e));
        }
        if let Err(e) = fs::write(&dest, dump(&payload)) {
            return Some(write_error(&dest, e));
        }
    }
    print!("{}{EOL}", dump_unicode(&payload));
    Some(ExitCode::SUCCESS)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn exif_partition_and_error_channel() {
        let report = exif_report(
            r#"[{"EXIF:Make":"ñ","EXIF:GPSLatitude":20,"File:FileSize":31}]"#,
            true,
        )
        .unwrap();
        assert_eq!(report["gps"]["EXIF:GPSLatitude"], 20);
        assert_eq!(report["exif"], json!({"EXIF:Make":"ñ"}));
        assert_eq!(exif_report("warning\n[]", true).unwrap()["status"], "error");
        assert_eq!(exif_report(" \nerror\n", false).unwrap()["reason"], "error");
    }
    #[test]
    fn c2pa_uses_validation_status_from_the_active_manifest_if_needed() {
        let store = json!({"active_manifest":"X","manifests":{"X":{
            "assertions":[{"label":"red"},false,{"label":""},{"label":"blue"}],
            "validation_status":[{"code":"warning"}]
        }},"validation_status":[]});
        let report = c2pa_report(Ok(store.clone())).unwrap();
        assert_eq!(report["manifest_store"], store);
        assert_eq!(report["validation_status"], json!([{"code":"warning"}]));
        assert_eq!(report["assertion_labels"], json!(["red", "blue"]));
        let report = c2pa_report(Err("SDK error".into())).unwrap();
        assert_eq!(report["status"], "absent_or_invalid");
        assert_eq!(report["reason"], "SDK error");
    }

    #[test]
    fn directory_listing_has_the_reference_json_position() {
        let report =
            exif_report("    1 directories scanned\n    0 image files read\n", true).unwrap();
        assert_eq!(report["status"], "error");
        assert_eq!(
            report["reason"],
            "JSON exiftool no valido: Extra data: line 1 column 7 (char 6)"
        );
    }
    #[test]
    fn proof_type_errors_differ_from_parse_failures() {
        for (v, kind) in [
            (json!([]), "list"),
            (json!("test"), "str"),
            (json!(true), "bool"),
            (json!(null), "NoneType"),
            (json!(0.5), "float"),
            (json!(7), "int"),
        ] {
            assert_eq!(
                invalid_structure(&v).unwrap(),
                format!("'{kind}' object has no attribute 'get'")
            );
        }
        assert_eq!(
            invalid_structure(&json!({"schema":{}})).as_deref(),
            Some("unhashable type: 'dict'")
        );
        assert_eq!(invalid_structure(&json!({})), None);
    }

    #[test]
    fn sdk_parameter_order_is_not_normalized() {
        let store = json!({"active_manifest":"X","manifests":{
            "X":{"assertions":[{"label":"c2pa.actions.v2","data":{"actions":[{"parameters":{"z":1,"a":2}}]}}]},
            "other":{"actions":[{"parameters":{"b":1,"a":2}}]}
        }});
        let report = c2pa_report(Ok(store.clone())).unwrap();
        assert_eq!(dump(&report["manifest_store"]), dump(&store));
        assert_eq!(report["assertion_labels"], json!(["c2pa.actions.v2"]));
    }
}
