//! Interchange with the original v4 demosaic cache. These are linear RGB
//! samples, before the exposure, curve, output encoding or chart measurements.
use crate::libraw::{Decoded, Engine};
use core_rs::port::{Raster, sha256_file};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::{
    fs,
    io::{self, BufReader, BufWriter, Read, Write},
    path::{Path, PathBuf},
    sync::Mutex,
    time::{Duration, Instant, SystemTime},
};

fn session(path: &Path) -> Option<PathBuf> {
    let path = std::path::absolute(path).ok()?;
    let path = path.canonicalize().unwrap_or(path);
    for p in path.ancestors() {
        if p.join("00_configuraciones").exists()
            && (p.join("01_ORG").exists() || p.join("02_DRV").exists())
        {
            return Some(p.to_owned());
        }
        if matches!(
            p.file_name().and_then(|v| v.to_str()),
            Some("01_ORG" | "02_DRV")
        ) && p.parent()?.exists()
        {
            return Some(p.parent()?.to_owned());
        }
    }
    None
}

pub struct Cache {
    root: PathBuf,
    pruned: Mutex<Option<Instant>>,
}

impl Cache {
    pub fn new(path: &Path) -> Self {
        Self {
            root: path.join("demosaic"),
            pruned: Mutex::new(None),
        }
    }
    pub fn batch(
        recipe: &Value,
        configured: Option<&Path>,
        input: &Path,
        output: &Path,
    ) -> Result<Option<Self>, String> {
        if recipe["use_cache"] != true {
            return Ok(None);
        }
        let home = || std::env::home_dir().ok_or("No se pudo determinar el directorio personal");
        let dir = if let Some(dir) = configured {
            match dir.strip_prefix("~") {
                Ok(relative) => home()?.join(relative),
                Err(_) => dir.to_owned(),
            }
        } else if let Some(base) = session(input).or_else(|| session(output)) {
            base.join("00_configuraciones/cache")
        } else {
            home()?.join(".probraw/cache")
        };
        if let Err(e) = fs::create_dir_all(&dir) {
            let text = e.to_string();
            #[cfg(windows)]
            if let Some(code) = e.raw_os_error() {
                let message = text
                    .split(" (os error ")
                    .next()
                    .unwrap_or(&text)
                    .trim_end_matches('.');
                let path = core_rs::port::quoted(&dir.to_string_lossy());
                return Err(format!("[WinError {code}] {message}: {path}"));
            }
            let reason = qa_rs::port::os_error(&dir, e);
            let error = serde_json::from_str::<Value>(&reason).unwrap_or_default();
            return Err(error["$error"]["message"]
                .as_str()
                .unwrap_or(&text)
                .to_owned());
        }
        Ok(Some(Self::new(&dir)))
    }

    fn locations(
        &self,
        path: &Path,
        recipe: &Value,
        color: i32,
        sha: Option<&str>,
    ) -> Option<Vec<(Engine, PathBuf)>> {
        let space = match color {
            0 => "camera_raw",
            1 => "srgb",
            2 => "adobe_rgb",
            4 => "prophoto_rgb",
            _ => return None,
        };
        let env = crate::tools::inventory();
        let mut payload = json!({
            "schema":"probraw-demosaic-cache-v4",
            "name":path.file_name()?.to_str()?,
            "size":path.metadata().ok()?.len(),
            "sha256":match sha { Some(s)=>s.to_owned(), None=>sha256_file(path).ok()? },
            "output_color_space":space,
            "rawpy":env["rawpy_version"],
            "libraw":env["libraw_version"],
            "flags":env["rawpy_flags"],
        });
        // Only sensor settings affect a decode. Keep the float casts even
        // for integer literals, as they are part of the serialized cache key.
        for key in [
            "raw_developer",
            "demosaic_algorithm",
            "demosaic_edge_quality",
            "false_color_suppression_steps",
            "four_color_rgb",
            "libraw_auto_bright",
            "libraw_highlight_mode",
            "libraw_no_auto_scale",
            "white_balance_mode",
            "black_level_mode",
        ] {
            payload[key] = recipe.get(key)?.clone();
        }
        for key in [
            "libraw_auto_bright_thr",
            "libraw_adjust_maximum_thr",
            "libraw_bright",
            "libraw_exp_shift",
            "libraw_exp_preserve_highlights",
            "libraw_gamma_power",
            "libraw_gamma_slope",
            "libraw_chromatic_aberration_red",
            "libraw_chromatic_aberration_blue",
        ] {
            payload[key] = json!(recipe[key].as_f64()?);
        }
        payload["wb_multipliers"] = json!(
            recipe["wb_multipliers"]
                .as_array()
                .into_iter()
                .flatten()
                .map(crate::white_balance::multiplier)
                .collect::<Option<Vec<_>>>()?
        );
        // The old Windows standard-space key did not distinguish between
        // cameras decoded by 0.18.7 and either form of calibration recovery.
        // Separate those keys, keeping camera-space and Linux caches unchanged.
        let routes: &[Engine] = if cfg!(windows) && color != 0 {
            &[Engine::Primary, Engine::NewDecoder, Engine::ImportedMatrix]
        } else {
            &[Engine::Primary]
        };
        routes
            .iter()
            .map(|&engine| {
                if routes.len() > 1 {
                    payload["color_calibration"] = json!(match engine {
                        Engine::Primary => "primary-v2",
                        Engine::ImportedMatrix => "libraw-0.18.7-matrix-0.22.2-v2",
                        Engine::NewDecoder => "libraw-0.22.2-v2",
                    });
                }
                let key = format!(
                    "{:x}",
                    Sha256::digest(probraw_canonical::compact(&payload, true))
                );
                let dest = self.root.join(&key[..2]).join(format!("{key}.npy"));
                (!dest.ancestors().any(Path::is_symlink)).then_some((engine, dest))
            })
            .collect()
    }

