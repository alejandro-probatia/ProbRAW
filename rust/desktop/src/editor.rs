//! Native state for the TIFF editor. Widgets cannot access the file while a
//! worker is rendering it, only a complete RGB snapshot from the current job.
mod batch;
mod cache;
mod camera;
pub use cache::prefetch_preview;
mod cache_cleanup;
pub(crate) mod catalogue;
mod mtf;
mod pitch;
pub use mtf::EdgeSearch;
pub(crate) use pitch::{SensorProbe, sensor_pitch};
#[cfg(test)]
mod mtf_csv;
mod output_target;
pub use output_target::ExportTarget;
mod preview_png;
mod profile_status;
mod profiles;
mod qa;
mod raster_cache;
mod samples;
mod selection;
mod tone_histogram;
mod transfer;
mod white;
use super::ffi::{Frame, Settings};
use crate::photo::{Photo, is_raw, select_space};
use chart_rs::raster::{self, Format};
use core_rs::port::{self, Curve, Raster};
use recipe_rs::port::native;
use serde_json::{Value, json};
use std::{
    env, fs,
    path::{Path, PathBuf},
    process::Command,
    sync::{
        Arc,
        atomic::{AtomicBool, AtomicU64, Ordering},
        mpsc::{self, Receiver, Sender},
    },
    thread::{self, JoinHandle},
};
pub(crate) use white::illuminants;

type Result<T> = std::result::Result<T, String>;

#[cfg(test)]
#[path = "tests.rs"]
mod tests;

impl Settings {
    pub(crate) fn from_recipe(recipe: &Value) -> Result<Self> {
        let value = recipe["tone_curve"]
            .as_str()
            .ok_or("Curva tonal inválida")?
            .to_lowercase();
        let (curve, gamma) = match value.trim() {
            "linear" => (0, 2.2),
            "srgb" => (1, 2.2),
            s if s.starts_with("gamma:") => (2, s[6..].parse().map_err(|_| "Gamma inválida")?),
            _ => return Err(format!("Curva tonal sin soporte en el visor: {value}")),
        };
        let result = Self {
            curve,
            gamma,
            exposure: recipe["exposure_compensation"]
                .as_f64()
                .ok_or("Exposición inválida")?,
            profiling: recipe["profiling_mode"]
                .as_bool()
                .ok_or("Modo perfilado inválido")?,
            linear: recipe["output_linear"]
                .as_bool()
                .ok_or("Salida lineal inválida")?,
        };
        result.validate()?;
        Ok(result)
    }
    fn validate(&self) -> Result<()> {
        if !(-8.0..=8.0).contains(&self.exposure)
            || !(0.8..=4.0).contains(&self.gamma)
            || self.curve > 2
        {
            return Err("Exposición fuera de ±8 EV o gamma fuera de 0,8 a 4,0".into());
        }
        Ok(())
    }
    fn apply(&self, recipe: &mut Value) {
        recipe["exposure_compensation"] = json!(self.exposure);
        recipe["tone_curve"] = match self.curve {
            1 => json!("srgb"),
            2 => json!(format!("gamma:{}", self.gamma)),
            _ => json!("linear"),
        };
        recipe["profiling_mode"] = json!(self.profiling);
        recipe["output_linear"] = json!(self.linear);
    }
    pub(crate) fn curve(&self) -> Curve {
        match self.curve {
            1 => Curve::Srgb,
            2 => Curve::Gamma((1. / self.gamma) as f32),
            _ => Curve::Linear,
        }
    }
}

#[derive(Clone, Copy)]
enum PreviewArea {
    Full,
    Fit(u32),
    Overview(u32),
    Region {
        x: u32,
        y: u32,
        width: u32,
        height: u32,
    },
}

struct Request {
    generation: u64,
    image: Arc<Raster>,
    settings: Settings,
    original: bool,
    adjustments: Option<crate::adjustments::Adjust>,
    preview: String,
    high_byte: bool,
    interactive: bool,
    area: PreviewArea,
}

impl Request {
    fn render(&self, current: &AtomicU64) -> Option<Frame> {
        let settings = self.settings;
        let (gain, curve) = if self.original {
            (1., Curve::Linear)
        } else {
            (2f64.powf(settings.exposure) as f32, settings.curve())
        };
        let mut processed = Vec::new();
        let image = if let Some(adjust) = &self.adjustments {
            for chunk in self.image.rgb.chunks(65536) {
                if current.load(Ordering::Relaxed) != self.generation {
                    return None;
                }
                // Pillow's 16-bit RGB preview enters adjustment as 8-bit RGB.
                // Keep the original f32 buffer for full-resolution MTF and export.
                processed.extend(chunk.iter().map(|&v| {
                    let source = if self.high_byte && !self.preview.is_empty() {
                        tone_histogram::preview(v)
                    } else {
                        v
                    };
                    port::render_sample(source, gain, curve)
                }));
            }
            adjust.apply(&mut processed, self.image.width as usize);
            processed.as_slice()
        } else {
            self.image.rgb.as_slice()
        };
        let mut histogram = vec![0u32; 3 * 256];
        // The curve editor uses linear 64-bin Y/R/G/B counts. The separate
        // clipping display uses 8-bit RGB after the display transform.
        let mut tone_histogram = vec![0u32; 4 * 64];
        let reduced = self.interactive && !self.original;
        let high_byte = self.high_byte && !self.original && self.adjustments.is_none();
        let origin = match self.area {
            PreviewArea::Region { x, y, .. } => Some((x, y)),
            _ => None,
        };
        // A viewport patch is not a representative histogram of the photograph.
        if reduced && origin.is_none() {
            tone_histogram = self.interactive_histogram(current)?;
        }
        let mut rgb = Vec::with_capacity(self.image.rgb.len());
        let mut shadows = 0usize;
        let mut highlights = 0usize;
        for row in image.chunks_exact(self.image.width as usize * 3) {
            if current.load(Ordering::Relaxed) != self.generation {
                return None;
            }
            for pixel in row.chunks_exact(3) {
                let mut black = false;
                let mut white = false;
                let mut tone = [0.; 3];
                for (c, &v) in pixel.iter().enumerate() {
                    // core.render_sample, then display_color.rgb_float_to_u8.
                    let linear = if self.adjustments.is_some() {
                        v
                    } else {
                        port::render_sample(v, gain, curve)
                    };
                    tone[c] = if high_byte && !reduced {
                        port::render_sample(tone_histogram::preview(v), gain, curve)
                    } else {
                        linear
                    };
                    let sample = (linear * 255.).round_ties_even() as u8;
                    histogram[c * 256 + sample as usize] += 1;
                    black |= sample == 0;
                    white |= sample == 255;
                    rgb.push(sample);
                }
                if !reduced {
                    tone_histogram::count(&mut tone_histogram, &tone);
                }
                shadows += usize::from(black);
                highlights += usize::from(white);
            }
        }
        let count = (rgb.len() / 3) as f64;
        let description = format!(
            "{} × {} px  ·  RGB 16 bits\nSombras al mínimo  {:.2} %\nLuces al máximo  {:.2} %",
            self.image.width,
            self.image.height,
            100. * shadows as f64 / count,
            100. * highlights as f64 / count
        );
        let (origin_x, origin_y) = origin.unwrap_or_default();
        Some(Frame {
            patch: origin.is_some(),
            origin_x,
            origin_y,
            width: self.image.width,
            height: self.image.height,
            rgb,
            histogram,
            tone_histogram,
            description,
            ..Frame::default()
        })
    }
}

// One worker cancels stale frames between rows, keeping all Qt calls on the GUI thread.
struct Renderer {
    current: Arc<AtomicU64>,
    send: Option<Sender<Request>>,
    receive: Receiver<(u64, Frame)>,
    worker: Option<JoinHandle<()>>,
}

impl Renderer {
    fn new() -> Self {
        let (send, work) = mpsc::channel::<Request>();
        let (done, receive) = mpsc::channel();
        let current = Arc::new(AtomicU64::new(0));
        let generation = Arc::clone(&current);
        let worker = thread::spawn(move || {
            let mut display = crate::screen::Display::default();
            while let Ok(mut job) = work.recv() {
                for latest in work.try_iter() {
                    job = latest;
                }
                if job.resize_preview(&generation).is_none() {
                    continue;
                }
                let Some(mut frame) = job.render(&generation) else {
                    continue;
                };
                if !job.preview.is_empty() {
                    display.convert(
                        &mut frame,
                        &job.image.rgb,
                        &job.preview,
                        job.settings,
                        job.original,
                        job.high_byte && job.adjustments.is_none(),
                    );
                }
                if generation.load(Ordering::Relaxed) == job.generation
                    && done.send((job.generation, frame)).is_err()
                {
                    break;
                }
            }
        });
        Self {
            current,
            send: Some(send),
            receive,
            worker: Some(worker),
        }
    }
    fn invalidate(&self) -> u64 {
        self.current.fetch_add(1, Ordering::Relaxed) + 1
    }
}

