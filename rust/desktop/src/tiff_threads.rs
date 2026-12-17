//! Match the per-TIFF allocation of the reference GUI batch. Resolve it
//! once before starting the queue, not again on every row.
use crate::{delivery::invoke, editor::native_cli};
use core_rs::port;
use std::env;

#[path = "../../shared/worker_memory.rs"]
mod memory;

fn positive(key: &str) -> Option<usize> {
    env::var(key).ok()?.trim().parse().ok().filter(|v| *v > 0)
}

fn concurrency(
    total: usize,
    cpus: usize,
    cap: usize,
    free: Option<u64>,
    override_count: Option<usize>,
) -> usize {
    let reserve = positive("PROBRAW_BATCH_MEMORY_RESERVE_MB").unwrap_or(1024);
    let per_file = positive("PROBRAW_BATCH_WORKER_RAM_MB").unwrap_or(2800);
    let memory_limit = memory::capacity(free, reserve, per_file);
    override_count
        .unwrap_or_else(|| memory_limit.min(cap).min(cpus))
        .min(total)
        .max(1)
}

pub(crate) struct Budget {
    cpus: usize,
    cap: usize,
    free: Option<u64>,
    requested: Option<usize>,
    tiff: Option<i32>,
}

impl Budget {
    pub(crate) fn new(compression: &str, requested: i32) -> Result<Self, String> {
        let tiff = if port::normalize_tiff_compression(Some(compression.to_owned()))?.is_none() {
            Some(0)
        } else {
            port::resolve_tiff_maxworkers(
                (requested > 0).then_some(requested),
                Some(compression.to_owned()),
            )?
            .map(|n| n as i32)
        };
        let report = native_cli()
            .and_then(|mut cmd| invoke(cmd.arg("tune-performance")))
            .ok();
        let number = |key: &str| {
            report
                .as_ref()
                .and_then(|v| v["active_policy"][key].as_u64())
                .map(|n| n as usize)
                .filter(|&n| n > 0)
        };
        let cpus = number("usable_cpus").unwrap_or_else(|| {
            std::thread::available_parallelism()
                .map(usize::from)
                .unwrap_or(1)
        });
        Ok(Self {
            cpus,
            cap: number("batch_worker_cap").unwrap_or(cpus),
            free: memory::free_bytes(),
            requested: positive("PROBRAW_BATCH_WORKERS"),
            tiff,
        })
    }
    pub(crate) fn group(&self, rows: usize) -> (usize, i32) {
        let n = concurrency(rows, self.cpus, self.cap, self.free, self.requested);
        (
            n,
            self.tiff
                .unwrap_or_else(|| (self.cpus / n).clamp(1, i32::MAX as usize) as i32),
        )
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn one_or_many_files_and_explicit_limit() {
        let mut budget = Budget {
            cpus: 32,
            cap: 2,
            free: None,
            requested: None,
            tiff: None,
        };
        assert_eq!(budget.group(1), (1, 32));
        assert_eq!(budget.group(12), (2, 16));
        budget.requested = Some(4);
        assert_eq!(budget.group(12), (4, 8));
        budget.requested = None;
        budget.free = Some(1);
        assert_eq!(budget.group(12), (1, 32));
    }
    #[test]
    fn per_file_limit_does_not_change_group_concurrency() {
        let budget = Budget {
            cpus: 32,
            cap: 8,
            free: None,
            requested: Some(3),
            tiff: Some(7),
        };
        assert_eq!(budget.group(12), (3, 7));
        assert_eq!(budget.group(2), (2, 7));
        assert_eq!(budget.group(1), (1, 7));
    }
}
