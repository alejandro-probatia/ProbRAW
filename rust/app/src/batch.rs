//! RAW, TIFF, PNG and JPEG batches with a session or standard ICC and local Proof key.
//! Hold the output and source directories through publication. Never delegate
//! after starting a timestamp request or publishing the batch.
mod history;
mod locks;
mod pending;
mod workers;
use crate::{
    cli, develop,
    publication::{self, Staged},
};
use core_rs::port;
use pending::Pending;
use probraw_c2pa_io::{Asset, Config, credentials};
use proof_rs::port::export::{Export, Render, SigningConfig};
use qa_rs::port::dump;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::sync::atomic::{AtomicBool, Ordering};
use std::{
    collections::{BTreeMap, HashSet},
    ffi::OsString,
    fs, io,
    path::{Path, PathBuf},
    process::ExitCode,
};

const OPTIONS: &[&str] = &[
    "--recipe",
    "--profile",
    "--out",
    "--cache-dir",
    "--c2pa-cert",
    "--c2pa-key",
    "--c2pa-alg",
    "--c2pa-timestamp-url",
    "--c2pa-signer-name",
    "--c2pa-technical-manifest",
    "--proof-key",
    "--proof-public-key",
    "--proof-key-passphrase",
    "--proof-signer-name",
    "--proof-signer-id",
    "--session-id",
    "--workers",
    "--tiff-workers",
    "--tiff-compression",
];
const FLAGS: &[&str] = &["--c2pa-sign", "--no-c2pa"];

pub(crate) fn selection(input: &Path) -> Option<Vec<PathBuf>> {
    let mut images = vec![];
    let mut raws = vec![];
    for file in fs::read_dir(input).ok()? {
        let entry = file.ok()?.path();
        if !entry.is_file() {
            continue;
        }
        match entry
            .extension()
            .and_then(|v| v.to_str())
            .unwrap_or_default()
            .to_ascii_lowercase()
            .as_str()
        {
            "raw" | "cr2" | "cr3" | "nef" | "arw" | "dng" | "raf" | "rw2" | "orf" | "pef" => {
                raws.push(entry);
            }
            "tif" | "tiff" | "png" | "jpg" | "jpeg" => images.push(entry),
            _ => {}
        }
    }
    let mut selected = if raws.is_empty() { images } else { raws };
    selected.sort_by_cached_key(|p| {
        let s = p.to_string_lossy();
        if cfg!(windows) {
            s.to_lowercase()
        } else {
            s.to_string()
        }
    });
    Some(selected)
}

fn configured(key: &str) -> Option<String> {
    ["PROBRAW", "NEXORAW"].iter().find_map(|prefix| {
        std::env::var(format!("{prefix}_{key}"))
            .ok()
            .filter(|v| !v.trim().is_empty())
    })
}
fn expand(value: String) -> Option<PathBuf> {
    let path = PathBuf::from(value);
    if let Ok(relative) = path.strip_prefix("~") {
        Some(std::env::home_dir()?.join(relative))
    } else if path.to_string_lossy().starts_with('~') {
        None
    } else {
        Some(path)
    }
}

pub(crate) fn home() -> Option<PathBuf> {
    match configured("HOME") {
        Some(v) => expand(v),
        None => Some(std::env::home_dir()?.join(".probraw")),
    }
}

