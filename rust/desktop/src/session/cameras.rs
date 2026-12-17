//! Camera profiles indexed by the session, development profiles and the ICC directory.
//! The on-disk ID uses the same relative POSIX path as ProbRAW's sidecar writer.
use super::{Session, inside, profiles::slug, relative_folder, root_path};
use chrono::{DateTime, SecondsFormat, Utc};
use serde_json::{Value, json};
use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};

fn field<'a>(item: &'a Value, key: &str) -> Option<&'a str> {
    item[key].as_str().filter(|s| !s.trim().is_empty())
}

fn key(name: &str, stored: &str) -> String {
    // Compatibility identifier only. File integrity uses SHA-256 separately.
    let digest = openssl::sha::sha1(stored.as_bytes());
    let suffix = digest[..6]
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect::<String>();
    format!("icc-{}-{suffix}", slug(name))
}

#[derive(Clone)]
pub(crate) struct CameraProfile {
    pub path: PathBuf,
    pub id: String,
    pub name: String,
    pub status: String,
    pub source: String,
    created: String,
    metadata: Value,
}

impl CameraProfile {
    fn descriptor(&self) -> Value {
        json!({
            "id":self.id,"name":self.name,"source":self.source,"path":self.metadata["path"],
            "profile_report_path":self.metadata["profile_report_path"],
            "development_profile_id":self.metadata["development_profile_id"],
            "development_profile_path":self.metadata["development_profile_path"],
            "recipe_path":self.metadata["recipe_path"],"status":self.status,
            "created_at":self.created,"updated_at":self.metadata["updated_at"],
        })
    }
    pub(crate) fn summary(&self) -> Value {
        json!({"id":self.id,"name":self.name,"kind":"icc"})
    }
}

