//! Saved adjustment profiles have separate on-disk manifests. Preserve all
//! unrelated fields, including older categories and named development profiles.
use super::*;

pub(crate) fn block(kind: &str) -> Result<&'static str> {
    match kind {
        "color_contrast" => Ok("render_adjustments"),
        "detail" => Ok("detail_adjustments"),
        "raw_export" => Ok("recipe"),
        _ => Err("Categoría de perfil desconocida".into()),
    }
}

pub(crate) fn slug(label: &str) -> String {
    let raw = label
        .chars()
        .map(|c| if c.is_alphanumeric() { c } else { '-' })
        .collect::<String>()
        .to_lowercase();
    let id = raw
        .split('-')
        .filter(|s| !s.is_empty())
        .collect::<Vec<_>>()
        .join("-");
    if id.is_empty() {
        "perfil".into()
    } else {
        id.chars().take(48).collect()
    }
}

impl Session {
    pub(crate) fn initialize_controls(
        &mut self,
        controls: &crate::ffi::ProfileControls,
    ) -> Result<()> {
        let recipe = self.recipe();
        let state = &self.data["state"];
        let values = json!({"render_adjustments":state["render_adjustments"],"detail_adjustments":state["adjustments"]});
        let (render, detail) = crate::photo::queue::current_controls(&values, &recipe);
        let mut next = self.with_panel_controls(controls, &recipe, &render, &detail)?;
        // Opening a project must preserve extension keys and previously
        // configured fields, even if the current UI cannot edit them.
        if let Some(fields) = state.as_object() {
            for (key, value) in fields {
                let target = &mut next.data["state"][key];
                if let (Some(dst), Some(src)) = (target.as_object_mut(), value.as_object()) {
                    for (field, val) in src {
                        dst.insert(field.clone(), val.clone());
                    }
                } else {
                    *target = value.clone();
                }
            }
        }
        next.sync_cameras(None);
        next.save_panel_controls()?;
        *self = next;
        Ok(())
    }

    pub(crate) fn reflect_camera_controls(&mut self, photo: &crate::photo::Photo, recipe: &Value) {
        self.sync_cameras(Some(Path::new(&photo.space)));
        self.select_photo_profiles(&photo.data);
        Self::reflect_rendered_adjustments(&mut self.data["state"], &photo.data, recipe);
        let target = &mut self.data["state"]["recipe"];
        // The panel retains its chart and command-line options even when
        // the development manifest did not supply them.
        if let Some(fields) = recipe.as_object() {
            for (key, value) in fields {
                if !matches!(key.as_str(), "chart_reference" | "argyll_colprof_args") {
                    target[key] = value.clone();
                }
            }
        }
    }

    pub(super) fn reflect_rendered_adjustments(state: &mut Value, data: &Value, recipe: &Value) {
        let (render, detail) = crate::photo::queue::current_controls(data, recipe);
        for (field, controls) in [("render_adjustments", render), ("adjustments", detail)] {
            if let Some(fields) = state.get_mut(field).and_then(Value::as_object_mut) {
                for (key, value) in fields {
                    if let Some(updated) = controls.get(key) {
                        *value = updated.clone();
                    }
                }
            }
        }
    }

    pub(crate) fn set_adjustment(&mut self, kind: &str, id: &str) {
        self.data["state"][format!("active_{kind}_profile_id")] = json!(id);
    }

    pub(crate) fn active_adjustments(&self) -> Value {
        let state = &self.data["state"];
        let mut result = json!({});
        for kind in ["color_contrast", "detail", "raw_export"] {
            result[kind] = state[format!("active_{kind}_profile_id")].clone();
        }
        result
    }