impl Drop for Renderer {
    fn drop(&mut self) {
        self.invalidate();
        self.send.take();
        if let Some(worker) = self.worker.take() {
            let _ = worker.join();
        }
    }
}

#[derive(Clone)]
struct Edit {
    // The same flag travels both ways with this undo/redo operation.
    // Recomputed readings alone do not constitute an annotation edit.
    edits_samples: bool,
    settings: Settings,
    recipe: Value,
    space: String,
    preview: String,
    recipe_file: String,
    autosave: bool,
    adjustments: Value,
}

#[derive(Clone, Copy)]
enum Transition {
    Refine,
    Open,
    Select,
    Balance,
    Camera(camera::Change),
    History(bool),
}

pub struct Editor {
    choice: Option<selection::Selection>,
    photo: Photo,
    reading: Option<samples::Reading>,
    save_sample_history: bool,
    initial_raster: Value,
    strip_raster: bool,
    released_raw: Option<ReleasedRaw>,
    viewed_rasters: std::collections::HashMap<PathBuf, String>,
    clipboard: std::collections::HashMap<String, Value>,
    transfer: Option<transfer::Copied>,
    raster_settings: std::collections::HashMap<PathBuf, (Photo, Value)>,
    job: Option<JoinHandle<Result<Value>>>,
    cache_task: cache::CacheTask,
    batch: batch::Batch,
    row_chart: Option<(String, Value)>,
    groups: Vec<Vec<crate::session::development::Row>>,
    preview: String,
    preview_cached: bool,
    overview: bool,
    high_byte: bool,
    session: Option<crate::session::Session>,
    path: PathBuf,
    image: Option<Arc<Raster>>,
    recipe: Value,
    settings: Settings,
    recipe_file: String,
    opened_for_editing: bool,
    history: Vec<Edit>,
    future: Vec<Edit>,
    transition: Transition,
    renderer: Renderer,
    load: Option<JoinHandle<Result<Document>>>,
    cancel_selection: Option<Arc<AtomicBool>>,
    export: Option<JoinHandle<Result<CompletedExport>>>,
    inspection: Option<JoinHandle<Result<String>>>,
}

struct CompletedExport {
    path: String,
    // Only synchronize the record written by this operation. Preserve
    // any manual changes made in the editor while the worker was running.
    saved: Option<(PathBuf, Photo)>,
}

// Retain just the last detached plane. A subsequent selection always
// reopens its sidecar and hashes the source before it may reuse pixels.
struct ReleasedRaw {
    path: PathBuf,
    hash: String,
    recipe: Value,
    space: String,
    image: Arc<Raster>,
}

impl ReleasedRaw {
    fn matches(&self, path: &Path, photo: &Photo, recipe: &Value) -> bool {
        self.path == path
            && self.hash == photo.original_hash
            && self.recipe == *recipe
            && self.space == photo.space
    }
}

struct Document {
    photo: Photo,
    preview_cached: bool,
    overview: bool,
    high_byte: bool,
    path: PathBuf,
    image: Arc<Raster>,
    recipe: Value,
    settings: Settings,
}

// The exposure field in the desktop is a QDoubleSpinBox with two
// decimals. Keep the profile recipe at full precision for batch export.
fn preview_controls(recipe: &mut Value) {
    crate::photo::queue::normalize_output(recipe);
    if let Some(n) = recipe["exposure_compensation"].as_f64() {
        recipe["exposure_compensation"] = json!((n * 100.).round() / 100.);
    }
}

impl Document {
    fn open(path: PathBuf, recipe: Value, photo: Photo, overview: bool) -> Result<Self> {
        Self::load_preview(path, recipe, photo, overview, None)
    }
    /// A cached RAW plane is usable only for the original associated with
    /// the active document. Verify both sides of the asynchronous read.
    fn reopen(path: PathBuf, recipe: Value, photo: Photo, overview: bool) -> Result<Self> {
        fn check(path: &Path, expected: &str) -> Result<()> {
            if port::sha256_file(path).map_err(|e| e.to_string())? != expected {
                return Err("El original ha cambiado desde la selección".into());
            }
            Ok(())
        }
        check(&path, &photo.original_hash)?;
        let doc = Self::open(path, recipe, photo, overview)?;
        check(&doc.path, &doc.photo.original_hash)?;
        Ok(doc)
    }
    fn load_preview(
        path: PathBuf,
        recipe: Value,
        photo: Photo,
        prefer_overview: bool,
        cancel: Option<&AtomicBool>,
    ) -> Result<Self> {
        check_selection(cancel)?;
        let settings = Settings::from_recipe(&recipe)?;
        let mut preview_cached = false;
        let mut overview = false;
        let image = if raster::format(&path).is_some() {
            let (raster, reused) = raster_cache::open(&path, &photo)?;
            preview_cached = reused;
            raster
        } else if is_raw(&path) {
            // Ask the native CLI for linear, demosaiced RGB. Exposure and
            // the transfer curve belong to the preview, exactly once.
            let scene = cache::scene(&recipe);
            if let Some(image) = cache::get(&path, &scene, &photo) {
                preview_cached = true;
                image
            } else {
                let temp = tempfile::tempdir().map_err(|e| e.to_string())?;
                // Restored measurements and crop coordinates already refer
                // to the original sensor. Do not briefly rebind them to a proxy.
                let geometry = &photo.data["render_adjustments"]["geometry"];
                let spatial = photo.data["mtf_analysis"].is_object()
                    || photo.data["color_samples"]["samples"]
                        .as_array()
                        .is_some_and(|v| !v.is_empty())
                    || !geometry["crop_rect"].is_null()
                    || !geometry["crop_normalized"].is_null();
                let name = if prefer_overview && !spatial {
                    "vista-lineal.tiff"
                } else {
                    "lineal.tiff"
                };
                let (out, reduced) =
                    run_export(&path, &scene, &temp.path().join(name), true, cancel)?;
                check_selection(cancel)?;
                overview = reduced;
                port::read_tiff(Path::new(&out))?
            }
        } else {
            return Err("Seleccione un TIFF, PNG, JPEG o RAW compatible".into());
        };
        if image.width == 0
            || image.height == 0
            || image.width > i32::MAX as u32 / 3
            || image.height > i32::MAX as u32
        {
            return Err("Dimensiones incompatibles con Qt".into());
        }
        Ok(Self {
            photo,
            preview_cached,
            overview,
            high_byte: is_tiff(&path) && crate::screen::is_16bit_rgb(&path),
            path,
            image: Arc::new(image),
            recipe,
            settings,
        })
    }
}

impl Editor {
    pub fn new() -> Self {
        let recipe = native::defaults();
        let settings = Settings::from_recipe(&recipe).expect("valid default settings");
        Self {
            choice: None,
            preview: String::new(),
            preview_cached: false,
            overview: false,
            photo: Photo::default(),
            reading: None,
            save_sample_history: false,
            initial_raster: native::defaults(),
            strip_raster: false,
            released_raw: None,
            viewed_rasters: Default::default(),
            clipboard: Default::default(),
            transfer: None,
            raster_settings: Default::default(),
            job: None,
            cache_task: Default::default(),
            batch: batch::Batch::default(),
            row_chart: None,
            groups: Vec::new(),
            high_byte: false,
            session: None,
            path: PathBuf::new(),
            image: None,
            recipe,
            settings,
            recipe_file: String::new(),
            opened_for_editing: false,
            history: vec![],
            future: vec![],
            transition: Transition::Open,
            renderer: Renderer::new(),
            load: None,
            cancel_selection: None,
            export: None,
            inspection: None,
        }
    }
    pub fn activate_session(&mut self, root: &str, create: bool) -> Result<String> {
        if self.load.is_some() || self.export.is_some() || self.inspection.is_some() {
            return Err("Espere a que termine la tarea actual".into());
        }
        self.flush_photo()?;
        let session = crate::session::Session::open(Path::new(root), create)?;
        let recipe = session.recipe();
        let settings = Settings::from_recipe(&recipe)?;
        let summary = session.opened();
        self.renderer.invalidate();
        self.path.clear();
        self.choice = None;
        self.raster_settings.clear();
        self.viewed_rasters.clear();
        self.released_raw = None;
        self.strip_raster = false;
        self.initial_raster = recipe.clone();
        self.photo = Photo::default();
        self.image = None;
        self.overview = false;
        self.history.clear();
        self.future.clear();
        self.recipe = recipe;
        self.settings = settings;
        self.session = Some(session);
        Ok(summary)
    }

