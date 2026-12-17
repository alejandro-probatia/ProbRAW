//! Each opened photograph owns its recipe, selected input ICC and auxiliary
//! blocks. The session's current controls are never the next photograph's defaults.
pub(crate) mod queue;
use crate::profile::profile_file;
use core_rs::port::sha256_file;
use recipe_rs::port::native;
use serde_json::{Value, json};
use std::{
    fs,
    io::Write,
    path::{Path, PathBuf},
};

type Result<T> = std::result::Result<T, String>;
pub const SPACES: [(&str, &str, &str); 3] = [
    ("sRGB", "srgb", "srgb"),
    ("Adobe RGB", "adobe_rgb", "gamma:2.2"),
    ("ProPhoto RGB", "prophoto_rgb", "gamma:1.8"),
];

pub fn is_raw(path: &Path) -> bool {
    matches!(
        path.extension()
            .and_then(|e| e.to_str())
            .unwrap_or_default()
            .to_ascii_lowercase()
            .as_str(),
        "nef" | "dng" | "cr2" | "cr3" | "arw" | "raf" | "rw2" | "orf" | "pef" | "raw"
    )
}

fn name(path: &Path, suffix: &str) -> PathBuf {
    let mut p = path.as_os_str().to_owned();
    p.push(suffix);
    PathBuf::from(p)
}
fn stored(path: &Path, root: &Path) -> String {
    if !root.as_os_str().is_empty()
        && let Ok(relative) = path.strip_prefix(root)
    {
        return relative.to_string_lossy().replace('\\', "/");
    }
    path.to_string_lossy().into_owned()
}
pub fn default_visible() -> Value {
    let mut v = native::defaults();
    v["white_balance_mode"] = json!("camera_metadata");
    select_space(&mut v, "ProPhoto RGB");
    v
}
pub fn select_space(recipe: &mut Value, space: &str) {
    if let Some((_, key, curve)) = SPACES.iter().find(|v| v.0 == space) {
        recipe["output_space"] = json!(key);
        recipe["output_linear"] = json!(false);
        recipe["tone_curve"] = json!(curve);
        recipe["profiling_mode"] = json!(false);
    } else {
        recipe["output_space"] = json!("scene_linear_camera_rgb");
        recipe["output_linear"] = json!(true);
        recipe["tone_curve"] = json!("linear");
    }
}
#[derive(Clone, Default)]
pub struct Photo {
    pub data: Value,
    pub space: String,
    pub root: PathBuf,
    pub session: String,
    pub original_hash: String,
    pub previous: Option<Vec<u8>>,
    pub dirty: bool,
    pub autosave: bool,
}
impl Photo {
    fn check_source(&self, data: &Value) -> Result<()> {
        match &data["source"]["sha256"] {
            // Measurements made by older versions may have no digest.
            Value::Null => Ok(()),
            Value::String(value) if value.is_empty() || value == &self.original_hash => Ok(()),
            _ => Err("La mochila pertenece a otro original. Revise la huella SHA-256.".into()),
        }
    }

