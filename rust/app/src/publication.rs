//! Publish new artifacts without clobbering collisions. For known ProbRAW
//! documents compare the exact input snapshot before each replacement.
use std::{
    collections::HashSet,
    fs,
    io::{self, Write},
    path::{Path, PathBuf},
};
use tempfile::NamedTempFile;

pub(crate) type Previous = Option<Vec<u8>>;

fn regular(path: &Path) -> bool {
    !path.ancestors().any(Path::is_symlink)
        && crate::calibration::writable_path(path)
        && (!path.exists() || path.is_file())
}

pub(crate) fn snapshot(path: &Path) -> Option<Previous> {
    if !regular(path) {
        return None;
    }
    match fs::read(path) {
        Ok(bytes) => Some(Some(bytes)),
        Err(err) if err.kind() == io::ErrorKind::NotFound => Some(None),
        _ => None,
    }
}

// A dangling link reserves its directory entry just like a regular file.
pub(crate) fn vacant(path: &Path) -> io::Result<bool> {
    match fs::symlink_metadata(path) {
        Ok(_) => Ok(false),
        Err(err) if err.kind() == io::ErrorKind::NotFound => Ok(true),
        Err(err) => Err(err),
    }
}

pub(crate) fn version(path: &Path, index: u64) -> io::Result<PathBuf> {
    let mut name = path
        .file_stem()
        .ok_or(io::ErrorKind::InvalidInput)?
        .to_owned();
    if index > 1 {
        name.push(format!("_v{index:03}"));
        if let Some(ext) = path.extension() {
            name.push(".");
            name.push(ext);
        }
        Ok(path.with_file_name(name))
    } else {
        Ok(path.to_owned())
    }
}

pub(crate) fn key(path: &Path) -> Option<PathBuf> {
    let path = std::path::absolute(path).ok()?;
    #[cfg(windows)]
    let path = PathBuf::from(path.to_str()?.to_lowercase());
    Some(path)
}

// Large intermediate TIFFs must not all be held in memory during a repeat.
enum Backup {
    Document(Vec<u8>),
    Artifact { file: NamedTempFile, digest: String },
}

pub(crate) struct Staged {
    path: PathBuf,
    pub(crate) file: NamedTempFile,
    previous: Option<Backup>,
}

fn conflict(path: &Path) -> io::Error {
    io::Error::new(
        io::ErrorKind::AlreadyExists,
        format!(
            "El archivo de destino cambió durante la operación: {}",
            path.display()
        ),
    )
}

impl Staged {
    pub(crate) fn new(folder: &Path, path: &Path, data: &[u8]) -> Option<Self> {
        Self::write(folder, path, data, None).ok()
    }

    pub(crate) fn write(
        folder: &Path,
        path: &Path,
        data: &[u8],
        previous: Previous,
    ) -> io::Result<Self> {
        let mut file = NamedTempFile::new_in(folder)?;
        file.write_all(data)?;
        file.flush()?;
        Ok(Self::from_file(file, path, previous))
    }

    pub(crate) fn from_file(file: NamedTempFile, path: &Path, previous: Previous) -> Self {
        Self {
            path: path.to_owned(),
            file,
            previous: previous.map(Backup::Document),
        }
    }

    pub(crate) fn replace_artifact(
        file: NamedTempFile,
        path: &Path,
        digest: String,
    ) -> io::Result<Self> {
        if !regular(path) {
            return Err(conflict(path));
        }
        let parent = file.path().parent().ok_or(io::ErrorKind::InvalidInput)?;
        let mut old = NamedTempFile::new_in(parent)?;
        io::copy(&mut fs::File::open(path)?, &mut old)?;
        old.flush()?;
        if core_rs::port::sha256_file(old.path())? != digest {
            return Err(conflict(path));
        }
        Ok(Self {
            path: path.to_owned(),
            file,
            previous: Some(Backup::Artifact { file: old, digest }),
        })
    }