fn default_identity(opts: &mut BTreeMap<&str, PathBuf>) -> Option<Result<(), String>> {
    // Without an explicit --proof-key the reference takes every field of
    // the signing configuration from the environment, including signer ID.
    for name in [
        "--proof-key-passphrase",
        "--proof-public-key",
        "--proof-signer-name",
        "--proof-signer-id",
    ] {
        opts.remove(name);
    }
    for (key, name) in [
        ("PROOF_SIGNER_NAME", "--proof-signer-name"),
        ("PROOF_SIGNER_ID", "--proof-signer-id"),
    ] {
        if let Some(value) = configured(key) {
            opts.insert(name, value.into());
        }
    }
    if let Some(key) = configured("PROOF_KEY") {
        opts.insert("--proof-key", expand(key)?);
        if let Some(value) = configured("PROOF_PUBLIC_KEY") {
            opts.insert("--proof-public-key", expand(value)?);
        }
        if let Some(value) = configured("PROOF_KEY_PASSPHRASE") {
            opts.insert("--proof-key-passphrase", value.into());
        }
    } else {
        let home = home()?;
        let dir = home.join("proof");
        // The two PEM files constitute one identity. A second CLI must not
        // observe the interval between their creation and report a partial key.
        let _identity = match fs::create_dir_all(&dir).and_then(|_| locks::acquire(&[&dir])) {
            Ok(guard) => guard,
            Err(error) => return Some(Err(error.to_string())),
        };
        let (secret, public) = match proof_rs::port::ensure_local(&dir) {
            Ok(paths) => paths,
            Err(error) => return Some(Err(credentials::local_proof_error(&dir, error))),
        };
        opts.insert("--proof-key", secret);
        opts.insert("--proof-public-key", public);
    }
    opts.remove("--session-id");
    Some(Ok(()))
}

fn space_error(recipe: &Value, has_profile: bool) -> Option<String> {
    let space = recipe["output_space"].as_str()?;
    let standard = raw_rs::port::canonical_standard_output_space(Some(space.to_owned())).ok()?;
    if standard.is_some() {
        return (recipe["output_linear"]==true).then(||format!(
            "output_space={space} requiere output_linear=false para usar un perfil ICC estandar de salida."
        ));
    }
    if !has_profile {
        return Some("batch-develop sin --profile solo es valido con output_space estandar (srgb, adobe_rgb o prophoto_rgb).".into());
    }
    if matches!(
        space.trim().to_lowercase().as_str(),
        "scene_linear_camera_rgb" | "camera_rgb" | "camera"
    ) {
        return None;
    }
    Some(format!(
        "output_space no soportado para export ICC: {}. Valores soportados: scene_linear_camera_rgb, camera_rgb, camera, srgb, adobe_rgb, prophoto_rgb.",
        port::quoted(space)
    ))
}

pub fn run(args: &[OsString]) -> Option<ExitCode> {
    let (dir, mut opts) = cli::files(args, OPTIONS, FLAGS)?;
    let recipe = opts.get("--recipe")?.clone();
    opts.get("--out")?;
    for key in ["--workers", "--tiff-workers"] {
        if let Some(v) = opts.get(key) {
            v.to_str()?.parse::<i64>().ok()?;
        }
    }
    if let Some(v) = opts.get("--tiff-compression")
        && !matches!(v.to_str()?, "none" | "zip" | "lzw" | "jpeg" | "zstd")
    {
        return None;
    }
    if !recipe.try_exists().ok()? {
        return Some(develop::missing(&recipe));
    }
    let base = match recipe_rs::port::native::load_recipe(&recipe) {
        Ok(recipe) => recipe,
        Err(message) => return Some(cli::error(&message)),
    };
    // Resolve before the implicit Proof identity removes --session-id.
    let c2pa = match Config::from_options(crate::tools::inventory(), &opts) {
        Ok(plan) => plan,
        Err(message) => return Some(cli::error(&message)),
    };
    if !opts.contains_key("--proof-key")
        && let Err(message) = default_identity(&mut opts)?
    {
        return Some(cli::error(&message));
    }
    let output = opts.get("--out")?;
    let result = selection(&dir);
    let paths = result.as_deref().unwrap_or_default();
    let error = if result.is_none() {
        cli::directory_message(&dir, fs::read_dir(&dir).err()?)
    } else if paths.is_empty() {
        format!(
            "No se encontraron RAWs ni imagenes compatibles en: {}",
            dir.display()
        )
    } else if let Some(profile) = opts.get("--profile")
        && !profile.try_exists().ok()?
    {
        format!("No existe perfil ICC: {}", profile.display())
    } else if let Some(error) = space_error(&base, opts.contains_key("--profile")) {
        error
    } else if let Some(profile) = opts.get("--profile") {
        return export(paths, &opts, &base, profile, output, c2pa.as_ref());
    } else {
        let space = base["output_space"].as_str()?.to_owned();
        let key = raw_rs::port::canonical_standard_output_space(Some(space)).ok()??;
        let label = match key.as_str() {
            "srgb" => "sRGB",
            "adobe_rgb" => "Adobe RGB",
            "prophoto_rgb" => "ProPhoto RGB",
            _ => return None,
        };
        let source = crate::standard::profile_file(label)?;
        return export(paths, &opts, &base, &source, output, c2pa.as_ref());
    };
    let audit = output.join("_linear_audit");
    if audit.ancestors().any(Path::is_file) {
        return None;
    }
    Some(match create_audit_dir(output) {
        Ok(()) => cli::error(&error),
        Err(e) => cli::error(&e.to_string()),
    })
}

