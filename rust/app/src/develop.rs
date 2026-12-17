//! TIFF branch of develop_controlled. Any unsupported input leaves the filesystem
//! untouched and is passed to the original by the dispatch layer.
mod outputs;
use crate::cli;
use core_rs::port::{self, Curve};
use recipe_rs::port::native;
use serde_json::{Value, json};
use std::{
    ffi::OsString,
    fs,
    io::{self, Write},
    path::{Component, Path, PathBuf},
    process::{Command, ExitCode},
};

struct Request {
    input: PathBuf,
    recipe: PathBuf,
    out: PathBuf,
    audit: Option<PathBuf>,
    cache: Option<PathBuf>,
}

fn path(text: &str) -> Option<PathBuf> {
    if text.is_empty() || text.ends_with('.') {
        return None;
    }
    let name: PathBuf = Path::new(text)
        .components()
        .filter(|c| *c != Component::CurDir)
        .collect();
    if name.as_os_str().is_empty() {
        None
    } else {
        Some(name)
    }
}

fn request(args: &[OsString]) -> Option<Request> {
    let (mut input, mut recipe, mut out, mut audit) = (None, None, None, None);
    let mut cache = None;
    let mut argv = args.iter();
    while let Some(arg) = argv.next() {
        let arg = arg.to_str()?;
        if arg.starts_with("--") {
            let (key, val) = if let Some((k, v)) = arg.split_once('=') {
                (k, v)
            } else {
                (arg, argv.next()?.to_str()?)
            };
            if key == "--cache-dir" {
                cache = if val == "." {
                    Some(PathBuf::from("."))
                } else if val.is_empty() {
                    None
                } else {
                    Some(path(val)?)
                };
                continue;
            }
            let file = path(val)?;
            match key {
                "--recipe" => recipe = Some(file),
                "--out" => out = Some(file),
                "--audit-linear" => audit = Some(file),
                _ => return None,
            }
        } else if input.is_none() {
            input = Some(path(arg)?);
        } else {
            return None;
        }
    }
    Some(Request {
        input: input?,
        recipe: recipe?,
        out: out?,
        audit,
        cache,
    })
}

fn revision() -> String {
    let mut cmd = Command::new("git");
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x08000000);
    }
    cmd.args(["rev-parse", "--short", "HEAD"])
        .output()
        .ok()
        .filter(|r| r.status.success())
        .and_then(|r| String::from_utf8(r.stdout).ok())
        .map(|s| s.trim().to_string())
        .unwrap_or_else(|| "unknown".into())
}

/// Dependency inventory of the reference environment supplied at build time.
/// No subcommand starts Python to collect this information.
pub fn run_context() -> Option<Value> {
    let deps: Value =
        serde_json::from_str(include_str!(concat!(env!("OUT_DIR"), "/dependencies.json"))).ok()?;
    let deterministic = std::env::var("ICC_DETERMINISTIC").is_ok_and(|s| s == "1");
    let now = if deterministic {
        "1970-01-01T00:00:00Z".into()
    } else {
        chrono::Utc::now().to_rfc3339_opts(chrono::SecondsFormat::Micros, false)
    };
    Some(
        json!({"software_version":env!("CARGO_PKG_VERSION"),"git_commit":revision(),"timestamp_utc":now,
        "deterministic_mode":deterministic,"dependencies":deps}),
    )
}

pub fn missing(path: &Path) -> ExitCode {
    cli::error(&format!(
        "[Errno 2] No such file or directory: {}",
        port::quoted(&path.to_string_lossy())
    ))
}

fn create(path: &Path, data: &[u8]) -> io::Result<()> {
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)?;
    }
    let mut out = fs::File::create_new(path)?;
    out.write_all(data)?;
    out.flush()
}