    pub fn save_session(
        &mut self,
        name: &str,
        illumination: &str,
        capture: &str,
        changes: &str,
    ) -> Result<String> {
        self.flush_sidecars()?;
        // The filmstrip binds the sliders before its deferred decode. Save
        // their recipe and adjustments together, even during that interval.
        let (recipe, panel) = match &self.choice {
            Some(next) => (&next.recipe, Some(&next.photo.data)),
            // Opening a bare raster outside the strip changes only its
            // recipe. Keep the project's saved panels until an edit, while
            // an unedited strip selection explicitly displays neutral values.
            None if self.image.is_some()
                && (self.strip_raster
                    || is_raw(&self.path)
                    || self.photo.data["render_adjustments"].is_object()
                    || self.photo.data["detail_adjustments"].is_object()) =>
            {
                (&self.recipe, Some(&self.photo.data))
            }
            None => (&self.recipe, None),
        };
        self.session
            .as_mut()
            .ok_or("Abra una sesión primero")?
            .save(recipe, panel, name, illumination, capture, changes)
    }
    pub fn edit_queue(
        &mut self,
        action: &str,
        sources: Vec<String>,
        rows: Vec<i32>,
        changes: &str,
    ) -> Result<String> {
        self.session
            .as_mut()
            .ok_or("Abra una sesión primero")?
            .edit_queue(action, sources, rows, changes)
    }
    // Keep the controls, the raster edit cache, the session and the queue.
    // A frozen viewport must no longer be able to write to the previous file.
    pub fn release_selection(&mut self) -> Result<()> {
        if self.decoding() {
            return Err("Hay una imagen en proceso de lectura".into());
        }
        self.flush_photo()?;
        self.renderer.invalidate();
        if let Some(image) = self.image.take() {
            self.released_raw =
                (!self.overview && is_raw(&self.path) && self.photo.autosave).then(|| {
                    ReleasedRaw {
                        path: self.path.clone(),
                        hash: self.photo.original_hash.clone(),
                        recipe: self.recipe.clone(),
                        space: self.photo.space.clone(),
                        image,
                    }
                });
        }
        self.overview = false;
        self.path.clear();
        self.choice = None;
        self.strip_raster = false;
        self.photo = Photo::default();
        self.save_sample_history = false;
        self.history.clear();
        self.future.clear();
        Ok(())
    }

    /// Poll until the obsolete selection can be dropped without installing
    /// its document. A camera edit, menu Open or export is never a selection.
    pub fn discard_selection(&mut self) -> Result<bool> {
        let token = self
            .cancel_selection
            .as_ref()
            .ok_or("Sin selección pendiente")?;
        token.store(true, Ordering::Relaxed);
        if self.load.as_ref().is_some_and(|job| !job.is_finished()) {
            return Ok(false);
        }
        self.cancel_selection = None;
        if let Some(job) = self.load.take() {
            let _ = job.join();
        }
        if let Some(session) = self.session.as_mut() {
            session.select_photo_profiles(&self.photo.data);
        }
        Ok(true)
    }

    pub fn start_selection(&mut self, path: &str) -> Result<()> {
        self.open_file(path, "", true, false)
    }

    pub fn start_image(&mut self, path: &str, recipe: &str) -> Result<()> {
        self.open_file(path, recipe, false, false)
    }

    pub fn start_overview(&mut self, path: &str, strip: bool) -> Result<()> {
        self.open_file(path, "", strip, true)
    }

    pub fn is_overview(&self) -> bool {
        self.overview
    }

    /// Promote the current document instead of reopening its saved sidecar.
    /// The recipe, undo stack, sample table and edits belong to the live document.
    pub fn refine_source(&mut self) -> Result<()> {
        if !self.overview || self.load.is_some() || self.selecting() || !is_raw(&self.path) {
            return Err("No hay una vista reducida disponible".into());
        }
        let path = self.path.clone();
        let photo = self.photo.clone();
        let recipe = self.recipe.clone();
        let cancel = Arc::new(AtomicBool::new(false));
        self.cancel_selection = Some(Arc::clone(&cancel));
        self.transition = Transition::Refine;
        self.renderer.invalidate();
        self.load = Some(thread::spawn(move || {
            let check = |path: &Path, expected: &str| -> Result<()> {
                check_selection(Some(&cancel))?;
                if port::sha256_file(path).map_err(|e| e.to_string())? != expected {
                    return Err("El original ha cambiado desde la selección".into());
                }
                Ok(())
            };
            check(&path, &photo.original_hash)?;
            let full = Document::load_preview(path, recipe, photo, false, Some(&cancel))?;
            check(&full.path, &full.photo.original_hash)?;
            Ok(full)
        }));
        Ok(())
    }

    pub(super) fn require_source(&self) -> Result<()> {
        if self.overview {
            return Err("Cargue el detalle 1:1 para medir la imagen".into());
        }
        Ok(())
    }

    fn open_file(
        &mut self,
        path: &str,
        recipe: &str,
        selection: bool,
        prefer_overview: bool,
    ) -> Result<()> {
        if self.load.is_some() {
            return Err("Hay una imagen en proceso de lectura".into());
        }
        self.flush_photo()?;
        let path = PathBuf::from(path);
        let (root, name) = self
            .session
            .as_ref()
            .map(|s| s.location())
            .unwrap_or_default();
        let selected = self.choice.take().filter(|s| selection && s.path == path);
        let saved = if selection {
            // A strip selection resets an unconfigured raster. Edits made
            // *after* this click, however, belong to the incoming image.
            selected
                .filter(|s| !is_raw(&s.path) && s.photo.dirty)
                .map(|s| (s.photo, s.recipe))
        } else if recipe.is_empty() {
            self.raster_settings.get(&path).cloned()
        } else {
            None
        };
        let previous = self.released_raw.take_if(|r| selection && r.path == path);
        // Keep a single decoded RAW when navigating the strip directly,
        // just as when the selection is released during a folder refresh.
        // Photo::open rechecks the digest and the saved controls on reuse.
        if selection
            && !self.overview
            && path != self.path
            && is_raw(&self.path)
            && self.photo.autosave
            && let Some(image) = &self.image
        {
            self.released_raw = Some(ReleasedRaw {
                path: self.path.clone(),
                hash: self.photo.original_hash.clone(),
                recipe: self.recipe.clone(),
                space: self.photo.space.clone(),
                image: Arc::clone(image),
            });
        }
        let raster_default = self.initial_raster.clone();
        let explicit = recipe.to_owned();
        self.transition = if selection {
            Transition::Select
        } else {
            Transition::Open
        };
        let cancel = selection.then(|| Arc::new(AtomicBool::new(false)));
        self.cancel_selection = cancel.clone();
        self.load = Some(thread::spawn(move || {
            check_selection(cancel.as_deref())?;
            // The path can now identify a different image or sidecar. A
            // pending edit must fail closed. An ordinary reopen instead
            // starts from the actual file and its own saved settings.
            let (mut photo, mut recipe) = Photo::open(&path, root, name, &explicit, None)?;
            let restore = match saved {
                Some((p, r))
                    if p.original_hash == photo.original_hash && p.previous == photo.previous =>
                {
                    photo = p;
                    recipe = r;
                    true
                }
                Some(_) if selection => {
                    return Err("El original o la mochila han cambiado desde la selección".into());
                }
                _ => false,
            };
            if raster::format(&path).is_some() && !restore {
                if selection {
                    selection::raster_controls(&photo, &mut recipe);
                } else if explicit.is_empty() && !photo.data["recipe"].is_object() {
                    recipe = raster_default;
                } else if !explicit.is_empty()
                    && recipe["output_space"] == "scene_linear_camera_rgb"
                {
                    // The unprofiled preview is presented as sRGB. Use that
                    // same standard display space on a photographic export,
                    // never tag the file as a measured camera profile.
                    photo.space = "sRGB".into();
                }
            }
            if is_raw(&path) && explicit.is_empty() {
                recipe = photo.visible(&recipe);
                preview_controls(&mut recipe);
            }
            if let Some(previous) = previous
                && previous.matches(&path, &photo, &recipe)
            {
                return Ok(Document {
                    settings: Settings::from_recipe(&recipe)?,
                    preview_cached: true,
                    overview: false,
                    high_byte: false,
                    image: previous.image,
                    path,
                    recipe,
                    photo,
                });
            }
            Document::load_preview(path, recipe, photo, prefer_overview, cancel.as_deref())
        }));
        Ok(())
    }
    pub fn saved_photo(&self) -> bool {
        self.photo.autosave && self.photo.previous.is_some()
    }
    pub fn preview_cached(&self) -> bool {
        self.preview_cached
    }
    pub fn finish_image(&mut self, wait: bool) -> Result<String> {
        if !wait && self.load.as_ref().is_none_or(|job| !job.is_finished()) {
            return Ok(String::new());
        }
        self.cancel_selection = None;
        let mut doc = self
            .load
            .take()
            .ok_or("Ninguna lectura pendiente")?
            .join()
            .unwrap_or_else(|_| Err("Error de lectura".into()))
            .inspect_err(|_| {
                // The strip provisionally bound the session's profiles to
                // the incoming file. The previous image is still displayed.
                if matches!(self.transition, Transition::Select)
                    && let Some(session) = self.session.as_mut()
                {
                    session.select_photo_profiles(&self.photo.data);
                }
            })?;
        self.renderer.invalidate();
        match self.transition {
            Transition::Refine => {
                if doc.overview
                    || doc.path != self.path
                    || self.photo.original_hash != doc.photo.original_hash
                    || self.recipe != doc.recipe
                {
                    return Err("La selección o la receta cambiaron durante la lectura".into());
                }
                self.overview = false;
                self.preview_cached = doc.preview_cached;
                self.image = Some(doc.image);
                return Ok(self.path.to_string_lossy().into_owned());
            }
            Transition::Open | Transition::Select => {
                self.opened_for_editing = doc.photo.autosave;
                self.strip_raster = matches!(self.transition, Transition::Select)
                    && raster::format(&doc.path).is_some();
                // A plane on disk may predate the session. Announce a hit
                // only after displaying this source and validating its digest.
                if self.strip_raster && !doc.photo.data["recipe"].is_object() {
                    let digest = &doc.photo.original_hash;
                    doc.preview_cached &= self.viewed_rasters.get(&doc.path) == Some(digest);
                    self.viewed_rasters.insert(doc.path.clone(), digest.clone());
                }
                // Switching to an unconfigured raster in the strip also
                // clears the previous RAW's development profile for Ctrl+R.
                if doc.photo.autosave
                    && (matches!(self.transition, Transition::Select) || is_raw(&doc.path))
                    && let Some(session) = self.session.as_mut()
                {
                    session.select_photo_profiles(&doc.photo.data);
                }
                self.history.clear();
                self.future.clear();
            }
            Transition::Camera(edit) => {
                samples::invalidate(&mut doc.photo.data);
                if doc.photo.autosave
                    && let Some(session) = self.session.as_mut()
                {
                    // Assigning an ICC edits one category. Keep the saved RAW
                    // recipe independent from the linear preview and the panel.
                    let saved = doc.photo.data["recipe"].clone();
                    if !matches!(edit, camera::Change::Assign) {
                        doc.photo.save_adjustment(&doc.path, &doc.recipe)?;
                    } else {
                        let recipe = if saved.is_object() {
                            &saved
                        } else {
                            &doc.recipe
                        };
                        doc.photo.save(&doc.path, recipe, None)?;
                    }
                    session.reflect_camera_controls(&doc.photo, &doc.recipe);
                    session.save_panel_controls()?;
                }
                self.remember();
            }
            Transition::Balance => {
                self.remember();
                samples::invalidate(&mut doc.photo.data);
            }
            Transition::History(redo) => self.advance(redo),
        }
        self.photo = doc.photo;
        // A scientific recipe explicitly requested by the caller can be
        // unprofiled camera RGB. Assigning ProPhoto to it would be misleading.
        self.preview =
            if !self.photo.autosave && doc.recipe["output_space"] == "scene_linear_camera_rgb" {
                String::new()
            } else {
                self.photo.space.clone()
            };
        self.preview_cached = doc.preview_cached;
        self.overview = doc.overview;
        self.high_byte = doc.high_byte;
        self.path = doc.path;
        self.image = Some(doc.image);
        self.recipe = doc.recipe;
        self.settings = doc.settings;
        Ok(self
            .path
            .file_name()
            .unwrap_or_default()
            .to_string_lossy()
            .into_owned())
    }
    pub fn recipe_file(&self) -> &str {
        &self.recipe_file
    }