impl Session {
    pub(crate) fn cameras(&self) -> Vec<CameraProfile> {
        let state = &self.data["state"];
        let mut rows: Vec<CameraProfile> = Vec::new();
        let mut by_path: HashMap<PathBuf, usize> = HashMap::new();
        let mut by_id: HashMap<String, usize> = HashMap::new();
        let mut add = |item: &Value| {
            let Some(input) = ["path", "icc_profile_path", "profile_path"]
                .into_iter()
                .find_map(|k| field(item, k))
            else {
                return;
            };
            let source = field(item, "source").unwrap_or("generated");
            let path = if let Some(rel) = relative_folder(&self.root, &input.replace('\\', "/")) {
                let file = self.root.join(rel);
                if inside(&self.root, &file).is_err() {
                    return;
                }
                file
            } else if Path::new(input).is_absolute() && source.eq_ignore_ascii_case("loaded") {
                PathBuf::from(input)
            } else {
                return;
            };
            if !path.is_file()
                || !path
                    .extension()
                    .and_then(|v| v.to_str())
                    .is_some_and(|ext| {
                        ext.eq_ignore_ascii_case("icc") || ext.eq_ignore_ascii_case("icm")
                    })
            {
                return;
            }
            let Some(stem) = path.file_stem().and_then(|s| s.to_str()) else {
                return;
            };
            let stored = path.strip_prefix(&self.root).map_or_else(
                |_| input.to_string(),
                |rel| rel.to_string_lossy().replace('\\', "/"),
            );
            let id = field(item, "id")
                .map(str::to_string)
                .unwrap_or_else(|| key(stem, &stored));
            let name = field(item, "name").unwrap_or(stem).to_string();
            let status = field(item, "status")
                .unwrap_or("unknown")
                .trim()
                .to_lowercase();
            let created = field(item, "created_at")
                .map(str::to_string)
                .unwrap_or_else(|| {
                    fs::metadata(&path)
                        .and_then(|m| m.modified())
                        .map(|t| {
                            DateTime::<Utc>::from(t).to_rfc3339_opts(SecondsFormat::Secs, false)
                        })
                        .unwrap_or_default()
                });
            let scoped = |name| -> Option<String> {
                let rel = relative_folder(&self.root, &field(item, name)?.replace('\\', "/"))?;
                inside(&self.root, &self.root.join(&rel)).ok()?;
                Some(rel.to_string_lossy().replace('\\', "/"))
            };
            let metadata = json!({
                "path":stored,
                "development_profile_id":field(item,"development_profile_id").unwrap_or_default(),
                "development_profile_path":scoped("development_profile_path").unwrap_or_default(),
                "profile_report_path":scoped("profile_report_path").unwrap_or_default(),
                "recipe_path":scoped("recipe_path").unwrap_or_default(),
                "updated_at":field(item,"updated_at").unwrap_or(&created),
            });
            // The final directory scan supplies the filename and stable path ID.
            // Keep the first known date and explicit QA status on duplicate entries.
            if let Some(&idx) = by_path.get(&path).or_else(|| by_id.get(&id)) {
                let row = &mut rows[idx];
                row.id = id;
                row.name = name;
                if source != "generated" {
                    row.source = source.into()
                }
                if status != "unknown" {
                    row.status = status
                }
                for (field, value) in metadata.as_object().unwrap() {
                    if value != "" {
                        row.metadata[field] = value.clone();
                    }
                }
                row.path = path.clone();
                by_path.insert(path, idx);
                return;
            }
            by_path.insert(path.clone(), rows.len());
            by_id.insert(id.clone(), rows.len());
            rows.push(CameraProfile {
                path,
                id,
                name,
                status,
                source: source.into(),
                created,
                metadata,
            });
        };
        for profile in state["icc_profiles"].as_array().into_iter().flatten() {
            add(profile);
        }
        for (k, source) in [
            ("profile_active_path", "active"),
            ("profile_output_path", "generated"),
        ] {
            add(&json!({"path":state[k],"source":source}));
        }
        for profile in state["development_profiles"]
            .as_array()
            .into_iter()
            .flatten()
        {
            add(
                &json!({"path":profile["icc_profile_path"],"name":profile["name"],
                "development_profile_id":profile["id"],"development_profile_path":profile["manifest_path"],
                "recipe_path":profile["recipe_path"],"profile_report_path":profile["profile_report_path"]}),
            );
        }
        if let Some(dir) = field(&self.data["directories"], "profiles").map(Path::new)
            && inside(&self.root, dir).is_ok()
            && let Ok(entries) = fs::read_dir(dir)
        {
            let mut paths = entries.flatten().map(|e| e.path()).collect::<Vec<_>>();
            paths.sort();
            for p in paths {
                if let Some(value) = p.to_str() {
                    add(&json!({"path":value}))
                }
            }
        }
        rows.sort_by(|a, b| (&b.created, &b.name).cmp(&(&a.created, &a.name)));
        rows
    }
    // A session descriptor can be addressed either by its current catalog ID
    // or by its file. Opening an individual RAW does not activate it globally.
    pub(crate) fn sync_cameras(&mut self, choice: Option<&Path>) {
        let mut rows = self.cameras();
        let state = &mut self.data["state"];
        let active = match choice {
            None => rows
                .iter()
                .position(|row| state["active_icc_profile_id"] == row.id)
                .or_else(|| {
                    let path = self.root.join(field(state, "profile_active_path")?);
                    rows.iter()
                        .position(|row| row.path == path && row.status != "rejected")
                }),
            Some(file) => rows.iter().position(|row| row.path == file),
        };
        if let Some(idx) = active {
            let item = &mut rows[idx];
            if item.source != "loaded" {
                item.source = "active".into();
            }
            state["active_icc_profile_id"] = json!(item.id);
            state["profile_active_path"] = json!(item.path);
        } else {
            state["active_icc_profile_id"] = json!("");
            state["profile_active_path"] = json!("");
        }
        if choice.is_some() || active.is_none() {
            state["preview_apply_profile"] = json!(active.is_some());
        }
        state["icc_profiles"] = Value::Array(rows.iter().map(CameraProfile::descriptor).collect());
    }

    // Resolve the link against the project catalog, never by opening an
    // untrusted manifest path directly from the ICC descriptor.
    pub(crate) fn linked_development(&self, file: &Path) -> super::Result<Option<Value>> {
        let Some(row) = self.cameras().into_iter().find(|row| row.path == file) else {
            return Ok(None);
        };
        let linked = field(&row.metadata, "development_profile_id");
        let manifest = field(&row.metadata, "development_profile_path");
        let profiles = self.data["state"]["development_profiles"].as_array();
        let candidates = || profiles.into_iter().flatten();
        let profile = candidates()
            .find(|item| linked.is_some() && field(item, "id") == linked)
            .or_else(|| {
                candidates().find(|item| {
                    manifest.is_some_and(|path| {
                        field(item, "manifest_path")
                            .is_some_and(|value| self.root.join(value) == self.root.join(path))
                    })
                })
            })
            .or_else(|| {
                candidates().find(|item| {
                    field(item, "icc_profile_path")
                        .is_some_and(|value| self.root.join(value) == file)
                })
            });
        let Some(id) = profile.and_then(|item| field(item, "id")) else {
            return Ok(None);
        };
        let Some((settings, status)) = self.named_development(id)? else {
            return Ok(None);
        };
        if status == "rejected" || status == "expired" {
            return Ok(None);
        }
        Ok(Some(settings))
    }

