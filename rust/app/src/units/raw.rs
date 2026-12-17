use std::process::ExitCode;
pub fn run(command: &str, _matches: &clap::ArgMatches) -> ExitCode {
    crate::usage::invoke(command, |args| {
        if let [input] = args
            && let Some(name) = input.to_str()
            && !name.starts_with('-')
        {
            let mut path: std::path::PathBuf = std::path::Path::new(name)
                .components()
                .filter(|c| *c != std::path::Component::CurDir)
                .collect();
            if path.as_os_str().is_empty() {
                path.push(".");
            }
            if path.is_dir() {
                // In the reference, the external tool prints its summary
                // before Python attempts to hash the directory.
                let _ = crate::raw::exif(&path);
                return Some(crate::cli::directory_error(&path));
            }
            if !path.exists() {
                return Some(crate::cli::error(&format!(
                    "RAW no encontrado: {}",
                    path.display()
                )));
            }
            if let Some(info) = crate::raw::info(&path) {
                print!("{}{}", qa_rs::port::dump(&info), crate::cli::lines("\n"));
                return Some(ExitCode::SUCCESS);
            }
        }
        None
    })
}