// Keep error handling from creating directories through an output alias.
pub(crate) fn create_audit_dir(output: &Path) -> io::Result<()> {
    let audit = output.join("_linear_audit");
    if audit.ancestors().any(Path::is_symlink) {
        return Ok(());
    }
    fs::create_dir_all(audit)
}

// The manifest and the signed Proof use different JSON separators for the
// recipe digest. Only the manifest uses Python's default spaces after , and :.
fn sorted_recipe(value: &Value) -> String {
    match value {
        Value::Object(fields) => {
            let mut keys = fields.keys().collect::<Vec<_>>();
            keys.sort_unstable();
            let parts = keys
                .into_iter()
                .map(|k| format!("{}: {}", dump(&json!(k)), sorted_recipe(&fields[k])))
                .collect::<Vec<_>>();
            format!("{{{}}}", parts.join(", "))
        }
        Value::Array(items) => format!(
            "[{}]",
            items
                .iter()
                .map(sorted_recipe)
                .collect::<Vec<_>>()
                .join(", ")
        ),
        _ => dump(value),
    }
}

fn reserve(root: &Path, file: &Path, used: &mut HashSet<PathBuf>) -> Option<(PathBuf, PathBuf)> {
    let requested = root.join(format!("{}.tiff", file.file_stem()?.to_str()?));
    for i in 1..10000 {
        let out = publication::version(&requested, i).ok()?;
        let stem = out.file_stem()?.to_str()?;
        let linear = root
            .join("_linear_audit")
            .join(format!("{stem}.scene_linear.tiff"));
        let proof = proof_rs::port::default_proof_sidecar_path(out.clone()).ok()?;
        if publication::vacant(&out).ok()?
            && publication::vacant(&linear).ok()?
            && publication::vacant(&proof).ok()?
            && used.insert(publication::key(&out)?)
        {
            return Some((out, linear));
        }
    }
    None
}

fn export(
    files: &[PathBuf],
    opts: &BTreeMap<&str, PathBuf>,
    recipe: &Value,
    profile: &Path,
    output: &Path,
    c2pa: Option<&Config>,
) -> Option<ExitCode> {
    let (job_context, destination) =
        match BatchContext::new(c2pa, recipe, opts, files.first()?.parent()?, output) {
            Ok(value) => value,
            Err(message) => {
                // The reference initializes the audit directory before resolving
                // the batch cache, even when the requested cache is a file.
                if let Err(error) = create_audit_dir(output) {
                    return Some(cli::error(&error.to_string()));
                }
                return Some(cli::error(&message));
            }
        };
    let batch = match prepare(
        files,
        opts,
        recipe,
        profile,
        destination,
        profile,
        &job_context,
    ) {
        Some(batch) => batch,
        // A timestamp request may already have reached the configured TSA.
        // Do not let a second implementation sign or submit the same job again.
        None if job_context.started.load(Ordering::Relaxed) => {
            return Some(cli::error("No se pudo completar la exportación firmada"));
        }
        None => return None,
    };
    let result = match batch.publish() {
        Ok(value) => value,
        Err(e) => return Some(cli::error(&e.to_string())),
    };
    print!("{}{}", dump(&result), cli::lines("\n"));
    Some(ExitCode::SUCCESS)
}

