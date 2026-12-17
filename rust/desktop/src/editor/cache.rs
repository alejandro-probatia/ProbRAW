//! Optional 1:1 cache of the native linear RAW preview, never the export.
//! Keys cover the input content, decoding recipe, executable and format version.
use super::*;
use sha2::{Digest, Sha256};

pub(super) fn directory() -> Option<PathBuf> {
    let root = env::var_os("PROBRAW_HOME")
        .or_else(|| env::var_os("LOCALAPPDATA"))
        .or_else(|| env::var_os("XDG_CACHE_HOME"))
        .map(PathBuf::from)
        .or_else(|| {
            Some(
                PathBuf::from(env::var_os("HOME")?).join(if cfg!(target_os = "macos") {
                    "Library/Caches"
                } else {
                    ".cache"
                }),
            )
        })?;
    root.is_absolute().then(|| root.join("ProbRAW/preview-v1"))
}

fn key(path: &Path, recipe: &Value, digest: &str) -> Result<PathBuf> {
    let command = native_cli()?;
    let exe = port::sha256_file(Path::new(command.get_program())).map_err(|e| e.to_string())?;
    Ok(directory()
        .ok_or("Directorio de caché no disponible")?
        .join(raw_id(path, recipe, digest, &exe)?))
}

fn raw_id(path: &Path, recipe: &Value, digest: &str, exe: &str) -> Result<String> {
    let mut hash = Sha256::new();
    hash.update(digest.as_bytes());
    hash.update(exe);
    hash.update(serde_json::to_vec(recipe).map_err(|e| e.to_string())?);
    hash.update(path.extension().unwrap_or_default().as_encoded_bytes());
    Ok(format!("{:x}", hash.finalize()))
}

pub(super) fn scene(recipe: &Value) -> Value {
    let mut value = recipe.clone();
    value["exposure_compensation"] = json!(0.);
    value["tone_curve"] = json!("linear");
    value
}
fn verified(folder: &Path) -> Option<PathBuf> {
    let image = folder.join("image.tiff");
    let seal = folder.join("sha256");
    if folder.is_symlink() || image.is_symlink() || seal.is_symlink() || !image.is_file() {
        return None;
    }
    let hash = fs::read_to_string(seal).ok()?;
    (hash.len() == 64 && port::sha256_file(&image).ok()? == hash).then_some(image)
}

// Remember which raster thumbnails were announced to the user. This
// index is never a source of decoded RAW pixels.
static WARMED: std::sync::Mutex<std::collections::VecDeque<[u8; 32]>> =
    std::sync::Mutex::new(std::collections::VecDeque::new());

fn warmed(file: &Path, digest: &str, recipe: &str, input: &str) -> bool {
    let mut hash = Sha256::new();
    hash.update(file.as_os_str().as_encoded_bytes());
    hash.update(digest);
    hash.update(recipe);
    hash.update(input);
    let key = hash.finalize().into();
    let mut recent = WARMED.lock().unwrap_or_else(|e| e.into_inner());
    if recent.contains(&key) {
        return true;
    }
    if recent.len() >= 48 {
        recent.pop_front();
    }
    recent.push_back(key);
    false
}

// A neighbour may have been prefetched with the previous photo's recipe.
// Only reuse the verified TIFF for this exact linear decoding request.
pub(super) fn get(path: &Path, scene: &Value, photo: &Photo) -> Option<Raster> {
    if !directory()?.is_dir() {
        return None;
    }
    let folder = key(path, scene, &photo.original_hash).ok()?;
    port::read_tiff(&verified(&folder)?).ok()
}

