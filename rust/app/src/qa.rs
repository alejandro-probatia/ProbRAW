//! The CLI owns argparse compatibility, streams and file output.
//! The qa-rs library owns data conversion and report comparison.
use qa_rs::port::{UNHANDLED, compare_qa_reports, dump, os_error};
use serde_json::Value as V;
use std::ffi::OsString;
use std::fs;
use std::path::{Component, Path, PathBuf};

const EOL: &str = if cfg!(windows) { "\r\n" } else { "\n" };

fn normalized(s: &str) -> PathBuf {
    let path: PathBuf = Path::new(s)
        .components()
        .filter(|c| *c != Component::CurDir)
        .collect();
    if path.as_os_str().is_empty() {
        ".".into()
    } else {
        path
    }
}

fn error_code(msg: &str) -> Option<u8> {
    if msg == UNHANDLED {
        return None;
    }
    if let Ok(data) = serde_json::from_str::<V>(msg) {
        eprint!("ERROR: {}{EOL}", data["$error"]["message"].as_str()?);
    } else {
        eprint!("ERROR: {}{EOL}", msg.split_once(": ")?.1);
    }
    Some(2)
}

fn save(path: &Path, body: &str) -> Result<(), String> {
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(|e| os_error(parent, e))?;
    }
    fs::write(path, body).map_err(|e| os_error(path, e))
}

/// Arguments omit the command name. Leave argparse help and unsupported input
/// forms to the front door before writing anything.
pub fn run(args: &[OsString]) -> Option<u8> {
    let mut reports = vec![];
    let mut out = None;
    let mut iter = args.iter();
    let mut options = true;
    while let Some(arg) = iter.next() {
        let s = arg.to_str()?;
        if options && s == "--" {
            options = false;
            continue;
        }
        if options && s.starts_with('-') && s != "-" {
            let (name, value) = s.split_once('=').map_or((s, None), |(k, v)| (k, Some(v)));
            if !matches!(name, "--out" | "--ou" | "--o") {
                return None;
            }
            let dest = match value {
                Some(v) => v,
                None => {
                    let v = iter.next()?.to_str()?;
                    if v.starts_with('-') && v != "-" {
                        return None;
                    };
                    v
                }
            };
            out = (!dest.is_empty()).then(|| normalized(dest));
            if !reports.is_empty() && !iter.as_slice().is_empty() {
                return None;
            }
        } else {
            reports.push(normalized(s))
        }
    }
    if reports.is_empty() {
        return None;
    }
    let body = match compare_qa_reports(reports) {
        Ok(value) => dump(&value),
        Err(msg) => return error_code(&msg),
    };
    if let Some(path) = out
        && let Err(msg) = save(&path, &body)
    {
        return error_code(&msg).or_else(|| {
            eprint!("ERROR: {}{EOL}", path.display());
            Some(2)
        });
    }
    print!("{body}{EOL}");
    Some(0)
}
