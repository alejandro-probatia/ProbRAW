//! Plan public develop outputs together. Return the paths requested by the
//! caller in reports, but reserve physical neighbours before writing either TIFF.
use super::write_error;
use crate::publication::{self, Staged};
use std::{
    fs, io,
    path::{Path, PathBuf},
    process::ExitCode,
};

struct Target {
    reported: PathBuf,
    physical: PathBuf,
}

fn parent(path: &Path) -> &Path {
    path.parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or(Path::new("."))
}

fn directory(path: &Path) -> Result<PathBuf, ExitCode> {
    let dir = parent(path);
    fs::create_dir_all(dir)
        .and_then(|()| dir.canonicalize())
        .map_err(|error| {
            #[cfg(windows)]
            if error.raw_os_error() == Some(183) {
                let reason = error.to_string();
                let message = reason
                    .split(" (os error")
                    .next()
                    .unwrap_or(&reason)
                    .trim_end_matches('.');
                return crate::cli::error(&format!(
                    "[WinError 183] {message}: {}",
                    core_rs::port::quoted(&dir.to_string_lossy())
                ));
            }
            write_error(dir, error)
        })
}

fn select(requested: &Path, dir: &Path, reserved: Option<&Target>) -> io::Result<Target> {
    let taken = reserved
        .map(|t| publication::key(&t.physical).ok_or(io::ErrorKind::InvalidInput))
        .transpose()?;
    for index in 1_u64.. {
        let reported = publication::version(requested, index)?;
        let physical = dir.join(reported.file_name().ok_or(io::ErrorKind::InvalidInput)?);
        if (taken.is_none() || publication::key(&physical) != taken)
            && publication::vacant(&physical)?
        {
            return Ok(Target { reported, physical });
        }
    }
    Err(io::Error::other("No hay un nombre libre para el TIFF"))
}

impl Target {
    fn stage(&self, bytes: &[u8]) -> Result<Staged, ExitCode> {
        Staged::write(parent(&self.physical), &self.physical, bytes, None)
            .map_err(|e| write_error(&self.reported, e))
    }
}

pub(super) fn save(
    out: &Path,
    bytes: &[u8],
    audit: Option<(&Path, &[u8])>,
) -> Result<(PathBuf, Option<PathBuf>), ExitCode> {
    // Reserving a name is optimistic. Another process may install a file
    // after selection but before persist_noclobber. Never retry an I/O or
    // rollback error. A retry does not re-decode the source photograph.
    let dir = directory(out)?;
    let linear = audit
        .map(|(path, bytes)| directory(path).map(|d| (path, bytes, d)))
        .transpose()?;
    let mut retries = 32;
    loop {
        let result = select(out, &dir, None).map_err(|e| write_error(out, e))?;
        let (commit, second) = if let Some((path, data, folder)) = &linear {
            // The rendered image keeps priority if the two names converge.
            let audit = select(path, folder, Some(&result)).map_err(|e| write_error(path, e))?;
            let files = vec![audit.stage(data)?, result.stage(bytes)?];
            (publication::publish(files), Some(audit.reported))
        } else {
            // No rollback hash is needed for a single file, including
            // the desktop's private full-size intermediate.
            let file = result.stage(bytes)?;
            let commit = file
                .file
                .persist_noclobber(&result.physical)
                .map(drop)
                .map_err(|e| e.error);
            (commit, None)
        };
        match commit {
            Ok(()) => return Ok((result.reported, second)),
            Err(e) if e.kind() == io::ErrorKind::AlreadyExists && retries > 0 => {
                retries -= 1;
            }
            Err(e) => return Err(write_error(&result.reported, e)),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn converging_names_preserve_prior_versions_and_both_outputs() {
        let dir = tempfile::tempdir().unwrap();
        let raw = dir.path().join("Cámara.tiff");
        fs::write(&raw, b"original").unwrap();
        let request = dir.path().join("sub/../Cámara_v002.tiff");
        let (out, audit) = save(&raw, b"final", Some((&request, b"linear"))).unwrap();
        assert_eq!(out, dir.path().join("Cámara_v002.tiff"));
        let linear = audit.unwrap();
        assert_eq!(linear, dir.path().join("sub/../Cámara_v002_v002.tiff"));
        assert_eq!(fs::read(raw).unwrap(), b"original");
        assert_eq!(fs::read(out).unwrap(), b"final");
        assert_eq!(fs::read(linear).unwrap(), b"linear");
    }
    #[test]
    fn failed_second_destination_leaves_no_orphan() {
        let dir = tempfile::tempdir().unwrap();
        let bad = dir.path().join("document");
        let valid = dir.path().join("output.tiff");
        fs::write(&bad, b"keep").unwrap();
        for (tiff, audit) in [
            (&valid, bad.join("a.tiff")),
            (&bad.join("b.tiff"), valid.clone()),
        ] {
            assert!(save(tiff, b"output", Some((&audit, b"linear"))).is_err());
            assert!(!valid.exists());
            assert_eq!(fs::read(&bad).unwrap(), b"keep");
        }
    }

    #[test]
    fn simultaneous_writers_keep_their_own_pairs() {
        let root = tempfile::tempdir().unwrap();
        let path = root.path().join("paper.tiff");
        fs::write(&path, b"keep").unwrap();
        let gate = std::sync::Barrier::new(4);
        std::thread::scope(|scope| {
            let workers = (1u8..=4)
                .map(|i| {
                    let gate = &gate;
                    let path = &path;
                    scope.spawn(move || {
                        gate.wait();
                        let (first, second) = save(path, &[i], Some((path, &[i + 10]))).unwrap();
                        let second = second.unwrap();
                        assert_ne!(first, second);
                        assert_eq!(fs::read(first).unwrap(), [i]);
                        assert_eq!(fs::read(second).unwrap(), [i + 10]);
                    })
                })
                .collect::<Vec<_>>();
            for q in workers {
                q.join().unwrap();
            }
        });
        assert_eq!(fs::read(path).unwrap(), b"keep");
        assert_eq!(fs::read_dir(root.path()).unwrap().count(), 9);
    }
}
