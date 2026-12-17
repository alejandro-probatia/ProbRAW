//! Prefer the pinned, relocatable local distribution. A package never
//! falls back to a build machine's .venv, even for an incomplete copy.
use std::path::PathBuf;

pub fn library(kind: &str) -> Option<PathBuf> {
    let root = std::env::current_exe().ok()?.parent()?.join("native");
    if !cfg!(feature = "standalone") && !root.try_exists().ok()? {
        return match kind {
            "raw" => option_env!("PROBRAW_LIBRAW_PATH"),
            "blas" => option_env!("PROBRAW_OPENBLAS_PATH"),
            "calibration" => option_env!("PROBRAW_CALIBRATION_PATH"),
            _ => None,
        }
        .map(PathBuf::from);
    }
    static PATHS: std::sync::OnceLock<Option<Vec<(String, PathBuf)>>> = std::sync::OnceLock::new();
    let paths = PATHS.get_or_init(|| {
        if root.is_symlink() || !root.is_dir() {
            return None;
        }
        let inventory: serde_json::Value =
            serde_json::from_str(include_str!(concat!(env!("OUT_DIR"), "/libraries.json"))).ok()?;
        let mut entries = vec![];
        for item in inventory.as_array()? {
            let path = root.join(item["path"].as_str()?);
            // Some macOS wheels keep their dependent libraries two
            // directories below native/. Reject links at every depth.
            let relative = path.strip_prefix(&root).ok()?;
            if relative
                .components()
                .any(|c| !matches!(c, std::path::Component::Normal(_)))
                || path
                    .ancestors()
                    .take_while(|p| *p != root)
                    .any(|p| p.is_symlink())
                || !path.is_file()
                || core_rs::port::sha256_file(&path).ok()? != item["sha256"].as_str()?
            {
                return None;
            }
            entries.push((item["kind"].as_str()?.to_owned(), path));
        }
        Some(entries)
    });
    paths
        .as_ref()?
        .iter()
        .find(|(k, _)| k == kind)
        .map(|(_, p)| p.clone())
}