    // The GUI commits the binding after a successful read or save. Typing in
    // the path field alone must not relabel snapshots in the undo stack.
    pub fn bind_recipe_file(&mut self, path: &str) {
        self.recipe_file = path.to_owned();
    }

    pub fn load_recipe(&mut self, path: &str) -> Result<Settings> {
        self.check_recipe_edit()?;
        let recipe = native::load_recipe(Path::new(path))?;
        self.replace_recipe(recipe, false)
    }

    pub fn reset_recipe(&mut self) -> Result<()> {
        self.check_recipe_edit()?;
        let recipe = if is_raw(&self.path) && self.opened_for_editing {
            let mut recipe = crate::photo::default_visible();
            select_space(&mut recipe, &self.photo.space);
            recipe
        } else {
            native::defaults()
        };
        self.replace_recipe(recipe, true)?;
        Ok(())
    }

    fn check_recipe_edit(&self) -> Result<()> {
        if self.decoding() || self.selecting() {
            return Err("Hay una imagen en proceso de lectura".into());
        }
        Ok(())
    }

    fn replace_recipe(&mut self, recipe: Value, reset: bool) -> Result<Settings> {
        let settings = Settings::from_recipe(&recipe)?;
        if self.image.is_some() && is_raw(&self.path) {
            // An interactive recipe changes the current photograph. Opening a
            // fresh Photo would detach its samples, ICC, sidecar and history.
            let standard = crate::photo::SPACES
                .iter()
                .find(|s| recipe["output_space"] == s.1);
            let space = if reset {
                self.photo.space.clone()
            } else {
                standard.map_or_else(|| self.photo.space.clone(), |s| s.0.to_owned())
            };
            // Unprofiled camera RGB has no generic ICC to save into a sidecar.
            // Never enable automatic writes for a document opened read-only.
            let autosave = self.opened_for_editing && (reset || standard.is_some());
            if self.recipe != recipe || space != self.photo.space || autosave != self.photo.autosave
            {
                self.flush_photo()?;
                let mut photo = self.photo.clone();
                photo.space = space;
                photo.autosave = autosave;
                photo.dirty = true;
                let path = self.path.clone();
                let overview = self.overview;
                self.transition = Transition::Balance;
                self.load = Some(thread::spawn(move || {
                    Document::reopen(path, recipe, photo, overview)
                }));
            }
        } else {
            // Loading a recipe onto an existing TIFF must select the same
            // standard output space as opening the TIFF with that recipe.
            // A reset or a camera recipe does not choose a generic ICC.
            let standard = crate::photo::SPACES
                .iter()
                .find(|entry| !reset && self.image.is_some() && recipe["output_space"] == entry.1);
            if self.recipe != recipe || standard.is_some_and(|s| self.photo.space != s.0) {
                self.remember();
                if let Some((name, _, _)) = standard {
                    self.photo.space = (*name).into();
                    self.preview = self.photo.space.clone();
                    self.photo.select_camera(self.session.as_ref());
                }
                self.recipe = recipe;
                self.settings = settings;
                self.photo.dirty = self.image.is_some();
                samples::invalidate(&mut self.photo.data);
            }
        }
        Ok(settings)
    }
    pub fn save_recipe(&self, path: &str) -> Result<String> {
        Self::write_recipe(&self.recipe, path)
    }
    // Save the visible calibration controls without applying them to the
    // session or replacing the photograph's current undo snapshot.
    pub fn save_control_recipe(
        &self,
        path: &str,
        reference: &str,
        options: &crate::ffi::ProfileSetup,
    ) -> Result<String> {
        Self::write_recipe(&self.control_recipe(reference, options)?, path)
    }

