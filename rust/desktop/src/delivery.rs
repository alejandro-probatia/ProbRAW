//! Final (profiled) TIFF and per-row exports. An intermediate from develop
//! is private until it has been tagged, signed and checked.
mod settings;
use crate::{
    editor::native_cli,
    photo::{Photo, is_raw},
};
use core_rs::port;
use proof_rs::port::export::{Export, Render, SigningConfig};
use serde_json::{Value, json};
use std::{
    fs,
    io::Write,
    path::{Path, PathBuf},
    process::Command,
};
type Result<T> = std::result::Result<T, String>;

/// Windows LibRaw writes an LF-terminated progress line before JSON for
/// precisely two algorithms. Do not accept arbitrary non-JSON text.
pub fn response(data: &[u8]) -> Result<Value> {
    let body = data
        .strip_prefix(b"DHT interpolating\n")
        .or_else(|| data.strip_prefix(b"AAHD interpolating\n"))
        .unwrap_or(data);
    serde_json::from_slice(body).map_err(|e| e.to_string())
}

pub fn invoke(cmd: &mut Command) -> Result<Value> {
    let output = cmd.output().map_err(|e| e.to_string())?;
    if !output.status.success() {
        return Err(String::from_utf8_lossy(&output.stderr).trim().to_owned());
    }
    response(&output.stdout)
}

fn setting(key: &str) -> Option<String> {
    if let Some(value) = crate::preferences::setting(key) {
        return Some(value);
    }
    ["PROBRAW", "NEXORAW"].iter().find_map(|prefix| {
        std::env::var(format!("{prefix}_{key}"))
            .ok()
            .filter(|v| !v.trim().is_empty())
    })
}
fn identity() -> Result<(PathBuf, Option<PathBuf>)> {
    if let Some(key) = setting("PROOF_KEY") {
        return Ok((key.into(), setting("PROOF_PUBLIC_KEY").map(Into::into)));
    }
    local_identity()
}
pub fn proof_directory() -> Result<PathBuf> {
    Ok(setting("HOME")
        .map(PathBuf::from)
        .or_else(|| std::env::home_dir().map(|p| p.join(".probraw")))
        .ok_or("No hay directorio para la identidad Proof")?
        .join("proof"))
}
fn local_identity() -> Result<(PathBuf, Option<PathBuf>)> {
    let root = proof_directory()?;
    static IDENTITY: std::sync::Mutex<()> = std::sync::Mutex::new(());
    let _guard = IDENTITY
        .lock()
        .map_err(|_| "Error al preparar la identidad Proof")?;
    let (secret, public) = proof_rs::port::ensure_local(&root)
        .map_err(|error| probraw_c2pa_io::credentials::local_proof_error(&root, error))?;
    Ok((secret, Some(public)))
}
pub(crate) fn proof_path(path: &Path) -> PathBuf {
    let mut raw = path.as_os_str().to_owned();
    raw.push(".probraw.proof.json");
    PathBuf::from(raw)
}
fn audit_path(path: &Path) -> PathBuf {
    path.parent()
        .unwrap_or(Path::new("."))
        .join("_linear_audit")
        .join(format!(
            "{}.scene_linear.tiff",
            path.file_stem().unwrap_or_default().to_string_lossy()
        ))
}

pub(crate) fn audit_requested(source: &Path) -> bool {
    is_raw(source) && std::env::var_os("PROBRAW_BATCH_AUDIT").is_some_and(|v| v == "1")
}
fn reservation_key(out: &Path) -> PathBuf {
    #[cfg(any(windows, target_os = "macos"))]
    return PathBuf::from(out.to_string_lossy().to_lowercase());
    #[cfg(not(any(windows, target_os = "macos")))]
    out.to_owned()
}
pub(crate) fn reserve(
    requested: &Path,
    audit: bool,
    reserved: &mut std::collections::HashSet<PathBuf>,
) -> Result<PathBuf> {
    let stem = requested
        .file_stem()
        .and_then(|s| s.to_str())
        .ok_or("Nombre no válido")?;
    let ext = requested
        .extension()
        .and_then(|s| s.to_str())
        .ok_or("Extensión no válida")?;
    if !matches!(ext.to_ascii_lowercase().as_str(), "tif" | "tiff") {
        return Err("El destino debe ser TIFF".into());
    }
    for i in 1..=9999 {
        let out = if i == 1 {
            requested.to_owned()
        } else {
            requested.with_file_name(format!("{stem}_v{i:03}.{ext}"))
        };
        if [out.clone(), proof_path(&out)]
            .into_iter()
            .chain(audit.then(|| audit_path(&out)))
            .all(|p| !p.is_symlink() && p.try_exists().is_ok_and(|exists| !exists))
            && reserved.insert(reservation_key(&out))
        {
            return Ok(out);
        }
    }
    Err("No hay un nombre libre para el TIFF".into())
}
fn stage(folder: &Path, bytes: &[u8]) -> Result<tempfile::NamedTempFile> {
    let mut f = tempfile::NamedTempFile::new_in(folder).map_err(|e| e.to_string())?;
    f.write_all(bytes)
        .and_then(|_| f.as_file().sync_all())
        .map_err(|e| e.to_string())?;
    Ok(f)
}
fn hash(file: &Path) -> Result<String> {
    port::sha256_file(file).map_err(|e| e.to_string())
}