    // Cache failures must not turn a valid RAW into a failed export.
    pub fn resolve(
        &self,
        path: &Path,
        recipe: &Value,
        color: i32,
        sha: Option<&str>,
        decode: impl FnOnce() -> Option<Result<Decoded, String>>,
    ) -> Option<Result<Decoded, String>> {
        let Some(slots) = self.locations(path, recipe, color, sha) else {
            return decode();
        };
        for (engine, file) in &slots {
            if let Some(image) = load(file) {
                return Some(Ok(Decoded {
                    image,
                    engine: *engine,
                    cached: true,
                }));
            }
        }
        let result = decode()?;
        if let Ok(frame) = &result
            && let Some((_, file)) = slots.iter().find(|(engine, _)| *engine == frame.engine)
        {
            let _ = save(file, &frame.image);
            self.prune();
        }
        Some(result)
    }

    fn prune(&self) {
        // The reference initializes the last-prune timestamp to zero on
        // the monotonic system clock, including on a freshly booted VM.
        if !pruning_started() {
            return;
        }
        let Ok(mut last) = self.pruned.lock() else {
            return;
        };
        if last.is_some_and(|t| t.elapsed() < Duration::from_secs(120)) {
            return;
        }
        *last = Some(Instant::now());
        drop(last);
        let gb = std::env::var("PROBRAW_DEMOSAIC_CACHE_MAX_GB")
            .ok()
            .and_then(|s| s.trim().parse::<f64>().ok())
            .unwrap_or(5.0);
        let limit = (gb * 1073741824.) as u64;
        if limit > 0 {
            prune(&self.root, limit);
        }
    }
}

#[cfg(unix)]
fn pruning_started() -> bool {
    rustix::time::clock_gettime(rustix::time::ClockId::Monotonic).tv_sec >= 120
}
#[cfg(windows)]
fn pruning_started() -> bool {
    // SAFETY: GetTickCount64 takes no pointers or application state.
    unsafe { windows_sys::Win32::System::SystemInformation::GetTickCount64() >= 120_000 }
}

fn header(width: u32, height: u32) -> [u8; 128] {
    let shape =
        format!("{{'descr': '<f4', 'fortran_order': False, 'shape': ({height}, {width}, 3), }}");
    let mut result = [b' '; 128];
    result[..10].copy_from_slice(b"\x93NUMPY\x01\x00\x76\x00");
    result[10..10 + shape.len()].copy_from_slice(shape.as_bytes());
    result[127] = b'\n';
    result
}

