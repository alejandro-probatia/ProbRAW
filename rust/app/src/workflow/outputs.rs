//! Keep intermediate images and session files private while a native request
//! can still fall back. Explicit destinations may be on a different volume.
use super::*;
use crate::{builder, publication};
use std::io;
use tempfile::{NamedTempFile, TempDir};

type Files = Vec<(PathBuf, PathBuf)>;

pub(super) struct Outputs {
    private: TempDir,
    pub folder: PathBuf,
    pub work: PathBuf,
    extra: Files,
    profile: builder::ProfileFiles,
    record: record::Record,
    inputs: Vec<PathBuf>,
    has_profile: bool,
    legacy: bool,
}

fn available(path: &Path) -> bool {
    !path.ancestors().any(Path::is_symlink) && crate::calibration::writable_path(path)
}

impl Outputs {
    pub fn new(work: &Path, record: record::Record, inputs: Vec<PathBuf>) -> Option<Self> {
        if work.ancestors().any(|p| p.is_symlink() || p.is_file()) {
            return None;
        }
        let private = tempfile::Builder::new()
            .prefix("probraw-calibration-")
            .tempdir()
            .ok()?;
        let folder = private.path().join("work");
        fs::create_dir(&folder).ok()?;
        Some(Self {
            private,
            folder,
            work: work.to_owned(),
            extra: vec![],
            profile: builder::ProfileFiles::new(),
            inputs,
            record,
            has_profile: false,
            legacy: false,
        })
    }

    // A changed QA limit reclassifies the same session. Only replace the
    // prior validation report when the corresponding profile identifies it
    // and both documents agree on the measurements and previous limits.
    pub fn session_profile(
        &mut self,
        out: &Path,
        report: &Path,
        validation: Option<&Path>,
    ) -> Option<()> {
        self.profile = builder::profile_files(out, report)?;
        if let Some(bytes) = self.profile.get(&publication::key(report)?)?.as_deref() {
            self.has_profile = true;
            let old: Value = serde_json::from_slice(bytes).ok()?;
            if let Some(recipe) = old["metadata"]["profile_recipe_path"].as_str() {
                self.legacy = old["metadata"]["session_profile_status"].is_object()
                    && crate::usage::location(Path::new(recipe)).ok()?
                        == crate::usage::location(&self.work.join("recipe_profile_scientific.yml"))
                            .ok()?;
            }
        }
        let Some(path) = validation else {
            return Some(());
        };
        let key = publication::key(path)?;
        if self.profile.contains_key(&key) {
            return None;
        }
        let previous = publication::snapshot(path)?;
        if let Some(bytes) = &previous {
            let original = self.profile.get(&publication::key(report)?)?.as_deref()?;
            let document: Value = serde_json::from_slice(original).ok()?;
            let status = &document["metadata"]["session_profile_status"];
            let qa: Value = serde_json::from_slice(bytes).ok()?;
            if publication::key(Path::new(status["qa_report_path"].as_str()?))? != key
                || !qa["checks"].is_array()
                || !qa["training_captures"].is_array()
                || !qa["validation_captures"].is_array()
                || !qa["thresholds"].is_object()
                || qa["thresholds"] != status["thresholds"]
                || qa["training_error_summary"] != status["training_error_summary"]
                || qa["status"] != status["validation_status"]
            {
                return None;
            }
        }
        self.profile.insert(key, previous);
        Some(())
    }

    pub fn extra(&mut self, target: &Path) -> Option<PathBuf> {
        // Only the staging path is used here. prepare() checks every
        // destination together, before the first public write.
        let path = self
            .private
            .path()
            .join(self.extra.len().to_string())
            .join(target.file_name()?);
        fs::create_dir(path.parent()?).ok()?;
        self.extra.push((path.clone(), target.to_owned()));
        Some(path)
    }

    pub fn json(&mut self, target: &Path, value: &Value) -> Option<()> {
        fs::write(self.extra(target)?, qa_rs::port::dump(value)).ok()
    }

