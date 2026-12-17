//! Compare sessions as in src/probraw/qa_compare.py. Preserve insertion order
//! in every JSON object, and order the two sets of changed checks by ID.
#![forbid(unsafe_code)]

use serde_json::{Value as V, json};
use std::collections::BTreeSet;
use std::path::{Path, PathBuf};

mod input;
pub use input::{os_error, read as read_json};
pub use json_rs::{dump, dump_unicode, number as python_number};

const MEAN: &str = "validation_mean_delta_e2000";
const MAX: &str = "validation_max_delta_e2000";
pub const UNHANDLED: &str = "Unsupported Python value";

pub fn compare_qa_reports(report_paths: Vec<PathBuf>) -> Result<V, String> {
    if report_paths.len() < 2 {
        return Err(
            "RuntimeError: Se necesitan al menos dos reportes QA para comparar sesiones.".into(),
        );
    }
    let mut sessions = Vec::with_capacity(report_paths.len());
    let mut counts = json!({});
    for path in report_paths {
        let s = summary(&path, &input::read(&path)?)?;
        let key = s["status"].as_str().ok_or(UNHANDLED)?;
        counts[key] = json!(counts[key].as_u64().unwrap_or(0) + 1);
        sessions.push(s);
    }
    let base = &sessions[0];
    let changes = sessions[1..]
        .iter()
        .map(|s| delta(base, s))
        .collect::<Result<Vec<_>, _>>()?;
    let mut ranked: Vec<_> = sessions.iter().filter(|s| !s[MEAN].is_null()).collect();
    ranked.sort_by(|a, b| {
        a[MEAN]
            .as_f64()
            .partial_cmp(&b[MEAN].as_f64())
            .unwrap_or(std::cmp::Ordering::Equal)
    });
    Ok(json!({
        "report_count":sessions.len(),
        "baseline_report":base["report_path"],
        "status_counts":counts,
        "best_validation_mean_delta_e2000":ranked.first(),
        "worst_validation_mean_delta_e2000":ranked.last(),
        "sessions":sessions,
        "deltas_vs_baseline":changes,
    }))
}

fn array(value: &V) -> &[V] {
    value.as_array().map_or(&[], Vec::as_slice)
}

fn type_name(v: &V) -> &'static str {
    match v {
        V::Array(_) => "list",
        V::Object(_) => "dict",
        V::String(_) => "str",
        V::Bool(_) => "bool",
        V::Number(n) if n.is_f64() => "float",
        V::Number(_) => "int",
        V::Null => "NoneType",
    }
}

fn text(value: &V, default: &str) -> Result<String, String> {
    Ok(match value {
        V::String(s) if !s.is_empty() => s.clone(),
        V::Bool(true) => "True".into(),
        V::Number(n) if n.as_f64() != Some(0.) => python_number(n),
        V::Array(a) if !a.is_empty() => return Err(UNHANDLED.into()),
        V::Object(o) if !o.is_empty() => return Err(UNHANDLED.into()),
        _ => default.into(),
    })
}

fn capture_count(v: &V) -> Result<usize, String> {
    match v {
        V::Array(a) => Ok(a.len()),
        V::String(s) => Ok(s.chars().count()),
        V::Object(o) => Ok(o.len()),
        V::Null | V::Bool(false) => Ok(0),
        _ if v.as_f64() == Some(0.) => Ok(0),
        _ => Err(format!(
            "TypeError: object of type '{}' has no len()",
            type_name(v)
        )),
    }
}

fn number(value: &V) -> Result<Option<f64>, String> {
    let converted = match value {
        V::Bool(b) => Some(f64::from(*b)),
        V::String(s) => {
            let s = s.trim();
            if !s.is_ascii() || s.contains('_') {
                return Err(UNHANDLED.into());
            }
            s.parse::<f64>().ok()
        }
        _ => value.as_f64(),
    };
    if converted.is_some_and(|n| !n.is_finite()) {
        return Err(UNHANDLED.into());
    }
    Ok(converted)
}

fn capture_quality(v: &V) -> Result<V, String> {
    let mut q = &v["validation_capture_quality"];
    if !q.is_object() {
        q = &v["training_capture_quality"]
    }
    if !q.is_object() {
        return Ok(json!({}));
    }
    let mut result = json!({"capture_count":q["capture_count"]});
    for field in [
        "min_brightest_neutral_luma",
        "min_median_luma",
        "max_neutral_density_spread_ev",
        "max_neutral_illumination_gradient_ev",
    ] {
        result[field] = json!(number(&q[field])?);
    }
    Ok(result)
}

