//! During a timestamp request all unpublished batch data, including finished
//! jobs, must disappear if the process is terminated. Use OS-managed temporary
//! files for that interval. Unsigned batches keep the direct rename path.
use crate::publication::{Previous, Staged};
use std::{
    fs::File,
    io::{self, Seek, Write},
    path::{Path, PathBuf},
};
use tempfile::NamedTempFile;

pub(super) enum Pending {
    Named(Staged),
    Temporary {
        folder: PathBuf,
        path: PathBuf,
        file: File,
        previous: Previous,
    },
}

impl Pending {
    pub(super) fn write(
        folder: &Path,
        path: &Path,
        data: &[u8],
        previous: Previous,
        private: bool,
    ) -> Option<Self> {
        if !private {
            return Staged::write(folder, path, data, previous)
                .ok()
                .map(Self::Named);
        }
        let mut file = tempfile::tempfile_in(folder).ok()?;
        file.write_all(data).ok()?;
        Some(Self::Temporary {
            folder: folder.to_owned(),
            path: path.to_owned(),
            file,
            previous,
        })
    }

    pub(super) fn file(&mut self) -> &mut File {
        match self {
            Self::Named(stage) => stage.file.as_file_mut(),
            Self::Temporary { file, .. } => file,
        }
    }

    pub(super) fn stage(self) -> io::Result<Staged> {
        let (folder, path, mut file, previous) = match self {
            Self::Named(stage) => return Ok(stage),
            Self::Temporary {
                folder,
                path,
                file,
                previous,
            } => (folder, path, file, previous),
        };
        let mut named = NamedTempFile::new_in(folder)?;
        file.rewind()?;
        if io::copy(&mut file, named.as_file_mut())? != file.metadata()?.len() {
            return Err(io::ErrorKind::UnexpectedEof.into());
        }
        named.flush()?;
        Ok(Staged::from_file(named, &path, previous))
    }
}
