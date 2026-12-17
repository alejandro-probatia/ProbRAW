//! Resolve development settings once per group. A profile descriptor in a
//! session is an index into a manifest, not the contents of the manifest.
use super::{Result, Session, inside, read_json};
use serde_json::{Value, json};
use std::collections::HashMap;
use std::path::{Path, PathBuf};

#[derive(Clone, Debug)]
pub(crate) struct Row {
    pub index: i32,
    pub source: PathBuf,
    pub profile: Option<Value>,
}

fn present(value: &Value) -> Option<&str> {
    value.as_str().map(str::trim).filter(|s| !s.is_empty())
}

fn selected<'a>(a: &'a Value, b: &'a Value) -> Option<&'a str> {
    present(a).or_else(|| present(b))
}

// An MTF measurement or color sample alone must not mask a queue profile.
fn own_recipe(path: &Path) -> bool {
    for suffix in [".probraw.json", ".nexoraw.json", ".iccraw.json"] {
        let mut file = path.as_os_str().to_owned();
        file.push(suffix);
        let side = PathBuf::from(file);
        if side.is_symlink() {
            return false;
        }
        if side.is_file() {
            return read_json(&side).is_ok_and(|v| v["recipe"].is_object());
        }
    }
    false
}

impl Session {
    fn profile_file(&self, path: &str) -> Result<Option<PathBuf>> {
        let file = Path::new(path);
        let file = if file.is_absolute() {
            file.to_owned()
        } else {
            let file = self.root.join(path.replace('\\', "/"));
            inside(&self.root, &file)?;
            file
        };
        Ok(file.is_file().then_some(file))
    }

    fn development(&self, descriptor: &Value) -> Result<Value> {
        self.development_settings(descriptor, &self.development_manifest(descriptor)?)
    }
    fn development_manifest(&self, descriptor: &Value) -> Result<Value> {
        let mut manifest = Value::Null;
        if let Some(path) = present(&descriptor["manifest_path"])
            && let Some(file) = self.profile_file(path)?
        {
            manifest = read_json(&file).unwrap_or_default();
        }
        Ok(manifest)
    }
    // Looking at a photograph changes which development controls are active.
    // It must not reassign any entry in the persistent queue.
    pub(crate) fn select_photo_profiles(&mut self, data: &Value) {
        let state = &mut self.data["state"];
        for kind in ["development", "color_contrast", "detail", "raw_export"] {
            let category = format!("{kind}_profiles");
            let field = format!("active_{kind}_profile_id");
            let id = if kind == "development" {
                &data["development_profile"]["id"]
            } else {
                &data["adjustment_profiles"][kind]["id"]
            };
            let known = present(id).filter(|id| {
                state[&category]
                    .as_array()
                    .is_some_and(|items| items.iter().any(|entry| entry["id"] == *id))
            });
            if state.get(&field).is_some() || known.is_some() {
                state[field] = json!(known.unwrap_or_default());
            }
        }
    }

    pub(crate) fn has_active_development(&self) -> bool {
        present(&self.data["state"]["active_development_profile_id"]).is_some()
    }
    pub(crate) fn active_development(&self) -> Result<Option<(Value, String)>> {
        let state = &self.data["state"];
        let Some(active) = present(&state["active_development_profile_id"]) else {
            return Ok(None);
        };
        self.named_development(active)
    }
    pub(super) fn named_development(&self, active: &str) -> Result<Option<(Value, String)>> {
        let state = &self.data["state"];
        let Some(descriptor) = state["development_profiles"]
            .as_array()
            .and_then(|ps| ps.iter().find(|p| p["id"] == active))
        else {
            return Ok(None);
        };
        let manifest = self.development_manifest(descriptor)?;
        let mut status = String::new();
        for value in [
            &descriptor["profile_status"],
            &descriptor["status"],
            &manifest["profile_status"],
            &manifest["status"],
        ] {
            let candidate = present(value)
                .or_else(|| present(&value["status"]))
                .unwrap_or_default()
                .to_lowercase();
            if matches!(candidate.as_str(), "validated" | "expired" | "rejected") {
                status = candidate;
                break;
            }
            if status.is_empty() {
                status = candidate;
            }
        }
        Ok(Some((
            self.development_settings(descriptor, &manifest)?,
            status,
        )))
    }
    fn development_settings(&self, descriptor: &Value, manifest: &Value) -> Result<Value> {
        let recipe = if let Some(path) =
            selected(&descriptor["recipe_path"], &manifest["render_recipe_path"])
            && let Some(file) = self.profile_file(path)?
        {
            recipe_rs::port::native::load_recipe(&file)?
        } else {
            [
                &manifest["recipe"],
                &manifest["calibrated_recipe"],
                &descriptor["recipe"],
            ]
            .into_iter()
            .find(|r| r.as_object().is_some_and(|o| !o.is_empty()))
            .cloned()
            .unwrap_or_default()
        };
        let id = present(&descriptor["id"]).unwrap_or("");
        let kind = selected(&descriptor["kind"], &manifest["kind"]).unwrap_or("manual");
        let profile_type = selected(&descriptor["profile_type"], &manifest["profile_type"])
            .filter(|s| matches!(*s, "basic" | "advanced"))
            .unwrap_or_else(|| {
                if matches!(kind.to_ascii_lowercase().as_str(), "chart" | "advanced") {
                    "advanced"
                } else {
                    "basic"
                }
            });
        let mut result = json!({
            "development_profile":{"id":id,"name":present(&descriptor["name"]).unwrap_or(id),"kind":kind,"profile_type":profile_type},
            "recipe":recipe,
        });
        for k in ["detail_adjustments", "render_adjustments"] {
            if let Some(value) = [&manifest[k], &descriptor[k]]
                .into_iter()
                .find(|v| v.is_object())
            {
                result[k] = value.clone();
            }
        }
        if let Some(path) = selected(
            &descriptor["icc_profile_path"],
            &manifest["icc_profile_path"],
        ) && let Some(file) = self.profile_file(path)?
        {
            result["color_management"] =
                json!({"icc_profile_path":file,"icc_profile_role":"session_input_icc"});
        }
        Ok(result)
    }

