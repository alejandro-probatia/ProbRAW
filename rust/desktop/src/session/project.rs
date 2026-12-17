//! Project folders, chart selection and batch controls persisted by the UI.
//! Keep unedited keys (including fields from later versions) byte-equivalent
//! in the state object, and publish edits in the same commit as the queue.
use super::{Result, Session, inside, relative_folder};
use serde_json::{Value, json};
use std::path::{Path, PathBuf};

fn has_images(folder: &Path) -> bool {
    std::fs::read_dir(folder)
        .into_iter()
        .flatten()
        .flatten()
        .any(|entry| {
            let p = entry.path();
            (crate::photo::is_raw(&p) || chart_rs::raster::format(&p).is_some()) && p.is_file()
        })
}

impl Session {
    fn project_path(&self, value: &str) -> Option<PathBuf> {
        let p = self.root.join(relative_folder(&self.root, value.trim())?);
        inside(&self.root, &p).ok()?;
        Some(p)
    }
    fn stored(&self, key: &str, fallback: &Path, must_exist: bool) -> PathBuf {
        let selected = self.data["state"][key].as_str().and_then(|v| {
            let p = self.project_path(v)?;
            if p == std::env::home_dir().unwrap_or_default()
                || (must_exist && !p.exists())
                || (Path::new(v).is_absolute() && p.starts_with(std::env::temp_dir()))
                || crate::browser::legacy_output(p.file_name()?.to_str()?)
            {
                return None;
            }
            Some(p)
        });
        selected.unwrap_or_else(|| fallback.to_owned())
    }
    fn chart_allowed(&self, candidate: &Path) -> bool {
        ["config", "profiles", "work", "exports"].iter().all(|key| {
            !candidate.starts_with(self.data["directories"][*key].as_str().unwrap_or_default())
        })
    }

    pub(super) fn project_controls(&self) -> Value {
        let dir =
            |key: &str| PathBuf::from(self.data["directories"][key].as_str().unwrap_or_default());
        let raw = dir("raw");
        let chart = dir("charts");
        let mut source = self.stored("batch_input_dir", &raw, true);
        if !source.is_dir() {
            source = raw.clone();
        }
        let mut charts = self.stored("profile_charts_dir", &chart, true);
        if !charts.is_dir() || !self.chart_allowed(&charts) {
            charts = raw.clone();
        }
        let selected: Vec<_> = self.data["state"]["profile_chart_files"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|v| self.project_path(v.as_str()?))
            .filter(|p| p.is_file() && self.chart_allowed(p) && crate::photo::is_raw(p))
            .collect();
        let candidates: Vec<_> = selected
            .first()
            .and_then(|p| p.parent())
            .into_iter()
            .chain([source.as_path(), &charts, &raw, &chart, &self.root])
            .collect();
        let start = candidates
            .iter()
            .copied()
            .find(|p| has_images(p))
            .unwrap_or(candidates[0]);
        let config = dir("config");
        let calibrated = config.join("recipe_calibrated.yml");
        let recipe = if calibrated.is_file() {
            calibrated
        } else {
            config.join("recipe.yml")
        };
        let name = self.data["metadata"]["name"].as_str().unwrap_or("session");
        // Project names are labels, never path components supplied by the user.
        let name = if name.contains(['/', '\\', ':']) || name.trim().is_empty() {
            "session"
        } else {
            name
        };
        let fallback = dir("profiles").join(format!("{name}.icc"));
        json!({
            "start":start,"batch_input_dir":source,
            "batch_output_dir":self.stored("batch_output_dir",&dir("exports"),false),
            "recipe_path":self.stored("recipe_path",&recipe, true),
            "profile_output_path":self.stored("profile_output_path",&fallback,false),
            "profile_charts_dir":charts,"profile_chart_files":selected,
            "batch_apply_adjustments":self.data["state"]["batch_apply_adjustments"].as_bool().unwrap_or(true)
        })
    }

    pub(super) fn merge_controls(&self, changes: &str) -> Result<Value> {
        let patch: serde_json::Map<String, Value> =
            serde_json::from_str(changes).map_err(|e| e.to_string())?;
        let mut data = self.data.clone();
        for (key, value) in patch {
            let valid = match key.as_str() {
                "batch_input_dir"
                | "batch_output_dir"
                | "profile_charts_dir"
                | "profile_output_path"
                | "recipe_path" => value.is_string(),
                "batch_apply_adjustments" => value.is_boolean(),
                "tiff_compression" => matches!(
                    value.as_str(),
                    Some("none" | "zip" | "lzw" | "jpeg" | "zstd")
                ),
                "tiff_maxworkers" => matches!(value.as_u64(), Some(0..=64)),
                "profile_chart_files" => value
                    .as_array()
                    .is_some_and(|a| a.iter().all(Value::is_string)),
                _ => false,
            };
            if !valid {
                return Err(format!("Ajuste de sesión no válido: {key}"));
            }
            data["state"][key] = value;
        }
        Ok(data)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn project_controls_use_internal_paths_and_keep_unrelated_keys() {
        let folder = tempfile::tempdir().unwrap();
        let mut session = Session::open(folder.path(), true).unwrap();
        std::fs::create_dir_all(folder.path().join("01_ORG/tomas")).unwrap();
        std::fs::write(folder.path().join("01_ORG/tomas/a.dng"), b"test").unwrap();
        session.data["state"] = json!({"batch_input_dir":"01_ORG/tomas",
            "batch_output_dir":"../otra","profile_charts_dir":"02_DRV",
            "profile_chart_files":["01_ORG/tomas/a.dng","../../input.dng"],
            "profile_output_path":"../../dest.icc","recipe_path":"../foreign.yml",
            "private_extension":{"kept":true}});
        let visible = session.project_controls();
        assert_eq!(visible["profile_chart_files"].as_array().unwrap().len(), 1);
        assert_eq!(visible["start"], visible["batch_input_dir"]);
        assert_eq!(
            visible["batch_output_dir"],
            session.data["directories"]["exports"]
        );
        assert_eq!(
            visible["profile_charts_dir"],
            session.data["directories"]["raw"]
        );
        assert!(
            Path::new(visible["profile_output_path"].as_str().unwrap()).starts_with(&session.root)
        );
        assert!(session.merge_controls(r#"{"tiff_maxworkers":65}"#).is_err());
        assert!(session.merge_controls(r#"{"recipe":{}}"#).is_err());
        let patch =
            r#"{"batch_apply_adjustments":false,"tiff_compression":"lzw","tiff_maxworkers":4}"#;
        session.edit_queue("clear", vec![], vec![], patch).unwrap();
        let restored = Session::open(folder.path(), false).unwrap();
        assert_eq!(restored.data["state"]["private_extension"]["kept"], true);
        assert_eq!(restored.data["state"]["tiff_maxworkers"], 4);
        assert_eq!(restored.data["state"]["tiff_compression"], "lzw");
        assert_eq!(
            restored.project_controls()["batch_apply_adjustments"],
            false
        );
    }
}