    fn check(&self) -> io::Result<()> {
        let path = &self.path;
        if !regular(path)
            || match &self.previous {
                Some(Backup::Document(old)) => fs::read(path)? != *old,
                Some(Backup::Artifact { digest, .. }) => {
                    core_rs::port::sha256_file(path)? != *digest
                }
                None => path.try_exists()?,
            }
        {
            return Err(conflict(path));
        }
        Ok(())
    }

    fn install(mut self) -> io::Result<Installed> {
        let digest = core_rs::port::sha256_file(self.file.path())?;
        let mut delays = [7, 13, 23, 37, 53, 79, 107].into_iter();
        loop {
            self.check()?;
            if self.previous.is_none() {
                self.file.persist_noclobber(&self.path)?;
                break;
            }
            match self.file.persist(&self.path) {
                Ok(_) => break,
                Err(err) => {
                    let retry =
                        cfg!(windows) && matches!(err.error.raw_os_error(), Some(5 | 32 | 33));
                    let Some(ms) = delays.next().filter(|_| retry) else {
                        return Err(err.error);
                    };
                    self.file = err.file;
                    std::thread::sleep(std::time::Duration::from_millis(ms));
                }
            }
        }
        Ok(Installed {
            path: self.path,
            previous: self.previous,
            digest,
        })
    }
}

struct Installed {
    path: PathBuf,
    previous: Option<Backup>,
    digest: String,
}

impl Installed {
    // Never delete a version subsequently edited by another application.
    fn undo(self) -> io::Result<()> {
        let path = self.path;
        let backup = match self.previous {
            Some(Backup::Document(old)) => {
                let mut file = NamedTempFile::new_in(path.parent().unwrap_or(Path::new(".")))?;
                file.write_all(&old)?;
                file.flush()?;
                Some(file)
            }
            Some(Backup::Artifact { file, .. }) => Some(file),
            None => None,
        };
        if !regular(&path) || core_rs::port::sha256_file(&path)? != self.digest {
            return Err(conflict(&path));
        }
        match backup {
            Some(file) => {
                file.persist(path)?;
            }
            None => fs::remove_file(path)?,
        }
        Ok(())
    }
}

pub(crate) fn publish(staged: Vec<Staged>) -> io::Result<()> {
    let mut seen = HashSet::new();
    for file in &staged {
        if !seen.insert(key(&file.path).ok_or_else(|| conflict(&file.path))?) {
            return Err(conflict(&file.path));
        }
        file.check()?;
    }
    let mut installed: Vec<Installed> = vec![];
    for file in staged {
        match file.install() {
            Ok(version) => installed.push(version),
            Err(error) => {
                let mut errors = vec![];
                for item in installed.into_iter().rev() {
                    if let Err(e) = item.undo() {
                        errors.push(e.to_string())
                    }
                }
                if errors.is_empty() {
                    return Err(error);
                }
                return Err(io::Error::other(format!(
                    "{error}. No se pudo revertir: {}",
                    errors.join(", ")
                )));
            }
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn stale_document_prevents_installing_its_siblings() {
        let dir = tempfile::tempdir().unwrap();
        let p = dir.path().join("manifest.json");
        let q = dir.path().join("image.tiff");
        fs::write(&p, b"old").unwrap();
        let files = vec![
            Staged::new(dir.path(), &q, b"image").unwrap(),
            Staged::write(dir.path(), &p, b"new", snapshot(&p).unwrap()).unwrap(),
        ];
        fs::write(&p, b"user").unwrap();
        assert!(publish(files).is_err());
        assert_eq!(fs::read(p).unwrap(), b"user");
        assert!(!q.exists());
    }
    #[test]
    fn rollback_restores_old_and_never_touches_a_concurrent_edit() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("data");
        fs::write(&path, b"first").unwrap();
        let replace = || {
            Staged::write(dir.path(), &path, b"second", snapshot(&path).unwrap())
                .unwrap()
                .install()
                .unwrap()
        };
        replace().undo().unwrap();
        assert_eq!(fs::read(&path).unwrap(), b"first");
        let installed = replace();
        fs::write(&path, b"user").unwrap();
        assert!(installed.undo().is_err());
        assert_eq!(fs::read(&path).unwrap(), b"user");
    }
}