    pub(crate) fn groups(&self, rows: &[i32], data: &Value) -> Result<Vec<Vec<Row>>> {
        let mut result: Vec<Vec<Row>> = Vec::new();
        let mut profiles = HashMap::<String, usize>::new();
        for &index in rows {
            let (source, descriptor) = self.row(data, index as usize)?;
            if data["queue"][index as usize]["status"] != "pending" {
                continue;
            }
            if own_recipe(&source) {
                result.push(vec![Row {
                    index,
                    source,
                    profile: None,
                }]);
                continue;
            }
            let id = data["queue"][index as usize]["development_profile_id"]
                .as_str()
                .unwrap_or("");
            let (group, profile) = if let Some(&group) = profiles.get(id) {
                (group, result[group][0].profile.clone())
            } else {
                let profile = descriptor
                    .as_ref()
                    .map(|d| self.development(d))
                    .transpose()?;
                let group = result.len();
                profiles.insert(id.to_owned(), group);
                result.push(Vec::new());
                (group, profile)
            };
            result[group].push(Row {
                index,
                source,
                profile,
            });
        }
        Ok(result)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;

    #[test]
    fn viewing_a_photo_applies_known_ids_and_leaves_existing_queue_alone() {
        let dir = tempfile::tempdir().unwrap();
        let mut session = Session::open(dir.path(), true).unwrap();
        let queue = json!([{"path":"other.dng","development_profile_id":"A"}]);
        session.data["state"] = json!({"active_development_profile_id":"A",
            "development_profiles":[{"id":"A"},{"id":"B"}],"detail_profiles":[{"id":"D"}],
            "active_color_contrast_profile_id":"old","batch_queue":queue});
        session.select_photo_profiles(&json!({"development_profile":{"id":"B"},
            "adjustment_profiles":{"detail":{"id":"D"}}}));
        let state = &session.data["state"];
        assert_eq!(state["active_development_profile_id"], "B");
        assert_eq!(state["active_detail_profile_id"], "D");
        assert_eq!(state["active_color_contrast_profile_id"], "");
        session.select_photo_profiles(&json!({"development_profile":{"id":"foreign"}}));
        assert_eq!(session.data["state"]["active_development_profile_id"], "");
        assert_eq!(session.data["state"]["active_detail_profile_id"], "");
        assert_eq!(session.data["state"]["batch_queue"], queue);
    }
    #[test]
    fn missing_recipe_uses_manifest_but_unreadable_recipe_stops_the_queue() {
        let dir = tempfile::tempdir().unwrap();
        let mut session = Session::open(dir.path(), true).unwrap();
        let descriptor = json!({"id":"p","manifest_path":"p.json","recipe_path":"file.json"});
        fs::write(
            dir.path().join("p.json"),
            br#"{"calibrated_recipe":{"exposure_compensation":0.25},"kind":"chart"}"#,
        )
        .unwrap();
        let profile = session.development(&descriptor).unwrap();
        assert_eq!(profile["recipe"]["exposure_compensation"], 0.25);
        assert_eq!(profile["development_profile"]["profile_type"], "advanced");
        let input = dir.path().join("01_ORG/test.dng");
        fs::write(&input, b"fixture").unwrap();
        session
            .edit_queue(
                "add",
                vec![input.to_str().unwrap().to_owned()],
                vec![],
                "{}",
            )
            .unwrap();
        session.data["state"]["development_profiles"] = json!([descriptor]);
        session.data["queue"][0]["development_profile_id"] = json!("p");
        session.finish_row(0, "anterior.tiff", "").unwrap();
        let saved = fs::read(&session.path).unwrap();
        fs::write(dir.path().join("file.json"), b"{").unwrap();
        let e = session.prepare_rows(vec![0], "{}").unwrap_err();
        assert!(e.starts_with("Perfil de ajuste no válido"));
        assert_eq!(session.data["queue"][0]["output_tiff"], "anterior.tiff");
        assert_eq!(fs::read(&session.path).unwrap(), saved);
    }
    #[test]
    fn only_a_recipe_masks_a_group_including_legacy_sidecars() {
        let dir = tempfile::tempdir().unwrap();
        let input = dir.path().join("test.dng");
        fs::write(dir.path().join("test.dng.iccraw.json"), br#"{"recipe":{}}"#).unwrap();
        assert!(own_recipe(&input));
        fs::write(dir.path().join("test.dng.probraw.json"), br#"{"mtf":{}}"#).unwrap();
        assert!(!own_recipe(&input));
    }
}