pub(crate) struct BatchDelivery {
    pub apply: bool,
    pub has_image_recipe: bool,
    pub progress: std::sync::mpsc::Sender<u8>,
    pub ticket: Option<crate::session::checkpoint::Ticket>,
}

pub(crate) enum ExportMode {
    Single,
    Batch(BatchDelivery),
}

impl ExportMode {
    fn prepare(
        self,
        source: &Path,
        recipe: &Value,
        visible: &mut Value,
    ) -> (bool, Option<BatchDelivery>) {
        let raster = chart_rs::raster::format(source).is_some();
        let batch = match self {
            Self::Single => None,
            Self::Batch(b) => Some(b),
        };
        // The visible profile defines the output ICC. Its RAW curve must
        // never replace the actual transfer selected for encoded pixels.
        if raster {
            if batch.as_ref().is_none_or(|b| b.apply && b.has_image_recipe) {
                visible["tone_curve"] = recipe["tone_curve"].clone();
                visible["exposure_compensation"] = recipe["exposure_compensation"].clone();
            } else {
                // A plain batch passes the decoded image through unchanged.
                // Its signed record must not claim that a RAW curve ran.
                visible["tone_curve"] = json!("linear");
                visible["exposure_compensation"] = json!(0.0);
            }
        }
        (raster, batch)
    }
}