// This worker has no access to the editor or its live widgets. Opening
// an adjacent preview must not switch the active profile or save edits.
pub fn prefetch_preview(path: &str, recipe: &str, input: &str) -> Result<bool> {
    let file = Path::new(path);
    if !file.is_file() || file.is_symlink() {
        return Ok(false);
    }
    let hash = port::sha256_file(file).map_err(|e| e.to_string())?;
    if is_raw(file) {
        let recipe: Value = serde_json::from_str(recipe).map_err(|e| e.to_string())?;
        generate(file, &recipe, &hash)
    } else if raster::format(file).is_some() {
        let photo = Photo {
            original_hash: hash.clone(),
            ..Photo::default()
        };
        let (_, cached) = raster_cache::open(file, &photo)?;
        let warmed = warmed(file, &hash, recipe, input);
        Ok(!cached || !warmed)
    } else {
        Ok(false)
    }
}

fn generate(path: &Path, recipe: &Value, hash: &str) -> Result<bool> {
    let base = directory().ok_or("Defina la carpeta privada de caché")?;
    fs::create_dir_all(&base).map_err(|e| e.to_string())?;
    if base.is_symlink() {
        return Err("No se permite una caché enlazada".into());
    }
    let scene = scene(recipe);
    let dest = key(path, &scene, hash)?;
    if verified(&dest).is_some() {
        return Ok(false);
    }
    if dest.exists() {
        return Err("Entrada de caché dañada. Se conservará sin utilizar.".into());
    }
    let tmp = tempfile::tempdir_in(&base).map_err(|e| e.to_string())?;
    let p = tmp.path().join("image.tiff");
    export(path, &scene, &p, true)?;
    if port::sha256_file(path).map_err(|e| e.to_string())? != hash {
        return Err("El original ha cambiado".into());
    }
    let seal = port::sha256_file(&p).map_err(|e| e.to_string())?;
    fs::write(tmp.path().join("sha256"), seal).map_err(|e| e.to_string())?;
    match fs::rename(tmp.path(), &dest) {
        Ok(()) => Ok(true),
        // The adjacent-image prefetch and a manual request may finish
        // together. Only count a competing entry after verifying its seal.
        Err(_) if verified(&dest).is_some() => Ok(false),
        Err(e) => Err(e.to_string()),
    }
}
impl Editor {
    pub fn clear_view_caches(&mut self) -> Result<crate::ffi::CacheStats> {
        let session = self.session.as_ref().map(|s| s.work_cache()).transpose()?;
        let native = self.clear_cache()?;
        self.released_raw = None;
        crate::thumbnail::clear_memory();
        WARMED.lock().unwrap_or_else(|e| e.into_inner()).clear();
        let mut stats = crate::ffi::CacheStats {
            files: native * 2,
            directories: 0,
            errors: vec![],
        };
        let native_dir = directory().ok_or("No hay directorio privado de caché")?;
        if let Err(e) = raster_cache::clear(&native_dir, &mut stats) {
            stats
                .errors
                .push(format!("{}: {e}", native_dir.join("raster-v1").display()));
        }
        if stats.files > 0 && fs::remove_dir(&native_dir).is_ok() {
            stats.directories += 1;
        }
        if let Some(base) = native_dir.parent() {
            cache_cleanup::clean(base, &mut stats);
        }
        if let Some(base) = session {
            cache_cleanup::clean(&base, &mut stats);
        }
        Ok(stats)
    }
    pub fn clear_cache(&self) -> Result<u64> {
        if self.job.is_some() || self.decoding() || self.export.is_some() {
            return Err("Hay otra tarea en curso".into());
        }
        let base = directory().ok_or("No hay directorio privado de caché")?;
        if !base.exists() {
            return Ok(0);
        }
        let safe = |path: &Path| cache_cleanup::directory(path).map_err(|e| e.to_string());
        if !safe(&base)? || !safe(base.parent().ok_or("Caché sin directorio padre")?)? {
            return Err("Carpeta enlazada".into());
        }
        let mut count = 0;
        for entry in fs::read_dir(&base).map_err(|e| e.to_string())? {
            let folder = entry.map_err(|e| e.to_string())?.path();
            let Some(name) = folder.file_name().and_then(|s| s.to_str()) else {
                continue;
            };
            if name.len() != 64 || !name.bytes().all(|b| b.is_ascii_hexdigit()) || !safe(&folder)? {
                continue;
            }
            let seal = folder.join("sha256");
            let image = folder.join("image.tiff");
            if [seal.clone(), image.clone()]
                .iter()
                .any(|p| !p.is_file() || p.is_symlink())
                || fs::read_dir(&folder).map_err(|e| e.to_string())?.count() != 2
            {
                continue;
            }
            fs::remove_file(image)
                .and_then(|_| fs::remove_file(seal))
                .and_then(|_| fs::remove_dir(folder))
                .map_err(|e| e.to_string())?;
            count += 1;
        }
        Ok(count)
    }
}