fn write_error(path: &Path, e: io::Error) -> ExitCode {
    let reason = match e.kind() {
        io::ErrorKind::PermissionDenied => "[Errno 13] Permission denied",
        io::ErrorKind::NotFound => "[Errno 2] No such file or directory",
        io::ErrorKind::AlreadyExists => "[Errno 17] File exists",
        io::ErrorKind::NotADirectory => "[Errno 20] Not a directory",
        _ => return cli::error(&e.to_string()),
    };
    cli::error(&format!(
        "{reason}: {}",
        port::quoted(&path.to_string_lossy())
    ))
}

pub fn run(args: &[OsString]) -> Option<ExitCode> {
    let req = request(args)?;
    if !req.recipe.try_exists().ok()? {
        return Some(missing(&req.recipe));
    }
    let recipe = match native::load_recipe(&req.recipe) {
        Ok(recipe) => recipe,
        Err(message) => return Some(cli::error(&message)),
    };
    let guard = crate::white_balance::guard(&recipe).ok()?;
    let ext = req
        .input
        .extension()
        .and_then(|e| e.to_str())
        .unwrap_or("")
        .to_lowercase();
    if !req.input.try_exists().ok()? {
        return Some(
            if matches!(
                ext.as_str(),
                "raw" | "cr2" | "cr3" | "nef" | "arw" | "dng" | "raf" | "rw2" | "orf" | "pef"
            ) {
                cli::error(&format!("RAW no encontrado: {}", req.input.display()))
            } else {
                missing(&req.input)
            },
        );
    }
    if req.input.is_dir() {
        if matches!(
            ext.as_str(),
            "nef" | "dng" | "cr2" | "cr3" | "arw" | "raf" | "rw2" | "orf" | "pef" | "raw"
        ) {
            let _ = crate::raw::exif(&req.input);
        }
        return Some(cli::directory_error(&req.input));
    }
    let cache = req
        .cache
        .as_deref()
        .filter(|_| recipe["use_cache"] == true)
        .map(crate::raw::Cache::new);
    let mut linear_bytes = None;
    let mut audit_cached = None;
    let mut execution = None;
    let (mut image, metadata) = match ext.as_str() {
        "nef" | "dng" | "cr2" | "cr3" | "arw" | "raf" | "rw2" | "orf" | "pef" | "raw" => {
            if let Some(reason) = crate::raw::method_error(&recipe) {
                return Some(cli::error(&reason));
            }
            let color = crate::raw::output_color(&recipe)?;
            // An overview belongs only to this exact temporary destination.
            // It is never stored in, or recovered from, the full sensor cache.
            if req.audit.is_none()
                && req.cache.is_none()
                && req.out.is_absolute()
                && req
                    .out
                    .file_name()
                    .is_some_and(|n| n == "vista-lineal.tiff")
                && std::env::var_os("PROBRAW_DESKTOP_LINEAR").as_deref()
                    == Some(req.out.as_os_str())
                && std::env::var_os("PROBRAW_NATIVE_ONLY").as_deref()
                    == Some(std::ffi::OsStr::new("1"))
                && recipe["tone_curve"] == "linear"
                && recipe["exposure_compensation"].as_f64() == Some(0.)
                && !matches!(
                    std::env::var("PROBRAW_PREVIEW_HQ_HALF_SIZE")
                        .unwrap_or_default()
                        .trim()
                        .to_ascii_lowercase()
                        .as_str(),
                    "0" | "false" | "no" | "off"
                )
                && let Some(image) = crate::raw::overview(&req.input, &recipe, color)
                && let Some(data) = linear_intermediate(&image)
            {
                if let Err(e) = create(&req.out, &data) {
                    return Some(write_error(&req.out, e));
                }
                let reply = json!({"develop":{"output_tiff":req.out, "overview":true}});
                print!("{}{}", qa_rs::port::dump(&reply), cli::lines("\n"));
                return Some(ExitCode::SUCCESS);
            }
            // The original populates the camera-space cache first even
            // when only the encoded TIFF is requested.
            if color != 0 && (req.audit.is_some() || cache.is_some()) {
                let (linear, _) = match crate::raw::develop(&req.input, &recipe, 0, cache.as_ref())?
                {
                    Ok(pair) => pair,
                    Err(message) => return Some(cli::error(&message)),
                };
                if req.audit.is_some() {
                    audit_cached = Some(linear.cached);
                    linear_bytes = Some(render_bytes(&linear.image)?)
                }
            }
            match crate::raw::develop(&req.input, &recipe, color, cache.as_ref())? {
                Ok((frame, info)) => {
                    execution = frame.execution(audit_cached);
                    (frame.image, info)
                }
                Err(message) => return Some(cli::error(&message)),
            }
        }
        _ => {
            let image = if matches!(ext.as_str(), "tif" | "tiff") {
                if let Some(reason) = chart_rs::raster::tiff_diagnostic(&req.input) {
                    return Some(cli::error(&reason));
                }
                port::read_tiff(&req.input).ok()?
            } else {
                match chart_rs::raster::read_encoded(&req.input) {
                    Ok(img) => img,
                    Err(message) => return Some(cli::error(&message)),
                }
            };
            let digest = port::sha256_file(&req.input).ok()?;
            (image, non_raw_metadata(&req.input, digest))
        }
    };
    let context = run_context()?;
    let audit_data = match (req.audit.as_ref(), linear_bytes) {
        (Some(_), None) => Some(render_bytes(&image)?),
        (_, existing) => existing,
    };
    transform(&mut image, &recipe)?;
    // The local chroma median returns fractional samples. A 16-bit intermediate
    // would round these before the desktop applies exposure, curves and edits.
    // The public develop output and any linear audit retain the original writer.
    let internal = std::env::var_os("PROBRAW_DESKTOP_LINEAR")
        .as_deref()
        .map(Path::new)
        == Some(req.out.as_path())
        && crate::publication::vacant(&req.out).unwrap_or(false)
        && std::env::var_os("PROBRAW_NATIVE_ONLY").as_deref() == Some(std::ffi::OsStr::new("1"))
        && recipe["tone_curve"] == "linear"
        && recipe["exposure_compensation"].as_f64() == Some(0.)
        && recipe["false_color_suppression_steps"]
            .as_u64()
            .unwrap_or(0)
            > 0;
    let out_data = if internal {
        linear_intermediate(&image)?
    } else {
        render_bytes(&image)?
    };
    // All fallbacks must occur before the first write.
    let audit_bytes = req.audit.as_deref().zip(audit_data.as_deref());
    let (output, audit) = match outputs::save(&req.out, &out_data, audit_bytes) {
        Ok(paths) => paths,
        Err(code) => return Some(code),
    };
    let mut payload = json!({"run_context":context,"requested_output_tiff":req.out,
        "requested_audit_tiff":req.audit,"develop":{"raw_metadata":metadata,"recipe":recipe,
        "scientific_guard":guard,"output_tiff":output,"audit_tiff":audit}});
    if let Some(record) = execution {
        payload["develop"]["libraw_execution"] = record;
    }
    print!("{}{}", qa_rs::port::dump(&payload), cli::lines("\n"));
    Some(ExitCode::SUCCESS)
}
fn non_raw_metadata(path: &Path, digest: String) -> Value {
    json!({
        "source_file":path,"input_sha256":digest,"camera_model":"non-raw-input","cfa_pattern":"none",
        "available_white_balance":"unknown","wb_multipliers":null,"black_level":null,"white_level":null,
        "color_matrix_hint":null,"iso":null,"exposure_time_seconds":null,"lens_model":null,
        "capture_datetime":null,"dimensions":null,"intermediate_working_space":"scene_linear_camera_rgb",
        "black_level_per_channel":null,"embedded_profile_description":null,"embedded_profile_source":null
    })
}

