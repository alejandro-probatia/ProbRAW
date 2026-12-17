//! Recover adjustment profiles, earlier exports and annotations from the
//! active RAW document. Legacy files are read in precedence order, never edited.
use crate::publication::{self, Previous, Staged};
use qa_rs::port::dump;
use serde_json::{Value, json};
use std::path::{Path, PathBuf};

pub(super) fn manifest(path: &Path) -> Option<Previous> {
    let previous = publication::snapshot(path)?;
    if let Some(bytes) = &previous {
        let record: Value = serde_json::from_slice(bytes).ok()?;
        let hash = record["recipe_sha256"].as_str()?;
        if hash.len() != 64
            || !hash.bytes().all(|b| b.is_ascii_hexdigit())
            || !record["color_management_mode"].is_string()
            || !record["profile_path"].is_string()
            || !record["software_version"].is_string()
            || !record["output_color_space"].is_string()
            || !record["entries"].as_array()?.iter().all(|entry| {
                [
                    "source_raw",
                    "source_sha256",
                    "output_tiff",
                    "output_sha256",
                    "linear_audit_tiff",
                    "proof_path",
                    "proof_sha256",
                ]
                .iter()
                .all(|&key| entry[key].is_string())
            })
        {
            return None;
        }
    }
    Some(previous)
}

/// Keep the stable name for the most recent successful CLI batch. The exact
/// previous bytes are installed under a vacant name in the same transaction.
/// Skipping a link (even a dangling link) avoids writing through anyone's file.
pub(super) fn stage_manifest(
    staged: &mut Vec<Staged>,
    folder: &Path,
    path: &Path,
    body: &[u8],
    previous: Previous,
) -> Option<()> {
    if let Some(old) = &previous {
        let mut index = 2;
        let archive = loop {
            let candidate = publication::version(path, index).ok()?;
            if publication::vacant(&candidate).ok()? {
                break candidate;
            }
            index = index.checked_add(1)?;
        };
        staged.push(Staged::new(folder, &archive, old)?);
    }
    staged.push(Staged::write(folder, path, body, previous).ok()?);
    Some(())
}

pub(super) struct History {
    path: PathBuf,
    previous: Previous,
    data: Value,
}

fn text<'a>(value: &'a Value, default: &'a str) -> &'a str {
    value.as_str().filter(|s| !s.is_empty()).unwrap_or(default)
}

impl History {
    pub(super) fn load(source: &Path) -> Option<Self> {
        let name = |suffix: &str| {
            let mut s = source.as_os_str().to_owned();
            s.push(suffix);
            PathBuf::from(s)
        };
        let path = name(".probraw.json");
        let previous = publication::snapshot(&path)?;
        let mut data = Value::Null;
        if let Some(bytes) = &previous {
            data = serde_json::from_slice(bytes).ok()?;
        } else {
            for suffix in [".nexoraw.json", ".iccraw.json"] {
                let legacy = name(suffix);
                if legacy.is_symlink() {
                    return None;
                }
                if legacy.try_exists().ok()? {
                    if !legacy.is_file() {
                        return None;
                    }
                    data = serde_json::from_slice(&std::fs::read(legacy).ok()?).ok()?;
                    break;
                }
            }
        }
        if (previous.is_some() || !data.is_null())
            && !matches!(
                data["schema"].as_str()?,
                "org.probatia.probraw.raw-sidecar.v1"
                    | "org.probatia.nexoraw.raw-sidecar.v1"
                    | "org.probatia.iccraw.raw-sidecar.v1"
            )
        {
            return None;
        }
        Some(Self {
            path,
            previous,
            data,
        })
    }

