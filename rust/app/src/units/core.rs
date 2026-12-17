use std::process::ExitCode;
pub fn run(command: &str, _matches: &clap::ArgMatches) -> ExitCode {
    crate::usage::invoke(command, |args| match command {
        "develop" if !std::env::var("RUST_ANYTHING_UNIT_RECIPE").is_ok_and(|v| v == "original") => {
            crate::develop::run(args)
        }
        _ => None,
    })
}