// A snapshot is published before each decode and after its result. Stopping
// never aborts a write in progress or affects the next, independent task.
#[derive(Clone, Default)]
pub(super) struct CacheTask(Arc<std::sync::Mutex<crate::ffi::CacheActivity>>);

impl CacheTask {
    fn new(total: usize) -> Self {
        let task = Self::default();
        task.lock().total = total;
        task
    }

    fn lock(&self) -> std::sync::MutexGuard<'_, crate::ffi::CacheActivity> {
        self.0.lock().unwrap_or_else(|e| e.into_inner())
    }

    fn run(&self, paths: &[PathBuf], mut process: impl FnMut(&Path) -> Result<bool>) -> Value {
        let mut errors = Vec::new();
        for file in paths {
            {
                let mut state = self.lock();
                if state.stopping {
                    break;
                }
                state.current = file
                    .file_name()
                    .unwrap_or_default()
                    .to_string_lossy()
                    .into_owned();
            }
            let outcome = process(file);
            let mut state = self.lock();
            match outcome {
                Ok(true) => state.created += 1,
                Ok(false) => state.reused += 1,
                Err(e) => {
                    state.failed += 1;
                    errors.push(format!("{}: {e}", file.display()));
                }
            }
            state.current.clear();
        }
        let state = self.lock();
        let pending = state.total - state.created - state.reused - state.failed;
        json!({"total":state.total,"created":state.created,"reused":state.reused,
            "errors":errors,"pending":pending,"cancelled":pending>0})
    }
}

fn selected_hash(path: &Path, expected: &str) -> Result<()> {
    if port::sha256_file(path).map_err(|e| e.to_string())? != expected {
        return Err(
            "Ha cambiado el original. Vuelva a abrir la imagen para preparar la caché.".into(),
        );
    }
    Ok(())
}

impl Editor {
    pub fn cache_activity(&self) -> crate::ffi::CacheActivity {
        self.cache_task.lock().clone()
    }
    pub fn cancel_cache(&self) {
        self.cache_task.lock().stopping = true;
    }
    pub fn cache_images(&mut self, entries: Vec<String>) -> Result<()> {
        if self.job.is_some() || self.decoding() || self.export.is_some() {
            return Err("Hay otra tarea en curso".into());
        }
        let path = self.path.clone();
        let mut paths = if entries.is_empty() {
            vec![path.clone()]
        } else {
            entries.into_iter().map(PathBuf::from).collect()
        };
        paths.retain(|p| is_raw(p));
        if paths.is_empty() {
            return Err("No hay RAW visibles para precalcular.".into());
        }
        self.flush_photo()?;
        let recipe = self.recipe.clone();
        let hash = self.photo.original_hash.clone();
        let (dir, name) = self
            .session
            .as_ref()
            .map(|s| s.location())
            .unwrap_or_default();
        let task = CacheTask::new(paths.len());
        self.cache_task = task.clone();
        self.job = Some(thread::spawn(move || {
            Ok(task.run(&paths, |file| {
                if !file.is_absolute() || !file.is_file() || file.is_symlink() {
                    return Err("Archivo no válido".into());
                }
                if file == path {
                    // Verify the live file even on a hit. A different original
                    // at this path must never be reported as a reused preview.
                    selected_hash(file, &hash)?;
                    return generate(file, &recipe, &hash);
                }
                let (photo, settings) = Photo::open(file, dir.clone(), name.clone(), "", None)?;
                generate(file, &photo.visible(&settings), &photo.original_hash)
            }))
        }));
        Ok(())
    }
}

