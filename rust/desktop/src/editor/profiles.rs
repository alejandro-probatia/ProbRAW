use super::*;
use crate::session::profiles::block;

const RAW_FIELDS: [&str; 6] = [
    "raw_developer",
    "demosaic_algorithm",
    "demosaic_edge_quality",
    "false_color_suppression_steps",
    "four_color_rgb",
    "black_level_mode",
];

pub(super) fn raw_subset(recipe: &Value) -> Value {
    let mut v = native::defaults();
    merge_raw(&mut v, recipe);
    v
}
pub(super) fn merge_raw(into: &mut Value, source: &Value) {
    for field in RAW_FIELDS {
        if let Some(v) = source.get(field) {
            into[field] = v.clone();
        }
    }
}
fn apply(photo: &mut Photo, recipe: &mut Value, kind: &str, payload: &Value) -> Result<()> {
    let key = block(kind)?;
    let settings = &payload["settings"];
    if !settings.is_object() {
        return Err("Ajustes no válidos".into());
    }
    if key == "recipe" {
        merge_raw(recipe, settings);
        if !crate::available_methods()
            .contains(&recipe["demosaic_algorithm"].as_str().unwrap_or_default())
        {
            return Err("El método de revelado no está disponible".into());
        }
    } else {
        photo.data[key] = settings.clone();
        if key == "render_adjustments"
            && let Some(raw) = settings["libraw"].as_object()
        {
            for (key, value) in raw {
                let field = match key.as_str() {
                    "white_balance_mode" | "wb_multipliers" => key.clone(),
                    _ => format!("libraw_{key}"),
                };
                if recipe.get(&field).is_some() {
                    recipe[field] = value.clone();
                }
            }
        }
    }
    // A clipboard is a set of adjustments, never a new profile assignment.
    if payload["id"].as_str().is_some_and(|id| !id.is_empty()) {
        if !photo.data["adjustment_profiles"].is_object() {
            photo.data["adjustment_profiles"] = json!({});
        }
        photo.data["adjustment_profiles"][kind] =
            json!({"id":payload["id"],"name":payload["name"],"kind":kind});
    }
    photo.dirty = true;
    Ok(())
}

impl Editor {
    // Activating a session in the desktop initializes the missing project
    // controls. Merely inspecting Session::open still has no write effects.
    pub fn initialize_controls(&mut self, controls: &crate::ffi::ProfileControls) -> Result<()> {
        self.session
            .as_mut()
            .ok_or("Abra una sesión")?
            .initialize_controls(controls)
    }

