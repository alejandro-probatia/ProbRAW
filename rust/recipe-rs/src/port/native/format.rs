//! Text codecs for the recipe fields, with Python-compatible scalar spelling.
use super::typename;
use serde_json::{Value, json};
use std::{fs, io, path::Path};
use yaml_rust2::scanner::{Scanner, TScalarStyle, Token, TokenType};

pub(super) fn suffix(path: &Path) -> String {
    let ext = path.extension().unwrap_or_default();
    ext.to_string_lossy().to_lowercase()
}

pub(super) fn quoted(s: &str) -> String {
    let double = s.contains('\'') && !s.contains('"');
    let quote = if double { '"' } else { '\'' };
    let escaped = s
        .replace('\\', "\\\\")
        .replace(quote, &format!("\\{quote}"))
        .replace('\n', "\\n")
        .replace('\r', "\\r")
        .replace('\t', "\\t");
    format!("{quote}{escaped}{quote}")
}

pub(super) fn file_error(path: &Path, e: io::Error) -> String {
    let (kind, code, reason) = match e.kind() {
        io::ErrorKind::NotFound => ("FileNotFoundError", 2, "No such file or directory"),
        io::ErrorKind::PermissionDenied if cfg!(windows) && path == Path::new("\\") => {
            ("FileNotFoundError", 2, "No such file or directory")
        }
        io::ErrorKind::PermissionDenied => ("PermissionError", 13, "Permission denied"),
        io::ErrorKind::IsADirectory => ("IsADirectoryError", 21, "Is a directory"),
        _ => return format!("OSError: {e}"),
    };
    let name = path.to_string_lossy();
    let msg = format!("[Errno {code}] {reason}: {}", quoted(&name));
    json!({"$error":{"type":kind,"message":msg,"args":[code,reason],"filename":name}}).to_string()
}

fn float(n: f64, yaml: bool) -> String {
    let raw = format!("{n:?}");
    let Some((m, e)) = raw.split_once('e') else {
        return raw;
    };
    let exp = e.parse::<i32>().unwrap_or_default();
    let suffix = if yaml && !m.contains('.') { ".0" } else { "" };
    format!("{m}{suffix}e{exp:+03}")
}

pub(super) fn string(v: &Value) -> String {
    match v {
        Value::Null => "None".into(),
        Value::Bool(true) => "True".into(),
        Value::Bool(false) => "False".into(),
        Value::String(s) => s.clone(),
        Value::Number(n) if n.is_f64() => n
            .as_f64()
            .map_or_else(|| n.to_string(), |f| float(f, false)),
        Value::Array(a) => format!("[{}]", a.iter().map(repr).collect::<Vec<_>>().join(", ")),
        Value::Object(m) => format!(
            "{{{}}}",
            m.iter()
                .map(|(k, v)| format!("{}: {}", quoted(k), repr(v)))
                .collect::<Vec<_>>()
                .join(", ")
        ),
        _ => v.to_string(),
    }
}

fn repr(v: &Value) -> String {
    v.as_str().map_or_else(|| string(v), quoted)
}

pub(super) fn mapping(raw: Value) -> Result<Value, String> {
    let mut out = json!({});
    let invalid = |i, n| {
        format!("ValueError: dictionary update sequence element #{i} has length {n}; 2 is required")
    };
    if raw.is_string() {
        return Err(invalid(0, 1));
    }
    let kind = typename(&raw);
    let items = raw
        .as_array()
        .ok_or_else(|| format!("TypeError: '{kind}' object is not iterable"))?;
    for (i, item) in items.iter().enumerate() {
        let name = format!("dictionary update sequence element #{i}");
        let fields = match item {
            Value::Array(a) => a.clone(),
            Value::String(s) => s.chars().map(|c| json!(c)).collect(),
            Value::Object(m) => m.keys().map(|s| json!(s)).collect(),
            _ => return Err(format!("TypeError: cannot convert {name} to a sequence")),
        };
        if fields.len() != 2 {
            return Err(invalid(i, fields.len()));
        }
        if let Some(k) = fields[0].as_str() {
            out[k] = fields[1].clone();
        }
    }
    Ok(out)
}

pub(super) fn parse_json(text: &str) -> Result<Value, String> {
    serde_json::from_str(text).map_err(|e| {
        let msg = e.to_string();
        let detail = msg.split(" at line").next().unwrap_or(&msg);
        let key = "Expecting property name enclosed in double quotes";
        let what = match detail {
            "EOF while parsing a value" | "EOF while parsing a list" => "Expecting value",
            "EOF while parsing an object" | "key must be a string" => key,
            "trailing characters" => "Extra data",
            "expected `:`" => "Expecting ':' delimiter",
            "expected `,` or `}`" | "expected `,` or `]`" => "Expecting ',' delimiter",
            "trailing comma" if text.trim_end().ends_with('}') => key,
            "trailing comma" | "expected value" => "Expecting value",
            _ => detail,
        };
        let line = e.line();
        let prior = text.split_inclusive('\n').take(line - 1);
        let start = prior.map(str::len).sum::<usize>();
        let end = if e.is_eof() {
            text.len()
        } else {
            start + e.column().saturating_sub(1)
        };
        let col = 1 + text.get(start..end).unwrap_or("").chars().count();
        let pos = text[..start].chars().count() + col - 1;
        format!("json.decoder.JSONDecodeError: {what}: line {line} column {col} (char {pos})")
    })
}