/// In a session the profile bytes come from a private temporary file. All
/// references in the proof, sidecar and manifest use the final logical path.
pub(crate) fn session(
    opts: &BTreeMap<&str, PathBuf>,
    recipe: &Value,
    staged_icc: &Path,
) -> Option<Result<PreparedBatch, String>> {
    let mut options = opts.clone();
    let dir = &opts["--targets"];
    let Some(sources) = selection(dir) else {
        return Some(Err(cli::directory_message(dir, fs::read_dir(dir).err()?)));
    };
    if sources.is_empty() {
        return Some(Err(format!(
            "No se encontraron RAWs ni imagenes compatibles en: {}",
            dir.display()
        )));
    }
    options.insert("--profile", opts["--profile-out"].clone());
    if let Err(message) = default_identity(&mut options)? {
        return Some(Err(message));
    }
    let (job_context, destination) =
        match BatchContext::new(None, recipe, &options, dir, &opts["--out"]) {
            Ok(value) => value,
            Err(message) => return Some(Err(message)),
        };
    Some(Ok(prepare(
        &sources,
        &options,
        recipe,
        &opts["--profile-out"],
        destination,
        staged_icc,
        &job_context,
    )?))
}

struct Destination {
    path: PathBuf,
    previous_manifest: publication::Previous,
    _guard: locks::Guard,
}

impl Destination {
    fn open(input: &Path, output: &Path) -> Result<Self, String> {
        let path = output.join("batch_manifest.json");
        let conflict = || {
            format!(
                "No se puede actualizar el manifiesto de lote sin perder datos: {}",
                path.display()
            )
        };
        if output.ancestors().any(Path::is_symlink) {
            return Err(conflict());
        }
        fs::create_dir_all(output).map_err(|e| e.to_string())?;
        let guard = locks::acquire(&[input, output]).map_err(|e| e.to_string())?;
        // Read *after* waiting. Another process may have just published.
        let previous_manifest = history::manifest(&path).ok_or_else(conflict)?;
        Ok(Self {
            path: output.to_owned(),
            previous_manifest,
            _guard: guard,
        })
    }
}

struct BatchContext<'a> {
    config: Option<&'a Config>,
    started: AtomicBool,
    cache: Option<crate::raw::Cache>,
}
impl<'a> BatchContext<'a> {
    fn new(
        config: Option<&'a Config>,
        recipe: &Value,
        opts: &BTreeMap<&str, PathBuf>,
        input: &Path,
        output: &Path,
    ) -> Result<(Self, Destination), String> {
        let cache = crate::raw::Cache::batch(
            recipe,
            opts.get("--cache-dir").map(PathBuf::as_path),
            input,
            output,
        )?;
        let destination = Destination::open(input, output)?;
        Ok((
            Self {
                config,
                started: AtomicBool::new(false),
                cache,
            },
            destination,
        ))
    }
}

pub(crate) struct PreparedBatch {
    processing_error: Option<String>,
    staged: Vec<Staged>,
    manifest: Value,
    destination: Destination,
    standard: bool,
}

impl PreparedBatch {
    pub(crate) fn publish(self) -> io::Result<Value> {
        create_audit_dir(&self.destination.path)?;
        if self.standard {
            fs::create_dir_all(self.destination.path.join("_profiles"))?;
        }
        // The manifest exists only after every required signature succeeds.
        // An explicit signing failure retains the independent linear audit
        // and ICC, like the original. No unsigned final TIFF is published.
        publication::publish(self.staged)?;
        if let Some(error) = self.processing_error {
            return Err(io::Error::other(error));
        }
        Ok(self.manifest)
    }
}