    // Saving a recipe and exporting the active TIFF describe the same
    // controls, even when the user has not moved a slider since opening.
    fn control_recipe(&self, reference: &str, options: &crate::ffi::ProfileSetup) -> Result<Value> {
        let mut effective = self.recipe.clone();
        let reference = reference.trim();
        effective["chart_reference"] = json!((!reference.is_empty()).then_some(reference));
        effective["argyll_colprof_args"] = crate::calibrate::flags(options)?;
        Ok(effective)
    }
    fn write_recipe(recipe: &Value, path: &str) -> Result<String> {
        let path = Path::new(path);
        if !matches!(
            path.extension()
                .and_then(|e| e.to_str())
                .map(str::to_ascii_lowercase)
                .as_deref(),
            Some("json" | "yml" | "yaml")
        ) {
            return Err("Elija una receta .json, .yml o .yaml".into());
        }
        let out = port::versioned_output_path(path, "_v", 3).map_err(|e| e.to_string())?;
        native::save_recipe(recipe, &out)?;
        Ok(out.to_string_lossy().into_owned())
    }
    pub fn settings(&self) -> Settings {
        self.settings
    }
    fn set(&mut self, s: Settings) {
        self.settings = s;
        s.apply(&mut self.recipe);
    }
    fn snapshot(&self, edits_samples: bool) -> Edit {
        Edit {
            edits_samples,
            settings: self.settings,
            recipe: self.recipe.clone(),
            space: self.photo.space.clone(),
            preview: self.preview.clone(),
            recipe_file: self.recipe_file.clone(),
            autosave: self.photo.autosave,
            adjustments: self.photo.data.clone(),
        }
    }
    fn remember(&mut self) {
        self.remember_edit(false);
    }
    fn remember_edit(&mut self, edits_samples: bool) {
        if self.history.len() == 80 {
            self.history.remove(0);
        }
        self.history.push(self.snapshot(edits_samples));
        self.future.clear();
    }
    pub fn decoding(&self) -> bool {
        self.load.is_some()
    }
    pub fn balance_hint(&self) -> String {
        use crate::white_balance::{Mode, mode};
        match mode(self.panel_source().2) {
            Some(Mode::Camera) => "Balance de cámara",
            Some(Mode::Auto) => "Balance automático de LibRaw",
            Some(Mode::Fixed) => "Balance fijo",
            None => "Modo de balance de blancos desconocido",
        }
        .into()
    }
    pub fn balance(&self) -> String {
        self.recipe["wb_multipliers"]
            .as_array()
            .into_iter()
            .flatten()
            .map(|v| {
                v.as_str()
                    .map(str::to_owned)
                    .unwrap_or_else(|| v.to_string())
            })
            .collect::<Vec<_>>()
            .join(", ")
    }
    fn redevelop(&mut self, recipe: Value, transition: Transition) {
        // The previous document and its history survive a failed RAW decode.
        let path = self.path.clone();
        self.transition = transition;
        let mut photo = self.photo.clone();
        photo.dirty = true;
        let overview = self.overview;
        self.load = Some(thread::spawn(move || {
            Document::open(path, recipe, photo, overview)
        }));
    }
    pub fn set_method(&mut self, method: &str) -> Result<()> {
        if !crate::available_methods().contains(&method) {
            return Err("Método de revelado no disponible".into());
        }
        let mut next = self.recipe.clone();
        next["demosaic_algorithm"] = json!(method);
        self.apply_decode(next)
    }
    pub fn change_decode(
        &mut self,
        four: bool,
        border: i32,
        passes: i32,
        mode: &str,
        level: i32,
    ) -> Result<()> {
        if !(0..=32).contains(&border)
            || !(0..=10).contains(&passes)
            || !(0..=65535).contains(&level)
        {
            return Err("Valores de revelado fuera del intervalo".into());
        }
        let black = match mode {
            "metadata" => mode.to_string(),
            "fixed" | "white" => format!("{mode}:{level}"),
            _ => return Err("Modo de negro desconocido".into()),
        };
        let mut next = self.recipe.clone();
        next["four_color_rgb"] = json!(four);
        next["demosaic_edge_quality"] = json!(border);
        next["false_color_suppression_steps"] = json!(passes);
        next["black_level_mode"] = json!(black);
        self.apply_decode(next)
    }
    fn apply_decode(&mut self, next: Value) -> Result<()> {
        if self.decoding() {
            return Err("Hay una imagen en proceso de lectura".into());
        }
        if self.recipe == next {
            return Ok(());
        }
        if self.image.is_some() && is_raw(&self.path) {
            self.redevelop(next, Transition::Balance);
        } else {
            self.remember();
            self.recipe = next;
            self.photo.dirty = true;
        }
        Ok(())
    }
    pub fn change_balance(&mut self, values: &str) -> Result<()> {
        if self.decoding() {
            return Err("Hay una imagen en proceso de lectura".into());
        }
        if crate::white_balance::mode(&self.recipe) != Some(crate::white_balance::Mode::Fixed) {
            return Err("La receta debe tener balance de blancos fijo".into());
        }
        self.set_balance(values, false)
    }
    pub fn set_balance(&mut self, values: &str, camera: bool) -> Result<()> {
        if self.decoding() {
            return Err("Hay una imagen en proceso de lectura".into());
        }
        if camera {
            if !is_raw(&self.path) {
                return Err("Seleccione un RAW con balance de cámara".into());
            }
            if crate::white_balance::mode(&self.recipe) != Some(crate::white_balance::Mode::Camera)
            {
                let mut recipe = self.recipe.clone();
                recipe["white_balance_mode"] = json!("camera_metadata");
                self.redevelop(recipe, Transition::Balance);
            }
            return Ok(());
        }
        let parsed = values
            .split(',')
            .map(|v| v.trim().parse::<f64>())
            .collect::<std::result::Result<Vec<_>, _>>()
            .map_err(|_| "Separe los valores con comas y use el punto decimal")?;
        if !crate::white_balance::valid(&parsed) {
            return Err(crate::white_balance::INVALID.into());
        }
        let wb = json!(parsed);
        if self.recipe["wb_multipliers"] != wb || self.recipe["white_balance_mode"] != "fixed" {
            if self.image.is_some() && raster::format(&self.path).is_none() {
                let mut recipe = self.recipe.clone();
                recipe["white_balance_mode"] = json!("fixed");
                recipe["wb_multipliers"] = wb;
                self.redevelop(recipe, Transition::Balance);
            } else {
                self.remember();
                self.recipe["white_balance_mode"] = json!("fixed");
                self.recipe["wb_multipliers"] = wb;
                self.photo.dirty = true;
            }
        }
        Ok(())
    }
    pub fn adjust(&mut self, detail: bool, key: &str, value: f64) -> Result<()> {
        if !value.is_finite() || self.image.is_none() || self.decoding() {
            return Err("Ajuste no disponible".into());
        }
        let block = if detail {
            "detail_adjustments"
        } else {
            "render_adjustments"
        };
        let number = if detail || key == "temperature_kelvin" {
            json!(value.round() as i64)
        } else {
            json!(value)
        };
        if self.photo.data[block][key] != number {
            self.remember();
            if !self.photo.data[block].is_object() {
                self.photo.data[block] = json!({});
            }
            self.photo.data[block][key] = number;
            samples::invalidate(&mut self.photo.data);
            self.photo.dirty = true;
        }
        Ok(())
    }
    pub fn change(&mut self, s: Settings) -> Result<()> {
        s.validate()?;
        if self.settings != s {
            self.remember();
            self.set(s);
            samples::invalidate(&mut self.photo.data);
            self.photo.dirty = true;
        }
        Ok(())
    }
    fn advance(&mut self, redo: bool) {
        let mut previous = self.snapshot(false);
        let (from, to) = if redo {
            (&mut self.future, &mut self.history)
        } else {
            (&mut self.history, &mut self.future)
        };
        if let Some(next) = from.pop() {
            self.recipe_file = next.recipe_file;
            previous.edits_samples = next.edits_samples;
            to.push(previous);
        }
    }
    pub fn can_undo(&self, redo: bool) -> bool {
        !self.selecting()
            && !self.decoding()
            && !(if redo { &self.future } else { &self.history }).is_empty()
    }

    pub fn clear_adjustments(&mut self) -> Result<()> {
        if self.decoding() {
            return Err("Hay una imagen en proceso de lectura".into());
        }
        let recipe = native::defaults();
        let settings = Settings::from_recipe(&recipe)?;
        let mut photo = self.photo.clone();
        // Keep samples, ICC, named profiles, references and previous exports.
        let mut changed = self.recipe != recipe;
        for key in ["render_adjustments", "detail_adjustments"] {
            changed |= photo.data[key]
                .as_object()
                .is_some_and(|obj| !obj.is_empty());
            photo.data[key] = json!({});
        }
        if !changed {
            return Ok(());
        }
        photo.dirty = true;
        if self.image.is_some()
            && is_raw(&self.path)
            && cache::scene(&recipe) != cache::scene(&self.recipe)
        {
            // Commit the single edit only once a replacement RAW can be decoded.
            let path = self.path.clone();
            self.transition = Transition::Balance;
            let overview = self.overview;
            self.load = Some(thread::spawn(move || {
                Document::open(path, recipe, photo, overview)
            }));
        } else {
            self.remember();
            self.photo = photo;
            self.recipe = recipe;
            self.settings = settings;
        }
        Ok(())
    }

