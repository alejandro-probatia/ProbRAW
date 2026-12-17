//! ProbRAW v1 sessions. No write to session.json until an explicit create,
//! queue edit or save. Preserve the raw state object, including other profiles.
mod cameras;
pub(crate) mod checkpoint;
pub(crate) mod development;
pub(crate) mod profiles;
mod project;
mod queue;
use chrono::{SecondsFormat, Utc};
use qa_rs::port::{dump_unicode, read_json};
use serde_json::{Value, json};
use session_rs::port::{metadata, queue_entry};
use std::{
    fs,
    io::Write,
    path::{Component, Path, PathBuf},
};

type Result<T> = std::result::Result<T, String>;
const DIRS: [(&str, &str); 8] = [
    ("config", "00_configuraciones"),
    ("raw", "01_ORG"),
    ("exports", "02_DRV"),
    ("charts", "01_ORG"),
    ("profiles", "00_configuraciones/profiles"),
    ("references", "00_configuraciones/references"),
    ("work", "00_configuraciones/work"),
    ("cache", "00_configuraciones/cache"),
];

/// Windows readers can briefly deny FILE_SHARE_DELETE. A retry must check
/// the snapshot again: an external edit while waiting always wins.
pub(crate) fn replace_snapshot(
    mut pending: tempfile::NamedTempFile,
    path: &Path,
    previous: &[u8],
    conflict: &str,
) -> Result<()> {
    let mut delays = [7, 13, 23, 37, 53, 79, 107].into_iter();
    loop {
        if path.is_symlink() || fs::read(path).map_err(|e| e.to_string())? != previous {
            return Err(conflict.to_owned());
        }
        match pending.persist(path) {
            Ok(_) => return Ok(()),
            Err(err) => {
                let temporary =
                    cfg!(windows) && matches!(err.error.raw_os_error(), Some(5 | 32 | 33));
                let Some(delay) = delays.next().filter(|_| temporary) else {
                    return Err(format!(
                        "No se pudo guardar {} · {}",
                        path.display(),
                        err.error
                    ));
                };
                pending = err.file;
                std::thread::sleep(std::time::Duration::from_millis(delay));
            }
        }
    }
}

fn now() -> String {
    Utc::now().to_rfc3339_opts(SecondsFormat::Secs, false)
}
fn path_string(path: &Path) -> Result<String> {
    path.to_str()
        .map(str::to_owned)
        .ok_or_else(|| "Ruta de sesión sin representación UTF-8".into())
}
pub(crate) fn root_path(path: &Path) -> Result<PathBuf> {
    let canonical = path.canonicalize().map_err(|e| e.to_string())?;
    #[cfg(windows)]
    {
        // Convert canonicalized paths to the form written by pathlib.Path.
        let s = path_string(&canonical)?;
        if let Some(unc) = s.strip_prefix(r"\\?\UNC\") {
            return Ok(PathBuf::from(format!(r"\\{unc}")));
        }
        if let Some(local) = s.strip_prefix(r"\\?\") {
            return Ok(PathBuf::from(local));
        }
    }
    Ok(canonical)
}

fn relative_folder(root: &Path, value: &str) -> Option<PathBuf> {
    let p = Path::new(value);
    if value.trim().is_empty()
        || value.starts_with('~')
        || (!cfg!(windows) && (value.as_bytes().get(1) == Some(&b':') || value.starts_with(r"\\")))
    {
        return None;
    }
    let suffix = if p.is_absolute() {
        p.strip_prefix(root).ok()?
    } else {
        p
    };
    let mut rel = PathBuf::new();
    for item in suffix.components() {
        match item {
            Component::Normal(s) => rel.push(s),
            Component::CurDir => {}
            Component::ParentDir if rel.pop() => {}
            _ => return None,
        }
    }
    Some(rel)
}