fn prepare(
    files: &[PathBuf],
    opts: &BTreeMap<&str, PathBuf>,
    recipe: &Value,
    profile: &Path,
    mut destination: Destination,
    original_profile: &Path,
    job_context: &BatchContext<'_>,
) -> Option<PreparedBatch> {
    let value = |k: &str| opts.get(k).and_then(|v| v.to_str());
    let space = recipe["output_space"].as_str()?;
    let standard = !opts.contains_key("--profile");
    let standard_mode = format!("standard_{space}_output_icc");
    let mode = if standard {
        standard_mode.as_str()
    } else {
        "camera_rgb_with_input_icc"
    };
    if (standard && recipe["output_linear"] != false)
        || (!standard
            && !matches!(
                space.trim().to_lowercase().as_str(),
                "scene_linear_camera_rgb" | "camera_rgb" | "camera"
            ))
        || files.iter().any(|p| {
            chart_rs::raster::format(p).is_none()
                && !matches!(
                    p.extension()
                        .and_then(|e| e.to_str())
                        .unwrap_or_default()
                        .to_ascii_lowercase()
                        .as_str(),
                    "raw" | "cr2" | "cr3" | "nef" | "arw" | "dng" | "raf" | "rw2" | "orf" | "pef"
                )
        })
        || std::env::var("RUST_ANYTHING_UNIT_PROOF").is_ok_and(|s| s == "original")
    {
        return None;
    }
    let config = SigningConfig {
        private_key_path: opts.get("--proof-key")?,
        public_key_path: opts.get("--proof-public-key").map(PathBuf::as_path),
        key_passphrase: value("--proof-key-passphrase"),
        signer_name: value("--proof-signer-name").unwrap_or("ProbRAW local signer"),
        signer_id: value("--proof-signer-id").or_else(|| value("--session-id")),
    };
    let compression =
        port::tiff_compression_for_metadata(value("--tiff-compression").map(String::from)).ok()?;
    let (concurrency, workers) = workers::allocate(
        files,
        recipe,
        value("--workers"),
        &compression,
        value("--tiff-workers"),
    );
    let software = include_str!(concat!(env!("OUT_DIR"), "/tiff-software.txt"));
    if software.is_empty() {
        return None;
    }
    let icc = fs::read(original_profile).ok()?;
    let mut planned = HashSet::new();
    let mut staged = vec![];
    let mut entries = vec![];
    let output = &destination.path;
    let manifest = output.join("batch_manifest.json");
    if output.join("_linear_audit").is_symlink() {
        return None;
    }
    let folder = output
        .ancestors()
        .find(|p| p.is_dir())
        .unwrap_or(Path::new("."));
    let private = job_context.config.is_some();
    let pending = |path: &Path, bytes: &[u8]| Pending::write(folder, path, bytes, None, private);
    let profile_digest = format!("{:x}", Sha256::digest(&icc));
    let target = output.join("_profiles").join(profile.file_name()?);
    let profile = if standard {
        if output.join("_profiles").is_symlink() || target.is_symlink() {
            return None;
        }
        if target.try_exists().ok()? {
            if profile_digest != port::sha256_file(&target).ok()? {
                return None;
            }
        } else {
            staged.push(pending(&target, &icc)?);
        }
        target.as_path()
    } else {
        profile
    };
    // Reserve in source order. Each worker has private buffers and temp files.
    // Join in the same order before publishing any part of the batch.
    let jobs = files
        .iter()
        .map(|source| Some((source, reserve(output, source, &mut planned)?)))
        .collect::<Option<Vec<_>>>()?;
    let process = |(source, (out, linear)): (&PathBuf, (PathBuf, PathBuf))| {
        let mut staged = Vec::new();
        let raw = chart_rs::raster::format(source).is_none();
        let mut sidecar = None;
        let mut audit_cached = None;
        let mut execution = None;
        let (mut image, metadata) = if raw {
            sidecar = Some(history::History::load(source)?);
            match crate::raw::develop(source, recipe, 0, job_context.cache.as_ref())? {
                Ok((frame, info)) => {
                    audit_cached = Some(frame.cached);
                    (frame.image, info)
                }
                Err(reason) => return Some((staged, Err(reason))),
            }
        } else {
            let img = match chart_rs::raster::read(source) {
                Ok(img) => img,
                Err(reason) => return Some((staged, Err(reason))),
            };
            (img, crate::raw::info(source)?)
        };
        staged.push(pending(&linear, &develop::render_bytes(&image)?)?);
        if raw && standard {
            drop(image);
            image = match crate::raw::develop(
                source,
                recipe,
                crate::raw::output_color(recipe)?,
                job_context.cache.as_ref(),
            )? {
                Ok((frame, _)) => {
                    execution = frame.execution(audit_cached);
                    frame.image
                }
                Err(reason) => return Some((staged, Err(reason))),
            };
        }
        develop::transform(&mut image, recipe)?;
        let mut tiff = pending(
            &out,
            &port::tiff16_with_workers(
                &image,
                Some(&icc),
                Some(compression.clone()),
                software,
                Some(probraw_jpeg12::encode),
                workers,
            )
            .ok()?,
        )?;
        let render = Render {
            recipe,
            profile_path: Some(profile),
            color_management_mode: mode,
        };
        let mut context = json!({"entrypoint":"batch_develop","linear_audit_tiff":linear,
            "tiff_compression":compression});
        if let Some(limit) = workers {
            context["tiff_maxworkers"] = json!(limit);
        }
        if let Some(record) = &execution {
            context["libraw_execution"] = record.clone();
        }
        let settings = render
            .settings_with_profile(None, None, Some(&context), Some(original_profile))
            .ok()?;
        let status = if let Some(conf) = job_context.config {
            job_context.started.store(true, Ordering::Relaxed);
            match probraw_c2pa_io::sign_temporary(
                crate::tools::inventory(),
                conf,
                Asset {
                    source,
                    output: &out,
                    metadata: &metadata,
                    settings: &settings,
                },
                folder,
                tiff.file(),
            ) {
                Ok(value) => value,
                Err(error) => return Some((staged, Err(error))),
            }
        } else {
            json!({"embedded":false,"status":"not_configured"})
        };
        let embedded = status["embedded"].as_bool()?;
        let timestamp = chrono::Utc::now().to_rfc3339_opts(chrono::SecondsFormat::Secs, true);
        let export = Export {
            source_raw: source,
            output_tiff: &out,
            raw_metadata: &metadata,
            render,
            render_settings: &settings,
            c2pa_status: Some(&status),
            c2pa_embedded: embedded,
            software_version: env!("CARGO_PKG_VERSION"),
            generated_at_utc: &timestamp,
        };
        let proof = match export.prepare_with_stream(&config, tiff.file(), original_profile) {
            Ok(value) => value,
            Err(error) => {
                let message = credentials::proof_error(
                    config.private_key_path,
                    config.public_key_path,
                    config.key_passphrase,
                    &error,
                )?;
                return Some((staged, Err(message)));
            }
        };
        let result = &proof.result;
        if proof.path.try_exists().ok()?
            || result["raw_sha256"] != metadata["input_sha256"]
            || (embedded && status["output_sha256_after_signing"] != result["output_tiff_sha256"])
        {
            return None;
        }
        let mut sidecar_stage = None;
        if let Some(sidecar) = sidecar {
            let now = chrono::Utc::now().to_rfc3339_opts(chrono::SecondsFormat::Secs, false);
            let info = source.metadata().ok()?;
            let modified = u64::try_from(
                info.modified()
                    .ok()?
                    .duration_since(std::time::UNIX_EPOCH)
                    .ok()?
                    .as_nanos(),
            )
            .ok()?;
            let mut data = json!({
                "schema":"org.probatia.probraw.raw-sidecar.v1","schema_version":1,
                "software":{"name":"ProbRAW","version":env!("CARGO_PKG_VERSION")},
                "status":"rendered","created_at":now,"updated_at":now,"session":{"name":"","root_path":""},
                "source":{"basename":source.file_name()?.to_str()?,"path":source,"relative_path":"",
                          "sha256":result["raw_sha256"],"size_bytes":info.len(),"mtime_ns":modified},
                "development_profile":{"id":"","name":"","kind":"","profile_type":""},
                "adjustment_profiles":{}, "recipe":recipe, "detail_adjustments":{}, "render_adjustments":{},
                "color_management":{"mode":mode,"icc_profile_role":if standard{"generic_output_icc"}else{"session_input_icc"},
                                    "icc_profile_path":profile,"icc_profile_sha256":&profile_digest},
                "outputs":[{"rendered_at":now,"tiff_path":out,"proof_path":proof.path,"color_management_mode":mode}],
                "raw_processing":crate::raw::processing_settings(recipe)?
            });
            if let Some(record) = &execution {
                data["raw_processing"]["libraw_execution"] = record.clone();
                data["outputs"][0]["libraw_execution"] = record.clone();
            }
            sidecar_stage = Some(sidecar.stage(data, private)?);
        }
        staged.push(tiff);
        staged.push(pending(&proof.path, proof.body.as_bytes())?);
        staged.extend(sidecar_stage);
        let mut entry = json!({
                "source_raw":source,"source_sha256":result["raw_sha256"],"output_tiff":out,
                "output_sha256":result["output_tiff_sha256"],"profile_path":profile,
                "color_management_mode":mode,"output_color_space":space,
                "linear_audit_tiff":linear,"proof_path":proof.path,
                "proof_sha256":result["proof_sha256"],"c2pa_embedded":embedded
        });
        if let Some(record) = execution {
            entry["libraw_execution"] = record;
        }
        Some((staged, Ok(entry)))
    };
    let mut processing_error = None;
    let mut has_render = false;
    // A serial batch stops at the first processing error. In a parallel
    // batch every independent job is attempted, even after a bad capture.
    // Preserve source order both for the manifest and for selecting an error.
    let results = if concurrency == 1 {
        let mut results = Vec::with_capacity(jobs.len());
        for item in jobs {
            let result = process(item)?;
            let failed = result.1.is_err();
            results.push(result);
            if failed {
                break;
            }
        }
        results
    } else {
        crate::parallel::ordered(jobs.len(), concurrency, |i| process(jobs[i].clone()))?
    };
    for (files, entry) in results {
        has_render |= !files.is_empty();
        staged.extend(files);
        match entry {
            Ok(data) => entries.push(data),
            Err(message) => {
                processing_error.get_or_insert(message);
            }
        }
    }
    if profile_digest != port::sha256_file(original_profile).ok()? {
        return None;
    }
    let hash = format!("{:x}", Sha256::digest(sorted_recipe(recipe).as_bytes()));
    let manifest_profile = if standard { Path::new("") } else { profile };
    let data = json!({"recipe_sha256":hash,"profile_path":manifest_profile,
        "color_management_mode":mode,"output_color_space":space,
        "software_version":env!("CARGO_PKG_VERSION"),"entries":entries});
    // All workers have finished signing. No names were needed during the wait.
    let mut staged = staged
        .into_iter()
        .map(Pending::stage)
        .collect::<io::Result<Vec<_>>>()
        .ok()?;
    if processing_error.is_none() {
        history::stage_manifest(
            &mut staged,
            folder,
            &manifest,
            dump(&data).as_bytes(),
            destination.previous_manifest.take(),
        )?;
    }
    // An unreadable first input creates the audit directory but the
    // reference never copies an unused profile or writes a manifest.
    if !has_render && processing_error.is_some() {
        staged.clear();
    }
    Some(PreparedBatch {
        processing_error,
        staged,
        manifest: data,
        destination,
        standard: standard && has_render,
    })
}

