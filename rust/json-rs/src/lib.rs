//! Shared CPython-compatible CLI JSON rendering. Preserve insertion order,
//! two-space indentation and platform newlines. Callers decide whether to
//! append a newline to the resulting text.
#![forbid(unsafe_code)]
use serde_json::{Number, Value as V, json};

const EOL: &str = if cfg!(windows) { "\r\n" } else { "\n" };

pub fn number(n: &Number) -> String {
    // zmij chooses even at ties, as Python does. Its fixed notation includes
    // exponent -5, while Python switches to scientific notation there.
    let repr = n.to_string();
    if let Some(decimals) = repr.trim_start_matches('-').strip_prefix("0.0000") {
        let digits = decimals.trim_start_matches('0');
        if let Some((first, rest)) = digits.split_at_checked(1) {
            let sign = if repr.starts_with('-') { "-" } else { "" };
            let dot = if rest.is_empty() { "" } else { "." };
            return format!(
                "{sign}{first}{dot}{rest}e-{:02}",
                decimals.len() - digits.len() + 5
            );
        }
    }
    if let Some((m, power)) = repr.split_once('e')
        && let Ok(exp) = power.parse::<i32>()
    {
        return format!("{m}e{exp:+03}");
    }
    repr
}

fn pretty(value: &V, level: usize) -> String {
    let (open, close, parts): (_, _, Vec<_>) = match value {
        V::Number(n) => return number(n),
        V::Object(obj) => (
            '{',
            '}',
            obj.iter()
                .map(|(k, v)| format!("{}: {}", json!(k), pretty(v, level + 1)))
                .collect(),
        ),
        V::Array(arr) => ('[', ']', arr.iter().map(|v| pretty(v, level + 1)).collect()),
        _ => return value.to_string(),
    };
    if parts.is_empty() {
        return format!("{open}{close}");
    }
    let indent = "  ".repeat(level);
    let next = format!("{EOL}{indent}  ");
    format!(
        "{open}{next}{}{EOL}{indent}{close}",
        parts.join(&format!(",{next}"))
    )
}

pub fn dump_unicode(value: &V) -> String {
    pretty(value, 0)
}

/// CPython json.dumps(value, indent=2, ensure_ascii=True) as written to a
/// text file in the current OS. Includes native line endings, no final LF.
pub fn dump(value: &V) -> String {
    use std::fmt::Write;
    let mut out = String::new();
    for unit in pretty(value, 0).encode_utf16() {
        if unit < 127 {
            out.push(unit as u8 as char)
        } else {
            let _ = write!(out, "\\u{unit:04x}");
        }
    }
    out
}
