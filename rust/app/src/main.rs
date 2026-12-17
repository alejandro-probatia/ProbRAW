mod batch;
mod builder;
mod c2pa;
mod calibration;
mod cgats;
mod cli;
mod develop;
mod diagnostics;
mod embedded;
mod environment;
mod geometry;
mod libraries;
mod libraw;
mod metadata;
#[path = "../../shared/methods.rs"]
mod methods;
mod npz;
#[cfg(not(feature = "standalone"))]
mod original;
#[cfg(feature = "standalone")]
mod original {
    use super::*;
    pub fn report_fallbacks() {
        // Keep the zero-count journal contract of Rust Anything.
        if let Some(path) = std::env::var_os("RUST_ANYTHING_FALLBACK_LOG") {
            let _ = std::fs::OpenOptions::new()
                .create(true)
                .append(true)
                .open(path);
        }
    }
    pub fn run(_args: &[OsString]) -> ExitCode {
        eprintln!("ProbRAW: esta operación aún necesita el motor de referencia.");
        ExitCode::from(125)
    }
}
mod parallel;
mod performance;
mod profile;
mod publication;
mod qa;
mod raw;
mod roi;
mod samples;
#[path = "../../shared/profile.rs"]
mod standard;
mod tools;
mod units;
mod usage;
#[cfg(probraw_vision)]
mod vision;
#[path = "../../shared/white_balance.rs"]
mod white_balance;
mod workflow;

use std::ffi::OsString;
use std::process::ExitCode;

fn main() -> ExitCode {
    original::report_fallbacks();
    let argv: Vec<OsString> = std::env::args_os().collect();
    if let Some(code) = embedded::worker(&argv) {
        return code;
    }
    if std::env::var_os("RUST_ANYTHING_MODE").is_none_or(|mode| mode != "old")
        && let Ok(matches) = cli::command().try_get_matches_from(&argv)
    {
        let (command, sub) = matches.subcommand().unwrap_or((cli::ROOT, &matches));
        // SAFETY: for a public subcommand the private thumbnail worker
        // returned before doing any work. No library or pool has started.
        unsafe { performance::initialize(command) };
        if let Some(code) = units::dispatch(command, sub) {
            return code;
        }
    }
    original::run(&argv[1..])
}