    pub fn undo(&mut self, redo: bool) -> Settings {
        let edits = if redo { &self.future } else { &self.history };
        if !self.decoding()
            && let Some(next) = edits.last().cloned()
        {
            let recipe = next.recipe;
            let raw_changed = cache::scene(&recipe) != cache::scene(&self.recipe);
            let mut photo = self.photo.clone();
            // Preserve the disk revision and output history across undo.
            for key in [
                "detail_adjustments",
                "render_adjustments",
                "adjustment_profiles",
                "color_samples",
            ] {
                photo.data[key] = next.adjustments[key].clone();
            }
            photo.space = next.space;
            photo.autosave = next.autosave;
            // Undo restores the complete sample sheet, even when the first
            // colour edit preceded any measurements in this photograph.
            if photo.data["color_samples"].is_null()
                && self.photo.data["color_samples"].is_null()
                && photo.data["render_adjustments"]["illuminant"].is_string()
            {
                photo.data["color_samples"] = self.sheet();
            }
            self.save_sample_history |= next.edits_samples
                && self.photo.data["color_samples"] != photo.data["color_samples"];
            photo.dirty = true;
            if self.image.is_some()
                && is_raw(&self.path)
                && (raw_changed
                    || photo.space != self.photo.space
                    || photo.autosave != self.photo.autosave)
            {
                self.transition = Transition::History(redo);
                let path = self.path.clone();
                let overview = self.overview;
                self.load = Some(thread::spawn(move || {
                    Document::reopen(path, recipe, photo, overview)
                }));
            } else {
                self.advance(redo);
                self.recipe = recipe;
                self.settings = next.settings;
                self.preview = next.preview;
                self.photo = photo;
            }
        }
        self.settings
    }
    pub fn warnings(&self) -> String {
        let report = match crate::white_balance::guard(&self.recipe) {
            Ok(value) => value,
            Err(message) => return message,
        };
        report["warnings"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(Value::as_str)
            .collect::<Vec<_>>()
            .join("\n")
    }
    pub fn preview_space(&mut self, space: &str) -> Result<()> {
        if self.image.is_none() {
            self.preview = space.to_owned();
            return Ok(());
        }
        if self.decoding() {
            return Err("Espere a que termine la lectura".into());
        }
        if self.photo.space == space && self.preview == space {
            return Ok(());
        }
        self.flush_photo()?;
        let mut photo = self.photo.clone();
        photo.space = space.to_owned();
        photo.select_camera(self.session.as_ref());
        let (p, _) = photo.profile()?;
        lcms2::Profile::new_file(&p).map_err(|e| e.to_string())?;
        let mut recipe = self.recipe.clone();
        if Path::new(space).is_absolute() {
            let work = p.with_extension("mediciones");
            if work.join("control.json").is_file() {
                let control: Value = serde_json::from_slice(
                    &fs::read(work.join("control.json")).map_err(|e| e.to_string())?,
                )
                .map_err(|e| e.to_string())?;
                if control["training_accepted"] != true
                    || control["icc_sha256"] != port::sha256_file(&p).map_err(|e| e.to_string())?
                {
                    return Err("El perfil no supera el control de la sesión".into());
                }
                recipe = native::load_recipe(&work.join("calibrada.json"))?;
            }
        }
        select_space(&mut recipe, space);
        if !is_raw(&self.path) {
            // Assigning a profile changes interpretation, not the encoded
            // samples. Preserve the curve the user actually chose.
            recipe["tone_curve"] = self.recipe["tone_curve"].clone();
        }
        samples::invalidate(&mut photo.data);
        photo.dirty = true;
        if is_raw(&self.path) {
            self.transition = self.prepare_profile(&mut photo, &mut recipe)?;
            let input = self.transition.pending_input();
            let overview = self.overview;
            let path = self.path.clone();
            self.load = Some(thread::spawn(move || {
                // In the generic workflow the first decode starts before
                // the input ICC is cleared. The reference develops in camera
                // RGB, then applies the visible output curve and controls.
                if !input {
                    return Document::open(path, recipe, photo, overview);
                }
                let mut scene = recipe.clone();
                select_space(&mut scene, "");
                let mut doc = Document::open(path, scene, photo, false)?;
                doc.settings = Settings::from_recipe(&recipe)?;
                doc.recipe = recipe;
                Ok(doc)
            }));
        } else {
            self.remember();
            self.settings = Settings::from_recipe(&recipe)?;
            self.recipe = recipe;
            self.preview = space.into();
            self.photo = photo;
        }
        Ok(())
    }
    pub fn photo_state(&self) -> String {
        let (_, photo, recipe) = self.panel_source();
        qa_rs::port::dump_unicode(
            &json!({"linked_adjustment":matches!(self.transition, Transition::Camera(camera::Change::Linked)),"active_profiles":self.session.as_ref().map(|session|session.active_adjustments()),"space":photo.space,"render":photo.data["render_adjustments"],
            "detail":photo.data["detail_adjustments"],"wb":recipe["white_balance_mode"],
            "color_management":photo.data["color_management"],"camera":photo.data["adjustment_profiles"]["icc"],"root":photo.root}),
        )
    }
    pub fn flush_photo(&mut self) -> Result<()> {
        // The reference saves the session immediately after a RAW sidecar
        // changes. Never publish a session snapshot if that write failed.
        let (path, photo, _) = self.panel_source();
        let save_panels = photo.dirty
            && photo.autosave
            && is_raw(path)
            && (self.choice.is_some() || self.image.is_some());
        self.flush_sidecars()?;
        if save_panels && let Some(session) = self.session.as_mut() {
            let (photo, recipe) = match &self.choice {
                Some(next) => (&next.photo, &next.recipe),
                None => (&self.photo, &self.recipe),
            };
            session.autosave_panels(&photo.data, recipe)?;
        }
        Ok(())
    }

    fn flush_sidecars(&mut self) -> Result<()> {
        self.persist_selection()?;
        if self.save_sample_history && self.photo.autosave && self.image.is_some() {
            self.photo.save_samples(&self.path, self.sheet())?;
            self.save_sample_history = false;
        }
        if self.photo.dirty && self.photo.autosave && self.image.is_some() {
            if is_raw(&self.path) {
                self.photo.select_camera(self.session.as_ref());
                // Fully materialised panel settings use the session's local ICC,
                // including subsequent slider edits and undo/redo.
                if self.session.is_some()
                    && self.photo.data["render_adjustments"]["illuminant"].is_string()
                {
                    self.photo.save_adjustment(&self.path, &self.recipe)?;
                } else {
                    self.photo.save(&self.path, &self.recipe, None)?;
                }
            } else {
                self.photo.dirty = false;
                self.raster_settings
                    .insert(self.path.clone(), (self.photo.clone(), self.recipe.clone()));
            }
        }
        Ok(())
    }
    pub fn recipe_json(&self) -> String {
        qa_rs::port::dump_unicode(&self.recipe)
    }
    pub fn full_detail(&mut self) -> bool {
        std::mem::take(&mut self.high_byte)
    }
    pub fn request(&mut self, original: bool, interactive: bool) -> Result<()> {
        self.queue_frame(original, interactive, &self.photo.data, PreviewArea::Full)
    }
    pub fn request_detail_preview(&mut self) -> Result<()> {
        // Only the interactive frame uses the 720-pixel source. Never
        // downsample the decoded sensor data, MTF buffer or output TIFF.
        self.queue_frame(false, true, &self.photo.data, PreviewArea::Fit(720))
    }
    pub fn request_view(&mut self, detail: bool) -> Result<()> {
        // Only a viewport update can replace the display buffer with a proxy.
        // Leave the decoder, history, measurements and exports at original size.
        let area = if detail {
            PreviewArea::Full
        } else {
            PreviewArea::Fit(560)
        };
        // At real size the tone graph must also represent the full frame.
        // Partial repaints below leave both whole-photo histograms untouched.
        self.queue_frame(false, !detail, &self.photo.data, area)
    }
    pub fn request_region(&mut self, x: u32, y: u32, width: u32, height: u32) -> Result<()> {
        self.queue_frame(
            false,
            true,
            &self.photo.data,
            PreviewArea::Region {
                x,
                y,
                width,
                height,
            },
        )
    }
    // Render a drag against a transient adjustment block. The ordinary
    // set_block call on release owns history, persistence and export.
    pub fn preview_tone(&mut self, render: &str) -> Result<()> {
        let state: Value = serde_json::from_str(render).map_err(|e| e.to_string())?;
        if !state.is_object() || self.decoding() {
            return Err("Ajustes no válidos".into());
        }
        let data = json!({"render_adjustments":state,"detail_adjustments":self.photo.data["detail_adjustments"]});
        self.queue_frame(false, true, &data, PreviewArea::Full)
    }
    fn queue_frame(
        &self,
        original: bool,
        interactive: bool,
        data: &Value,
        area: PreviewArea,
    ) -> Result<()> {
        let image = Arc::clone(self.image.as_ref().ok_or("Sin archivo seleccionado")?);
        let area = if self.overview {
            match area {
                PreviewArea::Full => PreviewArea::Overview(1800),
                PreviewArea::Fit(side) => PreviewArea::Overview(side),
                _ => return Err("Cargue el detalle 1:1 para trabajar por regiones".into()),
            }
        } else {
            area
        };
        if let PreviewArea::Region {
            x,
            y,
            width,
            height,
        } = area
            && (width == 0
                || height == 0
                || width > image.width
                || height > image.height
                || x > image.width - width
                || y > image.height - height)
        {
            return Err("Región de vista previa fuera de la imagen".into());
        }
        let generation = self.renderer.invalidate();
        self.renderer
            .send
            .as_ref()
            .ok_or("Visor cerrado")?
            .send(Request {
                generation,
                image,
                // Raster defaults are neutral at selection time. Subsequent
                // exposure and curve edits must also reach the preview.
                settings: if original && !is_raw(&self.path) {
                    Settings {
                        exposure: 0.,
                        curve: 0,
                        ..self.settings
                    }
                } else {
                    self.settings
                },
                original,
                adjustments: if original {
                    None
                } else {
                    crate::adjustments::Adjust::read(data)
                },
                preview: self.preview.clone(),
                high_byte: self.high_byte,
                area,
                interactive,
            })
            .map_err(|_| "No se pudo iniciar la previsualización".to_owned())
    }
    pub fn take_frame(&mut self, wait: bool) -> Result<Frame> {
        let rx = &self.renderer.receive;
        loop {
            let (n, frame) = if wait {
                // Blocking, offscreen checks may run alongside other full-resolution
                // renders. The interactive event loop always uses try_recv below.
                rx.recv_timeout(std::time::Duration::from_secs(120))
                    .map_err(|e| e.to_string())?
            } else {
                match rx.try_recv() {
                    Ok(answer) => answer,
                    Err(mpsc::TryRecvError::Empty) => return Ok(Frame::default()),
                    Err(mpsc::TryRecvError::Disconnected) => {
                        return Err("El visor se ha detenido".into());
                    }
                }
            };
            if n == self.renderer.current.load(Ordering::Relaxed) {
                return Ok(frame);
            }
        }
    }
    pub fn start_derivative(
        &mut self,
        source: &str,
        path: &str,
        compression: &str,
        workers: i32,
        controls: &crate::ffi::ProfileControls,
    ) -> Result<()> {
        // The save dialog can yield to selection and decode events. A command
        // for another document must not flush or export the previous one.
        if self.selecting() || self.path != Path::new(source) {
            return Err(
                "La selección cambió. Vuelva a elegir la imagen que desea exportar.".into(),
            );
        }
        if self.image.is_none()
            || self.decoding()
            || self.export.is_some()
            || self.job.is_some()
            || self.batch.busy()
        {
            return Err("No hay una imagen disponible".into());
        }
        let recipe = self.control_recipe(&controls.reference, &controls.setup)?;
        self.flush_photo()?;
        let input = self.path.clone();
        let mut photo = self.photo.clone();
        let output = PathBuf::from(path);
        let codec = compression.to_owned();
        let mode = crate::delivery::ExportMode::Single;
        self.export = Some(thread::spawn(move || {
            let entry = crate::delivery::render(
                &input, &output, &mut photo, &recipe, mode, &codec, workers,
            )?;
            Ok(CompletedExport {
                path: entry["output_tiff"]
                    .as_str()
                    .ok_or("Sin resultado")?
                    .to_owned(),
                saved: is_raw(&input).then_some((input, photo)),
            })
        }));
        Ok(())
    }
    pub fn configure_chart(&mut self, options: &crate::ffi::ProfileSetup) -> Result<()> {
        let args = crate::calibrate::flags(options)?;
        if let Some(session) = self.session.as_mut() {
            session.chart_controls(options, &args)?;
        }
        self.recipe["argyll_colprof_args"] = args;
        Ok(())
    }
    pub fn start_chart(
        &mut self,
        output: &str,
        reference: &str,
        corners: Vec<f64>,
        options: &crate::ffi::ProfileSetup,
        detection_only: bool,
    ) -> Result<()> {
        if self.job.is_some()
            || self.batch.busy()
            || self.export.is_some()
            || self.decoding()
            || !is_raw(&self.path)
        {
            return Err("Seleccione una captura RAW o DNG de la carta".into());
        }
        self.require_source()?;
        let image = self.image.as_ref().ok_or("No hay captura")?;
        if ((detection_only || !corners.is_empty()) && corners.len() != 8)
            || corners
                .chunks_exact(2)
                .any(|v| v[0] >= image.width as f64 || v[1] >= image.height as f64)
        {
            return Err("Marque cuatro esquinas dentro de la imagen.".into());
        }
        self.flush_photo()?;
        if detection_only {
            let path = self.path.clone();
            let dest = PathBuf::from(output);
            let recipe = self.recipe.clone();
            let it8 = options.it8;
            self.job = Some(thread::spawn(move || {
                crate::calibrate::manual(&path, &recipe, &dest, corners, it8)
            }));
            return Ok(());
        }
        self.configure_chart(options)?;
        let job = crate::calibrate::ChartJob {
            input: self.path.clone(),
            output: output.into(),
            catalogue: reference.into(),
            corners,
            it8: options.it8,
            minimum: options.minimum,
            fallback: options.fallback,
            base: self.recipe.clone(),
        };
        self.job = Some(thread::spawn(move || job.run()));
        Ok(())
    }
    pub fn prepare_rows(
        &mut self,
        rows: Vec<i32>,
        changes: &str,
        reference: &str,
        setup: &crate::ffi::ProfileSetup,
    ) -> Result<String> {
        if self.decoding() || self.export.is_some() || self.job.is_some() || self.batch.busy() {
            return Err("Espere a que termine la tarea actual".into());
        }
        self.row_chart = Some((reference.trim().to_owned(), crate::calibrate::flags(setup)?));
        let session = self.session.as_mut().ok_or("Sin sesión")?;
        self.groups.clear();
        self.groups = session.prepare_rows(rows, changes)?;
        Ok(session.summary())
    }
    pub fn finish_queue(&mut self, rows: Vec<i32>) -> Result<crate::ffi::BatchResult> {
        self.session
            .as_mut()
            .ok_or("Sin sesión")?
            .finish_queue(rows, self.batch.cancelled)
    }
    pub fn finish_job(&mut self, wait: bool) -> Result<String> {
        if !wait && self.job.as_ref().is_some_and(|j| !j.is_finished()) {
            return Ok(String::new());
        }
        let value = self
            .job
            .take()
            .ok_or("Sin tarea")?
            .join()
            .map_err(|_| "Fallo del proceso")??;
        self.update_rendered(&value)?;
        Ok(qa_rs::port::dump_unicode(&value))
    }
    // Reload a completed direct export only if the selected RAW actually
    // participated. Keep the existing linear frame for a cache hit.
    pub fn sync_direct(&mut self) -> Result<bool> {
        if self.image.is_none() || !is_raw(&self.path) || self.photo.dirty {
            return Err("La fotografía seleccionada ha cambiado".into());
        }
        let (updated, recipe) = Photo::open(
            &self.path,
            self.photo.root.clone(),
            self.photo.session.clone(),
            "",
            None,
        )?;
        if updated.original_hash != self.photo.original_hash
            || updated.previous != self.photo.previous
        {
            return Err("El original o la mochila han cambiado desde el revelado".into());
        }
        let mut recipe = updated.visible(&recipe);
        preview_controls(&mut recipe);
        let same = !self.transition.pending_input()
            && Path::new(&updated.space) == Path::new(&self.photo.space)
            && recipe.as_object().unwrap().iter().all(|(key, value)| {
                matches!(key.as_str(), "chart_reference" | "argyll_colprof_args")
                    || self.recipe[key] == *value
            });
        let settings = Settings::from_recipe(&recipe)?;
        if let Some(session) = self.session.as_mut() {
            session.reflect_camera_controls(&updated, &recipe);
        }
        self.history.clear();
        self.future.clear();
        self.photo = updated;
        self.recipe = recipe;
        self.settings = settings;
        Ok(same)
    }
    fn update_rendered(&mut self, value: &Value) -> Result<()> {
        if let Some(src) = value["source_raw"].as_str()
            && self.path == Path::new(src)
            && is_raw(&self.path)
        {
            let (updated, _) = Photo::open(
                &self.path,
                self.photo.root.clone(),
                self.photo.session.clone(),
                "",
                None,
            )?;
            self.photo.previous = updated.previous;
            self.photo.data = updated.data;
        }
        Ok(())
    }
    pub fn finish_row(&mut self, row: i32, output: &str, error: &str) -> Result<String> {
        self.session
            .as_mut()
            .ok_or("Sin sesión")?
            .finish_row(row as usize, output, error)
    }
    pub fn save_manifest(&self, folder: &str, entries: &str) -> Result<String> {
        let entries: Value = serde_json::from_str(entries).map_err(|e| e.to_string())?;
        crate::delivery::manifest(Path::new(folder), entries)
    }
    pub fn start_export(&mut self, path: &str) -> Result<()> {
        if self.export.is_some() {
            return Err("Ya hay una exportación en curso".into());
        }
        if self.image.is_none() {
            return Err("Sin archivo seleccionado".into());
        }
        let output = PathBuf::from(path);
        if !is_tiff(&output) {
            return Err("El destino debe ser un TIFF".into());
        }
        let input = self.path.clone();
        let recipe = self.recipe.clone();
        self.export = Some(thread::spawn(move || {
            export(&input, &recipe, &output, false)
                .map(|path| CompletedExport { path, saved: None })
        }));
        Ok(())
    }
    pub fn finish_export(&mut self, wait: bool) -> Result<String> {
        if !wait && self.export.as_ref().is_none_or(|job| !job.is_finished()) {
            return Ok(String::new());
        }
        let completed = self
            .export
            .take()
            .ok_or("No hay una exportación pendiente")?
            .join()
            .map_err(|_| "Error de exportación")??;
        if let Some((source, updated)) = completed.saved
            && self.path == source
            && self.photo.original_hash == updated.original_hash
        {
            self.photo.previous = updated.previous;
            self.photo.data["outputs"] = updated.data["outputs"].clone();
        }
        Ok(completed.path)
    }
    pub fn start_inspection(&mut self, kind: u8, proof: &str) -> Result<()> {
        if self.inspection.is_some() {
            return Err("Hay una consulta en curso".into());
        }
        if matches!(kind, 0 | 1 | 5) && self.image.is_none() {
            return Err("Sin archivo seleccionado".into());
        }
        let mut cli = native_cli()?;
        match kind {
            0 => cli.arg("metadata").arg(&self.path).arg("--no-c2pa"),
            1 if Path::new(proof).is_absolute() => cli
                .arg("verify-proof")
                .arg(proof)
                .arg(if is_tiff(&self.path) {
                    "--tiff"
                } else {
                    "--raw"
                })
                .arg(&self.path),
            1 => return Err("Seleccione un archivo ProbRAW Proof".into()),
            2 => cli.arg("check-display-profile"),
            3 => cli.arg("check-color-environment"),
            4 => cli.arg("check-tools"),
            5 => cli.arg("metadata").arg(&self.path),
            _ => return Err("Consulta desconocida".into()),
        };
        // Never inherit a caller's journal path for read-only operations.
        self.inspection = Some(thread::spawn(move || {
            let output = cli.output().map_err(|e| e.to_string())?;
            // A failed signature is an inspection result, not a transport error.
            if !output.status.success()
                && !(kind == 1 && output.status.code() == Some(2) && !output.stdout.is_empty())
            {
                return Err(String::from_utf8_lossy(&output.stderr).trim().to_owned());
            }
            let report: Value =
                serde_json::from_slice(&output.stdout).map_err(|e| e.to_string())?;
            if !report.is_object() {
                return Err("Respuesta de inspección inválida".into());
            }
            Ok(qa_rs::port::dump_unicode(&report))
        }));
        Ok(())
    }
    pub fn finish_inspection(&mut self, wait: bool) -> Result<String> {
        if !wait
            && self
                .inspection
                .as_ref()
                .is_none_or(|job| !job.is_finished())
        {
            return Ok(String::new());
        }
        self.inspection
            .take()
            .ok_or("No hay una consulta pendiente")?
            .join()
            .map_err(|_| "Error de inspección")?
    }
    pub fn chart(&self, it8: bool) -> Result<Vec<f64>> {
        self.require_source()?;
        let image = self.image.as_ref().ok_or("Sin archivo seleccionado")?;
        let grid = chart_rs::port::full_frame_grid(image, it8)?;
        let mut coords = vec![];
        for patch in grid["patches"].as_array().ok_or("Carta sin parches")? {
            for p in patch["sample_region"]
                .as_array()
                .ok_or("Parche sin región")?
            {
                coords.push(p["x"].as_f64().ok_or("Coordenada X inválida")?);
                coords.push(p["y"].as_f64().ok_or("Coordenada Y inválida")?);
            }
        }
        Ok(coords)
    }
}

impl Drop for Editor {
    fn drop(&mut self) {
        if let Some(job) = self.reading.take() {
            let _ = job.worker.join();
        }
        if let Some(job) = self.load.take() {
            let _ = job.join();
        }
        if let Some(job) = self.export.take() {
            let _ = job.join();
        }
        if let Some(job) = self.job.take() {
            let _ = job.join();
        }
        if let Some(job) = self.inspection.take() {
            let _ = job.join();
        }
    }
}

fn is_tiff(path: &Path) -> bool {
    raster::format(path) == Some(Format::Tiff)
}

pub(crate) fn native_cli() -> Result<Command> {
    let cli = match env::var_os("PROBRAW_NATIVE_CLI") {
        Some(path) => PathBuf::from(path),
        None => {
            let exe = env::current_exe().map_err(|e| e.to_string())?;
            let public = exe
                .file_stem()
                .is_some_and(|s| s.eq_ignore_ascii_case("probraw-ui"));
            let name = if public { "probraw" } else { "probraw-local" };
            exe.with_file_name(format!("{name}{}", env::consts::EXE_SUFFIX))
        }
    };
    if !cli.is_absolute() || !cli.is_file() {
        return Err(format!(
            "No se encontró {}. Configure PROBRAW_NATIVE_CLI con su ruta absoluta",
            cli.file_stem().unwrap_or_default().to_string_lossy()
        ));
    }
    let mut cmd = Command::new(cli);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x08000000);
    }
    cmd.env("PROBRAW_NATIVE_ONLY", "1")
        .env_remove("RUST_ANYTHING_FALLBACK_LOG")
        .env_remove("PROBRAW_DESKTOP_LINEAR")
        .env_remove("PROBRAW_DESKTOP_BATCH")
        .env_remove("RUST_ANYTHING_MODE")
        .env_remove("RUST_ANYTHING_UNIT_CORE")
        .env_remove("RUST_ANYTHING_UNIT_RAW");
    Ok(cmd)
}

