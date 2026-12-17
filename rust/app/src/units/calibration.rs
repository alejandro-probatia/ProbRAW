use std::process::ExitCode;
pub fn run(command: &str, _matches: &clap::ArgMatches) -> ExitCode {
    crate::usage::invoke(command, |args| {
        crate::calibration::run(args).map(ExitCode::from)
    })
}