    // Walk only the tree we created, without following links. Reuse matching
    // artifacts in an existing work directory, preserving unrelated files.
    fn inventory(&self) -> Option<(Vec<PathBuf>, Files)> {
        let mut dirs = vec![self.work.clone()];
        let mut files = self.extra.clone();
        let mut todo = vec![self.folder.clone()];
        while let Some(folder) = todo.pop() {
            for entry in fs::read_dir(folder).ok()? {
                let path = entry.ok()?.path();
                let target = self.work.join(path.strip_prefix(&self.folder).ok()?);
                if path.is_symlink() {
                    return None;
                }
                if path.is_dir() {
                    dirs.push(target);
                    todo.push(path);
                } else {
                    files.push((path, target));
                }
            }
        }
        Some((dirs, files))
    }

    fn conflict(&self, target: &Path) -> Problem {
        if self.record.previous.is_none()
            && self.legacy
            && target.strip_prefix(&self.work).is_ok_and(|r| {
                r.components()
                    .all(|p| matches!(p, std::path::Component::Normal(_)))
            })
        {
            Problem::Legacy
        } else {
            Problem::File(format!(
                "No se puede sustituir una medición ajena o modificada: {}. Elija otro directorio de trabajo.",
                target.display()
            ))
        }
    }

    pub fn prepare(&mut self) -> Result<Plan, Problem> {
        let (dirs, files) = self
            .inventory()
            .ok_or_else(|| Problem::File("No se pueden enumerar las mediciones.".into()))?;
        let mut incoming = vec![];
        let invalid = |path: &Path| {
            Problem::File(format!(
                "Destino no válido para el perfilado: {}",
                path.display()
            ))
        };
        for dir in &dirs {
            if dir.ancestors().any(|p| p.is_symlink() || p.is_file()) {
                return Err(invalid(dir));
            }
        }
        let mut targets: Vec<_> = files.iter().map(|(_, p)| p.clone()).collect();
        targets.push(self.record.path.clone());
        let inputs: Vec<_> = self.inputs.iter().map(PathBuf::as_path).collect();
        if !crate::usage::disjoint(&inputs, &targets)? {
            return Err(Problem::File("La salida coincide con un archivo de entrada o con otra salida. Elija una ruta distinta.".into()));
        }
        for (source, target) in files {
            let key = publication::key(&target).ok_or_else(|| invalid(&target))?;
            if !available(&target) || !source.is_file() {
                return Err(invalid(&target));
            }
            let hash = core_rs::port::sha256_file(&source)?;
            let prior = self
                .record
                .track(&target, hash.clone())
                .ok_or_else(|| invalid(&target))?;
            if let Some(previous) = self.profile.get(&key) {
                if let (Some(expected), Some(bytes)) = (&prior, previous) {
                    use sha2::{Digest, Sha256};
                    if format!("{:x}", Sha256::digest(bytes)) != *expected {
                        return Err(self.conflict(&target));
                    }
                }
                incoming.push((source, target, Prior::Small(previous.clone())));
                continue;
            }
            let old = if !publication::vacant(&target)? {
                let current = core_rs::port::sha256_file(&target)?;
                if current == hash {
                    continue;
                }
                if prior.as_ref() != Some(&current) {
                    return Err(self.conflict(&target));
                }
                Prior::Measured(current)
            } else {
                Prior::Small(None)
            };
            incoming.push((source, target, old));
        }
        if self.record.has_entries() {
            let path = self.private.path().join("record");
            self.record.save(&path)?;
            incoming.push((
                path,
                self.record.path.clone(),
                Prior::Small(self.record.previous.clone()),
            ));
        }
        Ok(Plan { dirs, incoming })
    }

    pub fn reject(&mut self, msg: &str) -> Option<ExitCode> {
        // A failed measurement must not replace data belonging to a
        // previously published profile. A completed QA rejection is
        // different: the caller publishes its full, rejected assessment.
        if !self.has_profile {
            match self.prepare() {
                Ok(plan) => {
                    if let Err(e) = plan.install() {
                        return Some(cli::error(&e.to_string()));
                    }
                }
                Err(Problem::File(message)) => return Some(cli::error(&message)),
                Err(Problem::Legacy) => {}
            }
        }
        Some(cli::error(msg))
    }
}

pub(super) enum Problem {
    Legacy,
    File(String),
}
impl From<io::Error> for Problem {
    fn from(e: io::Error) -> Self {
        Self::File(e.to_string())
    }
}
enum Prior {
    Small(publication::Previous),
    Measured(String),
}
pub(super) struct Plan {
    dirs: Vec<PathBuf>,
    incoming: Vec<(PathBuf, PathBuf, Prior)>,
}