    pub fn open(
        path: &Path,
        root: PathBuf,
        session: String,
        explicit: &str,
        assigned: Option<&Value>,
    ) -> Result<(Self, Value)> {
        Self::open_with_profile(path, root, session, explicit, assigned, false)
    }
    pub(crate) fn open_with_profile(
        path: &Path,
        root: PathBuf,
        session: String,
        explicit: &str,
        assigned: Option<&Value>,
        direct: bool,
    ) -> Result<(Self, Value)> {
        let mut photo = Self {
            root,
            session,
            autosave: explicit.is_empty(),
            original_hash: sha256_file(path).map_err(|e| e.to_string())?,
            data: json!({}),
            ..Self::default()
        };
        let mut recipe = default_visible();
        if explicit.is_empty() {
            let source = name(path, ".probraw.json");
            for suffix in [".probraw.json", ".nexoraw.json", ".iccraw.json"] {
                let file = name(path, suffix);
                if file.is_symlink() {
                    return Err("No se admite una mochila enlazada".into());
                }
                if !file.try_exists().map_err(|e| e.to_string())? {
                    continue;
                }
                let bytes = fs::read(&file).map_err(|e| e.to_string())?;
                let data: Value = serde_json::from_slice(&bytes)
                    .map_err(|e| format!("Mochila no válida · {e}"))?;
                if !data.is_object() || data.get("recipe").is_some_and(|v| !v.is_object()) {
                    return Err("Mochila sin formato de ajustes válido".into());
                }
                photo.check_source(&data)?;
                if file == source {
                    photo.previous = Some(bytes);
                }
                photo.data = data;
                break;
            }
            if (direct || !photo.data["recipe"].is_object())
                && let Some(profile) = assigned.and_then(Value::as_object)
            {
                if direct && let Some(fields) = photo.data.as_object_mut() {
                    fields.remove("color_management");
                }
                // A sidecar may contain only measurements. Retain them while
                // applying the selected development profile to this photo.
                for (key, value) in profile {
                    if key == "adjustment_profiles"
                        && let (Some(existing), Some(selected)) =
                            (photo.data[key].as_object_mut(), value.as_object())
                    {
                        existing.extend(selected.clone());
                        continue;
                    }
                    photo.data[key] = value.clone();
                }
            }
            if let Some(fields) = photo.data["recipe"].as_object() {
                for (k, v) in fields {
                    if recipe.get(k).is_some() {
                        recipe[k] = v.clone();
                    }
                }
            }
        } else {
            recipe = native::load_recipe(Path::new(explicit))?;
        }
        let color = &photo.data["color_management"];
        if color["icc_profile_role"] == "session_input_icc"
            && let Some(file) = color["icc_profile_path"].as_str().filter(|p| !p.is_empty())
        {
            let p = photo.root.join(file);
            if !p.is_absolute() || !p.is_file() {
                return Err(format!("No se encontró el ICC de la imagen · {file}"));
            }
            if let Some(hash) = color["icc_profile_sha256"]
                .as_str()
                .filter(|v| !v.is_empty())
                && sha256_file(&p).map_err(|e| e.to_string())? != hash
            {
                return Err("El perfil ICC de la mochila ha cambiado".into());
            }
            photo.space = p.to_string_lossy().into_owned();
        } else {
            photo.space = SPACES
                .iter()
                .find(|v| recipe["output_space"] == v.1)
                .map_or("ProPhoto RGB", |v| v.0)
                .into();
        }
        Ok((photo, recipe))
    }
    pub fn select_camera(&mut self, session: Option<&crate::session::Session>) {
        let Some(session) = session else { return };
        if Path::new(&self.space).is_absolute() {
            if let Some(camera) = session.camera_summary(Path::new(&self.space)) {
                if !self.data["adjustment_profiles"].is_object() {
                    self.data["adjustment_profiles"] = json!({});
                }
                self.data["adjustment_profiles"]["icc"] = camera;
            }
        } else if self.data["adjustment_profiles"]["icc"]["id"]
            .as_str()
            .is_some_and(|id| !id.is_empty())
        {
            self.data["adjustment_profiles"]["icc"] = json!({"id":"","name":"","kind":"icc"});
        }
    }
    pub fn visible(&self, recipe: &Value) -> Value {
        let mut v = recipe.clone();
        if Path::new(&self.space).is_absolute()
            || !SPACES
                .iter()
                .any(|(display, key, _)| *display == self.space && v["output_space"] == *key)
            || v["tone_curve"] == "linear"
        {
            select_space(&mut v, &self.space);
        }
        v
    }
    pub fn profile(&self) -> Result<(PathBuf, String)> {
        let p = profile_file(&self.space)
            .filter(|p| p.is_file())
            .ok_or_else(|| {
                format!(
                    "No se encontró el ICC de {}. Exportación detenida.",
                    self.space
                )
            })?;
        let mode = SPACES.iter().find(|v| v.0 == self.space).map_or_else(
            || "camera_rgb_with_input_icc".to_string(),
            |v| format!("standard_{}_output_icc", v.1),
        );
        Ok((p, mode))
    }
    /// Materialize standard profiles in the session for portable readings.
    /// A chosen camera ICC keeps its own location. Never replace a foreign
    /// profile merely because it has the same file name.
    pub fn sample_profile(&self, root: &str) -> Result<PathBuf> {
        let (source, _) = self.profile()?;
        if !SPACES.iter().any(|entry| entry.0 == self.space) || root.is_empty() {
            return Ok(source);
        }
        Self::stage_profile(&source, Path::new(root))
    }
    fn stage_profile(source: &Path, root: &Path) -> Result<PathBuf> {
        let mut folder = root.to_owned();
        for part in ["00_configuraciones", "profiles", "standard"] {
            folder.push(part);
            if folder.is_symlink() {
                return Err(format!("Directorio ICC enlazado: {}", folder.display()));
            }
        }
        let target = folder.join(source.file_name().ok_or("Perfil ICC sin nombre")?);
        let bytes = fs::read(source).map_err(|e| e.to_string())?;
        if !target.try_exists().map_err(|e| e.to_string())? {
            fs::create_dir_all(&folder).map_err(|e| e.to_string())?;
            let mut file = tempfile::NamedTempFile::new_in(&folder).map_err(|e| e.to_string())?;
            file.write_all(&bytes).map_err(|e| e.to_string())?;
            if let Err(e) = file.persist_noclobber(&target)
                && e.error.kind() != std::io::ErrorKind::AlreadyExists
            {
                return Err(e.error.to_string());
            }
        }
        if target.is_symlink()
            || !target.is_file()
            || fs::read(&target).map_err(|e| e.to_string())? != bytes
        {
            return Err(format!(
                "Conflicto con el perfil ICC de sesión: {}",
                target.display()
            ));
        }
        Ok(target)
    }
    pub fn save(
        &mut self,
        path: &Path,
        recipe: &Value,
        output: Option<(&Path, &Path)>,
    ) -> Result<()> {
        let (profile, mode) = self.profile()?;
        self.save_sidecar(path, recipe, output, (&profile, &mode), None, None)
    }
    pub fn save_adjustment(&mut self, path: &Path, recipe: &Value) -> Result<()> {
        let (source, mode) = self.profile()?;
        let profile = if mode.starts_with("standard_") && !self.root.as_os_str().is_empty() {
            Self::stage_profile(&source, &self.root)?
        } else {
            source
        };
        if self.data["development_profile"].is_object()
            && self.data["development_profile"]["profile_type"]
                .as_str()
                .unwrap_or_default()
                .is_empty()
        {
            self.data["development_profile"]["profile_type"] = json!("basic");
        }
        self.save_sidecar(path, recipe, None, (&profile, &mode), None, None)
    }