fn linear_intermediate(image: &port::Raster) -> Option<Vec<u8>> {
    use tiff::{
        encoder::{TiffEncoder, colortype::RGB32Float},
        tags::Tag,
    };
    let mut buffer = std::io::Cursor::new(Vec::new());
    {
        let mut writer = TiffEncoder::new(&mut buffer).ok()?;
        let mut output = writer
            .new_image::<RGB32Float>(image.width, image.height)
            .ok()?;
        let software = include_str!(concat!(env!("OUT_DIR"), "/tiff-software.txt")).trim();
        output.encoder().write_tag(Tag::Software, software).ok()?;
        output.write_data(&image.rgb).ok()?;
    }
    Some(buffer.into_inner())
}

// Reuse the original writer's IFD as generated at build time. These four
// single-valued LONG fields depend on image geometry; all others stay intact.
pub(crate) fn render_bytes(image: &port::Raster) -> Option<Vec<u8>> {
    let mut out = include_bytes!(concat!(env!("OUT_DIR"), "/rgb16.header")).to_vec();
    if out.get(..4)? != b"II\x2a\0" {
        return None;
    }
    let entries = usize::from(u16::from_le_bytes(out.get(8..10)?.try_into().ok()?));
    let count = image.width.checked_mul(image.height)?.checked_mul(6)?;
    if count as usize != image.rgb.len().checked_mul(2)? {
        return None;
    }
    let len = out.len();
    let mut fields = 0;
    for tag in out.get_mut(10..10 + 12 * entries)?.chunks_exact_mut(12) {
        let code = u16::from_le_bytes([tag[0], tag[1]]);
        let n = match code {
            256 => image.width,
            257 | 278 => image.height,
            279 => count,
            273 if u32::from_le_bytes(tag[8..12].try_into().ok()?) as usize != len => return None,
            _ => continue,
        };
        if tag[2..8] != [4, 0, 1, 0, 0, 0] {
            return None;
        }
        tag[8..12].copy_from_slice(&n.to_le_bytes());
        fields += 1;
    }
    if fields != 4 {
        return None;
    }
    out.try_reserve(count as usize).ok()?;
    for &sample in &image.rgb {
        out.extend_from_slice(&port::quantize(sample).to_le_bytes());
    }
    Some(out)
}

