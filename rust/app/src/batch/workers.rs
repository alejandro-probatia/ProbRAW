//! Resolve independent batch jobs first, then divide the compression budget
//! between them. The effective TIFF limit is also part of the signed record.

#[path = "../../../shared/worker_memory.rs"]
mod memory;
use crate::usage;
use serde_json::Value;
use std::{env, path::PathBuf};

const DEFAULT_RAM_MB: usize = 2800;
const DEFAULT_RESERVE_MB: usize = 1024;

fn positive(text: &str) -> Option<usize> {
    let s = usage::nonnegative_integer(text)?;
    let n = s.parse::<usize>().unwrap_or(usize::MAX);
    (n > 0).then_some(n)
}

fn estimate(max_bytes: u64, raw: bool, method: &str, cache: bool) -> usize {
    let size = max_bytes as f64 / (1024. * 1024.);
    let mut mb = if max_bytes == 0 {
        DEFAULT_RAM_MB as f64
    } else if size <= 18. {
        1200.
    } else if size <= 45. {
        2000.
    } else if size <= 75. {
        2800.
    } else {
        3600.
    };
    match method.trim().to_ascii_lowercase().as_str() {
        "linear" | "vng" | "ppg" => mb *= 0.75,
        "amaze" | "dcb" | "lmmse" | "afd" => mb *= 1.10,
        _ => {}
    }
    if cache {
        mb *= 1.05;
    }
    (mb.round_ties_even() as usize).max(if raw { 1800 } else { 512 })
}

fn job_cost(files: &[PathBuf], recipe: &Value) -> usize {
    if let Ok(value) = env::var("PROBRAW_BATCH_WORKER_RAM_MB")
        && !value.trim().is_empty()
    {
        return positive(&value).unwrap_or(DEFAULT_RAM_MB);
    }
    let raw = files.iter().any(|f| chart_rs::raster::format(f).is_none());
    let largest = files
        .iter()
        .filter_map(|p| p.metadata().ok())
        .map(|m| m.len())
        .max()
        .unwrap_or(0);
    estimate(
        largest,
        raw,
        recipe["demosaic_algorithm"].as_str().unwrap_or_default(),
        recipe["use_cache"] == true,
    )
}

// Only an omitted option allows PROBRAW_BATCH_WORKERS to override automatic
// scheduling. Explicit zero and negative values request automatic sizing.
fn count(
    total: usize,
    requested: Option<&str>,
    setting: Option<&str>,
    automatic: impl FnOnce() -> usize,
) -> usize {
    requested
        .or(setting)
        .and_then(positive)
        .unwrap_or_else(automatic)
        .clamp(1, total.max(1))
}

pub(super) fn allocate(
    files: &[PathBuf],
    recipe: &Value,
    workers: Option<&str>,
    compression: &str,
    tiff: Option<&str>,
) -> (usize, Option<usize>) {
    let (cpus, cap) = crate::performance::batch_capacity();
    let n = count(
        files.len(),
        workers,
        env::var("PROBRAW_BATCH_WORKERS").ok().as_deref(),
        || {
            let reserve = env::var("PROBRAW_BATCH_MEMORY_RESERVE_MB")
                .ok()
                .as_deref()
                .and_then(positive)
                .unwrap_or(DEFAULT_RESERVE_MB);
            memory::capacity(memory::free_bytes(), reserve, job_cost(files, recipe))
                .min(cpus)
                .min(cap)
        },
    );
    let per_file = (compression != "none").then(|| {
        tiff.or(env::var("PROBRAW_TIFF_MAXWORKERS").ok().as_deref())
            .and_then(positive)
            .unwrap_or_else(|| (cpus / n).max(1))
    });
    (n, per_file)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn explicit_limit_beats_environment_and_auto_ignores_environment() {
        for (requested, setting, expected) in [
            (None, None, 3),
            (None, Some("  2 "), 2),
            (None, Some("auto"), 3),
            (None, Some("bad"), 3),
            (Some("0"), Some("1"), 3),
            (Some("-2"), Some("1"), 3),
            (Some("2"), Some("5"), 2),
            (None, Some("１_２"), 6),
            (Some("99999999999999999999999999"), None, 6),
        ] {
            assert_eq!(count(6, requested, setting, || 3), expected);
        }
        assert_eq!(
            count(6, Some("4"), None, || panic!("explicit worker count")),
            4
        );
    }
    #[test]
    fn raw_cost_floor_cache_and_size_thresholds() {
        let mib = 1024 * 1024;
        for (size, cost) in [
            (0, 2800),
            (1, 1200),
            (18 * mib, 1200),
            (18 * mib + 1, 2000),
            (45 * mib + 1, 2800),
            (75 * mib + 1, 3600),
        ] {
            assert_eq!(estimate(size, false, "", false), cost);
        }
        assert_eq!(estimate(1, true, "linear", false), 1800);
        assert_eq!(estimate(1, false, "vng", true), 945);
        assert_eq!(estimate(50 * mib, true, " DcB ", true), 3234);
        assert_eq!(estimate(90 * mib, true, "amaze", false), 3960);
    }
    #[test]
    fn memory_budget_keeps_at_least_one_job() {
        let bytes = (1024 + 3 * 1800) * 1024 * 1024_u64;
        assert_eq!(memory::capacity(Some(bytes), 1024, 1800), 3);
        assert_eq!(memory::capacity(Some(bytes - 1), 1024, 1800), 2);
        assert_eq!(memory::capacity(Some(bytes), usize::MAX, 1800), 1);
        assert_eq!(memory::capacity(None, 0, 1800), usize::MAX);
    }
}
