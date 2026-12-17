//! A private record of generated intermediates. Never infer ownership from a
//! file extension or the fact that a directory was once used by ProbRAW.
use super::*;
use crate::publication;
use sha2::{Digest, Sha256};
use std::io;

const FORMAT: &str = "probraw.measurements.v1";

fn digest(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

fn key(path: &Path) -> Option<String> {
    Some(digest(
        crate::usage::location(path)
            .ok()?
            .as_os_str()
            .as_encoded_bytes(),
    ))
}

fn valid_digest(value: &str) -> bool {
    value.len() == 64 && value.bytes().all(|v| v.is_ascii_hexdigit())
}

pub(super) struct Record {
    pub path: PathBuf,
    pub previous: publication::Previous,
    hashes: BTreeMap<String, String>,
}

impl Record {
    pub fn open(base: &Path, work: &Path, profile: &Path) -> Result<Self, String> {
        // Scope permissions to a specific ICC, even if callers share a workspace.
        let scope = format!(
            "{}:{}",
            key(work).ok_or("No se puede identificar el directorio de mediciones.")?,
            key(profile).ok_or("No se puede identificar la ruta del perfil.")?
        );
        let path = base
            .join("measurements")
            .join(format!("{}.json", digest(scope.as_bytes())));
        let invalid = || {
            format!(
                "No se puede comprobar el registro de mediciones de {}.",
                work.display()
            )
        };
        let previous = publication::snapshot(&path).ok_or_else(invalid)?;
        let hashes = if let Some(bytes) = &previous {
            let (kind, hashes): (String, BTreeMap<String, String>) =
                serde_json::from_slice(bytes).map_err(|_| invalid())?;
            if kind != FORMAT
                || !hashes
                    .iter()
                    .all(|(k, h)| valid_digest(k) && valid_digest(h))
            {
                return Err(invalid());
            }
            hashes
        } else {
            BTreeMap::new()
        };
        Ok(Self {
            path,
            previous,
            hashes,
        })
    }

    // Return the hash from BEFORE the operation. Keep entries that a
    // minimal pass did not produce, so a later full pass can check them.
    pub fn track(&mut self, target: &Path, sha: String) -> Option<Option<String>> {
        Some(self.hashes.insert(key(target)?, sha))
    }

    pub fn has_entries(&self) -> bool {
        !self.hashes.is_empty()
    }

    pub fn save(&self, stage: &Path) -> io::Result<()> {
        fs::write(stage, serde_json::to_vec(&(FORMAT, &self.hashes))?)
    }
}

// Only follow an automatically numbered direct child of this workspace,
// identified by both the existing profile and our own local record.
pub(super) fn active(opts: &BTreeMap<&str, PathBuf>, home: &Path) -> Option<PathBuf> {
    let work = &opts["--workdir"];
    let report = qa_rs::port::read_json(&opts["--profile-report"]).ok()?;
    let recipe = Path::new(report["metadata"]["profile_recipe_path"].as_str()?);
    let dir = recipe.parent()?;
    let part = dir.file_name()?.to_str()?.strip_prefix("probraw_v")?;
    if part.len() < 3
        || !part.bytes().all(|b| b.is_ascii_digit())
        || recipe.file_name()? != "recipe_profile_scientific.yml"
        || key(dir.parent()?)? != key(work)?
        || !dir.is_dir()
        || dir.ancestors().any(Path::is_symlink)
        || Record::open(home, dir, &opts["--profile-out"])
            .ok()?
            .previous
            .is_none()
    {
        return None;
    }
    // The report must be part of a complete, consistent ICC/JSON triplet.
    crate::builder::profile_files(&opts["--profile-out"], &opts["--profile-report"])?;
    Some(work.join(dir.file_name()?))
}

pub(super) fn next(work: &Path) -> io::Result<PathBuf> {
    for i in 2u64.. {
        let dir = work.join(format!("probraw_v{i:03}"));
        if publication::vacant(&dir)? {
            return Ok(dir);
        }
    }
    Err(io::ErrorKind::AlreadyExists.into())
}
