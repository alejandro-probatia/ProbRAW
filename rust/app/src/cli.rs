//! Command selection only. Preserve every argument and its position for each unit.
use clap::{Arg, Command, value_parser};
use std::ffi::OsString;
use std::process::ExitCode;

pub const ROOT: &str = "probraw-local";
pub const COMMANDS: &[&str] = &[
    "raw-info",
    "metadata",
    "develop",
    "detect-chart",
    "sample-chart",
    "build-profile",
    "export-cgats",
    "build-develop-profile",
    "batch-develop",
    "proof-keygen",
    "verify-proof",
    "validate-profile",
    "auto-profile-batch",
    "compare-qa-reports",
    "check-tools",
    "check-amaze",
    "check-c2pa",
    "check-display-profile",
    "check-color-environment",
    "tune-performance",
    "mtf-roi-worker",
    "verify-c2pa",
];

fn raw(name: &'static str) -> Command {
    Command::new(name)
        .disable_help_flag(true)
        .disable_version_flag(true)
        .disable_help_subcommand(true)
        .arg(
            Arg::new("args")
                .num_args(0..)
                .trailing_var_arg(true)
                .allow_hyphen_values(true)
                .value_parser(value_parser!(OsString)),
        )
}

pub fn command() -> Command {
    raw(ROOT)
        .args_conflicts_with_subcommands(true)
        .subcommands(COMMANDS.iter().copied().map(raw))
}

pub fn lines(text: &str) -> String {
    if cfg!(windows) {
        text.replace('\n', "\r\n")
    } else {
        text.to_owned()
    }
}

pub(crate) fn input_message(e: &str) -> Option<String> {
    if let Ok(data) = serde_json::from_str::<serde_json::Value>(e) {
        return Some(data["$error"]["message"].as_str()?.into());
    }
    Some(e.split_once(": ")?.1.into())
}

pub fn error(message: &str) -> ExitCode {
    eprint!("{}", lines(&format!("ERROR: {message}\n")));
    2.into()
}

// pathlib reports native Windows errors for mkdir/iterdir and errno for
// file I/O. Use the platform message so localized diagnostics are retained.
pub(crate) fn directory_message(path: &std::path::Path, error: std::io::Error) -> String {
    #[cfg(windows)]
    if let Some(code) = error.raw_os_error() {
        let message = error.to_string();
        let text = message
            .split(" (os error ")
            .next()
            .unwrap_or(&message)
            .trim_end_matches('.');
        return format!(
            "[WinError {code}] {text}: {}",
            core_rs::port::quoted(&path.to_string_lossy())
        );
    }
    let text = error.to_string();
    let payload = qa_rs::port::os_error(path, error);
    let data: serde_json::Value = serde_json::from_str(&payload).unwrap_or_default();
    data["$error"]["message"]
        .as_str()
        .unwrap_or(&text)
        .to_owned()
}

pub fn directory_error(path: &std::path::Path) -> ExitCode {
    let kind = if cfg!(windows) {
        std::io::ErrorKind::PermissionDenied
    } else {
        std::io::ErrorKind::IsADirectory
    };
    let reason = qa_rs::port::os_error(path, kind.into());
    let data: serde_json::Value = serde_json::from_str(&reason).unwrap_or_default();
    error(data["$error"]["message"].as_str().unwrap_or(&reason))
}

pub fn json_report(
    value: &serde_json::Value,
    out: Option<&std::path::Path>,
    status: ExitCode,
) -> ExitCode {
    let text = qa_rs::port::dump(value);
    if let Some(file) = out {
        let dir = file.parent().unwrap_or(std::path::Path::new(""));
        let result = std::fs::create_dir_all(dir)
            .map_err(|e| (dir, e))
            .and_then(|_| std::fs::write(file, &text).map_err(|e| (file, e)));
        if let Err((name, e)) = result {
            let detail = qa_rs::port::os_error(name, e);
            if let Ok(doc) = serde_json::from_str::<serde_json::Value>(&detail)
                && let Some(reason) = doc["$error"]["message"].as_str()
            {
                return error(reason);
            }
            return error(&name.to_string_lossy());
        }
    }
    print!("{text}{}", lines("\n"));
    status
}

/// Convert the validated input and named options to native paths.
pub fn files<'a>(
    args: &'a [OsString],
    values: &[&str],
    flags: &[&str],
) -> Option<(
    std::path::PathBuf,
    std::collections::BTreeMap<&'a str, std::path::PathBuf>,
)> {
    use std::path::{Component, Path, PathBuf};
    let normalize = |s: &str| {
        if s.is_empty() {
            return None;
        }
        let p: PathBuf = Path::new(s)
            .components()
            .filter(|c| *c != Component::CurDir)
            .collect();
        Some(if p.as_os_str().is_empty() {
            PathBuf::from(".")
        } else {
            p
        })
    };
    let mut iter = args.iter();
    let mut options = std::collections::BTreeMap::new();
    let mut file = None;
    while let Some(arg) = iter.next() {
        let token = arg.to_str()?;
        if flags.contains(&token) {
            options.insert(token, PathBuf::new());
            continue;
        }
        if token.starts_with("--") {
            let (key, v) = match token.split_once('=') {
                Some(pair) => pair,
                None => (token, iter.next()?.to_str()?),
            };
            if !values.contains(&key) {
                return None;
            }
            // argparse treats a final empty optional credential as absent.
            // Remove an earlier occurrence, preserving last-value precedence.
            if v.is_empty()
                && matches!(
                    key,
                    "--c2pa-key"
                        | "--c2pa-cert"
                        | "--c2pa-technical-manifest"
                        | "--proof-key"
                        | "--proof-public-key"
                        | "--proof-signer-id"
                        | "--proof-signer-name"
                        | "--proof-key-passphrase"
                        | "--cache-dir"
                )
            {
                options.remove(key);
                continue;
            }
            // These values can contain slashes, leading dots or spaces.
            // Pass the literal value through to the signer without normalizing.
            let value = match key {
                "--camera" | "--lens" => PathBuf::from(v),
                // The command grammar has already validated signed worker
                // counts. Negative values select automatic allocation.
                "--workers" | "--tiff-workers" if v.parse::<i64>().is_ok() => PathBuf::from(v),
                "--c2pa-timestamp-url"
                | "--c2pa-signer-name"
                | "--c2pa-alg"
                | "--proof-key-passphrase"
                | "--proof-signer-id"
                | "--proof-signer-name"
                | "--session-id" => PathBuf::from(v),
                _ => normalize(v)?,
            };
            options.insert(key, value);
        } else if file.replace(normalize(token)?).is_some() {
            return None;
        }
    }
    Some((file?, options))
}
