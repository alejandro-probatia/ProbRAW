use std::process::ExitCode;
pub fn run(command: &str, _matches: &clap::ArgMatches) -> ExitCode {
    crate::usage::invoke(command, |args| {
        proof_rs::port::run(command, args).map(ExitCode::from)
    })
}
