use std::process::ExitCode;
pub fn run(command: &str, _matches: &clap::ArgMatches) -> ExitCode {
    crate::usage::invoke(command, |args| {
        if command == "check-color-environment" {
            crate::environment::run(args)
        } else {
            crate::tools::run(command, args).map(ExitCode::from)
        }
    })
}