    pub(crate) fn camera_summary(&self, file: &Path) -> Option<Value> {
        let path = root_path(&self.root.join(file)).ok()?;
        self.cameras()
            .into_iter()
            .find(|p| p.path == path || root_path(&p.path).ok().as_ref() == Some(&path))
            .map(|p| p.summary())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn catalog_merges_path_variants_without_losing_status() {
        let dir = tempfile::tempdir().unwrap();
        let mut session = Session::open(dir.path(), true).unwrap();
        let file = "00_configuraciones/profiles/Cámara de ensayo.icc";
        let p = session.root.join(file);
        fs::create_dir_all(p.parent().unwrap()).unwrap();
        fs::write(&p, b"fixture").unwrap();
        session.data["state"] = json!({"icc_profiles":[{"path":file.replace('/',"\\"),"id":"previo","name":"Perfil registrado","status":"validated"}],"development_profiles":[{"icc_profile_path":file,"name":"Revelado"}]});
        let rows = session.cameras();
        assert_eq!(rows.len(), 1);
        assert_eq!(rows[0].status, "validated");
        let value = json!({"name":"Cámara de ensayo","id":"icc-cámara-de-ensayo-93f8fb0a1299","kind":"icc"});
        assert_eq!(session.camera_summary(&p), Some(value.clone()));
        assert_eq!(session.camera_summary(Path::new(file)), Some(value));
        fs::remove_file(p).unwrap();
        assert!(session.cameras().is_empty());
    }
    #[test]
    fn catalog_normalizes_the_link_without_reassigning_the_queue() {
        let dir = tempfile::tempdir().unwrap();
        let mut session = Session::open(dir.path(), true).unwrap();
        let file = "00_configuraciones/profiles/Cámara de ensayo.icc";
        let path = session.root.join(file);
        fs::create_dir_all(path.parent().unwrap()).unwrap();
        fs::write(&path, b"fixture").unwrap();
        let manifest = "00_configuraciones/camera.json";
        fs::write(
            session.root.join(manifest),
            br#"{"render_adjustments":{"brightness_ev":0.5}}"#,
        )
        .unwrap();
        session.data["state"] = json!({
            "icc_profiles":[{"path":file,"id":"viejo","status":"validated","created_at":"2020-03-19","profile_report_path":"../externo.json"}],
            "active_icc_profile_id":"viejo","active_development_profile_id":"A",
            "development_profiles":[{"id":"B","manifest_path":manifest,"icc_profile_path":file,"kind":"chart"}]
        });
        let queue = json!([{"development_profile_id":"A"}]);
        session.data["queue"] = queue.clone();
        session.sync_cameras(None);
        let state = &session.data["state"];
        let item = &state["icc_profiles"][0];
        assert_eq!(item["profile_report_path"], "");
        assert_eq!(item["development_profile_id"], "B");
        assert_eq!(item["development_profile_path"], manifest);
        assert_eq!(item["created_at"], "2020-03-19");
        assert_ne!(item["updated_at"], item["created_at"]);
        assert_eq!(state["active_icc_profile_id"], "");
        session.sync_cameras(Some(&path));
        let linked = session.linked_development(&path).unwrap().unwrap();
        assert_eq!(linked["render_adjustments"]["brightness_ev"], 0.5);
        assert_eq!(linked["development_profile"]["id"], "B");
        assert_eq!(
            session.data["state"]["active_icc_profile_id"],
            "icc-cámara-de-ensayo-93f8fb0a1299"
        );
        session.data["state"]["development_profiles"][0]["status"] = json!("rejected");
        assert!(session.linked_development(&path).unwrap().is_none());
        session.sync_cameras(Some(Path::new("ProPhoto RGB")));
        assert_eq!(session.data["state"]["active_icc_profile_id"], "");
        assert_eq!(session.data["state"]["preview_apply_profile"], false);
        assert_eq!(session.data["state"]["active_development_profile_id"], "A");
        assert_eq!(session.data["queue"], queue);
    }
    #[test]
    fn only_a_loaded_descriptor_can_reference_an_external_file() {
        let base = tempfile::tempdir().unwrap();
        let external = base.path().join("prueba.icm");
        fs::write(&external, b"fixture").unwrap();
        let mut session = Session::open(&base.path().join("project"), true).unwrap();
        let descriptor =
            json!({"path":external,"id":"registro","name":"Externo","status":"rejected"});
        session.data["state"]["icc_profiles"] =
            json!([descriptor,{"path":"../prueba.icm","source":"loaded"}]);
        assert!(session.cameras().is_empty());
        session.data["state"]["icc_profiles"][0]["source"] = json!("loaded");
        let rows = session.cameras();
        assert_eq!(rows.len(), 1);
        assert_eq!(rows[0].id, "registro");
        assert_eq!(rows[0].status, "rejected");
        assert_eq!(rows[0].source, "loaded");
    }
}