fn load(path: &Path) -> Option<Raster> {
    if !path.is_file() {
        return None;
    }
    let file = fs::File::open(path).ok()?;
    let mut reader = BufReader::new(&file);
    let mut head = [0; 128];
    reader.read_exact(&mut head).ok()?;
    let shape = std::str::from_utf8(&head[10..])
        .ok()?
        .split_once("'shape': (")?
        .1;
    let (h, w) = shape.split_once(", 3),")?.0.split_once(", ")?;
    let (height, width) = (h.parse::<u32>().ok()?, w.parse::<u32>().ok()?);
    if head != header(width, height) || width == 0 || height == 0 {
        return None;
    }
    let n = (height as usize)
        .checked_mul(width as usize)?
        .checked_mul(3)?;
    let size = n.checked_mul(4)?.checked_add(128)?;
    if size as u64 != file.metadata().ok()?.len() {
        return None;
    }
    let mut rgb = Vec::new();
    rgb.try_reserve_exact(n).ok()?;
    let mut block = [0u8; 32768];
    while rgb.len() < n {
        let bytes = ((n - rgb.len()) * 4).min(block.len());
        reader.read_exact(&mut block[..bytes]).ok()?;
        rgb.extend(
            block[..bytes]
                .chunks_exact(4)
                .map(|p| f32::from_le_bytes(p.try_into().unwrap())),
        );
    }
    if let Ok(f) = fs::OpenOptions::new().write(true).open(path) {
        let now = SystemTime::now();
        let _ = f.set_times(fs::FileTimes::new().set_accessed(now).set_modified(now));
    }
    Some(Raster {
        width,
        height,
        rgb,
        icc: None,
        software: None,
    })
}

fn save(path: &Path, image: &Raster) -> io::Result<()> {
    let parent = path.parent().ok_or(io::ErrorKind::InvalidInput)?;
    fs::create_dir_all(parent)?;
    let mut temp = tempfile::Builder::new()
        .suffix(".tmp")
        .tempfile_in(parent)?;
    {
        let mut writer = BufWriter::with_capacity(1 << 18, &mut temp);
        writer.write_all(&header(image.width, image.height))?;
        let mut block = [0u8; 32768];
        for samples in image.rgb.chunks(block.len() / 4) {
            for (dst, sample) in block.chunks_exact_mut(4).zip(samples) {
                dst.copy_from_slice(&sample.to_le_bytes());
            }
            writer.write_all(&block[..samples.len() * 4])?;
        }
        writer.flush()?;
    }
    #[cfg(windows)]
    {
        // Another reader or a competing replace can briefly block MoveFileEx.
        // Retry only the atomic rename, preserving the completed temporary file.
        for ms in [1, 2, 4, 8, 16, 32, 64] {
            match temp.persist(path) {
                Ok(_) => return Ok(()),
                Err(err) if matches!(err.error.raw_os_error(), Some(5 | 32 | 33)) => {
                    temp = err.file;
                    std::thread::sleep(Duration::from_millis(ms));
                }
                Err(err) => return Err(err.error),
            }
        }
    }
    temp.persist(path)?;
    Ok(())
}

