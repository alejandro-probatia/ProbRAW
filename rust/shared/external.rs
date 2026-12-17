//! Search paths shared by the standalone CLI and desktop. No change to
//! the user's process-wide PATH or installation is required.
use std::{
    env,
    path::{Component, Path, PathBuf},
};

pub(crate) fn normalized(path: &Path) -> PathBuf {
    let path: PathBuf = path
        .components()
        .filter(|c| *c != Component::CurDir)
        .collect();
    if path.as_os_str().is_empty() {
        ".".into()
    } else {
        path
    }
}
pub(crate) fn expand(s: &str) -> PathBuf {
    let path = normalized(Path::new(s));
    if let Ok(rest) = path.strip_prefix("~")
        && let Some(home) = env::home_dir()
    {
        return home.join(rest);
    }
    path
}
pub(crate) fn configured(name: &str) -> Option<PathBuf> {
    let s = env::var(name).ok()?;
    (!s.trim().is_empty()).then(|| expand(s.trim()))
}
pub(crate) fn resolved(path: &Path) -> PathBuf {
    let Ok(full) = path.canonicalize() else {
        return path.to_owned();
    };
    #[cfg(windows)]
    if let Some(plain) = full.to_str().and_then(|v| v.strip_prefix(r"\\?\")) {
        if let Some(unc) = plain.strip_prefix(r"UNC\") {
            return format!(r"\\{unc}").into();
        }
        return plain.into();
    }
    full
}

pub(crate) fn bundled_dirs(development: Option<PathBuf>) -> Vec<PathBuf> {
    let mut dirs: Vec<_> = configured("PROBRAW_TOOL_DIR").into_iter().collect();
    let executable = development.or_else(|| env::current_exe().ok().map(|p| resolved(&p)));
    if let Some(base) = executable.as_deref().and_then(Path::parent) {
        for rel in ["tools/bin", "tools/argyll/bin", "tools/exiftool"] {
            dirs.push(normalized(&base.join(rel)));
        }
    }
    #[cfg(target_os = "macos")]
    dirs.extend(
        [
            "/opt/homebrew/bin",
            "/opt/homebrew/opt/argyll-cms/bin",
            "/usr/local/bin",
            "/usr/local/opt/argyll-cms/bin",
            "/opt/local/bin",
        ]
        .map(PathBuf::from),
    );
    #[cfg(target_os = "linux")]
    dirs.push("/usr/bin/vendor_perl".into());
    dirs
}