// Never follow a link supplied by session.json for a directory or a save.
fn inside(root: &Path, path: &Path) -> Result<()> {
    let mut current = root.to_path_buf();
    for c in path
        .strip_prefix(root)
        .map_err(|_| "Ruta fuera de la sesión")?
        .components()
    {
        if !matches!(c, Component::Normal(_)) {
            return Err("Ruta de sesión no válida".into());
        }
        current.push(c);
        if current.is_symlink() || (current.exists() && !root_path(&current)?.starts_with(root)) {
            return Err(format!(
                "Enlace fuera de la estructura de sesión: {}",
                current.display()
            ));
        }
    }
    Ok(())
}
/// Recover a missing browser entry only at the six former project directory
/// names. Folder names inside an unrelated project and existing files win.
/// No recursive filename searches, directory creation or sidecar migration.
pub(crate) fn relocated_entry(path: &Path, directory: bool) -> Option<PathBuf> {
    if !path.is_absolute()
        || path
            .components()
            .any(|part| matches!(part, Component::ParentDir))
        || !matches!(fs::symlink_metadata(path), Err(e) if e.kind()==std::io::ErrorKind::NotFound)
    {
        return None;
    }
    let root = path.ancestors().skip(1).find(|parent| {
        ["00_configuraciones", "01_ORG", "02_DRV"]
            .iter()
            .any(|x| parent.join(x).is_dir())
    })?;
    let mut suffix = path.strip_prefix(root).ok()?.components();
    let Component::Normal(key) = suffix.next()? else {
        return None;
    };
    let key = key.to_str()?;
    if !matches!(
        key,
        "config" | "raw" | "charts" | "exports" | "profiles" | "work"
    ) {
        return None;
    }
    let (_, folder) = DIRS.iter().find(|(name, _)| *name == key)?;
    let root = root_path(root).ok()?;
    inside(&root, &root.join(key).join(suffix.as_path())).ok()?;
    let mapped = root.join(folder).join(suffix.as_path());
    inside(&root, &mapped).ok()?;
    if directory {
        mapped.is_dir()
    } else {
        mapped.is_file()
            && (crate::photo::is_raw(&mapped) || chart_rs::raster::format(&mapped).is_some())
    }
    .then_some(mapped)
}

fn text(v: &Value) -> Result<String> {
    match v {
        Value::Null | Value::Bool(false) => Ok(String::new()),
        Value::String(s) => Ok(s.clone()),
        Value::Number(n) if n.as_f64() == Some(0.) => Ok(String::new()),
        Value::Number(n) => Ok(qa_rs::port::python_number(n)),
        Value::Bool(true) => Ok("True".into()),
        _ => Err("La sesión usa un valor estructurado en un campo de texto".into()),
    }
}

pub struct Session {
    root: PathBuf,
    path: PathBuf,
    previous: Option<Vec<u8>>,
    data: Value,
    cleanup: Option<(PathBuf, usize)>,
    recovery: String,
}