    // Work on a snapshot. A failed manifest write must not register the
    // profile or replace previously saved settings in the open project.
    pub(crate) fn with_panel_controls(
        &self,
        controls: &crate::ffi::ProfileControls,
        recipe: &Value,
        render: &Value,
        detail: &Value,
    ) -> Result<Self> {
        let mut data = self.merge_controls(&controls.project)?;
        let dir =
            |name: &str| PathBuf::from(self.data["directories"][name].as_str().unwrap_or_default());
        let config = dir("config");
        let project = self.project_controls();
        let reference = controls.reference.trim();
        let mut state = json!({
            "profile_charts_dir":project["profile_charts_dir"], "profile_chart_files":project["profile_chart_files"],
            "reference_path":reference,"profile_output_path":project["profile_output_path"],
            "profile_report_path":config.join("profile_report.json"),
            "profile_workdir":dir("work").join("profile_generation"),
            "development_profile_path":config.join("development_profile.json"),
            "calibrated_recipe_path":config.join("recipe_calibrated.yml"),
            "profile_chart_type":"colorchecker24","profile_min_confidence":0.35,
            "profile_allow_fallback_detection":false, "profile_camera":"","profile_lens":"",
            "recipe_path":project["recipe_path"],"profile_active_path":"",
            "icc_profiles":[],"active_icc_profile_id":"",
            "development_profiles":[],"active_development_profile_id":"",
            "color_contrast_profiles":[],"active_color_contrast_profile_id":"",
            "detail_profiles":[],"active_detail_profile_id":"",
            "raw_export_profiles":[],"active_raw_export_profile_id":"",
            "batch_input_dir":project["batch_input_dir"],"batch_output_dir":project["batch_output_dir"],
            "preview_png_path":dir("exports").join("preview.png"),
            "preview_apply_profile":false,"batch_embed_profile":true,"batch_apply_adjustments":true,
            "tiff_compression":"none","tiff_maxworkers":0,"fast_raw_preview":false,"preview_max_side":0,
            "adjustments":null,"render_adjustments":null,"recipe":null
        });
        if let Some(fields) = data["state"].as_object() {
            for (key, value) in fields {
                state[key] = value.clone();
            }
        }
        state["reference_path"] = json!(reference);
        state["profile_chart_type"] = json!(controls.chart);
        state["profile_min_confidence"] = json!(controls.setup.minimum);
        state["profile_allow_fallback_detection"] = json!(controls.setup.fallback);
        state["adjustments"] = detail.clone();
        state["render_adjustments"] = render.clone();
        let mut effective = recipe.clone();
        effective["chart_reference"] = json!((!reference.is_empty()).then_some(reference));
        effective["argyll_colprof_args"] = crate::calibrate::flags(&controls.setup)?;
        if let Some(fields) = state["recipe"].as_object() {
            for (key, value) in fields {
                if effective.get(key).is_none() {
                    effective[key] = value.clone();
                }
            }
        }
        state["recipe"] = effective;
        data["state"] = state;
        Ok(Self {
            root: self.root.clone(),
            path: self.path.clone(),
            previous: self.previous.clone(),
            data,
            cleanup: self.cleanup.clone(),
            recovery: self.recovery.clone(),
        })
    }
    pub(crate) fn save_panel_controls(&mut self) -> Result<()> {
        self.persist(self.data.clone())
    }

