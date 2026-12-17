//! Both Qt save dialogs confirm the exact on-disk destination.
use super::{Editor, Path, PathBuf, Result, fs};
use sha2::{Digest, Sha256};
use std::io::{self, BufWriter, Write};

pub struct ExportTarget {
    path: PathBuf,
    source: PathBuf,
    previous: Option<[u8; 32]>,
}

fn snapshot(path: &Path) -> io::Result<Option<[u8; 32]>> {
    match fs::symlink_metadata(path) {
        Err(err) if err.kind() == io::ErrorKind::NotFound => Ok(None),
        Err(err) => Err(err),
        Ok(meta) if !meta.is_file() => Err(io::Error::other("Destino no regular")),
        Ok(_) => {
            let mut reader = fs::File::open(path)?;
            let mut hash = Sha256::new();
            io::copy(&mut reader, &mut hash)?;
            Ok(Some(hash.finalize().into()))
        }
    }
}

impl Editor {
    pub(super) fn export_target(
        &self,
        path: PathBuf,
        protected_message: &str,
    ) -> Result<Box<ExportTarget>> {
        if self.selecting() || self.decoding() || self.image.is_none() {
            return Err("Espere a que se muestre una imagen".into());
        }
        if !path.is_absolute() || path.file_name().is_none() {
            return Err("Elija un archivo de destino".into());
        }
        let error = || format!("No se pudo guardar: {}", path.display());
        let previous = snapshot(&path).map_err(|_| error())?;
        if previous.is_some() {
            let dest = path.canonicalize().map_err(|_| error())?;
            let source = self.path.canonicalize().map_err(|_| error())?;
            let originals = self.session.as_ref().and_then(|s| s.image_folder("raw"));
            let protected = match originals {
                Some(folder) => dest.starts_with(folder.canonicalize().map_err(|_| error())?),
                None => false,
            };
            if source == dest || protected {
                return Err(protected_message.into());
            }
        }
        Ok(Box::new(ExportTarget {
            path,
            previous,
            source: self.path.clone(),
        }))
    }

    pub fn mtf_target(&self, selected: &str) -> Result<Box<ExportTarget>> {
        self.export_target(
            PathBuf::from(selected),
            "El CSV no puede sustituir una imagen original. Elija otro destino.",
        )
    }

    pub fn save_mtf_csv(
        &self,
        target: &ExportTarget,
        measurement: &str,
        pitch: f64,
        origin: &str,
    ) -> Result<()> {
        if self.selecting() || self.decoding() || self.path != target.source {
            return Err("Ha cambiado la fotografía seleccionada.".into());
        }
        let data = self.format_measurement(measurement, pitch, origin, true)?;
        target
            .write_with(|writer| writer.write_all(data.as_bytes()))
            .map_err(|_| format!("No se pudo guardar: {}", target.path.display()))
    }
}

impl ExportTarget {
    pub fn output_path(&self) -> String {
        self.path.to_string_lossy().into_owned()
    }
    pub fn replaces_file(&self) -> bool {
        self.previous.is_some()
    }

    pub(super) fn write_with(
        &self,
        encode: impl FnOnce(&mut BufWriter<fs::File>) -> io::Result<()>,
    ) -> io::Result<()> {
        let dir = self
            .path
            .parent()
            .ok_or_else(|| io::Error::other("Falta el directorio"))?;
        fs::create_dir_all(dir)?;
        let temp = tempfile::NamedTempFile::new_in(dir)?;
        let mut writer = BufWriter::new(temp.reopen()?);
        encode(&mut writer)?;
        writer.flush()?;
        drop(writer);
        // Check the destination again after encoding. A new or modified file needs a fresh confirmation.
        if self.previous.is_some() {
            if snapshot(&self.path)? != self.previous {
                return Err(io::Error::other("El archivo ha cambiado"));
            }
            temp.persist(&self.path)?;
        } else {
            temp.persist_noclobber(&self.path)?;
        }
        Ok(())
    }
}