impl Session {
    pub fn open(folder: &Path, create: bool) -> Result<Self> {
        if create && !folder.exists() && folder.is_absolute() {
            fs::create_dir_all(folder).map_err(|e| e.to_string())?;
        }
        let root = root_path(folder)?;
        if !root.is_dir() {
            return Err("Seleccione la carpeta de la sesión".into());
        }
        let current = root.join("00_configuraciones").join("session.json");
        let legacy = root.join("config").join("session.json");
        let path = if !current.exists() && legacy.exists() {
            legacy
        } else {
            current
        };
        inside(&root, &path)?;
        if create && path.exists() {
            return Err("La sesión ya existe. Utilice Abrir sesión.".into());
        }
        if !create && !path.exists() {
            return Err(format!("No existe sesión en: {}", path.display()));
        }
        let (previous, raw) = if create {
            (None, json!({}))
        } else {
            let bytes = fs::read(&path).map_err(|e| e.to_string())?;
            let loaded = read_json(&path)?;
            if fs::read(&path).map_err(|e| e.to_string())? != bytes {
                return Err("La sesión cambió durante la lectura".into());
            }
            (Some(bytes), loaded)
        };
        if !raw.is_object()
            || !matches!(raw["version"].as_i64(), None | Some(0 | 1))
            || !(raw["version"].is_null() || raw["version"].is_i64())
        {
            return Err("La versión de la sesión no es compatible".into());
        }
        let m = &raw["metadata"];
        let meta = metadata(
            text(&m["name"])?,
            text(&m["illumination_notes"])?,
            text(&m["capture_notes"])?,
            text(&m["created_at"])?,
            text(&m["updated_at"])?,
            root.file_name()
                .and_then(|s| s.to_str())
                .unwrap_or_default()
                .to_owned(),
            now(),
        )?;
        let mut queue = vec![];
        if let Some(list) = raw["queue"].as_array() {
            for item in list.iter().filter(|v| v.is_object()) {
                let entry = queue_entry(
                    text(&item["source"])?,
                    text(&item["development_profile_id"])?,
                    text(&item["status"])?,
                    text(&item["output_tiff"])?,
                    text(&item["message"])?,
                )?;
                if entry.get("source").is_some() {
                    queue.push(entry)
                }
            }
        }
        let mut dirs = json!({"root":path_string(&root)?});
        let mut needed = vec![];
        for (key, default) in DIRS {
            let original: PathBuf = Path::new(default).components().collect();
            let rel = raw["directories"][key]
                .as_str()
                .and_then(|s| relative_folder(&root, s))
                .unwrap_or_else(|| original.clone());
            let actual = root.join(rel);
            for dir in [root.join(original), actual.clone()] {
                inside(&root, &dir)?;
                needed.push(dir);
            }
            dirs[key] = json!(path_string(&actual)?);
        }
        for dir in needed {
            fs::create_dir_all(dir).map_err(|e| e.to_string())?;
        }
        let state = match raw.get("state") {
            Some(v) if v.is_object() => v.clone(),
            _ => json!({}),
        };
        let data =
            json!({"version":1,"metadata":meta,"directories":dirs,"state":state,"queue":queue});
        let mut session = Self {
            root,
            path,
            previous,
            data,
            cleanup: None,
            recovery: String::new(),
        };
        if !create {
            session.load_run(&raw);
        }
        if create {
            session.persist(session.data.clone())?;
        }
        Ok(session)
    }

    pub(crate) fn image_folder(&self, key: &str) -> Option<PathBuf> {
        self.data["directories"][key].as_str().map(PathBuf::from)
    }
    pub(crate) fn work_cache(&self) -> Result<PathBuf> {
        let dir = PathBuf::from(text(&self.data["directories"]["work"])?).join("cache");
        inside(&self.root, &dir)?;
        Ok(dir)
    }
    pub(crate) fn references(&self) -> Result<PathBuf> {
        let dir = PathBuf::from(text(&self.data["directories"]["references"])?);
        inside(&self.root, &dir)?;
        Ok(dir)
    }
    pub(crate) fn chart_controls(
        &mut self,
        options: &crate::ffi::ProfileSetup,
        args: &Value,
    ) -> Result<()> {
        let mut data = self.data.clone();
        let state = &mut data["state"];
        state["profile_min_confidence"] = json!(options.minimum);
        state["profile_allow_fallback_detection"] = json!(options.fallback);
        state["profile_chart_type"] = json!(if options.it8 { "it8" } else { "colorchecker24" });
        if !state["recipe"].is_object() {
            state["recipe"] = json!({});
        }
        state["recipe"]["argyll_colprof_args"] = args.clone();
        if self.data != data {
            self.persist(data)?;
        }
        Ok(())
    }
    pub(crate) fn reference_path(&mut self, path: &str) -> Result<()> {
        let mut data = self.data.clone();
        data["state"]["reference_path"] = json!(path);
        self.persist(data)
    }
    pub fn registered_icc(&self, path: &Path) -> Option<(Option<PathBuf>, String)> {
        let target = path.canonicalize().ok()?;
        let entry = self.data["state"]["icc_profiles"]
            .as_array()?
            .iter()
            .find(|row| {
                row["path"]
                    .as_str()
                    .and_then(|p| self.root.join(p).canonicalize().ok())
                    .as_ref()
                    == Some(&target)
            })?;
        let report = entry["profile_report_path"]
            .as_str()
            .filter(|s| !s.is_empty())
            .map(|p| self.root.join(p));
        Some((
            report,
            entry["status"]
                .as_str()
                .unwrap_or_default()
                .trim()
                .to_lowercase(),
        ))
    }

