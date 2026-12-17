//! Execute independent items in a scoped worker pool and collect in source order.
use std::{
    sync::{
        OnceLock,
        atomic::{AtomicUsize, Ordering},
    },
    thread,
};

pub(crate) fn ordered<T: Send + Sync>(
    len: usize,
    workers: usize,
    job: impl Fn(usize) -> Option<T> + Sync,
) -> Option<Vec<T>> {
    if workers <= 1 || len <= 1 {
        return (0..len).map(job).collect();
    }
    let slots: Vec<_> = (0..len).map(|_| OnceLock::new()).collect();
    let next = AtomicUsize::new(0);
    let work = || {
        loop {
            let i = next.fetch_add(1, Ordering::Relaxed);
            if i >= len {
                break;
            }
            let Some(result) = job(i) else {
                next.store(len, Ordering::Relaxed);
                return None;
            };
            slots[i].set(result).ok()?;
        }
        Some(())
    };
    thread::scope(|scope| {
        let mut threads = Vec::new();
        for _ in 1..workers.min(len) {
            // If the OS cannot provide another worker, the existing
            // workers and the caller can still finish all queued items.
            let Ok(handle) = thread::Builder::new().spawn_scoped(scope, work) else {
                break;
            };
            threads.push(handle);
        }
        let done = work();
        for h in threads {
            h.join().ok()??;
        }
        done
    })?;
    slots.into_iter().map(OnceLock::into_inner).collect()
}