pub(crate) fn transform(image: &mut port::Raster, recipe: &Value) -> Option<()> {
    let exposure = 2_f64.powf(recipe["exposure_compensation"].as_f64()?) as f32;
    if !exposure.is_finite() {
        return None;
    }
    let curve = match recipe["tone_curve"].as_str()?.to_lowercase().as_str() {
        "srgb" => Curve::Srgb,
        s if s.starts_with("gamma:") => {
            let gamma = s[6..].parse::<f64>().ok()?;
            if !gamma.is_finite() || gamma <= 0.0 {
                return None;
            }
            Curve::Gamma((1.0 / gamma) as f32)
        }
        _ => Curve::Linear,
    };
    for x in &mut image.rgb {
        *x = port::render_sample(*x, exposure, curve);
    }
    Some(())
}

#[cfg(test)]
mod intermediate_tests {
    use super::*;
    #[test]
    fn chroma_median_fraction_survives_private_desktop_transfer() {
        // The private cache root may use forward slashes even on Windows.
        // request() rebuilds the argument using native components.
        let mixed = "cache/subfolder/linear.tiff";
        let requested = path(mixed).unwrap();
        assert_eq!(Some(Path::new(mixed)), Some(requested.as_path()));
        assert_ne!(
            Path::new(mixed),
            requested.with_file_name("linear_v002.tiff")
        );
        let frame = port::Raster {
            width: 2,
            height: 1,
            rgb: vec![0., 1., 0.123456, 0.5, 0.345678, 0.98],
            software: None,
            icc: None,
        };
        let tmp = tempfile::tempdir().unwrap();
        let path = tmp.path().join("linear.tiff");
        fs::write(&path, linear_intermediate(&frame).unwrap()).unwrap();
        let decoded = port::read_tiff(&path).unwrap();
        assert_eq!(frame.rgb, decoded.rgb);
        assert_ne!(
            frame.rgb[3],
            f32::from(port::quantize(frame.rgb[3])) / 65535.
        );
    }
}