    pub fn location(&self) -> (PathBuf, String) {
        (
            self.root.clone(),
            self.data["metadata"]["name"]
                .as_str()
                .unwrap_or_default()
                .to_owned(),
        )
    }
    pub fn recipe(&self) -> Value {
        let mut result = recipe_rs::port::native::defaults();
        if let Some(saved) = self.data["state"]["recipe"].as_object() {
            for (k, value) in saved {
                if result.get(k).is_some() {
                    result[k] = value.clone();
                }
            }
        }
        result
    }
    pub fn summary(&self) -> String {
        dump_unicode(&self.describe())
    }
    pub fn opened(&self) -> String {
        let mut data = self.describe();
        if !self.recovery.is_empty() {
            data["recovery"] = json!(self.recovery);
        }
        data["project"] = self.project_controls();
        dump_unicode(&data)
    }
    fn describe(&self) -> Value {
        let state = &self.data["state"];
        json!({
            "file":self.path,"name":self.data["metadata"]["name"],"raw":self.data["directories"]["raw"],
            "directories":self.data["directories"], "metadata":self.data["metadata"],
            "profiles":self.data["state"]["development_profiles"],
            "reference_path":state["reference_path"],
            "profile_min_confidence":state["profile_min_confidence"],
            "profile_chart_type":state["profile_chart_type"],
            "profile_allow_fallback_detection":state["profile_allow_fallback_detection"],
            "active":self.data["state"]["active_development_profile_id"],
            "controls":{
                "render":state["render_adjustments"], "detail":state["adjustments"],
                "active_color_contrast_profile_id":state["active_color_contrast_profile_id"],
                "active_detail_profile_id":state["active_detail_profile_id"],
                "active_raw_export_profile_id":state["active_raw_export_profile_id"],
                "color_contrast_profiles":state["color_contrast_profiles"],
                "detail_profiles":state["detail_profiles"], "raw_export_profiles":state["raw_export_profiles"],
                "tiff_compression":state["tiff_compression"], "tiff_maxworkers":state["tiff_maxworkers"]
            },
            "queue":self.data["queue"],"root":self.data["directories"]["root"]
        })
    }
    pub fn save(
        &mut self,
        recipe: &Value,
        panel: Option<&Value>,
        name: &str,
        illumination: &str,
        capture: &str,
        changes: &str,
    ) -> Result<String> {
        let mut data = self.merge_controls(changes)?;
        let m = &mut data["metadata"];
        m["name"] = json!(if name.trim().is_empty() {
            self.root
                .file_name()
                .and_then(|s| s.to_str())
                .unwrap_or("session")
        } else {
            name.trim()
        });
        m["illumination_notes"] = json!(illumination.trim());
        m["capture_notes"] = json!(capture.trim());
        self.persist_panels(data, panel, recipe)?;
        Ok(self.summary())
    }

    pub(crate) fn autosave_panels(&mut self, photo: &Value, recipe: &Value) -> Result<()> {
        self.persist_panels(self.data.clone(), Some(photo), recipe)
    }

    fn persist_panels(
        &mut self,
        mut data: Value,
        panel: Option<&Value>,
        recipe: &Value,
    ) -> Result<()> {
        if let Some(photo) = panel {
            Self::reflect_rendered_adjustments(&mut data["state"], photo, recipe);
        }
        let target = &mut data["state"]["recipe"];
        if !target.is_object() {
            *target = json!({});
        }
        for (k, value) in recipe.as_object().ok_or("Receta no válida")? {
            if matches!(k.as_str(), "chart_reference" | "argyll_colprof_args")
                && value.is_null()
                && !target[k].is_null()
            {
                continue;
            }
            target[k] = value.clone();
        }
        self.persist(data)
    }

