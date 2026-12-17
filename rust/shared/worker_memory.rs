//! Platform memory available to a group of simultaneous batch jobs.
//! The CLI estimates the cost from its inputs. The GUI plans before decode.
#[cfg(windows)]
pub(super) fn free_bytes() -> Option<u64> {
    use windows_sys::Win32::System::SystemInformation::{GlobalMemoryStatusEx, MEMORYSTATUSEX};
    let mut info = MEMORYSTATUSEX {
        dwLength: std::mem::size_of::<MEMORYSTATUSEX>() as u32,
        ..Default::default()
    };
    // SAFETY: the initialized structure carries the SDK's required size.
    (unsafe { GlobalMemoryStatusEx(&mut info) } != 0).then_some(info.ullAvailPhys)
}

#[cfg(target_os = "linux")]
pub(super) fn free_bytes() -> Option<u64> {
    // SAFETY: both selectors are constants declared in the platform libc.
    let pages = unsafe { libc::sysconf(libc::_SC_AVPHYS_PAGES) };
    let bytes = unsafe { libc::sysconf(libc::_SC_PAGESIZE) };
    if pages > 0 && bytes > 0 {
        return (pages as u64).checked_mul(bytes as u64);
    }
    std::fs::read_to_string("/proc/meminfo")
        .ok()?
        .lines()
        .find_map(|line| line.strip_prefix("MemAvailable:"))?
        .split_whitespace()
        .next()?
        .parse::<u64>()
        .ok()?
        .checked_mul(1024)
}

#[cfg(not(any(windows, target_os = "linux")))]
pub(super) fn free_bytes() -> Option<u64> {
    None
}

pub(super) fn capacity(free: Option<u64>, reserve_mb: usize, per_job_mb: usize) -> usize {
    free.filter(|&n| n > 0)
        .map(|n| ((n / (1024 * 1024)) as usize).saturating_sub(reserve_mb) / per_job_mb.max(1))
        .unwrap_or(usize::MAX)
        .max(1)
}
