use std::process::ExitCode;
pub fn run(command: &str, _matches: &clap::ArgMatches) -> ExitCode {
    crate::usage::invoke(command, crate::metadata::run)
}
