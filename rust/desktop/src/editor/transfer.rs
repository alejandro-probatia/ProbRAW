//! Thumbnail transfers use the persisted RAW settings, independent from the
//! active panel clipboard. Never copy measurements, samples or output history.
use super::*;

pub(super) struct Copied {
    kind: String,
    recipe: Value,
    space: String,
    data: Value,
}

impl Copied {
    fn new(kind: &str, photo: &Photo, recipe: Value) -> Result<Self> {
        let data = &photo.data;
        let named = ["id", "name"].iter().any(|key| {
            data["adjustment_profiles"][kind][*key]
                .as_str()
                .is_some_and(|s| !s.trim().is_empty())
        });
        let available = match kind {
            "all" => true,
            "icc" => data["color_management"].is_object(),
            "color_contrast" | "detail" => {
                let key = if kind == "detail" {
                    "detail_adjustments"
                } else {
                    "render_adjustments"
                };
                data[key].as_object().is_some_and(|m| !m.is_empty())
            }
            "raw_export" => {
                profiles::raw_subset(&recipe) != profiles::raw_subset(&native::defaults())
            }
            _ => return Err("Categoría de ajuste no válida".into()),
        };
        if !available && !named {
            return Err("La imagen no contiene ese tipo de ajuste aplicado.".into());
        }
        Ok(Self {
            kind: kind.into(),
            recipe,
            space: photo.space.clone(),
            data: json!({
                "development_profile":data["development_profile"],"render_adjustments":data["render_adjustments"],
                "detail_adjustments":data["detail_adjustments"],"adjustment_profiles":data["adjustment_profiles"],
                "color_management":data["color_management"]
            }),
        })
    }

    fn apply(&self, photo: &mut Photo, recipe: &mut Value) -> Result<()> {
        let kind = self.kind.as_str();
        if matches!(kind, "icc" | "all") {
            photo.space = self.space.clone();
            if Path::new(&photo.space).is_absolute() {
                let hash = port::sha256_file(Path::new(&photo.space)).map_err(|e| e.to_string())?;
                if let Some(expected) = self.data["color_management"]["icc_profile_sha256"]
                    .as_str()
                    .filter(|s| !s.is_empty())
                    && expected != hash
                {
                    return Err("El perfil ICC de la mochila ha cambiado".into());
                }
            }
        }
        match kind {
            "all" => {
                *recipe = self.recipe.clone();
                for field in [
                    "development_profile",
                    "adjustment_profiles",
                    "render_adjustments",
                    "detail_adjustments",
                ] {
                    photo.data[field] = self.data[field].clone();
                }
            }
            "icc" => select_space(recipe, &self.space),
            "raw_export" => profiles::merge_raw(recipe, &self.recipe),
            "detail" => photo.data["detail_adjustments"] = self.data["detail_adjustments"].clone(),
            "color_contrast" => {
                photo.data["render_adjustments"] = self.data["render_adjustments"].clone();
                for field in ["white_balance_mode", "wb_multipliers"] {
                    if let Some(v) = self.recipe.get(field) {
                        recipe[field] = v.clone();
                    }
                }
            }
            _ => return Err("Categoría desconocida".into()),
        }
        if kind != "all" {
            if !photo.data["adjustment_profiles"].is_object() {
                photo.data["adjustment_profiles"] = json!({});
            }
            photo.data["adjustment_profiles"][kind] =
                self.data["adjustment_profiles"][kind].clone();
        }
        Settings::from_recipe(recipe)?;
        Ok(())
    }
}

impl Editor {
    pub fn has_thumbnail(&self) -> bool {
        self.transfer.is_some()
    }

    pub fn copy_thumbnail(&mut self, file: &str, kind: &str) -> Result<()> {
        let path = Path::new(file);
        if !is_raw(path) {
            return Err("Selecciona un RAW con ajustes guardados.".into());
        }
        self.flush_photo()?;
        let (root, name) = self
            .session
            .as_ref()
            .map(|s| s.location())
            .unwrap_or_default();
        let (photo, recipe) = Photo::open(path, root, name, "", None)?;
        if !photo.data["recipe"].is_object() {
            return Err("La mochila de esta imagen no contiene ajustes copiables.".into());
        }
        self.transfer = Some(Copied::new(kind, &photo, recipe)?);
        Ok(())
    }