    pub fn save_export(
        &mut self,
        path: &Path,
        recipe: &Value,
        output: (&Path, &Path),
        profile: (&Path, &str),
        batch: Option<bool>,
        execution: Option<&Value>,
    ) -> Result<()> {
        self.save_sidecar(path, recipe, Some(output), profile, batch, execution)
    }
    fn save_sidecar(
        &mut self,
        path: &Path,
        recipe: &Value,
        output: Option<(&Path, &Path)>,
        (profile, mode): (&Path, &str),
        batch: Option<bool>,
        execution: Option<&Value>,
    ) -> Result<()> {
        let role = if mode.starts_with("standard_") {
            "generic_output_icc"
        } else {
            "session_input_icc"
        };
        let now = chrono::Utc::now().to_rfc3339_opts(chrono::SecondsFormat::Secs, false);
        let meta = fs::metadata(path).map_err(|e| e.to_string())?;
        let mtime = meta
            .modified()
            .ok()
            .and_then(|v| v.duration_since(std::time::UNIX_EPOCH).ok())
            .map(|v| v.as_nanos() as u64);
        let root = &self.root;
        let hash = sha256_file(path).map_err(|e| e.to_string())?;
        let mut data = self.data.clone();
        if hash != self.original_hash {
            return Err("El original cambió tras su apertura".into());
        }
        data["schema"] = json!("org.probatia.probraw.raw-sidecar.v1");
        data["schema_version"] = json!(1);
        data["software"] = json!({"name":"ProbRAW","version":env!("CARGO_PKG_VERSION")});
        data["status"] = json!(if output.is_some() {
            "rendered"
        } else {
            "configured"
        });
        if data["created_at"].is_null() {
            data["created_at"] = json!(now);
        }
        data["updated_at"] = json!(now);
        data["session"] = json!({"name":self.session,"root_path":root});
        data["source"] = json!({"basename":path.file_name().and_then(|s|s.to_str()),"path":stored(path,root),
            "relative_path":if !root.as_os_str().is_empty()&&path.starts_with(root){stored(path,root)}else{String::new()},
            "sha256":hash,"size_bytes":meta.len(),"mtime_ns":mtime});
        if !data["development_profile"].is_object() {
            data["development_profile"] =
                json!({"id":"","name":"Ajustes actuales","kind":"manual","profile_type":"basic"});
        }
        for key in [
            "detail_adjustments",
            "render_adjustments",
            "adjustment_profiles",
        ] {
            if !data[key].is_object() {
                data[key] = json!({});
            }
        }
        for key in ["icc", "detail", "color_contrast", "raw_export"] {
            if !data["adjustment_profiles"][key].is_object() {
                data["adjustment_profiles"][key] = json!({"id":"","name":"","kind":key});
            }
        }
        // Older exports inserted a null when looking up an absent block.
        // Drop only that placeholder or settings for a replaced recipe.
        if data.get("raw_processing").is_some_and(Value::is_null)
            || (batch.is_none() && &data["recipe"] != recipe)
        {
            data.as_object_mut().unwrap().shift_remove("raw_processing");
        }
        data["recipe"] = recipe.clone();
        data["color_management"] = json!({"mode":mode,"icc_profile_role":role,
            "icc_profile_path":stored(profile,root),"icc_profile_sha256":sha256_file(profile).map_err(|e|e.to_string())?});
        if !data["outputs"].is_array() {
            data["outputs"] = json!([]);
        }
        if let Some((tiff, proof)) = output {
            // Keep the source of each export in its own history row. A
            // previously loaded CLI sidecar must not label a later export.
            let mut row = json!({"rendered_at":now,"tiff_path":stored(tiff,root),"proof_path":stored(proof,root),"color_management_mode":mode});
            if let Some(record) = execution {
                row["libraw_execution"] = record.clone();
            }
            if let Some(settings) = data
                .get_mut("raw_processing")
                .and_then(Value::as_object_mut)
            {
                settings.remove("libraw_execution");
                if let Some(record) = execution {
                    settings.insert("libraw_execution".to_owned(), record.clone());
                }
            }
            let outputs = data["outputs"].as_array_mut().unwrap();
            outputs.push(row);
            outputs.drain(..outputs.len().saturating_sub(50));
        }
        if let Some(apply) = batch {
            data = queue::for_queue(data, apply);
        }
        self.persist(path, data)?;
        self.dirty = false;
        Ok(())
    }