impl Plan {
    pub fn install(self) -> io::Result<()> {
        for dir in self.dirs {
            fs::create_dir_all(dir)?;
        }
        let mut staged = Vec::new();
        for (source, target, previous) in self.incoming {
            let dir = target
                .parent()
                .filter(|p| !p.as_os_str().is_empty())
                .unwrap_or(Path::new("."));
            fs::create_dir_all(dir)?;
            let mut tmp = NamedTempFile::new_in(dir)?;
            io::copy(&mut fs::File::open(source)?, &mut tmp)?;
            staged.push(match previous {
                Prior::Small(previous) => publication::Staged::from_file(tmp, &target, previous),
                Prior::Measured(digest) => {
                    publication::Staged::replace_artifact(tmp, &target, digest)?
                }
            });
        }
        publication::publish(staged)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn setup(folder: &Path) -> Outputs {
        let work = folder.join("work");
        let record =
            record::Record::open(&folder.join("home"), &work, &folder.join("camera.icc")).unwrap();
        Outputs::new(&work, record, vec![]).unwrap()
    }
    fn write(folder: &Path, text: &[u8]) {
        let mut s = setup(folder);
        fs::write(s.folder.join("one"), text).unwrap();
        s.prepare().ok().unwrap().install().unwrap();
    }
    #[test]
    fn matching_workspace_is_reusable_and_conflicts_are_untouched() {
        let base = tempfile::tempdir().unwrap();
        let root = base.path().join("work");
        fs::create_dir(&root).unwrap();
        fs::write(root.join("one"), b"first").unwrap();
        fs::write(root.join("other"), b"unrelated").unwrap();
        let mut s = setup(base.path());
        fs::write(s.folder.join("one"), b"second").unwrap();
        fs::write(s.folder.join("new"), b"data").unwrap();
        assert!(matches!(s.prepare(), Err(Problem::File(_))));
        assert_eq!(fs::read(root.join("one")).unwrap(), b"first");
        assert!(!root.join("new").exists());
        write(base.path(), b"first");
        write(base.path(), b"second");
        assert_eq!(fs::read(root.join("one")).unwrap(), b"second");
        assert_eq!(fs::read(root.join("other")).unwrap(), b"unrelated");
    }
    #[test]
    fn a_changed_measurement_blocks_siblings_and_prior_receipts_survive() {
        let base = tempfile::tempdir().unwrap();
        let path = base.path().join("work/one");
        write(base.path(), b"first");
        let mut s = setup(base.path());
        fs::write(s.folder.join("one"), b"again").unwrap();
        fs::write(s.folder.join("extra"), b"data").unwrap();
        let plan = s.prepare().ok().unwrap();
        fs::write(&path, b"user").unwrap();
        assert!(plan.install().is_err());
        assert_eq!(fs::read(&path).unwrap(), b"user");
        assert!(!path.with_file_name("extra").exists());
        let mut retry = setup(base.path());
        fs::write(retry.folder.join("one"), b"updated").unwrap();
        assert!(matches!(retry.prepare(), Err(Problem::File(_))));
        fs::write(&path, b"first").unwrap();
        write(base.path(), b"again");
        assert_eq!(fs::read(path).unwrap(), b"again");
    }
    #[test]
    fn input_alias_is_protected_even_when_a_previous_export_matches() {
        let base = tempfile::tempdir().unwrap();
        let path = base.path().join("work/one");
        write(base.path(), b"first");
        let alias = base.path().join("input");
        fs::hard_link(&path, &alias).unwrap();
        let mut s = setup(base.path());
        s.inputs.push(alias);
        fs::write(s.folder.join("one"), b"again").unwrap();
        assert!(matches!(s.prepare(), Err(Problem::File(_))));
        assert_eq!(fs::read(path).unwrap(), b"first");
    }
    #[test]
    fn invalid_registry_never_grants_ownership() {
        let base = tempfile::tempdir().unwrap();
        write(base.path(), b"first");
        let s = setup(base.path());
        let saved = fs::read(&s.record.path).unwrap();
        assert!(!String::from_utf8(saved).unwrap().contains("work"));
        fs::write(&s.record.path, b"{}").unwrap();
        assert!(
            record::Record::open(
                &base.path().join("home"),
                &s.work,
                &base.path().join("camera.icc")
            )
            .is_err()
        );
        assert_eq!(fs::read(&s.record.path).unwrap(), b"{}");
    }
}
