//! Run capture jobs with independent images and numbered output paths.
//! The caller merges detections, samples and rejections in capture order.
pub(super) use crate::parallel::ordered;

pub(super) fn count(total: usize, workers: Option<i64>) -> usize {
    let cpus = crate::performance::cpu_count();
    resolve(
        total,
        workers,
        std::env::var("PROBRAW_PROFILE_WORKERS").ok().as_deref(),
        std::env::var_os("PYTEST_CURRENT_TEST").is_some_and(|v| !v.is_empty()),
        cpus,
    )
}

fn resolve(
    total: usize,
    workers: Option<i64>,
    env: Option<&str>,
    pytest: bool,
    cpus: usize,
) -> usize {
    let total = total.max(1);
    let automatic = (cpus / 2).clamp(1, total);
    if let Some(n) = workers {
        return if n > 0 {
            total.min(n as usize)
        } else {
            automatic
        };
    }
    if let Some(text) = env.map(str::trim).filter(|v| !v.is_empty()) {
        match text.parse::<i64>() {
            Ok(n) if n > 0 => return total.min(n as usize),
            Err(_) => return automatic,
            _ => {}
        }
    }
    if pytest { 1 } else { automatic }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicUsize, Ordering};
    #[test]
    fn configuration_priority_and_automatic_limit() {
        for (explicit, setting, testing, expected) in [
            (Some(2), Some("3"), false, 2),
            (Some(0), Some("1"), true, 4),
            (Some(-1), None, false, 4),
            (Some(32), None, false, 5),
            (None, Some(" 2 "), true, 2),
            (None, Some("auto"), true, 4),
            (None, Some("all"), false, 4),
            (None, Some("max"), true, 4),
            (None, Some("bad"), true, 4),
            (None, Some("-1"), true, 1),
            (None, None, true, 1),
            (None, None, false, 4),
        ] {
            assert_eq!(resolve(5, explicit, setting, testing, 9), expected);
        }
        assert_eq!(resolve(4, None, None, false, 1), 1);
        assert_eq!(resolve(0, None, None, false, 12), 1);
    }

    #[test]
    fn concurrent_completion_does_not_reorder_or_duplicate_captures() {
        let rendezvous = std::sync::Barrier::new(3);
        let count = AtomicUsize::new(0);
        let out = ordered(17, 3, |i| {
            count.fetch_add(1, Ordering::Relaxed);
            if i < 3 {
                rendezvous.wait();
            }
            Some(i)
        })
        .unwrap();
        assert_eq!(count.load(Ordering::Relaxed), 17);
        assert_eq!(out, (0..17).collect::<Vec<_>>());
        assert_eq!(ordered(9, 3, |i| (i != 4).then_some(i)), None);
    }
}