    /// As in write_raw_color_samples, changing the annotations must not write
    /// a raster recipe, replace unrelated fields, or reset the rendered status.
    pub fn save_samples(&mut self, path: &Path, samples: Value) -> Result<()> {
        self.save_annotation(path, "color_samples", samples, None)
    }

    pub fn save_mtf(
        &mut self,
        path: &Path,
        measurement: Value,
        session_name: &str,
    ) -> Result<bool> {
        // The reference avoids rewriting a measurement when a preview refresh
        // produces the same payload (including its UTC second) and session.
        // Leave the usual conflict and input checks in place on every write.
        if self.data["mtf_analysis"] == measurement
            && let Some(bytes) = &self.previous
            && let Ok(previous) = serde_json::from_slice::<Value>(bytes)
            && previous["source"]["sha256"] == self.original_hash
            && previous["session"]["name"] == session_name
            && previous["session"]["root_path"] == json!(self.root)
            && previous["outputs"].is_array()
            && previous["mtf_analysis"] == measurement
        {
            return Ok(false);
        }
        self.save_annotation(path, "mtf_analysis", measurement, Some(session_name))?;
        Ok(true)
    }

    fn save_annotation(
        &mut self,
        path: &Path,
        field: &str,
        payload: Value,
        session_name: Option<&str>,
    ) -> Result<()> {
        if !self.autosave {
            return Err(
                "Vuelva a abrir la imagen sin una receta externa para guardar anotaciones.".into(),
            );
        }
        let mut data = if let Some(bytes) = &self.previous {
            serde_json::from_slice(bytes).map_err(|e| format!("Mochila no válida · {e}"))?
        } else {
            // Preserve a legacy sidecar when migrating it to .probraw.json.
            let mut initial = json!({});
            for suffix in [".nexoraw.json", ".iccraw.json"] {
                let legacy = name(path, suffix);
                if legacy.is_symlink() {
                    return Err("No se admite una mochila enlazada".into());
                }
                if legacy.is_file() {
                    initial = serde_json::from_slice(&fs::read(legacy).map_err(|e| e.to_string())?)
                        .map_err(|e| e.to_string())?;
                    break;
                }
            }
            initial
        };
        if !data.is_object() {
            return Err("Mochila no válida".into());
        }
        // A legacy sidecar can be replaced between open and migration.
        // Never bind its measurements to a different original.
        self.check_source(&data)?;
        let meta = fs::metadata(path).map_err(|e| e.to_string())?;
        let hash = sha256_file(path).map_err(|e| e.to_string())?;
        if hash != self.original_hash {
            return Err("El original cambió tras su apertura".into());
        }
        let now = chrono::Utc::now().to_rfc3339_opts(chrono::SecondsFormat::Secs, false);
        data["schema"] = json!("org.probatia.probraw.raw-sidecar.v1");
        data["schema_version"] = json!(1);
        data["software"] = json!({"name":"ProbRAW","version":env!("CARGO_PKG_VERSION")});
        if data["status"].as_str().unwrap_or("").is_empty() {
            data["status"] = json!("configured");
        }
        if data["created_at"].as_str().unwrap_or("").is_empty() {
            data["created_at"] = json!(now);
        }
        data["updated_at"] = json!(now);
        if !data["session"].is_object() {
            data["session"] = json!({});
        }
        data["session"]["name"] = json!(session_name.unwrap_or(&self.session));
        if !self.root.as_os_str().is_empty() || data["session"]["root_path"].is_null() {
            data["session"]["root_path"] = json!(self.root);
        }
        let mtime = meta
            .modified()
            .ok()
            .and_then(|v| v.duration_since(std::time::UNIX_EPOCH).ok())
            .map(|v| v.as_nanos() as u64);
        data["source"] = json!({"basename":path.file_name().and_then(|s|s.to_str()),"path":stored(path,&self.root),
            "relative_path":if !self.root.as_os_str().is_empty()&&path.starts_with(&self.root){stored(path,&self.root)}else{String::new()},
            "sha256":hash,"size_bytes":meta.len(),"mtime_ns":mtime});
        // MTF sidecars always have a list of prior exports. A colour-only
        // annotation leaves this field as it was, including when absent.
        if field == "mtf_analysis" && !data["outputs"].is_array() {
            data["outputs"] = json!([]);
        }
        data[field] = payload.clone();
        let mut live = self.data.clone();
        live["source"] = data["source"].clone();
        self.persist(path, data)?;
        self.data = live;
        self.data[field] = payload;
        Ok(())
    }

