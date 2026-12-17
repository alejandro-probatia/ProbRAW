use std::process::ExitCode;
pub fn run(command: &str, _matches: &clap::ArgMatches) -> ExitCode {
    crate::usage::invoke(command, |args| {
        chart_rs::port::run_full(
            command,
            args,
            Some(crate::geometry::project),
            crate::geometry::vision(),
        )
        .map(ExitCode::from)
    })
}
