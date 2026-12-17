//! Protect report inputs before any of the command's outputs are created.
//! Use the parser's final option values (including repeated or abbreviated
//! switches). Read-only inputs may legitimately refer to one another.
use std::{
    collections::BTreeMap,
    fs, io,
    path::{Component, Path, PathBuf},
    process::ExitCode,
};

const CONFLICT: &str =
    "La salida coincide con un archivo de entrada o con otra salida. Elija una ruta distinta.";

#[derive(Default)]
pub(super) struct Paths<'a> {
    positional: Vec<&'a Path>,
    named: BTreeMap<&'a str, &'a Path>,
}

impl<'a> Paths<'a> {
    pub(super) fn positional(&mut self, value: &'a str) {
        self.positional.push(Path::new(value));
    }

    pub(super) fn option(&mut self, key: &'a str, value: &'a str) {
        if matches!(
            key,
            "--out"
                | "--preview"
                | "--calibrated-recipe"
                | "--report"
                | "--recipe"
                | "--detection"
                | "--reference"
                | "--profile"
                | "--private-key"
                | "--public-key"
        ) {
            self.named.insert(key, Path::new(value));
        }
    }

    pub(super) fn check(&self, command: &str) -> Result<(), ExitCode> {
        let mut outputs = Vec::new();
        let mut inputs = self.positional.clone();
        let named = |key: &str| {
            self.named
                .get(key)
                .copied()
                .filter(|p| !p.as_os_str().is_empty())
        };
        let mut derived = Vec::new();
        match command {
            "metadata" => {
                // The report consumes a Proof implicitly, even with --no-c2pa.
                // Also reserve the possible legacy names when another Proof exists.
                if let Some(asset) = inputs.first()
                    && !asset
                        .extension()
                        .is_some_and(|e| e.eq_ignore_ascii_case("json"))
                {
                    for label in ["probraw", "nexoraw", "iccraw"] {
                        let mut side = asset.as_os_str().to_owned();
                        side.push(format!(".{label}.proof.json"));
                        derived.push(PathBuf::from(side));
                    }
                }
            }
            "build-profile" => {
                if let Some(out) = named("--out") {
                    outputs.push(out.with_extension("profile.json"));
                }
            }
            "proof-keygen" => {
                if let Some(secret) = named("--private-key") {
                    outputs.push(secret.to_owned());
                    outputs.push(
                        named("--public-key")
                            .map(Path::to_owned)
                            .unwrap_or_else(|| secret.with_extension("pub.pem")),
                    );
                }
            }
            "export-cgats"
            | "compare-qa-reports"
            | "validate-profile"
            | "detect-chart"
            | "sample-chart"
            | "build-develop-profile" => {}
            // Other commands own their output rules, e.g. versioned TIFFs.
            _ => return Ok(()),
        }
        inputs.extend(derived.iter().map(PathBuf::as_path));
        inputs.extend(
            ["--recipe", "--reference", "--detection", "--profile"]
                .into_iter()
                .filter_map(named),
        );
        outputs.extend(
            ["--out", "--preview", "--calibrated-recipe", "--report"]
                .into_iter()
                .filter_map(named)
                .map(Path::to_owned),
        );
        check_outputs(&inputs, &outputs).map_err(|reason| crate::cli::error(&reason))
    }
}

pub(crate) fn check_outputs(inputs: &[&Path], outputs: &[PathBuf]) -> Result<(), String> {
    match disjoint(inputs, outputs) {
        Ok(true) => Ok(()),
        Ok(false) => Err(CONFLICT.into()),
        Err(e) => Err(format!("No se pudieron comprobar las rutas de salida: {e}")),
    }
}