    fn persist(&mut self, path: &Path, data: Value) -> Result<()> {
        let side = name(path, ".probraw.json");
        let mut tmp =
            tempfile::NamedTempFile::new_in(path.parent().ok_or("Sin carpeta de imagen")?)
                .map_err(|e| e.to_string())?;
        let bytes = qa_rs::port::dump(&data).into_bytes();
        tmp.write_all(&bytes)
            .and_then(|_| tmp.as_file().sync_all())
            .map_err(|e| e.to_string())?;
        if let Some(old) = &self.previous {
            crate::session::replace_snapshot(
                tmp,
                &side,
                old,
                "Otra aplicación modificó la mochila. Vuelva a abrir la imagen.",
            )?;
        } else {
            tmp.persist_noclobber(&side).map_err(|e| e.to_string())?;
        }
        self.previous = Some(bytes);
        self.data = data;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn read_image(path: &Path) -> Result<(Photo, Value)> {
        Photo::open(path, PathBuf::new(), String::new(), "", None)
    }

    #[test]
    fn annotations_pin_the_original_even_before_the_first_export() {
        for mtf in [true, false] {
            let tmp = tempfile::tempdir().unwrap();
            let p = tmp.path().join("medición.tiff");
            fs::write(&p, b"original").unwrap();
            let (mut photo, _) = read_image(&p).unwrap();
            photo.data["render_adjustments"] = json!({"brightness": 10});
            if mtf {
                assert!(photo.save_mtf(&p, json!({"roi":[0,0,32,32]}), "M").unwrap());
            } else {
                photo
                    .save_samples(&p, json!({"samples":[{"x":32}]}))
                    .unwrap();
            }
            let side = name(&p, ".probraw.json");
            let bytes = fs::read(&side).unwrap();
            let data: Value = serde_json::from_slice(&bytes).unwrap();
            assert_eq!(data["source"]["sha256"], sha256_file(&p).unwrap());
            assert_eq!(photo.data["source"], data["source"]);
            assert_eq!(photo.data["render_adjustments"]["brightness"], 10);
            assert!(data.get("render_adjustments").is_none() && data.get("recipe").is_none());
            assert_eq!(read_image(&p).unwrap().0.data, data);
            fs::write(&p, b"distinto").unwrap();
            assert!(read_image(&p).is_err());
            assert!(photo.save_samples(&p, json!({"samples":[]})).is_err());
            assert_eq!(bytes, fs::read(side).unwrap());
        }
    }

    #[test]
    fn first_annotation_write_binds_old_metadata_and_keeps_export_history() {
        let tmp = tempfile::tempdir().unwrap();
        let p = tmp.path().join("anterior.nef");
        fs::write(&p, b"old").unwrap();
        let side = name(&p, ".probraw.json");
        let old = json!({"status":"rendered","source":{"sha256":null},
            "outputs":[{"tiff_path":"anterior.tiff"}],"recipe":{"exposure_compensation":0.7},
            "session":{"root_path":"","name":"M"},"mtf_analysis":{"roi":[0,0,32,32]},
            "color_samples":{"samples":[{"x":7}]},"other":{"flag":1}});
        let bytes = serde_json::to_vec(&old).unwrap();
        fs::write(&side, &bytes).unwrap();
        let (mut photo, _) = read_image(&p).unwrap();
        assert_eq!(fs::read(&side).unwrap(), bytes);
        let value = old["mtf_analysis"].clone();
        assert!(photo.save_mtf(&p, value.clone(), "M").unwrap());
        let first = fs::read(&side).unwrap();
        assert!(!photo.save_mtf(&p, value, "M").unwrap());
        assert_eq!(first, fs::read(&side).unwrap());
        let data = read_image(&p).unwrap().0.data;
        assert_eq!(data["source"]["sha256"], sha256_file(&p).unwrap());
        for k in [
            "outputs",
            "recipe",
            "session",
            "status",
            "mtf_analysis",
            "color_samples",
            "other",
        ] {
            assert_eq!(data[k], old[k], "{k}");
        }
    }

    #[test]
    fn foreign_legacy_annotations_are_never_rebound_after_open() {
        let tmp = tempfile::tempdir().unwrap();
        let p = tmp.path().join("carta.dng");
        fs::write(&p, b"source").unwrap();
        let side = name(&p, ".probraw.json");
        let legacy = name(&p, ".nexoraw.json");
        fs::write(&legacy, br#"{"source":{"sha256":null}}"#).unwrap();
        let (mut photo, _) = read_image(&p).unwrap();
        for hash in [json!("other"), json!(55), json!(["foreign"])] {
            let bytes = serde_json::to_vec(&json!({"source":{"sha256":hash}})).unwrap();
            fs::write(&legacy, &bytes).unwrap();
            assert!(read_image(&p).is_err());
            assert!(photo.save_samples(&p, json!({"samples":[]})).is_err());
            assert_eq!(fs::read(&legacy).unwrap(), bytes);
            assert!(!side.exists());
        }
    }

    #[test]
    fn sample_profiles_are_portable_and_protect_local_changes() {
        let dir = tempfile::tempdir().unwrap();
        let root = dir.path().join("Sesión 1");
        let source = dir.path().join("ProPhoto.icm");
        fs::write(&source, b"profile 1").unwrap();
        let target = root
            .join("00_configuraciones")
            .join("profiles")
            .join("standard")
            .join("ProPhoto.icm");
        assert_eq!(Photo::stage_profile(&source, &root).unwrap(), target);
        assert_eq!(fs::read(&target).unwrap(), b"profile 1");
        assert_eq!(Photo::stage_profile(&source, &root).unwrap(), target);
        fs::write(&target, b"profile 2").unwrap();
        assert!(Photo::stage_profile(&source, &root).is_err());
        assert_eq!(fs::read(&target).unwrap(), b"profile 2");
        assert_eq!(fs::read(&source).unwrap(), b"profile 1");
        let photo = Photo {
            space: source.to_string_lossy().to_string(),
            ..Photo::default()
        };
        assert_eq!(
            photo.sample_profile(root.to_str().unwrap()).unwrap(),
            source
        );
    }
    #[cfg(unix)]
    #[test]
    fn sample_profiles_do_not_follow_links_outside_the_session() {
        let dir = tempfile::tempdir().unwrap();
        let root = dir.path().join("session");
        let source = dir.path().join("ProPhoto.icm");
        fs::write(&source, b"profile").unwrap();
        fs::create_dir(&root).unwrap();
        std::os::unix::fs::symlink(dir.path(), root.join("00_configuraciones")).unwrap();
        assert!(Photo::stage_profile(&source, &root).is_err());
        assert!(!dir.path().join("profiles").exists());
    }
    #[test]
    fn export_preserves_optional_processing_and_per_output_history() {
        let temp = tempfile::tempdir().unwrap();
        let root = temp.path();
        let source = root.join("foto.dng");
        let tiff = root.join("foto.tiff");
        let proof = root.join("foto.proof.json");
        let profile = root.join("perfil.icc");
        fs::write(&source, b"original").unwrap();
        fs::write(&profile, b"profile").unwrap();
        let (mut photo, recipe) = read_image(&source).unwrap();
        let side = name(&source, ".probraw.json");
        let record = json!({"camera_coefficients":"test"});
        let save = |photo: &mut Photo, batch, execution| {
            photo
                .save_export(
                    &source,
                    &recipe,
                    (&tiff, &proof),
                    (&profile, "standard_srgb"),
                    batch,
                    execution,
                )
                .unwrap();
            let data: Value = serde_json::from_slice(&fs::read(&side).unwrap()).unwrap();
            assert_eq!(data, photo.data);
            data
        };
        // Saving a queue result must not create an absent optional key.
        let first = save(&mut photo, Some(true), None);
        assert!(first.get("raw_processing").is_none());
        // Migrate the null left by older exports, preserving per-output data.
        photo.data["raw_processing"] = Value::Null;
        let second = save(&mut photo, Some(false), Some(&record));
        assert!(second.get("raw_processing").is_none());
        assert_eq!(second["outputs"][1]["libraw_execution"], record);
        photo.data["raw_processing"] = json!({"algorithm":"dcb","extra":[1,2]});
        let third = save(&mut photo, None, Some(&record));
        assert_eq!(third["raw_processing"]["libraw_execution"], record);
        let last = save(&mut photo, None, None);
        assert_eq!(
            last["raw_processing"],
            json!({"algorithm":"dcb","extra":[1,2]})
        );
        assert_eq!(last["outputs"][2]["libraw_execution"], record);
        assert!(last["outputs"][3].get("libraw_execution").is_none());
        assert_eq!(fs::read(source).unwrap(), b"original");
    }

    #[test]
    fn partial_sidecar_does_not_inherit_another_recipe() {
        let temp = tempfile::tempdir().unwrap();
        let p = temp.path().join("ejemplo.dng");
        fs::write(&p, b"original").unwrap();
        let side = name(&p, ".probraw.json");
        fs::write(
            &side,
            br#"{"recipe":{"exposure_compensation":0.6},"color_samples":{"items":[]}}"#,
        )
        .unwrap();
        let (photo, r) = read_image(&p).unwrap();
        assert_eq!(r["exposure_compensation"], 0.6);
        assert_eq!(r["white_balance_mode"], "camera_metadata");
        assert_eq!(photo.space, "ProPhoto RGB");
        assert!(photo.data["color_samples"]["items"].is_array());
        fs::write(&side, br#"{"source":{"sha256":"wrong"}}"#).unwrap();
        assert!(read_image(&p).is_err());
        fs::write(&side, b"{").unwrap();
        assert!(read_image(&p).is_err());
        assert_eq!(fs::read(p).unwrap(), b"original");
    }
}