    fn source_profile(data: &Value, source: &Path) -> Result<String> {
        let mut active = text(&data["state"]["active_development_profile_id"])?;
        if source.is_file() {
            for ext in [".probraw.json", ".nexoraw.json", ".iccraw.json"] {
                let sidecar = PathBuf::from(format!("{}{ext}", path_string(source)?));
                if !sidecar.is_file() {
                    continue;
                }
                if let Ok(payload) = read_json(&sidecar)
                    && let Some(id) = payload["development_profile"]["id"].as_str()
                    && !id.is_empty()
                    && data["state"]["development_profiles"]
                        .as_array()
                        .is_some_and(|profiles| profiles.iter().any(|p| p["id"] == id))
                {
                    active = id.to_owned();
                }
                break;
            }
        }
        Ok(active)
    }
    pub fn edit_queue(
        &mut self,
        action: &str,
        sources: Vec<String>,
        mut rows: Vec<i32>,
        changes: &str,
    ) -> Result<String> {
        // Validate the whole selection before publishing one replacement.
        let mut data = self.merge_controls(changes)?;
        let queue = data["queue"]
            .as_array_mut()
            .ok_or("Cola de sesión no válida")?;
        match action {
            "add" if !sources.is_empty() => {
                for file in sources {
                    let source = Path::new(&file);
                    if !source.is_file() {
                        return Err("Abra una imagen para añadirla a la cola".into());
                    }
                    // QDir emits '/' on all platforms. pathlib stores the host
                    // separators in queue entries, including on Windows.
                    let name = path_string(&source.components().collect::<PathBuf>())?;
                    if !queue.iter().any(|e| e["source"] == name) {
                        queue.push(queue_entry(
                            name,
                            Self::source_profile(&self.data, source)?,
                            String::new(),
                            String::new(),
                            String::new(),
                        )?);
                    }
                }
            }
            "clear" => queue.clear(),
            "remove" | "assign" if !rows.is_empty() => {
                rows.sort_unstable();
                rows.dedup();
                let active = text(&self.data["state"]["active_development_profile_id"])?;
                for row in rows.into_iter().rev() {
                    if row < 0 || row as usize >= queue.len() {
                        return Err("Fila fuera de la cola".into());
                    }
                    if action == "remove" {
                        queue.remove(row as usize);
                    } else if active.is_empty() {
                        return Err("No hay un perfil de ajuste activo".into());
                    } else {
                        queue[row as usize]["development_profile_id"] = json!(active);
                    }
                }
            }
            _ => return Err("Seleccione una entrada de la cola".into()),
        }
        self.persist(data)?;
        Ok(self.summary())
    }
    fn row(&self, data: &Value, index: usize) -> Result<(PathBuf, Option<Value>)> {
        let item = data["queue"].get(index).ok_or("Fila no encontrada")?;
        let file = self
            .root
            .join(item["source"].as_str().ok_or("Falta archivo de origen")?);
        let profile = item["development_profile_id"]
            .as_str()
            .filter(|s| !s.is_empty())
            .and_then(|id| {
                data["state"]["development_profiles"]
                    .as_array()?
                    .iter()
                    .find(|v| v["id"] == id)
            })
            .cloned();
        Ok((file, profile))
    }
    pub fn finish_row(&mut self, index: usize, output: &str, error: &str) -> Result<String> {
        let mut data = self.data.clone();
        let item = data["queue"].get_mut(index).ok_or("Fila no encontrada")?;
        item["status"] = json!(if error.is_empty() { "done" } else { "error" });
        item["message"] = json!(if error.is_empty() {
            "Completado"
        } else {
            error
        });
        item["output_tiff"] = json!(output);
        self.persist(data)?;
        Ok(self.summary())
    }
    fn persist(&mut self, mut data: Value) -> Result<()> {
        inside(&self.root, &self.path)?;
        data["metadata"]["updated_at"] = json!(now());
        let bytes = dump_unicode(&data).into_bytes();
        let mut output = tempfile::NamedTempFile::new_in(
            self.path
                .parent()
                .ok_or("Sin directorio de configuración")?,
        )
        .map_err(|e| e.to_string())?;
        output
            .write_all(&bytes)
            .and_then(|_| output.as_file().sync_all())
            .map_err(|e| e.to_string())?;
        if let Some(prev) = &self.previous {
            replace_snapshot(
                output,
                &self.path,
                prev,
                "La sesión se modificó en otro proceso. Vuelva a abrirla.",
            )?;
        } else {
            output
                .persist_noclobber(&self.path)
                .map_err(|e| e.to_string())?;
        }
        self.previous = Some(bytes);
        self.data = data;
        if let Some((dir, count)) = self.cleanup.take() {
            checkpoint::clean(&dir, count);
        }
        self.recovery.clear();
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn session_changes_are_not_overwritten() {
        let root = tempfile::tempdir().unwrap();
        let mut s = Session::open(root.path(), true).unwrap();
        assert!(Session::open(root.path(), true).is_err());
        fs::write(&s.path, b"other").unwrap();
        assert!(s.save(&json!({}), None, "test", "", "", "{}").is_err());
        assert_eq!(fs::read(&s.path).unwrap(), b"other");
    }

    #[test]
    fn form_and_multiselection_roundtrip() {
        let parent = tempfile::tempdir().unwrap();
        let root = parent.path().join("óptica");
        let mut s = Session::open(&root, true).unwrap();
        s.save(
            &json!({"exposure_compensation":0.25}),
            None,
            "Luz de tarde",
            "D50",
            "Óptica · 50 mm",
            "{}",
        )
        .unwrap();
        let sources: Vec<_> = ["uno.tiff", "dos.tiff", "tres.tiff"]
            .into_iter()
            .map(|name| {
                let file = root.join("01_ORG").join(name);
                fs::write(&file, b"fixture").unwrap();
                path_string(&file).unwrap()
            })
            .collect();
        let mut mixed = sources.clone();
        mixed.push("missing.png".into());
        assert!(s.edit_queue("add", mixed, vec![], "{}").is_err());
        assert_eq!(s.data["queue"], json!([]));
        s.edit_queue("add", sources.clone(), vec![], "{}").unwrap();
        s.edit_queue("remove", vec![], vec![0, 2, 0], "{}").unwrap();
        let mut restored = Session::open(&root, false).unwrap();
        assert_eq!(restored.data["metadata"]["name"], "Luz de tarde");
        assert_eq!(restored.data["metadata"]["illumination_notes"], "D50");
        assert_eq!(restored.data["metadata"]["capture_notes"], "Óptica · 50 mm");
        assert_eq!(restored.recipe()["exposure_compensation"], 0.25);
        let queue = restored.data["queue"].as_array().unwrap();
        assert_eq!(queue.len(), 1);
        assert_eq!(queue[0]["source"], sources[1]);
        restored.edit_queue("clear", vec![], vec![], "{}").unwrap();
        assert_eq!(
            Session::open(&root, false).unwrap().data["queue"],
            json!([])
        );
    }

    #[test]
    fn paths_stay_in_root() {
        let root = tempfile::tempdir().unwrap();
        for s in [
            "../outside",
            "C:\\external",
            "/outside",
            "custom/../../another",
        ] {
            assert!(relative_folder(root.path(), s).is_none());
        }
        assert_eq!(
            relative_folder(root.path(), "in/../lib"),
            Some(PathBuf::from("lib"))
        );
    }
}

#[test]
#[cfg(windows)]
fn windows_short_reader_does_not_lose_a_save() {
    use std::os::windows::fs::OpenOptionsExt;
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("session.json");
    fs::write(&path, b"original").unwrap();
    let reader = fs::OpenOptions::new()
        .read(true)
        .share_mode(3)
        .open(&path)
        .unwrap();
    let thread = std::thread::spawn(move || {
        std::thread::sleep(std::time::Duration::from_millis(35));
        drop(reader);
    });
    let mut pending = tempfile::NamedTempFile::new_in(root.path()).unwrap();
    pending.write_all(b"updated").unwrap();
    replace_snapshot(pending, &path, b"original", "external edit").unwrap();
    thread.join().unwrap();
    assert_eq!(fs::read(&path).unwrap(), b"updated");
    let stale = tempfile::NamedTempFile::new_in(root.path()).unwrap();
    assert_eq!(
        replace_snapshot(stale, &path, b"original", "external edit").unwrap_err(),
        "external edit"
    );
    assert_eq!(fs::read(&path).unwrap(), b"updated");
}