    fn merge(&self, fresh: &mut Value) {
        if let Some(created) = self.data["created_at"].as_str().filter(|s| !s.is_empty()) {
            fresh["created_at"] = json!(created);
        }
        if let Some(outputs) = self.data["outputs"].as_array() {
            // The new export occupies the last slot of the 50-entry history.
            let mut recent = outputs[outputs.len().saturating_sub(49)..].to_vec();
            recent.push(fresh["outputs"][0].clone());
            fresh["outputs"] = Value::Array(recent);
        }
        for kind in ["icc", "color_contrast", "detail", "raw_export"] {
            let block = &self.data["adjustment_profiles"][kind];
            fresh["adjustment_profiles"][kind] = json!({
                "id":text(&block["id"],""),"name":text(&block["name"],""),
                "kind":text(&block["kind"],kind)
            });
        }
        for key in ["mtf_analysis", "color_samples"] {
            if self.data[key].is_object() {
                fresh[key] = self.data[key].clone();
            }
        }
    }

    pub(super) fn stage(self, mut record: Value, private: bool) -> Option<super::Pending> {
        self.merge(&mut record);
        super::Pending::write(
            self.path.parent()?,
            &self.path,
            dump(&record).as_bytes(),
            self.previous,
            private,
        )
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;
    #[test]
    fn bounded_history_includes_new_export_and_preserves_analysis() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("a.raw");
        let record = json!({"schema":"org.probatia.iccraw.raw-sidecar.v1",
            "created_at":"old","outputs":(1..=56).collect::<Vec<_>>(),
            "adjustment_profiles":{"detail":{"id":"a","kind":"","name":"Árbol","extra":3}},
            "mtf_analysis":{"score":1.5},"color_samples":{"samples":[]}
        });
        let old = dir.path().join("a.raw.iccraw.json");
        fs::write(&old, dump(&record)).unwrap();
        let mut new = json!({"outputs":[57],"created_at":"now","adjustment_profiles":{}});
        History::load(&path).unwrap().merge(&mut new);
        assert_eq!(new["outputs"], json!((8..=57).collect::<Vec<_>>()));
        for key in ["mtf_analysis", "color_samples", "created_at"] {
            assert_eq!(new[key], record[key]);
        }
        assert_eq!(
            new["adjustment_profiles"]["detail"],
            json!({"id":"a","name":"Árbol","kind":"detail"})
        );
        assert_eq!(fs::read_to_string(old).unwrap(), dump(&record));
    }
    #[test]
    fn archive_preserves_bytes_and_a_racing_writer_cancels_the_rotation() {
        let temp = tempfile::tempdir().unwrap();
        let dir = temp.path();
        let current = dir.join("batch_manifest.json");
        let reserved = dir.join("batch_manifest_v002.json");
        let archive = dir.join("batch_manifest_v003.json");
        let previous = b"previous\r\n";
        fs::write(&current, previous).unwrap();
        fs::write(&reserved, b"reserved").unwrap();
        let stage = || {
            let mut files = Vec::new();
            stage_manifest(&mut files, dir, &current, b"new", Some(previous.to_vec())).unwrap();
            files
        };
        let stale = stage();
        fs::write(&archive, b"another writer").unwrap();
        assert!(publication::publish(stale).is_err());
        assert_eq!(fs::read(&current).unwrap(), previous);
        assert_eq!(fs::read(&archive).unwrap(), b"another writer");
        publication::publish(stage()).unwrap();
        assert_eq!(fs::read(&current).unwrap(), b"new");
        assert_eq!(
            fs::read(dir.join("batch_manifest_v004.json")).unwrap(),
            previous
        );
        assert_eq!(fs::read(&reserved).unwrap(), b"reserved");
    }
    #[test]
    fn unknown_sidecar_and_unrelated_manifest_are_never_overwritten() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("a.raw");
        let side = dir.path().join("a.raw.probraw.json");
        for bad in [
            "{}",
            "null",
            r#"{"schema":"another application"}"#,
            "damaged",
        ] {
            fs::write(&side, bad).unwrap();
            assert!(History::load(&path).is_none());
            assert!(manifest(&side).is_none());
            assert_eq!(fs::read_to_string(&side).unwrap(), bad);
        }
    }
}