    pub fn has_clipboard(&self, kind: &str) -> bool {
        self.clipboard.contains_key(kind)
    }
    pub fn named_profile(
        &mut self,
        kind: &str,
        action: i32,
        label: &str,
        targets: Vec<String>,
        controls: &crate::ffi::ProfileControls,
    ) -> Result<String> {
        use crate::photo::queue::{current_controls, neutral_render};
        let key = block(kind)?;
        if self.decoding() || self.export.is_some() || self.batch.busy() {
            return Err("Espere a que termine la tarea actual".into());
        }
        if action == 1 && label.is_empty() {
            if let Some(session) = self.session.as_mut() {
                session.set_adjustment(kind, "");
            }
            return Ok(String::new());
        }
        let (render, detail) = current_controls(&self.photo.data, &self.recipe);
        if action == 0 {
            let session = self
                .session
                .as_mut()
                .ok_or("Abra una sesión para guardar perfiles")?;
            let mut updated =
                session.with_panel_controls(controls, &self.recipe, &render, &detail)?;
            let current = match key {
                "recipe" => raw_subset(&self.recipe),
                "render_adjustments" => render,
                _ => detail,
            };
            let id = updated.save_profile(kind, label, &current)?;
            *session = updated;
            return Ok(qa_rs::port::dump_unicode(
                &json!({"id":id,"state":session.summary()}),
            ));
        }
        if action == 3 {
            let path = Path::new(targets.first().ok_or("Seleccione un RAW")?);
            if !is_raw(path) || path.is_symlink() || !path.is_file() {
                return Err("Imagen no válida".into());
            }
            // Read the saved adjustments belonging to the selected RAW,
            // even if the viewer still holds a different photograph.
            let (dir, name) = self
                .session
                .as_ref()
                .map(|s| s.location())
                .unwrap_or_default();
            let (photo, recipe) = Photo::open(path, dir, name, "", None)?;
            if !photo.data[key].is_object() {
                return Ok(String::new());
            }
            let saved = if key == "recipe" {
                raw_subset(&recipe)
            } else {
                photo.data[key].clone()
            };
            self.clipboard.insert(
                kind.to_owned(),
                json!({"settings":saved,"kind":kind,"name":"","id":""}),
            );
            return Ok(path
                .file_name()
                .unwrap_or_default()
                .to_string_lossy()
                .into_owned());
        }
        let payload = match action {
            1 | 2 => self
                .session
                .as_ref()
                .ok_or("Abra una sesión")?
                .get_profile(kind, label)?,
            4 => self
                .clipboard
                .get(kind)
                .ok_or("Copie primero ajustes de esta categoría")?
                .clone(),
            _ => return Err("Acción de perfil desconocida".into()),
        };
        // Assignment saves the project before reloading the current sidecar.
        // Clipboard paste saves it afterwards, with the target controls.
        let prior = if action == 2 {
            self.session
                .as_ref()
                .map(|session| {
                    session.with_panel_controls(controls, &self.recipe, &render, &detail)
                })
                .transpose()?
        } else {
            None
        };
        let mut count = 0;
        if action == 1 {
            let mut photo = self.photo.clone();
            let mut recipe = self.recipe.clone();
            let geometry = photo.data["render_adjustments"]["geometry"].clone();
            apply(&mut photo, &mut recipe, kind, &payload)?;
            if key != "recipe" {
                let (mut color, detail) = current_controls(&photo.data, &recipe);
                color["geometry"] = if geometry.is_object() {
                    geometry
                } else {
                    neutral_render()["geometry"].clone()
                };
                photo.data["render_adjustments"] = color;
                photo.data["detail_adjustments"] = detail;
                if photo.data["development_profile"]["id"]
                    .as_str()
                    .unwrap_or_default()
                    .is_empty()
                {
                    photo.data["development_profile"] = json!({"id":"","name":"Ajustes actuales","kind":"manual","profile_type":"basic"});
                }
                let reference = controls.reference.trim();
                recipe["chart_reference"] = json!((!reference.is_empty()).then_some(reference));
                recipe["argyll_colprof_args"] = crate::calibrate::flags(&controls.setup)?;
            } else {
                // Loading a RAW preset updates its LibRaw controls, but
                // only the six raw-export fields are assigned to a selection.
                for (field, value) in payload["settings"].as_object().unwrap() {
                    if field.starts_with("libraw_")
                        || matches!(field.as_str(), "wb_multipliers" | "white_balance_mode")
                    {
                        recipe[field] = value.clone();
                    }
                }
                if let Some(fields) = photo.data["render_adjustments"].as_object_mut() {
                    fields.shift_remove("libraw");
                }
                photo.dirty = self.photo.dirty;
            }
            // The profile selector and its Apply button reach the same
            // operation. A second click must not timestamp an unchanged RAW.
            if photo.data == self.photo.data && self.recipe == recipe {
                photo.dirty = self.photo.dirty;
            } else if self.image.is_some() {
                self.remember();
            }
            self.photo = photo;
            self.recipe = recipe;
            if let Some(session) = self.session.as_mut() {
                session.set_adjustment(kind, label);
            }
            if key != "recipe" && self.photo.dirty && self.photo.autosave && self.image.is_some() {
                if is_raw(&self.path) {
                    self.photo.save_adjustment(&self.path, &self.recipe)?;
                } else {
                    self.flush_photo()?;
                }
            }
            count = 1;
        } else {
            if targets.is_empty() {
                return Err("Seleccione al menos una imagen".into());
            }
            let (dir, name) = self
                .session
                .as_ref()
                .map(|s| s.location())
                .unwrap_or_default();
            self.flush_photo()?;
            let mut prepared = Vec::new();
            let mut seen = std::collections::HashSet::new();
            for entry in targets {
                let path = PathBuf::from(entry);
                if !path.is_absolute() || !path.is_file() || path.is_symlink() || !is_raw(&path) {
                    return Err(format!("Imagen no válida: {}", path.display()));
                }
                if !seen.insert(path.clone()) {
                    continue;
                }
                let (mut photo, mut recipe) =
                    Photo::open(&path, dir.clone(), name.clone(), "", None)?;
                // Check the open snapshot as well as Photo::save's final
                // optimistic comparison. Never overwrite another editor's changes.
                if path == self.path
                    && (photo.original_hash != self.photo.original_hash
                        || (self.photo.autosave && photo.previous != self.photo.previous))
                {
                    return Err(format!("Cambió la imagen o la mochila: {}", path.display()));
                }
                if !photo.data["recipe"].is_object() {
                    recipe = self.recipe.clone();
                    let reference = controls.reference.trim();
                    recipe["chart_reference"] = json!((!reference.is_empty()).then_some(reference));
                    recipe["argyll_colprof_args"] = crate::calibrate::flags(&controls.setup)?;
                    photo.space = self.photo.space.clone();
                }
                for (field, source) in [
                    ("render_adjustments", &render),
                    ("detail_adjustments", &detail),
                    (
                        "development_profile",
                        &self.photo.data["development_profile"],
                    ),
                    (
                        "adjustment_profiles",
                        &self.photo.data["adjustment_profiles"],
                    ),
                ] {
                    if !photo.data[field].is_object() && source.is_object() {
                        photo.data[field] = source.clone();
                    }
                }
                apply(&mut photo, &mut recipe, kind, &payload)?;
                prepared.push((path, photo, recipe));
            }
            for (path, mut photo, recipe) in prepared {
                photo
                    .save_adjustment(&path, &recipe)
                    .map_err(|e| format!("{count} guardadas. {}: {e}", path.display()))?;
                if path == self.path {
                    let mut visible = photo.visible(&recipe);
                    preview_controls(&mut visible);
                    if let Some(session) = self.session.as_mut() {
                        session.select_photo_profiles(&photo.data);
                    }
                    if self.image.is_some() {
                        self.remember();
                    }
                    self.photo = photo;
                    self.recipe = visible;
                }
                count += 1;
            }
        }
        if let Some(session) = self.session.as_mut() {
            let (render, detail) = current_controls(&self.photo.data, &self.recipe);
            if let Some(mut snapshot) = prior {
                let active = session.active_adjustments();
                snapshot.save_panel_controls()?;
                for (kind, id) in active.as_object().unwrap() {
                    snapshot.set_adjustment(kind, id.as_str().unwrap_or_default());
                }
                *session = snapshot;
            } else {
                let mut updated =
                    session.with_panel_controls(controls, &self.recipe, &render, &detail)?;
                updated.save_panel_controls()?;
                *session = updated;
            }
        }
        Ok(count.to_string())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn controls() -> crate::ffi::ProfileControls {
        crate::ffi::ProfileControls {
            project: "{}".into(),
            reference: "chart.json".into(),
            chart: "colorchecker24".into(),
            setup: crate::ffi::ProfileSetup {
                it8: false,
                minimum: 0.35,
                fallback: false,
                model: "-al".into(),
                quality: "m".into(),
                extra: "-u -R".into(),
            },
        }
    }

    #[test]
    fn clipboard_preserves_destination_identity_and_other_settings() {
        let mut photo = Photo {
            data: json!({"adjustment_profiles":{"detail":{"id":"D","name":"Óptica","kind":"detail"}},"mtf_analysis":{"value":42},"render_adjustments":{"brightness_ev":0.5}}),
            ..Photo::default()
        };
        let mut recipe = native::defaults();
        let initial = recipe.clone();
        let clipboard = json!({"id":"","settings":{"radius":16}});
        apply(&mut photo, &mut recipe, "detail", &clipboard).unwrap();
        assert_eq!(photo.data["adjustment_profiles"]["detail"]["id"], "D");
        assert_eq!(photo.data["detail_adjustments"]["radius"], 16);
        assert_eq!(photo.data["mtf_analysis"]["value"], 42);
        assert_eq!(photo.data["render_adjustments"]["brightness_ev"], 0.5);
        assert_eq!(recipe, initial);
        let color = json!({"id":"C","name":"Luz","settings":{"libraw":{"white_balance_mode":"camera_metadata","auto_bright":true,"other":true}}});
        apply(&mut photo, &mut recipe, "color_contrast", &color).unwrap();
        assert_eq!(
            photo.data["adjustment_profiles"]["color_contrast"]["name"],
            "Luz"
        );
        assert_eq!(recipe["white_balance_mode"], "camera_metadata");
        assert_eq!(recipe["libraw_auto_bright"], true);
        assert!(recipe.get("libraw_other").is_none());
    }

    #[test]
    fn saved_controls_do_not_copy_crop_and_keep_project_settings() {
        let temp = tempfile::tempdir().unwrap();
        let mut editor = Editor::new();
        editor
            .activate_session(temp.path().to_str().unwrap(), true)
            .unwrap();
        editor.photo.data = json!({"render_adjustments":{"brightness_ev":-0.25,"geometry":{"rotation_degrees":90}},"detail_adjustments":{"radius":16}});
        let mut context = controls();
        context.project = json!({"tiff_maxworkers":3}).to_string();
        editor
            .named_profile("color_contrast", 0, "Luz y color", vec![], &context)
            .unwrap();
        let reopened = crate::session::Session::open(temp.path(), false).unwrap();
        let saved = reopened
            .get_profile("color_contrast", "luz-y-color")
            .unwrap();
        let values = &saved["settings"];
        assert!(values.get("geometry").is_none());
        assert_eq!(values["brightness_ev"], -0.25);
        assert_eq!(
            values["tone_curve_channel_points"]["blue"],
            json!([[0.0, 0.0], [1.0, 1.0]])
        );
        let state: Value = serde_json::from_slice(
            &std::fs::read(temp.path().join("00_configuraciones/session.json")).unwrap(),
        )
        .unwrap();
        let state = &state["state"];
        assert_eq!(state["adjustments"]["radius"], 16);
        assert_eq!(state["tiff_maxworkers"], 3);
        assert_eq!(
            state["color_contrast_profiles"][0]["manifest_path"],
            "00_configuraciones/adjustment_profiles/color_contrast/luz-y-color/profile.json"
        );
        assert_eq!(state["recipe"]["chart_reference"], "chart.json");
    }

    #[test]
    fn raw_profile_roundtrip_without_an_open_photo() {
        let temp = tempfile::tempdir().unwrap();
        let root = temp.path().join("sesión");
        let mut editor = Editor::new();
        editor
            .activate_session(root.to_str().unwrap(), true)
            .unwrap();
        assert!(editor.image.is_none());
        editor.recipe["four_color_rgb"] = json!(true);
        let receipt = editor
            .named_profile("raw_export", 0, "Sensor", vec![], &controls())
            .unwrap();
        let data: Value = serde_json::from_str(&receipt).unwrap();
        let id = data["id"].as_str().unwrap();
        let mut reopened = Editor::new();
        let summary = reopened
            .activate_session(root.to_str().unwrap(), false)
            .unwrap();
        let session: Value = serde_json::from_str(&summary).unwrap();
        assert_eq!(session["controls"]["active_raw_export_profile_id"], id);
        reopened.recipe["four_color_rgb"] = json!(false);
        reopened
            .named_profile("raw_export", 1, id, vec![], &controls())
            .unwrap();
        assert_eq!(reopened.recipe["four_color_rgb"], true);
        assert!(reopened.image.is_none());
    }

    #[test]
    #[ignore = "requires the original NEF and installed ProPhoto profile"]
    fn selected_raw_clipboard_preserves_target_measurements_and_source() {
        let original = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF");
        let temp = tempfile::tempdir().unwrap();
        let build = |name: &str, radius: i32| {
            let path = temp.path().join(name);
            std::fs::copy(&original, &path).unwrap();
            let (mut photo, recipe) =
                Photo::open(&path, PathBuf::new(), String::new(), "", None).unwrap();
            photo.data =
                json!({"detail_adjustments":{"radius":radius},"mtf_analysis":{"source":name}});
            photo.save(&path, &recipe, None).unwrap();
            path.to_str().unwrap().to_string()
        };
        let source = build("origen.nef", 16);
        let target = build("copia.nef", 10);
        let side = temp.path().join("origen.nef.probraw.json");
        let before = std::fs::read(&side).unwrap();
        let mut editor = Editor::new();
        assert!(!editor.has_clipboard("detail"));
        assert_eq!(
            editor
                .named_profile("detail", 3, "", vec![source], &controls())
                .unwrap(),
            "origen.nef"
        );
        assert!(editor.has_clipboard("detail") && !editor.has_clipboard("raw_export"));
        assert_eq!(
            editor
                .named_profile("detail", 4, "", vec![target.clone()], &controls())
                .unwrap(),
            "1"
        );
        assert_eq!(std::fs::read(side).unwrap(), before);
        let (photo, _) =
            Photo::open(Path::new(&target), PathBuf::new(), String::new(), "", None).unwrap();
        assert_eq!(photo.data["detail_adjustments"]["radius"], 16);
        assert_eq!(photo.data["mtf_analysis"]["source"], "copia.nef");
        assert!(editor.image.is_none());
    }
}