    pub fn paste_thumbnails(&mut self, targets: Vec<String>, live: bool) -> Result<u32> {
        if self.decoding() || self.export.is_some() || self.job.is_some() {
            return Err("Espere a que termine el proceso".into());
        }
        let current;
        let copied = if live {
            if self.image.is_none() {
                return Err("Seleccione primero una imagen".into());
            }
            current = Copied::new("all", &self.photo, self.recipe.clone())?;
            &current
        } else {
            self.transfer
                .as_ref()
                .ok_or("Copia primero ajustes desde una miniatura.")?
        };
        let (root, name) = self
            .session
            .as_ref()
            .map(|s| s.location())
            .unwrap_or_default();
        let mut prepared = Vec::new();
        let mut seen = std::collections::HashSet::new();
        for path in targets.into_iter().map(PathBuf::from) {
            if !seen.insert(path.clone()) {
                continue;
            }
            if !is_raw(&path) || !path.is_absolute() || path.is_symlink() || !path.is_file() {
                return Err("Seleccione un RAW de destino válido.".into());
            }
            let (mut photo, mut recipe) = if path == self.path {
                if !self.photo.autosave {
                    return Err("Vuelva a abrir el RAW sin una receta externa.".into());
                }
                (self.photo.clone(), self.recipe.clone())
            } else {
                Photo::open(&path, root.clone(), name.clone(), "", None)?
            };
            copied.apply(&mut photo, &mut recipe)?;
            photo.profile()?;
            prepared.push((path, photo, recipe));
        }
        if prepared.is_empty() {
            return Err("Selecciona uno o más RAW de destino.".into());
        }
        let mut count = 0;
        for (path, mut photo, recipe) in prepared {
            photo
                .save(&path, &recipe, None)
                .map_err(|e| format!("{count} guardadas. {}: {e}", path.display()))?;
            if path == self.path {
                self.photo = photo;
                self.settings = Settings::from_recipe(&recipe)?;
                self.recipe = recipe;
                self.history.clear();
                self.future.clear();
            }
            count += 1;
        }
        Ok(count)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    #[ignore = "requires the original NEF and installed ProPhoto profile"]
    fn saved_raw_settings_keep_target_history_and_reject_a_changed_input() {
        let dir = tempfile::tempdir().unwrap();
        let original = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF");
        let digest = port::sha256_file(&original).unwrap();
        let setup = |name: &str, sharp: i64| {
            let path = dir.path().join(name);
            fs::copy(&original, &path).unwrap();
            let (mut photo, recipe) =
                Photo::open(&path, PathBuf::new(), String::new(), "", None).unwrap();
            photo.data = json!({
                "detail_adjustments":{"sharpen":sharp},"render_adjustments":{"contrast":sharp as f64/100.},
                "color_samples":{"items":[{"x":sharp}]},"mtf_analysis":{"summary":{"source":name}},
                "outputs":[{"tiff_path":format!("{name}.tiff")}]
            });
            photo.save(&path, &recipe, None).unwrap();
            path
        };
        let src = setup("fuente.nef", 35);
        let target = setup("destino.nef", 5);
        let other = dir.path().join("alterado.nef");
        fs::copy(&original, &other).unwrap();
        fs::write(
            dir.path().join("alterado.nef.probraw.json"),
            br#"{"source":{"sha256":"mismatch"}}"#,
        )
        .unwrap();
        let mut editor = Editor::new();
        editor
            .copy_thumbnail(src.to_str().unwrap(), "detail")
            .unwrap();
        let src_side = dir.path().join("fuente.nef.probraw.json");
        let saved = fs::read(&src_side).unwrap();
        let dst_side = dir.path().join("destino.nef.probraw.json");
        let before = fs::read(&dst_side).unwrap();
        let to = target.to_str().unwrap().to_string();
        assert!(
            editor
                .paste_thumbnails(vec![to.clone(), other.to_str().unwrap().into()], false)
                .is_err()
        );
        assert_eq!(fs::read(&dst_side).unwrap(), before);
        for (category, contrast) in [("detail", 0.05), ("all", 0.35)] {
            editor
                .copy_thumbnail(src.to_str().unwrap(), category)
                .unwrap();
            assert_eq!(
                editor
                    .paste_thumbnails(vec![to.clone(), to.clone()], false)
                    .unwrap(),
                1
            );
            let dst: Value = serde_json::from_slice(&fs::read(&dst_side).unwrap()).unwrap();
            assert_eq!(dst["detail_adjustments"]["sharpen"], 35);
            assert_eq!(dst["render_adjustments"]["contrast"], contrast);
            assert_eq!(dst["color_samples"]["items"][0]["x"], 5);
            assert_eq!(dst["mtf_analysis"]["summary"]["source"], "destino.nef");
            assert_eq!(dst["outputs"][0]["tiff_path"], "destino.nef.tiff");
            assert_eq!(dst["source"]["sha256"], digest);
        }
        assert_eq!(fs::read(src_side).unwrap(), saved);
        for path in [src, target, original] {
            assert_eq!(port::sha256_file(&path).unwrap(), digest);
        }
    }

    #[test]
    fn partial_copy_preserves_unrelated_adjustments_and_measurements() {
        let mut src = Photo::default();
        src.data["detail_adjustments"] = json!({"sharpen":31});
        src.data["mtf_analysis"] = json!({"file":"source"});
        let mut dest = Photo::default();
        dest.data["render_adjustments"] = json!({"contrast":0.2});
        dest.data["mtf_analysis"] = json!({"file":"target"});
        let mut recipe = native::defaults();
        let before = recipe.clone();
        let copied = Copied::new("detail", &src, before.clone()).unwrap();
        copied.apply(&mut dest, &mut recipe).unwrap();
        assert_eq!(recipe, before);
        assert_eq!(dest.data["render_adjustments"]["contrast"], 0.2);
        assert_eq!(dest.data["detail_adjustments"]["sharpen"], 31);
        assert_eq!(dest.data["mtf_analysis"]["file"], "target");
        assert!(Copied::new("icc", &src, recipe).is_err());
    }
}