pub fn render(
    source: &Path,
    requested: &Path,
    photo: &mut Photo,
    recipe: &Value,
    mode: ExportMode,
    compression: &str,
    workers: i32,
) -> Result<Value> {
    // A single export always uses the current edits. A batch snapshots the
    // checkbox when it starts, including the setting in each proof.
    let mut visible = photo.visible(recipe);
    let (raster, batch_adjustments) = mode.prepare(source, recipe, &mut visible);
    let queue = batch_adjustments.is_some();
    let apply = batch_adjustments.as_ref().is_none_or(|batch| batch.apply);
    let advance = |n| {
        if let Some(batch) = &batch_adjustments {
            let _ = batch.progress.send(n);
        }
    };
    let source_hash = hash(source)?;
    if source_hash != photo.original_hash {
        return Err("Ha cambiado el original. Vuelva a abrir la imagen antes de exportar.".into());
    }
    // The original desktop writes one TIFF/Proof pair. Retain the additional
    // RAW audit and manifest as an opt-in, independent of CLI batch output.
    let audit_requested = queue && audit_requested(source);
    let out = if queue {
        requested.to_owned()
    } else {
        reserve(requested, false, &mut Default::default())?
    };
    let folder = out.parent().ok_or("Carpeta de salida no válida")?;
    let (mut profile, mode) = photo.profile()?;
    if !photo.root.as_os_str().is_empty() {
        profile = photo.sample_profile(&photo.root.to_string_lossy())?;
    }
    let profile_hash = hash(&profile)?;
    let icc = fs::read(&profile).map_err(|e| e.to_string())?;
    let color = lcms2::Profile::new_icc(&icc).map_err(|e| e.to_string())?;
    if color.color_space() != lcms2::ColorSpaceSignature::RgbData {
        return Err("Se necesita un ICC RGB".into());
    }
    if queue && mode.starts_with("standard_") {
        crate::photo::queue::normalize_output(&mut visible);
    }
    fs::create_dir_all(folder).map_err(|e| e.to_string())?;
    let temp = tempfile::tempdir_in(folder).map_err(|e| e.to_string())?;
    let snapshot = temp.path().join("ajustes.json");
    let result = temp.path().join("revelado.tiff");
    let audit = temp.path().join("lineal.tiff");
    // The filmstrip and queue read already-rendered samples. Running
    // the RAW recipe here would apply its output transfer curve a second time.
    let mut execution = None;
    let mut image = if raster {
        let mut source_image = chart_rs::raster::read(source)?;
        let settings = crate::ffi::Settings::from_recipe(&visible)?;
        if settings.curve != 0 || settings.exposure != 0.0 {
            let gain = 2_f64.powf(settings.exposure) as f32;
            let curve = settings.curve();
            for sample in &mut source_image.rgb {
                *sample = port::render_sample(*sample, gain, curve);
            }
        }
        let writer = include_str!(concat!(env!("OUT_DIR"), "/tiff-software.txt")).trim();
        source_image.software = (!writer.is_empty()).then(|| writer.to_owned());
        source_image
    } else {
        // LibRaw supplies integer samples. Preserve those values at the
        // process boundary, then apply exposure, curve and desktop controls
        // in floating point before a single final quantization.
        let mut decode = visible.clone();
        let tone = if is_raw(source)
            && let Ok(options) = crate::ffi::Settings::from_recipe(&visible)
        {
            decode["exposure_compensation"] = json!(0.0);
            decode["tone_curve"] = json!("linear");
            Some((2_f64.powf(options.exposure) as f32, options.curve()))
        } else {
            None
        };
        recipe_rs::port::native::save_recipe(&decode, &snapshot)?;
        let mut command = native_cli()?;
        if queue {
            command.env("PROBRAW_DESKTOP_BATCH", "1");
        }
        if tone.is_some() {
            command.env("PROBRAW_DESKTOP_LINEAR", &result);
        }
        command
            .arg("develop")
            .arg(source)
            .arg("--recipe")
            .arg(snapshot)
            .arg("--out")
            .arg(&result);
        if audit_requested {
            command.arg("--audit-linear").arg(&audit);
        }
        let report = invoke(&mut command).map_err(|error| {
            if queue {
                error.strip_prefix("ERROR: ").unwrap_or(&error).to_owned()
            } else {
                error
            }
        })?;
        execution = report["develop"].get("libraw_execution").cloned();
        let mut decoded = port::read_tiff(&result)?;
        if let Some((gain, curve)) = tone {
            for value in &mut decoded.rgb {
                *value = port::render_sample(*value, gain, curve);
            }
        }
        decoded
    };
    advance(35);
    let saved = &photo.data["render_adjustments"];
    let mut resolved = settings::geometry(if apply { saved } else { &Value::Null });
    if apply && saved["geometry"].is_object() {
        crate::geometry::resolve(&mut resolved, image.width, image.height)?;
        photo.data["render_adjustments"]["geometry"] = settings::sidecar_geometry(&resolved);
    }
    let controls = &photo.data["render_adjustments"];
    let geometry = &resolved;
    if apply {
        if let Some(adjust) = crate::adjustments::Adjust::read(&photo.data) {
            adjust.apply(&mut image.rgb, image.width as usize);
        }
        crate::geometry::apply(&mut image, geometry)?;
    }
    advance(70);
    let software = image
        .software
        .as_deref()
        .ok_or("Falta identificación del escritor TIFF")?;
    let compression = port::tiff_compression_for_metadata(Some(compression.into()))?;
    let explicit = (workers > 0).then_some(workers);
    let limit = port::resolve_tiff_maxworkers(explicit, Some(compression.clone()))?;
    // The single-output context retains a manual value even when there
    // are no compressed strips. The batch context uses the resolved count.
    let recorded = limit.or_else(|| (!queue).then_some(explicit.map(|n| n as usize)).flatten());
    let mut file = stage(
        folder,
        &port::tiff16_with_workers(
            &image,
            Some(&icc),
            Some(compression.clone()),
            software,
            Some(probraw_jpeg12::encode),
            limit,
        )
        .map_err(|e| e.to_string())?,
    )?;
    drop(image);
    let raw = invoke(native_cli()?.arg("raw-info").arg(source))?;
    let render = Render {
        recipe: &visible,
        profile_path: Some(&profile),
        color_management_mode: &mode,
    };
    let linear = audit_path(&out);
    let mut context = json!({
        "entrypoint":if queue{"gui_batch_develop"}else{"gui_single_develop"},
        "geometry":geometry,"tiff_compression":compression,
        "tiff_maxworkers":recorded,
    });
    if queue {
        if audit_requested {
            context["linear_audit_tiff"] = json!(linear);
        }
        context["apply_adjustments"] = json!(apply);
    }
    let adjustments = settings::render(controls, geometry, apply);
    let detail = settings::detail(&photo.data["detail_adjustments"], apply);
    if let Some(record) = &execution {
        context["libraw_execution"] = record.clone();
    }
    let settings = render.settings(Some(&detail), Some(&adjustments), Some(&context))?;
    let c2pa = crate::preferences::c2pa(photo)?;
    // The standalone Windows distribution carries its own pinned SDK.
    // Installing a Python package cannot repair it. Never downgrade a signed job.
    #[cfg(all(windows, feature = "standalone"))]
    if c2pa.is_some() && probraw_c2pa_io::installed_sdk(crate::preferences::inventory()).is_none() {
        return Err(
            "C2PA no disponible. Extraiga de nuevo el ZIP completo o reinstale ProbRAW para recuperar c2pa\\c2pa_c.dll. Después, reinicie la aplicación.".into(),
        );
    }
    let status = probraw_c2pa_io::sign(
        crate::preferences::inventory(),
        c2pa.as_ref(),
        probraw_c2pa_io::Asset {
            source,
            output: &out,
            metadata: &raw,
            settings: &settings,
        },
        &mut file,
    )?;
    file.as_file().sync_all().map_err(|e| e.to_string())?;
    let embedded = status["embedded"] == true;
    let tiff_hash = hash(file.path())?;
    if embedded && status["output_sha256_after_signing"] != tiff_hash {
        return Err("El TIFF cambió durante la firma C2PA".into());
    }
    let mut entry = json!({"source_raw":source,"source_sha256":source_hash,"output_tiff":out,
        "output_sha256":tiff_hash,"profile_path":profile,"color_management_mode":mode,
        "output_color_space":visible["output_space"],"c2pa_embedded":embedded});
    if let Some(record) = &execution {
        entry["libraw_execution"] = record.clone();
    }
    let mut pending = vec![];
    let (secret, public) = identity()?;
    let pass = setting("PROOF_KEY_PASSPHRASE");
    let signer = setting("PROOF_SIGNER_NAME");
    let id = if crate::preferences::setting("PROOF_KEY").is_some() {
        if !photo.root.as_os_str().is_empty() {
            Some(photo.root.to_string_lossy().into_owned())
        } else {
            (!photo.session.is_empty()).then(|| photo.session.clone())
        }
    } else {
        setting("PROOF_SIGNER_ID")
    };
    let config = SigningConfig {
        private_key_path: &secret,
        public_key_path: public.as_deref(),
        key_passphrase: pass.as_deref(),
        signer_name: signer.as_deref().unwrap_or("ProbRAW local signer"),
        signer_id: id.as_deref(),
    };
    let proof = Export {
        source_raw: source,
        output_tiff: &out,
        raw_metadata: &raw,
        render,
        render_settings: &settings,
        c2pa_status: Some(&status),
        c2pa_embedded: embedded,
        software_version: env!("CARGO_PKG_VERSION"),
        generated_at_utc: &chrono::Utc::now().to_rfc3339_opts(chrono::SecondsFormat::Secs, true),
    }
    .prepare(&config, None, Some(file.path()))
    .map_err(|error| {
        probraw_c2pa_io::credentials::proof_error(
            config.private_key_path,
            config.public_key_path,
            config.key_passphrase,
            &error,
        )
        .unwrap_or(error)
    })?;
    if proof.result["raw_sha256"] != source_hash || proof.result["output_tiff_sha256"] != tiff_hash
    {
        return Err("El archivo cambió durante la firma".into());
    }
    entry["proof_path"] = json!(proof.path);
    entry["proof_sha256"] = proof.result["proof_sha256"].clone();
    pending.push((proof.path, stage(folder, proof.body.as_bytes())?));
    if audit_requested {
        let audit_folder = linear.parent().ok_or("Sin directorio de auditoría")?;
        if audit_folder.is_symlink() {
            return Err("El directorio de auditoría está enlazado".into());
        }
        fs::create_dir_all(audit_folder).map_err(|e| e.to_string())?;
        entry["linear_audit_tiff"] = json!(linear);
        let mut f = tempfile::NamedTempFile::new_in(audit_folder).map_err(|e| e.to_string())?;
        std::io::copy(
            &mut fs::File::open(&audit).map_err(|e| e.to_string())?,
            &mut f,
        )
        .map_err(|e| e.to_string())?;
        f.as_file().sync_all().map_err(|e| e.to_string())?;
        pending.push((linear, f));
    }
    if hash(source)? != source_hash || hash(&profile)? != profile_hash {
        return Err("Cambió el original o el ICC durante la exportación".into());
    }
    // Never overwrite a racing writer. Only expose the final TIFF after its auxiliaries.
    if let Some(ticket) = batch_adjustments.as_ref().and_then(|b| b.ticket.as_ref()) {
        // Publish the recovery record in the same rollback scope as Proof.
        let body = ticket.encode(&entry)?;
        let dir = ticket
            .path
            .parent()
            .ok_or("Falta la carpeta de recuperación")?;
        pending.push((ticket.path.clone(), stage(dir, &body)?));
    }
    pending.push((out.clone(), file));
    let mut created = Vec::new();
    let publish = (|| -> Result<()> {
        for (path, f) in pending {
            let digest = if path == out {
                tiff_hash.clone()
            } else {
                hash(f.path())?
            };
            f.persist_noclobber(&path).map_err(|e| e.to_string())?;
            created.push((path, digest));
        }
        if is_raw(source) {
            let proof_path = proof_path(&out);
            photo.save_export(
                source,
                &visible,
                (&out, &proof_path),
                (&profile, &mode),
                queue.then_some(apply),
                execution.as_ref(),
            )?;
        }
        Ok(())
    })();
    if let Err(err) = publish {
        for (p, digest) in created {
            if !p.is_symlink() && hash(&p).is_ok_and(|h| h == digest) {
                let _ = fs::remove_file(p);
            }
        }
        return Err(err);
    }
    Ok(entry)
}
pub fn manifest(folder: &Path, entries: Value) -> Result<String> {
    let target = port::versioned_output_path(&folder.join("batch_manifest.json"), "_v", 3)
        .map_err(|e| e.to_string())?;
    let data = qa_rs::port::dump_unicode(
        &json!({"software_version":env!("CARGO_PKG_VERSION"),"entries":entries}),
    );
    stage(folder, data.as_bytes())?
        .persist_noclobber(&target)
        .map_err(|e| e.to_string())?;
    Ok(target.to_string_lossy().into_owned())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn raster_exports_use_the_visible_controls_and_keep_the_icc() {
        let photo = Photo {
            space: "ProPhoto RGB".into(),
            ..Default::default()
        };
        for curve in ["linear", "srgb", "gamma:2.2"] {
            let recipe = json!({"tone_curve":curve,"exposure_compensation":1.5});
            for file in ["source.tiff", "source.png", "source.jpg"] {
                let mut visible = photo.visible(&recipe);
                assert!(
                    ExportMode::Single
                        .prepare(Path::new(file), &recipe, &mut visible)
                        .0
                );
                assert_eq!(visible["tone_curve"], curve);
                assert_eq!(visible["exposure_compensation"], 1.5);
                assert_eq!(visible["output_space"], "prophoto_rgb");
            }
        }
        let recipe = json!({"tone_curve":"linear","exposure_compensation":0.0});
        let mut visible = photo.visible(&recipe);
        assert!(
            !ExportMode::Single
                .prepare(Path::new("source.dng"), &recipe, &mut visible)
                .0
        );
        assert_eq!(visible["tone_curve"], "gamma:1.8");
    }

    #[test]
    fn raster_batch_proof_records_only_the_tone_actually_applied() {
        let recipe = json!({"tone_curve":"srgb","exposure_compensation":-1.0});
        for apply in [false, true] {
            for has_image_recipe in [false, true] {
                let mode = ExportMode::Batch(BatchDelivery {
                    progress: std::sync::mpsc::channel().0,
                    apply,
                    has_image_recipe,
                    ticket: None,
                });
                let mut visible = json!({"tone_curve":"gamma:1.8","exposure_compensation":0.0});
                let (raster, job) = mode.prepare(Path::new("source.tiff"), &recipe, &mut visible);
                assert!(raster && job.is_some());
                if has_image_recipe && apply {
                    assert_eq!(visible, recipe);
                } else {
                    assert_eq!(visible["tone_curve"], "linear");
                    assert_eq!(visible["exposure_compensation"], 0.);
                }
            }
        }
    }
}
