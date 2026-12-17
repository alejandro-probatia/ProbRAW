//! Hardware fingerprint and thread budgeting in probraw.performance.
#![forbid(unsafe_code)]

use serde::{Deserialize, Serialize};
use serde_json::{Value as V, json};
use sha2::{Digest, Sha256};
use std::fmt::Write;

pub const MODE: &str = "PROBRAW_PERFORMANCE_MODE";
const NATIVE: &str = "PROBRAW_NATIVE_THREADS";
const OPENCV: &str = "PROBRAW_OPENCV_THREADS";
const BATCH: &str = "PROBRAW_BATCH_NATIVE_THREADS";
const BLAS: &str = "PROBRAW_BLAS_THREADS";
const GIB: f64 = 1073741824.0;

fn usable(count: i64, affinity: i64) -> i64 {
    if affinity == 0 {
        count.max(1)
    } else {
        affinity.max(1)
    }
}

fn fingerprint(cpus: i64, memory: Option<f64>, fields: [&str; 4]) -> String {
    let [arch, model, machine, processor] = fields.map(|s| json!(s));
    let gib = memory.unwrap_or_default().round_ties_even() as i64;
    // json.dumps(sort_keys=True) preserves one space after every colon
    // and comma, and spells supplementary characters as UTF-16 pairs.
    let raw = format!(
        r#"{{"architecture": {arch}, "cpu_model": {model}, "machine": {machine}, "memory_gib": {gib}, "processor": {processor}, "usable_cpus": {cpus}}}"#
    );
    let mut ascii = String::with_capacity(raw.len());
    for unit in raw.encode_utf16() {
        if unit < 127 {
            ascii.push(unit as u8 as char)
        } else {
            let _ = write!(ascii, "\\u{unit:04x}");
        }
    }
    format!("{:x}", Sha256::digest(ascii.as_bytes()))
}

pub fn signature(
    cpu_count: i64,
    affinity_count: i64,
    memory_bytes: i64,
    architecture: String,
    machine: String,
    processor: String,
    cpu_model: String,
) -> Result<String, String> {
    let memory = (memory_bytes != -1).then_some(memory_bytes as f64 / GIB);
    Ok(fingerprint(
        usable(cpu_count, affinity_count),
        memory,
        [&architecture, &cpu_model, &machine, &processor],
    ))
}

#[derive(Clone, Copy, Default, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
enum Mode {
    #[serde(alias = "safe", alias = "low")]
    Conservative,
    #[default]
    Balanced,
    #[serde(alias = "fast", alias = "high")]
    Aggressive,
}

fn memory_cap(gib: Option<f64>, mode: Mode) -> i64 {
    let caps = match mode {
        Mode::Conservative => [6, 1, 2, 4, 6, 8, 12],
        Mode::Aggressive => [12, 1, 2, 6, 8, 14, 16],
        Mode::Balanced => [12, 1, 2, 6, 8, 10, 12],
    };
    let Some(x) = gib else { return caps[0] };
    let bounds = [6.0, 10.0, 16.0, 32.0, 64.0];
    caps[1 + bounds.partition_point(|&n| x >= n)]
}

fn positive(value: &V, fallback: i64) -> i64 {
    let raw = value.as_str().unwrap_or("").trim();
    for (i, _) in raw.match_indices('_') {
        let digit = |j| raw.as_bytes().get(j).is_some_and(u8::is_ascii_digit);
        if i == 0 || !digit(i - 1) || !digit(i + 1) {
            return fallback;
        }
    }
    raw.replace('_', "")
        .parse::<i64>()
        .unwrap_or(fallback)
        .max(1)
}

pub fn environment(policy: &V) -> V {
    let native = policy["native_threads"].to_string();
    let blas = policy["blas_threads"].to_string();
    json!({
        "OMP_NUM_THREADS":native,"OPENBLAS_NUM_THREADS":blas,
        "MKL_NUM_THREADS":blas,"NUMEXPR_NUM_THREADS":blas,
        (NATIVE):native,(OPENCV):policy["opencv_threads"].to_string(),
        (BATCH):policy["batch_native_threads"].to_string(),(BLAS):blas
    })
}

pub fn policy(hw: &V, mode: &str, env: &V) -> V {
    let cpu = |k: &str| hw[k].as_i64().unwrap_or_default();
    let cpus = usable(cpu("cpu_count"), cpu("affinity_count"));
    let memory = hw["total_memory_bytes"].as_f64().map(|n| n / GIB);
    let names = ["architecture", "cpu_model", "machine", "processor"];
    let hash = fingerprint(cpus, memory, names.map(|k| hw[k].as_str().unwrap_or("")));
    let mode = if mode.is_empty() {
        env[MODE].as_str().unwrap_or("")
    } else {
        mode
    };
    let mode: Mode =
        serde_json::from_value(json!(mode.trim().to_ascii_lowercase())).unwrap_or_default();
    let (factor, cap) = match mode {
        Mode::Conservative => (0.5, 6),
        Mode::Aggressive => (0.85, 16),
        Mode::Balanced => (0.65, 12),
    };
    let memory_limit = memory_cap(memory, mode);
    let target = if mode == Mode::Aggressive && cpus <= 4 {
        cpus
    } else {
        let count = (cpus as f64 * factor).round_ties_even() as i64;
        count.min(cpus - 1).max(1)
    };
    let native = positive(&env[NATIVE], target.min(cap).min(memory_limit));
    let cv = positive(&env[OPENCV], native.min(cpus));
    let blas = positive(&env[BLAS], native.min(4));
    let per_worker = if cpus >= 8 {
        (cpus as f64 / 3.0).round_ties_even() as i64
    } else {
        native
    };
    let batch = positive(&env[BATCH], native.min(per_worker));
    json!({
        "policy_version":1,"mode":mode,"usable_cpus":cpus,
        "native_threads":native,"opencv_threads":cv,"blas_threads":blas,
        "batch_native_threads":batch,"interactive_worker_cap":(cpus-1).clamp(1,16).min(memory_limit),
        "batch_worker_cap":(cpus/batch).max(1),"memory_gib":memory,"hardware_signature":hash
    })
}

/// Explicit hardware and environment for the original's comparison adapter.
pub fn recommend(
    cpu_count: i64,
    affinity_count: i64,
    memory_bytes: i64,
    mode: String,
    environment_mode: String,
    native: String,
    opencv: String,
    batch: String,
    blas: String,
) -> Result<serde_json::Value, String> {
    let hw = json!({
        "cpu_count":cpu_count,"affinity_count":affinity_count,
        "architecture":"64bit","machine":"x86_64","processor":"test","cpu_model":"Synthetic CPU",
        "total_memory_bytes":(memory_bytes!=-1).then_some(memory_bytes)
    });
    let env =
        json!({(MODE):environment_mode,(NATIVE):native,(OPENCV):opencv,(BATCH):batch,(BLAS):blas});
    let value = policy(&hw, &mode, &env);
    Ok(json!({"policy":value,"environment":environment(&value)}))
}
