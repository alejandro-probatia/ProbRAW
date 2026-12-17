//! Exercise the native command in isolation. Exit 125 identifies an unhandled
//! invocation. This driver has no Python fallback.
use std::process::ExitCode;
#[path = "../../app/src/qa.rs"]
mod qa;

fn main() -> ExitCode {
    let args = std::env::args_os().skip(1).collect::<Vec<_>>();
    ExitCode::from(qa::run(&args).unwrap_or(125))
}