// Resolve existing ancestors before handling "..". A command may create a
// previously absent parent, turning e.g. "new/../image.tif" into an alias.
pub(crate) fn location(path: &Path) -> io::Result<PathBuf> {
    let absolute = std::path::absolute(path)?;
    let mut resolved = PathBuf::new();
    for part in absolute.components() {
        match part {
            Component::ParentDir => {
                resolved.pop();
            }
            Component::CurDir => {}
            Component::Normal(name) => {
                resolved.push(name);
                if resolved.is_symlink() {
                    resolved = fs::canonicalize(&resolved)?;
                }
            }
            _ => resolved.push(part),
        }
    }
    #[cfg(windows)]
    {
        // Canonical paths can contain a verbatim prefix after a junction.
        let path = resolved.to_string_lossy().to_lowercase();
        let path = path.strip_prefix(r"\\?\").unwrap_or(&path);
        Ok(match path.strip_prefix(r"unc\") {
            Some(share) => PathBuf::from(format!(r"\\{share}")),
            None => PathBuf::from(path),
        })
    }
    #[cfg(not(windows))]
    Ok(resolved)
}

#[cfg(unix)]
fn file_id(path: &Path) -> io::Result<(u64, u64)> {
    use std::os::unix::fs::MetadataExt;
    let meta = fs::metadata(path)?;
    Ok((meta.dev(), meta.ino()))
}

#[cfg(windows)]
fn file_id(path: &Path) -> io::Result<(u64, u64)> {
    use std::os::windows::{fs::OpenOptionsExt, io::AsRawHandle};
    use windows_sys::Win32::Storage::FileSystem::{
        BY_HANDLE_FILE_INFORMATION, GetFileInformationByHandle,
    };
    // Opening for attributes only avoids reading or locking the image payload.
    let file = fs::OpenOptions::new()
        .read(true)
        .access_mode(0)
        .open(path)?;
    let mut info = BY_HANDLE_FILE_INFORMATION::default();
    // SAFETY: the handle remains live and info is writable for the entire call.
    if unsafe { GetFileInformationByHandle(file.as_raw_handle(), &mut info) } == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok((
        u64::from(info.dwVolumeSerialNumber),
        (u64::from(info.nFileIndexHigh) << 32) | u64::from(info.nFileIndexLow),
    ))
}

struct Target {
    path: PathBuf,
    id: Option<(u64, u64)>,
}

impl Target {
    fn new(raw: &Path) -> io::Result<Self> {
        let path = location(raw)?;
        let id = if raw.is_file() {
            Some(file_id(raw)?)
        } else if path.is_file() {
            Some(file_id(&path)?)
        } else {
            None
        };
        Ok(Self { path, id })
    }

    fn same(&self, other: &Self) -> bool {
        self.path == other.path || self.id.is_some() && self.id == other.id
    }
}

pub(crate) fn disjoint(inputs: &[&Path], outputs: &[PathBuf]) -> io::Result<bool> {
    if outputs.is_empty() {
        return Ok(true);
    }
    let mut destinations = Vec::new();
    for path in outputs {
        let target = Target::new(path)?;
        if destinations.iter().any(|other| {
            target.same(other)
                || target.path.starts_with(&other.path)
                || other.path.starts_with(&target.path)
        }) {
            return Ok(false);
        }
        destinations.push(target);
    }
    for path in inputs {
        let target = Target::new(path)?;
        if destinations.iter().any(|other| target.same(other)) {
            return Ok(false);
        }
    }
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::ffi::OsString;

    #[test]
    fn report_aliases_are_rejected_before_creating_directories() {
        let temp = tempfile::tempdir().unwrap();
        let source = temp.path().join("Cámara.tiff");
        fs::write(&source, b"original").unwrap();
        let alias = temp.path().join("otra.json");
        fs::hard_link(&source, &alias).unwrap();
        for out in [
            source.clone(),
            alias,
            temp.path().join("nueva/../Cámara.tiff"),
        ] {
            assert!(!disjoint(&[&source], &[out]).unwrap());
        }
        assert!(!temp.path().join("nueva").exists());
        assert_eq!(fs::read(&source).unwrap(), b"original");
    }

    #[test]
    fn identical_inputs_and_duplicate_flags_are_allowed() {
        let temp = tempfile::tempdir().unwrap();
        let original = temp.path().join("datos.json");
        let output = temp.path().join("resumen.json");
        let other = temp.path().join("anterior.json");
        fs::write(&original, b"{}").unwrap();
        fs::write(&other, b"{}").unwrap();
        assert!(disjoint(&[&original, &original], &[output.clone(), other]).unwrap());
        let mut paths = Paths::default();
        paths.positional(original.to_str().unwrap());
        paths.option("--out", original.to_str().unwrap());
        paths.option("--out", output.to_str().unwrap());
        assert!(paths.check("metadata").is_ok());
    }

    #[test]
    fn adjacent_and_legacy_proof_paths_are_reserved() {
        let temp = tempfile::tempdir().unwrap();
        let photo = temp.path().join("image.tif");
        fs::write(&photo, b"source").unwrap();
        for name in ["probraw", "iccraw", "nexoraw"] {
            let mut proof = OsString::from(&photo);
            proof.push(format!(".{name}.proof.json"));
            let mut paths = Paths::default();
            paths.positional(photo.to_str().unwrap());
            paths.option("--out", proof.to_str().unwrap());
            assert!(paths.check("metadata").is_err());
            assert!(!Path::new(&proof).exists());
        }
    }

    #[test]
    fn collisions_between_new_outputs_do_not_depend_on_existing_files() {
        let temp = tempfile::tempdir().unwrap();
        let out = temp.path().join("new/profile.icc");
        let side = out.with_extension("profile.json");
        let mut paths = Paths::default();
        paths.option("--out", out.to_str().unwrap());
        paths.option("--report", side.to_str().unwrap());
        assert!(paths.check("build-profile").is_err());
        assert!(!out.parent().unwrap().exists());
        assert!(!disjoint(&[], &[out.clone(), out.join("sub")]).unwrap());
        assert!(!disjoint(&[], &[out.join("sub"), out]).unwrap());
    }

    #[test]
    fn only_report_commands_treat_the_output_as_a_literal_destination() {
        let temp = tempfile::tempdir().unwrap();
        let file = temp.path().join("image.tiff");
        let mut paths = Paths::default();
        let name = file.to_str().unwrap();
        paths.option("--out", name);
        paths.positional(name);
        assert!(paths.check("metadata").is_err());
        assert!(paths.check("develop").is_ok());
    }

    #[cfg(unix)]
    #[test]
    fn parent_after_directory_link_uses_the_real_directory() {
        let temp = tempfile::tempdir().unwrap();
        fs::create_dir_all(temp.path().join("real/child")).unwrap();
        std::os::unix::fs::symlink("real/child", temp.path().join("link")).unwrap();
        let input = temp.path().join("real/original");
        let alias = temp.path().join("link/../original");
        assert!(!disjoint(&[&input], &[alias]).unwrap());
    }
}
