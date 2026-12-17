//! Path and JSON diagnostics for input files.
use super::{UNHANDLED, V};
use serde_json::json;
use std::fs;
use std::io::ErrorKind;
use std::path::Path;

pub fn os_error(path: &Path, e: std::io::Error) -> String {
    let (class, errno, reason) = match e.kind() {
        ErrorKind::NotFound => ("FileNotFoundError", 2, "No such file or directory"),
        ErrorKind::PermissionDenied if cfg!(windows) && path == Path::new("\\") => {
            ("FileNotFoundError", 2, "No such file or directory")
        }
        ErrorKind::PermissionDenied => ("PermissionError", 13, "Permission denied"),
        ErrorKind::IsADirectory => ("IsADirectoryError", 21, "Is a directory"),
        ErrorKind::AlreadyExists => ("FileExistsError", 17, "File exists"),
        ErrorKind::NotADirectory => ("NotADirectoryError", 20, "Not a directory"),
        _ => return UNHANDLED.into(),
    };
    let name = path.to_string_lossy();
    let q = if name.contains('\'') && !name.contains('"') {
        '"'
    } else {
        '\''
    };
    let repr = name
        .replace('\\', "\\\\")
        .replace(q, &format!("\\{q}"))
        .replace('\n', "\\n")
        .replace('\r', "\\r")
        .replace('\t', "\\t");
    let message = format!("[Errno {errno}] {reason}: {q}{repr}{q}");
    json!({"$error":{"type":class,"message":message,"args":[errno,reason],"filename":name}})
        .to_string()
}

fn json_error(s: &str, err: serde_json::Error) -> String {
    if s.starts_with('\u{feff}') || s.contains("NaN") || s.contains("Infinity") {
        return UNHANDLED.into();
    }
    // Serde columns are bytes. CPython counts Unicode code points.
    let reason = err.to_string();
    let kind = reason.split(" at line ").next().unwrap_or("");
    let offset = s
        .split_inclusive('\n')
        .take(err.line().saturating_sub(1))
        .map(str::len)
        .sum::<usize>();
    let (message, pos) = match kind {
        "EOF while parsing an object" if s.trim_end().ends_with(['{', ',']) => {
            ("Expecting property name enclosed in double quotes", s.len())
        }
        "EOF while parsing a value" => ("Expecting value", s.len()),
        "EOF while parsing a list" if s.trim_end().ends_with(['[', ',']) => {
            ("Expecting value", s.len())
        }
        "key must be a string" => (
            "Expecting property name enclosed in double quotes",
            offset + err.column().saturating_sub(1),
        ),
        "expected value" => ("Expecting value", offset + err.column().saturating_sub(1)),
        "trailing characters" => ("Extra data", offset + err.column().saturating_sub(1)),
        "expected `:`" => (
            "Expecting ':' delimiter",
            offset + err.column().saturating_sub(1),
        ),
        _ => return UNHANDLED.into(),
    };
    let Some(before) = s.get(..pos) else {
        return UNHANDLED.into();
    };
    let line = before.matches('\n').count() + 1;
    let col = before
        .rsplit('\n')
        .next()
        .map_or(1, |x| x.chars().count() + 1);
    format!(
        "json.decoder.JSONDecodeError: {message}: line {line} column {col} (char {})",
        before.chars().count()
    )
}

pub fn read(path: &Path) -> Result<V, String> {
    let s = fs::read_to_string(path).map_err(|e| os_error(path, e))?;
    let s = s.replace("\r\n", "\n").replace('\r', "\n");
    // CPython retains arbitrary precision integers. serde_json may silently
    // reclassify a large integer as a float. Decline before creating files.
    for token in s.split([' ', '\n', '\t', ',', ':', '[', ']', '{', '}']) {
        if token.len() >= 19
            && token
                .trim_start_matches('-')
                .bytes()
                .all(|b| b.is_ascii_digit())
            && token.parse::<i64>().is_err()
            && token.parse::<u64>().is_err()
        {
            return Err(UNHANDLED.into());
        }
    }
    serde_json::from_str(&s).map_err(|e| json_error(&s, e))
}