#[cfg(test)]
mod activity_tests {
    use super::*;
    fn paths() -> Vec<PathBuf> {
        ["uno.dng", "dos.dng", "dañada.nef", "última.dng"]
            .map(PathBuf::from)
            .into()
    }
    #[test]
    fn cancellation_drains_current_file_and_never_opens_the_next_one() {
        let paths = paths();
        let task = CacheTask::new(paths.len());
        let observer = task.clone();
        let report = task.run(&paths, |file| {
            assert_eq!(file, paths[0]);
            assert_eq!(observer.lock().current, "uno.dng");
            observer.lock().stopping = true;
            Ok(true)
        });
        assert_eq!(
            report,
            json!({"total":4,"created":1,"reused":0,"errors":[],"pending":3,"cancelled":true})
        );
        assert!(observer.lock().current.is_empty());
    }
    #[test]
    fn cancellation_before_first_item_leaves_all_pending_and_new_task_can_resume() {
        let paths = paths();
        let task = CacheTask::new(paths.len());
        task.lock().stopping = true;
        let result = task.run(&paths, |_| panic!("cancelled"));
        assert_eq!(result["pending"], 4);
        let fresh = CacheTask::new(paths.len());
        let result = fresh.run(&paths, |p| {
            if p == paths[2] {
                Err("Sin datos".into())
            } else {
                Ok(p == paths[0])
            }
        });
        assert_eq!(
            result,
            json!({"total":4,"created":1,"reused":2,"errors":["dañada.nef: Sin datos"],"pending":0,"cancelled":false})
        );
    }
    #[test]
    fn stopping_during_last_item_never_invents_pending_work() {
        let task = CacheTask::new(1);
        let report = task.run(&paths()[..1], |_| {
            task.lock().stopping = true;
            Err("Lectura fallida".into())
        });
        assert_eq!(report["pending"], 0);
        assert_eq!(report["cancelled"], false);
        assert_eq!(task.lock().failed, 1);
    }
    #[test]
    fn selected_file_is_checked_by_content_before_a_hit() {
        let dir = tempfile::tempdir().unwrap();
        let file = dir.path().join("control.dng");
        fs::write(&file, b"alpha").unwrap();
        let expected = port::sha256_file(&file).unwrap();
        selected_hash(&file, &expected).unwrap();
        fs::write(&file, b"bravo").unwrap();
        assert!(
            selected_hash(&file, &expected)
                .unwrap_err()
                .contains("Ha cambiado el original")
        );
        assert_eq!(fs::read(&file).unwrap(), b"bravo");
    }
}

#[cfg(test)]
mod neighbour_tests {
    use super::*;
    #[test]
    fn cached_raw_requires_the_requested_source_and_full_decode_recipe() {
        let recipe = crate::photo::default_visible();
        let path = Path::new("source.dng");
        let id = |r: &Value| raw_id(path, &scene(r), "first", "exe").unwrap();
        let original = id(&recipe);
        for (key, value) in [
            ("libraw_bright", json!(0.35)),
            ("false_color_suppression_steps", json!(1)),
            ("four_color_rgb", json!(true)),
            ("libraw_highlight_mode", json!("blend")),
            ("white_balance_mode", json!("auto")),
            ("future_decoder_parameter", json!(42)),
        ] {
            let mut modified = recipe.clone();
            modified[key] = value;
            assert_ne!(id(&modified), original, "{key}");
        }
        let linear = scene(&recipe);
        assert_ne!(raw_id(path, &linear, "second", "exe").unwrap(), original);
        assert_ne!(raw_id(path, &linear, "first", "other").unwrap(), original);
        assert_ne!(
            raw_id(Path::new("source.nef"), &linear, "first", "exe").unwrap(),
            original
        );
        let mut visible = recipe.clone();
        visible["tone_curve"] = json!("srgb");
        visible["exposure_compensation"] = json!(-0.25);
        assert_eq!(id(&visible), original);
    }
}