fn prune(root: &Path, limit: u64) {
    // Never delete arbitrary NumPy data from a caller-selected folder.
    let mut candidates = Vec::new();
    let mut total = 0u64;
    let Ok(items) = fs::read_dir(root) else {
        return;
    };
    for bucket in items.flatten() {
        if !bucket.file_type().is_ok_and(|t| t.is_dir()) {
            continue;
        }
        let prefix = bucket.file_name();
        let Some(prefix) = prefix.to_str().filter(|s| s.len() == 2) else {
            continue;
        };
        let Ok(files) = bucket.path().read_dir() else {
            continue;
        };
        for file in files.flatten() {
            let name = file.file_name();
            let Some(stem) = name.to_str().and_then(|s| s.strip_suffix(".npy")) else {
                continue;
            };
            if stem.len() != 64
                || !stem.starts_with(prefix)
                || !stem.bytes().all(|c| c.is_ascii_hexdigit())
            {
                continue;
            }
            let Ok(info) = file.metadata() else { continue };
            if !info.is_file() || info.is_symlink() {
                continue;
            }
            let Ok(time) = info.accessed() else { continue };
            candidates.push((time, info.len(), file.path()));
            total = total.saturating_add(info.len());
        }
    }
    if total <= limit {
        return;
    }
    candidates.sort_by_key(|item| item.0);
    for (_, size, path) in candidates {
        if fs::remove_file(path).is_ok() {
            total = total.saturating_sub(size)
        }
        if total <= limit {
            break;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn tiny() -> Raster {
        Raster {
            width: 2,
            height: 1,
            rgb: vec![0., 0.125, 0.5, 0.75, 0.99, 1.],
            icc: None,
            software: None,
        }
    }

    #[test]
    fn decoder_and_matrix_source_are_not_interchangeable() {
        let mut frame = Decoded {
            image: tiny(),
            engine: Engine::Primary,
            cached: false,
        };
        assert!(frame.execution(None).is_none());
        frame.engine = Engine::NewDecoder;
        let modern = frame.execution(None).unwrap();
        assert_eq!(modern["demosaic"], "0.22.2");
        assert_eq!(modern["color_conversion"], "0.22.2");
        assert_eq!(modern["camera_coefficients"], "0.22.2");
        assert!(modern.get("linear_audit").is_none());
        frame.engine = Engine::ImportedMatrix;
        frame.cached = true;
        assert_eq!(
            frame.execution(Some(false)).unwrap(),
            json!({
                "reason":"missing_camera_matrix",
                "demosaic":"0.18.7",
                "color_conversion":"0.18.7",
                "camera_coefficients":"0.22.2",
                "from_cache":true,
                "linear_audit":{"demosaic":"0.18.7","from_cache":false}
            })
        );
    }

    #[test]
    fn cache_hits_retain_the_decoder_and_do_not_cross_output_spaces() {
        let work = tempfile::tempdir().unwrap();
        let source = work.path().join("input.nef");
        fs::write(&source, b"fixture").unwrap();
        let recipe = recipe_rs::port::native::defaults();
        let cache = Cache::new(work.path());
        let slots = cache.locations(&source, &recipe, 4, None).unwrap();
        assert_eq!(slots.len(), if cfg!(windows) { 3 } else { 1 });
        assert_eq!(cache.locations(&source, &recipe, 0, None).unwrap().len(), 1);
        for (engine, file) in slots {
            let frame = cache
                .resolve(&source, &recipe, 4, None, || {
                    Some(Ok(Decoded {
                        image: tiny(),
                        engine,
                        cached: false,
                    }))
                })
                .unwrap()
                .unwrap();
            assert!(!frame.cached);
            assert!(file.is_file());
            let hit = cache
                .resolve(&source, &recipe, 4, None, || {
                    panic!("decoder called on a hit")
                })
                .unwrap()
                .unwrap();
            assert!(hit.cached);
            assert_eq!(hit.engine, engine);
            assert_eq!(hit.image.rgb, tiny().rgb);
            assert!(cache.resolve(&source, &recipe, 0, None, || None).is_none());
            assert!(cache.resolve(&source, &recipe, 1, None, || None).is_none());
            fs::remove_file(file).unwrap();
        }
    }

    #[test]
    fn header_and_payload_must_agree_before_allocating() {
        let dir = tempfile::tempdir().unwrap();
        let file = dir.path().join("x.npy");
        save(&file, &tiny()).unwrap();
        assert_eq!(load(&file).unwrap().rgb, tiny().rgb);
        for invalid in [header(u32::MAX, u32::MAX), header(0, 0), header(2, 1)] {
            fs::write(&file, invalid).unwrap();
            assert!(load(&file).is_none());
        }
    }

    #[test]
    fn remove_the_oldest_cache_entry_and_leave_other_arrays_alone() {
        let root = tempfile::tempdir().unwrap();
        let old = root
            .path()
            .join("01")
            .join(format!("01{}.npy", "0".repeat(62)));
        let new = root
            .path()
            .join("b4")
            .join(format!("b4{}.npy", "0".repeat(62)));
        for f in [&old, &new] {
            save(f, &tiny()).unwrap()
        }
        let unrelated = root.path().join("01/reference.npy");
        fs::write(&unrelated, b"outside the cache").unwrap();
        let old_time = SystemTime::UNIX_EPOCH + Duration::from_secs(946684800);
        fs::OpenOptions::new()
            .write(true)
            .open(&old)
            .unwrap()
            .set_times(fs::FileTimes::new().set_accessed(old_time))
            .unwrap();
        prune(root.path(), new.metadata().unwrap().len());
        assert!(!old.exists());
        assert_eq!(load(&new).unwrap().rgb, tiny().rgb);
        assert_eq!(fs::read(unrelated).unwrap(), b"outside the cache");
    }

    #[test]
    fn concurrent_publication_is_atomic_and_leaves_no_temporary_files() {
        let dir = tempfile::tempdir().unwrap();
        let file = dir.path().join("image.npy");
        std::thread::scope(|s| {
            for _ in 0..4 {
                s.spawn(|| {
                    let data = tiny();
                    for _ in 0..3 {
                        save(&file, &data).unwrap();
                        assert_eq!(load(&file).unwrap().rgb, data.rgb);
                    }
                });
            }
        });
        assert_eq!(dir.path().read_dir().unwrap().count(), 1);
    }
}
