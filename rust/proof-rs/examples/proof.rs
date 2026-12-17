//! Direct native driver. Exit 125 identifies invocations left to Python.
use std::process::ExitCode;

fn main() -> ExitCode {
    let args = std::env::args_os().skip(1).collect::<Vec<_>>();
    ExitCode::from(
        args.split_first()
            .and_then(|(name, rest)| proof_rs::port::run(name.to_str()?, rest))
            .unwrap_or(125),
    )
}
