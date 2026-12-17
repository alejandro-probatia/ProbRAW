#![forbid(unsafe_code)]
//! Sorted compact JSON and truth tests shared by Proof and C2PA.
use json_rs::number as python_number;
use serde_json::{Value, json};

pub fn compact(value: &Value, ascii: bool) -> String {
    match value {
        Value::Object(obj) => {
            let mut keys: Vec<_> = obj.keys().collect();
            keys.sort_unstable();
            let parts = keys
                .into_iter()
                .map(|k| format!("{}:{}", compact(&json!(k), ascii), compact(&obj[k], ascii)))
                .collect::<Vec<_>>();
            format!("{{{}}}", parts.join(","))
        }
        Value::Array(items) => {
            let parts = items
                .iter()
                .map(|item| compact(item, ascii))
                .collect::<Vec<_>>();
            format!("[{}]", parts.join(","))
        }
        Value::Number(n) => python_number(n),
        Value::String(_) if ascii => json_rs::dump(value),
        _ => value.to_string(),
    }
}

pub fn truthy(value: &Value) -> bool {
    match value {
        Value::Null => false,
        Value::Bool(b) => *b,
        Value::Number(n) => n.as_f64() != Some(0.0),
        Value::Array(arr) => !arr.is_empty(),
        Value::Object(obj) => !obj.is_empty(),
        Value::String(s) => !s.is_empty(),
    }
}