fn patch_ids(v: &V) -> Result<Vec<String>, String> {
    let mut ids = vec![];
    for patch in array(v) {
        let id = text(&patch["patch_id"], "")?;
        if !id.is_empty() {
            ids.push(id)
        }
    }
    Ok(ids)
}

fn summary(path: &Path, v: &V) -> Result<V, String> {
    if !v.is_object() {
        return Err(format!(
            "AttributeError: '{}' object has no attribute 'get'",
            type_name(v)
        ));
    }
    let parent = path
        .parent()
        .and_then(|p| p.components().next_back())
        .and_then(|p| match p {
            std::path::Component::Normal(part) => part.to_str(),
            std::path::Component::ParentDir => Some(".."),
            _ => None,
        });
    let stem = if path.extension().is_some_and(|e| e.is_empty()) {
        path.file_name()
    } else {
        path.file_stem()
    }
    .and_then(|s| s.to_str())
    .ok_or(UNHANDLED)?;
    let label = parent.map_or_else(|| stem.to_string(), |p| format!("{p}/{stem}"));
    let mut failed = vec![];
    for c in array(&v["checks"]).iter().filter(|c| c["passed"] == false) {
        failed.push(json!({"id":text(&c["id"],"")?,"severity":text(&c["severity"],"warning")?}));
    }
    let count = |kind: &str| failed.iter().filter(|c| c["severity"] == kind).count();
    let mut patches = vec![];
    for p in array(&v["validation_worst_patches"])
        .iter()
        .take(5)
        .filter(|p| p.is_object())
    {
        patches.push(
            json!({"patch_id":text(&p["patch_id"],"")?,"delta_e2000":number(&p["delta_e2000"])?}),
        );
    }
    let training = &v["training_error_summary"];
    let validation = &v["validation_error_summary"];
    Ok(json!({
        "report_path":path,
        "label":label,
        "status":text(&v["status"],"unknown")?,
        "training_capture_count":capture_count(&v["training_captures"])?,
        "validation_capture_count":capture_count(&v["validation_captures"])?,
        "training_mean_delta_e2000":number(&training["mean_delta_e2000"])?,
        "training_max_delta_e2000":number(&training["max_delta_e2000"])?,
        "validation_mean_delta_e2000":number(&validation["mean_delta_e2000"])?,
        "validation_max_delta_e2000":number(&validation["max_delta_e2000"])?,
        "validation_p95_delta_e2000":number(&validation["p95_delta_e2000"])?,
        "failed_checks":failed,
        "failed_error_count":count("error"),
        "failed_warning_count":count("warning"),
        "training_patch_outliers":patch_ids(&v["training_patch_outliers"])?,
        "validation_patch_outliers":patch_ids(&v["validation_patch_outliers"])?,
        "worst_validation_patches":patches,
        "capture_quality":capture_quality(v)?,
    }))
}

fn check_ids(s: &V) -> BTreeSet<&str> {
    array(&s["failed_checks"])
        .iter()
        .filter_map(|v| v["id"].as_str())
        .filter(|s| !s.is_empty())
        .collect()
}

fn delta(base: &V, s: &V) -> Result<V, String> {
    let before = check_ids(base);
    let after = check_ids(s);
    let diff = |key: &str| {
        let d = s[key].as_f64().zip(base[key].as_f64()).map(|(a, b)| a - b);
        if d.is_some_and(|x| !x.is_finite()) {
            return Err(UNHANDLED);
        }
        Ok(d)
    };
    let count = |key: &str| Some(s[key].as_i64()? - base[key].as_i64()?);
    Ok(json!({
        "report_path":s["report_path"], "label":s["label"],
        "status_changed":s["status"]!=base["status"],
        "status_delta":{"from":base["status"],"to":s["status"]},
        "validation_mean_delta_e2000_delta":diff(MEAN)?,
        "validation_max_delta_e2000_delta":diff(MAX)?,
        "failed_warning_count_delta":count("failed_warning_count"),
        "failed_error_count_delta":count("failed_error_count"),
        "new_failed_checks":after.difference(&before).collect::<Vec<_>>(),
        "resolved_failed_checks":before.difference(&after).collect::<Vec<_>>(),
    }))
}