fn check_selection(cancel: Option<&AtomicBool>) -> Result<()> {
    if cancel.is_some_and(|flag| flag.load(Ordering::Relaxed)) {
        Err("Selección sustituida".into())
    } else {
        Ok(())
    }
}

fn export(input: &Path, recipe: &Value, output: &Path, intermediate: bool) -> Result<String> {
    run_export(input, recipe, output, intermediate, None).map(|(path, _)| path)
}

fn run_export(
    input: &Path,
    recipe: &Value,
    output: &Path,
    intermediate: bool,
    cancel: Option<&AtomicBool>,
) -> Result<(String, bool)> {
    let mut cmd = native_cli()?;
    if intermediate && is_raw(input) {
        cmd.env("PROBRAW_DESKTOP_LINEAR", output);
    }
    let temp = tempfile::tempdir().map_err(|e| e.to_string())?;
    let snapshot = temp.path().join("ajustes.json");
    let log = temp.path().join("delegaciones.jsonl");
    native::save_recipe(recipe, &snapshot)?;
    cmd.env("RUST_ANYTHING_FALLBACK_LOG", &log)
        .arg("develop")
        .arg(input)
        .arg("--recipe")
        .arg(snapshot)
        .arg("--out")
        .arg(output);
    let run = if intermediate && let Some(flag) = cancel {
        // Only this throwaway linear preview can be interrupted. Files keep
        // both streams draining while the worker polls the child handle.
        let stdout = temp.path().join("stdout");
        let stderr = temp.path().join("stderr");
        check_selection(Some(flag))?;
        let mut child = cmd
            .stdin(std::process::Stdio::null())
            .stdout(fs::File::create(&stdout).map_err(|e| e.to_string())?)
            .stderr(fs::File::create(&stderr).map_err(|e| e.to_string())?)
            .spawn()
            .map_err(|e| e.to_string())?;
        loop {
            if flag.load(Ordering::Relaxed) {
                let _ = child.kill();
                let _ = child.wait();
                return Err("Selección sustituida".into());
            }
            match child.try_wait() {
                Ok(Some(status)) => {
                    break std::process::Output {
                        status,
                        stdout: fs::read(stdout).map_err(|e| e.to_string())?,
                        stderr: fs::read(stderr).map_err(|e| e.to_string())?,
                    };
                }
                Ok(None) => thread::sleep(std::time::Duration::from_millis(16)),
                Err(error) => {
                    let _ = child.kill();
                    let _ = child.wait();
                    return Err(error.to_string());
                }
            }
        }
    } else {
        cmd.output().map_err(|e| e.to_string())?
    };
    if run.status.code() == Some(125) || fs::metadata(&log).is_ok_and(|m| m.len() != 0) {
        return Err("El motor nativo no admite este archivo o esta receta".into());
    }
    if !run.status.success() {
        return Err(String::from_utf8_lossy(&run.stderr).trim().to_owned());
    }
    let response = crate::delivery::response(&run.stdout)?;
    let result = response["develop"]["output_tiff"]
        .as_str()
        .ok_or("El CLI no indicó el TIFF de salida")?;
    if !Path::new(result).is_file() {
        return Err("No se encontró el TIFF exportado".into());
    }
    let overview = response["develop"]["overview"] == true;
    if overview && (!intermediate || output.file_name().is_none_or(|n| n != "vista-lineal.tiff")) {
        return Err("Resolución reducida no válida para esta operación".into());
    }
    Ok((result.into(), overview))
}
impl Editor {
    pub fn set_block(&mut self, detail: bool, payload: &str) -> Result<()> {
        if self.image.is_none() || self.decoding() {
            return Err("Abra una imagen".into());
        }
        let key = if detail {
            "detail_adjustments"
        } else {
            "render_adjustments"
        };
        let data: Value = serde_json::from_str(payload).map_err(|e| e.to_string())?;
        if !data.is_object() {
            return Err("Ajustes no válidos".into());
        }
        if self.photo.data[key] != data {
            self.remember();
            self.photo.data[key] = data;
            samples::invalidate(&mut self.photo.data);
            self.photo.dirty = true;
        }
        Ok(())
    }
}