// PyYAML treats only plain YAML 1.1 boolean words as booleans. Scanner indices
// count characters, not bytes. Keep quoted words, comments and block scalars intact.
fn bool_word(s: &str) -> Option<&'static str> {
    match s {
        "yes" | "Yes" | "YES" | "on" | "On" | "ON" => Some("true"),
        "no" | "No" | "NO" | "off" | "Off" | "OFF" => Some("false"),
        _ => None,
    }
}

fn yaml_scalar(s: &str) -> Result<Option<String>, String> {
    if matches!(
        s.to_ascii_lowercase().as_str(),
        ".nan" | ".inf" | "-.inf" | "+.inf"
    ) {
        return Err(format!("ValueError: non-finite {s}"));
    }
    if s.len() > 1 && s.starts_with('0') && s.bytes().all(|b| b.is_ascii_digit()) {
        return Ok(Some(
            i64::from_str_radix(s, 8).map_or_else(|_| quoted(s), |n| n.to_string()),
        ));
    }
    if let Some((m, e)) = s.split_once(['e', 'E'])
        && (!m.contains('.') || !e.starts_with(['+', '-']))
        && s.parse::<f64>().is_ok()
    {
        return Ok(Some(quoted(s)));
    }
    Ok(bool_word(s).map(str::to_owned))
}

pub(super) fn parse_yaml(text: &str) -> Result<Value, String> {
    let text = text.strip_prefix('\u{feff}').unwrap_or(text);
    let mut doc = String::new();
    let mut chars = text.chars();
    let mut offset = 0;
    let mut tagged = false;
    for Token(mark, kind) in Scanner::new(text.chars()) {
        if let TokenType::Scalar(TScalarStyle::Plain, ref s) = kind
            && !tagged
            && let Some(value) = yaml_scalar(s)?
        {
            doc.extend(chars.by_ref().take(mark.index() - offset));
            chars.by_ref().take(s.len()).for_each(drop);
            doc.push_str(&value);
            offset = mark.index() + s.len();
        }
        tagged = matches!(kind, TokenType::Tag(..));
    }
    doc.extend(chars);
    let error = |e| format!("ValueError: {e}");
    if !doc.contains("<<") {
        return serde_yaml_ng::from_str(&doc).map_err(error);
    }
    let mut v: serde_yaml_ng::Value = serde_yaml_ng::from_str(&doc).map_err(error)?;
    v.apply_merge().map_err(error)?;
    serde_json::to_value(v).map_err(|e| e.to_string())
}

fn text(recipe: &Value, yaml: bool) -> Result<String, String> {
    use std::fmt::Write;
    let raw = if yaml {
        serde_yaml_ng::to_string(recipe).map_err(|e| e.to_string())?
    } else {
        serde_json::to_string_pretty(recipe).map_err(|e| e.to_string())?
    };
    let mut out = String::new();
    for line in raw.split_inclusive('\n') {
        let body = line.trim().trim_end_matches(',');
        let v = body
            .split_once(": ")
            .map_or(body.trim_start_matches("- "), |(_, v)| v);
        let inner = v.trim_matches('\'');
        let corrected = if yaml && inner != v && yaml_scalar(inner)?.as_deref() == Some(v) {
            Some(inner.to_string())
        } else if yaml && bool_word(v).is_some() {
            Some(quoted(v))
        } else if v.contains(['e', '.'])
            && let Ok(n) = v.parse::<f64>()
        {
            Some(float(n, yaml))
        } else {
            None
        };
        let mut line = line.to_string();
        if let (Some(repr), Some(i)) = (corrected, line.rfind(v)) {
            line.replace_range(i..i + v.len(), &repr);
        }
        if yaml {
            out.push_str(&line)
        } else {
            for u in line.encode_utf16() {
                if u < 127 {
                    out.push(u as u8 as char)
                } else {
                    let _ = write!(out, "\\u{u:04x}");
                }
            }
        }
    }
    Ok(if cfg!(windows) {
        out.replace('\n', "\r\n")
    } else {
        out
    })
}

/// Mirrors save_recipe for a loaded Recipe or a subset of its fields.
pub fn save_recipe(recipe: &Value, path: &Path) -> Result<(), String> {
    let mut ordered = super::defaults();
    for (k, v) in ordered.as_object_mut().into_iter().flatten() {
        if let Some(x) = recipe.get(k) {
            *v = x.clone()
        }
    }
    let data = text(&ordered, suffix(path) != "json")?;
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(|e| e.to_string())?;
    }
    fs::write(path, data).map_err(|e| e.to_string())
}