#[cfg(test)]
mod reservation_tests {
    use super::*;
    #[test]
    fn proof_and_audit_claim_the_entire_version_before_workers_start() {
        let sess = tempfile::tempdir().unwrap();
        let dir = sess.path();
        let proof = dir.join("A.tiff.probraw.proof.json");
        let audit = dir.join("_linear_audit/A_v002.scene_linear.tiff");
        fs::create_dir(audit.parent().unwrap()).unwrap();
        fs::write(&proof, b"proof").unwrap();
        fs::write(&audit, b"linear").unwrap();
        let mut used = HashSet::new();
        for (name, stem) in [("A.tif", "A_v003"), ("A.jpg", "A_v004")] {
            let pair = reserve(dir, Path::new(name), &mut used).unwrap();
            assert_eq!(pair.0, dir.join(format!("{stem}.tiff")));
            assert_eq!(
                pair.1,
                dir.join(format!("_linear_audit/{stem}.scene_linear.tiff"))
            );
        }
        assert_eq!(fs::read(proof).unwrap(), b"proof");
        assert_eq!(fs::read(audit).unwrap(), b"linear");
    }
    #[cfg(unix)]
    #[test]
    fn dangling_link_cannot_claim_a_destination() {
        let dir = tempfile::tempdir().unwrap();
        let root = dir.path();
        std::os::unix::fs::symlink("absent", root.join("image.tiff")).unwrap();
        let (path, _) = reserve(root, Path::new("image.jpg"), &mut HashSet::new()).unwrap();
        assert_eq!(path, root.join("image_v002.tiff"));
        assert!(root.join("image.tiff").is_symlink() && !root.join("absent").exists());
    }
}
