fn main() -> std::process::ExitCode {
    let mut args = std::env::args_os().skip(1);
    let command = args.next().unwrap_or_default();
    std::process::ExitCode::from(
        chart_rs::port::run(&command.to_string_lossy(), &args.collect::<Vec<_>>()).unwrap_or(125),
    )
}