    pub(crate) fn save_profile(
        &mut self,
        kind: &str,
        label: &str,
        value: &Value,
    ) -> Result<String> {
        let key = block(kind)?;
        let name = label.trim();
        if name.is_empty() || !value.is_object() {
            return Err("Indique un nombre y ajustes válidos".into());
        }
        let list = format!("{kind}_profiles");
        let mut data = self.data.clone();
        let state = &mut data["state"];
        if state[&list].is_null() {
            state[&list] = json!([]);
        }
        let profiles = state[&list]
            .as_array_mut()
            .ok_or("Lista de perfiles no válida")?;
        let parent = self
            .root
            .join("00_configuraciones/adjustment_profiles")
            .join(kind);
        inside(&self.root, &parent)?;
        fs::create_dir_all(&parent).map_err(|e| e.to_string())?;
        let base = slug(name);
        let mut id = base.clone();
        let mut n = 2;
        while profiles.iter().any(|p| p["id"] == id)
            || parent.join(&id).try_exists().map_err(|e| e.to_string())?
        {
            id = format!("{base}-{n}");
            n += 1;
        }
        let dir = parent.join(&id);
        inside(&self.root, &dir)?;
        let relative = |file: &str| -> Result<String> {
            path_string(
                dir.join(file)
                    .strip_prefix(&self.root)
                    .map_err(|_| "Ruta de perfil no válida")?,
            )
            .map(|value| value.replace('\\', "/"))
        };
        let time = now();
        let mut manifest = json!({"id":id,"name":name,"category":kind,"created_at":time});
        let mut entry =
            json!({"id":id,"name":name,"category":kind,"manifest_path":relative("profile.json")?});
        let tmp = tempfile::Builder::new()
            .prefix(".profile-")
            .tempdir_in(&parent)
            .map_err(|e| e.to_string())?;
        if kind == "raw_export" {
            recipe_rs::port::native::save_recipe(value, &tmp.path().join("recipe.yml"))?;
            manifest["recipe_path"] = json!(relative("recipe.yml")?);
            entry["recipe_path"] = manifest["recipe_path"].clone();
        }
        manifest[key] = value.clone();
        entry["created_at"] = json!(time);
        entry["updated_at"] = json!(time);
        fs::write(
            tmp.path().join("profile.json"),
            qa_rs::port::dump(&manifest),
        )
        .map_err(|e| e.to_string())?;
        profiles.push(entry);
        profiles.sort_by(|a, b| a["name"].as_str().cmp(&b["name"].as_str()));
        state[format!("active_{kind}_profile_id")] = json!(id);
        fs::rename(tmp.path(), &dir).map_err(|e| e.to_string())?;
        if let Err(error) = self.persist(data) {
            // Return only the just-created folder to the private staging area.
            if fs::rename(&dir, tmp.path()).is_err() {
                return Err(format!(
                    "{error}. Perfil no registrado en {}",
                    dir.display()
                ));
            }
            return Err(error);
        }
        Ok(id)
    }

    pub(crate) fn get_profile(&self, kind: &str, id: &str) -> Result<Value> {
        let key = block(kind)?;
        let entry = self.data["state"][format!("{kind}_profiles")]
            .as_array()
            .and_then(|items| items.iter().find(|v| v["id"] == id))
            .ok_or("Seleccione un perfil guardado")?;
        let p = text(&entry["manifest_path"])?;
        let path = self.root.join(p.replace('\\', "/"));
        inside(&self.root, &path)?;
        let payload = read_json(&path).map_err(|e| e.to_string())?;
        if payload["id"] != id || payload["category"] != kind || !payload[key].is_object() {
            return Err("El manifiesto no corresponde al perfil seleccionado".into());
        }
        Ok(json!({"settings":payload[key],"id":id,"kind":kind,"name":entry["name"]}))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn profiles_reopen_and_preserve_categories() {
        let tmp = tempfile::tempdir().unwrap();
        let mut s = Session::open(tmp.path(), true).unwrap();
        let values = json!({"sharpen":35});
        assert_eq!(
            s.save_profile("detail", "Óptica 85", &values).unwrap(),
            "óptica-85"
        );
        assert_eq!(
            s.save_profile("detail", "Óptica 85", &values).unwrap(),
            "óptica-85-2"
        );
        s.save_profile("color_contrast", "Óptica 85", &json!({"saturation":0.7}))
            .unwrap();
        let s = Session::open(tmp.path(), false).unwrap();
        assert_eq!(
            s.get_profile("detail", "óptica-85").unwrap()["settings"],
            values
        );
        assert_eq!(
            s.get_profile("color_contrast", "óptica-85").unwrap()["settings"]["saturation"],
            0.7
        );
        assert!(s.get_profile("detail", "../..").is_err());
        assert!(s.get_profile("../detail", "óptica-85").is_err());
    }
}
