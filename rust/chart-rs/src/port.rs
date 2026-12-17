//! Temporary CLI boundary for src/probraw/cli.py detect-chart and sample-chart.
//! Only write once every option, format and operation is known to be supported.
#![forbid(unsafe_code)]

mod detection;
mod sampling;
use core_rs::port::{Raster, quoted};
pub use detection::full_frame_grid;
use serde_json::Value;
use std::{ffi::OsString, fs, io, path::Path};

const EOL: &str = if cfg!(windows) { "\r\n" } else { "\n" };

#[derive(Debug)]
enum Failure {
    Unsupported,
    Error(String),
}
use Failure::*;
type Outcome<T> = Result<T, Failure>;

/// The CLI profiling and sampling commands use the same local and
/// bundled reference catalogues, including their validation diagnostics.
pub fn load_reference(path: &Path) -> Result<Value, String> {
    sampling::reference_payload(path).map_err(|err| match err {
        Error(message) => message,
        Unsupported => format!("Referencia de carta no válida: {}", path.display()),
    })
}

/// Apply the inverse of H to complete groups of four canonical (x, y) points.
/// Keeping the original 3x4 product shape preserves NumPy's BLAS operation order.
pub type Polygon = [[f64; 2]; 4];
pub type Projection = fn([f64; 9], &mut [Polygon]) -> Option<()>;
/// Score the warped chart and project its oriented polygons at the input precision.
pub type Orientation = fn(&Raster, [f64; 9], bool, &mut [Polygon]) -> Option<u8>;

/// Use exactly the same D50 catalogue validation for profile sessions.
/// Malformed inputs remain with the original parser for its diagnostics.
pub fn accepts_catalogue(payload: &Value) -> bool {
    sampling::catalogue(payload).is_ok()
}

fn file_error(path: &Path, e: io::Error) -> Failure {
    let (code, description) = match e.kind() {
        io::ErrorKind::NotFound => (2, "No such file or directory"),
        io::ErrorKind::PermissionDenied => (13, "Permission denied"),
        io::ErrorKind::IsADirectory => (21, "Is a directory"),
        io::ErrorKind::NotADirectory => (20, "Not a directory"),
        io::ErrorKind::AlreadyExists => (17, "File exists"),
        _ => return Error(e.to_string()),
    };
    let name: std::path::PathBuf = path
        .components()
        .filter(|c| !matches!(c, std::path::Component::CurDir))
        .collect();
    Error(format!(
        "[Errno {code}] {description}: {}",
        quoted(&name.to_string_lossy())
    ))
}

fn raster(path: &Path) -> Outcome<Raster> {
    use crate::raster::{self, Format};
    let format = raster::format(path).ok_or(Unsupported)?;
    if format != Format::Tiff {
        if !path.try_exists().map_err(|_| Unsupported)? {
            return Err(file_error(path, io::ErrorKind::NotFound.into()));
        }
        return raster::read(path).map_err(Error);
    }
    if !path.try_exists().map_err(|_| Unsupported)? {
        let abs = std::path::absolute(path).map_err(|_| Unsupported)?;
        // tifffile expands Windows 8.3 names before reporting missing files.
        #[cfg(windows)]
        let abs = {
            let parent =
                fs::canonicalize(abs.parent().ok_or(Unsupported)?).map_err(|_| Unsupported)?;
            let parent = parent.to_str().ok_or(Unsupported)?;
            let parent = parent.strip_prefix(r"\\?\").unwrap_or(parent);
            if parent.starts_with(r"UNC\") {
                return Err(Unsupported);
            }
            Path::new(parent).join(abs.file_name().ok_or(Unsupported)?)
        };
        return Err(file_error(&abs, io::ErrorKind::NotFound.into()));
    }
    core_rs::port::read_tiff(path).map_err(|_| Unsupported)
}

#[derive(Default)]
struct Args<'a> {
    image: Option<&'a Path>,
    out: Option<&'a Path>,
    chart: Option<&'a str>,
    preview: Option<&'a Path>,
    detection: Option<&'a Path>,
    reference: Option<&'a Path>,
    recipe: Option<&'a Path>,
    corners: Option<[[f32; 2]; 4]>,
}

fn parse<'a>(command: &str, args: &'a [OsString]) -> Option<Args<'a>> {
    let mut options = Args::default();
    let mut iter = args.iter();
    while let Some(arg) = iter.next() {
        let arg = arg.to_str()?;
        if !arg.starts_with('-') {
            if arg.is_empty() || options.image.is_some() {
                return None;
            }
            options.image = Some(Path::new(arg));
            continue;
        }
        if arg == "--manual-corners" && command == "detect-chart" {
            let mut corners = [[0.; 2]; 4];
            for point in &mut corners {
                let s = iter.next()?.to_str()?;
                if s.starts_with('-') {
                    return None;
                }
                let (x, y) = s.split_once(',')?;
                *point = [
                    x.trim().parse::<f64>().ok()? as f32,
                    y.trim().parse::<f64>().ok()? as f32,
                ];
            }
            options.corners = Some(corners);
            continue;
        }
        let (key, v) = if let Some(kv) = arg.split_once('=') {
            kv
        } else {
            let value = iter.next()?.to_str()?;
            if value.starts_with('-') {
                return None;
            }
            (arg, value)
        };
        if v.is_empty() {
            return None;
        }
        match (command, key) {
            (_, "--out") => options.out = Some(Path::new(v)),
            ("detect-chart", "--preview") => options.preview = Some(Path::new(v)),
            ("detect-chart", "--chart-type") if matches!(v, "colorchecker24" | "it8") => {
                options.chart = Some(v)
            }
            ("sample-chart", "--detection") => options.detection = Some(Path::new(v)),
            ("sample-chart", "--reference") => options.reference = Some(Path::new(v)),
            ("sample-chart", "--recipe") => options.recipe = Some(Path::new(v)),
            _ => return None,
        }
    }
    Some(options)
}

/// Run with the subcommand removed from args. None requests the original CLI.
pub fn run(command: &str, args: &[OsString]) -> Option<u8> {
    run_with_projection(command, args, None)
}

/// A caller with the reference BLAS can also project non-diagonal homographies.
pub fn run_with_projection(
    command: &str,
    args: &[OsString],
    project: Option<Projection>,
) -> Option<u8> {
    run_full(command, args, project, None)
}
pub enum Found {
    Quad {
        points: [[f32; 2]; 4],
        score: f64,
    },
    Grid {
        matrix: [f64; 9],
        score: f64,
        count: usize,
    },
    Fallback,
}
pub type Detector = fn(&Raster, &str) -> Option<Found>;
#[derive(Copy, Clone)]
pub struct Vision {
    pub detect: Detector,
    pub grid: Projection,
    pub orient: Orientation,
    pub overlay: fn(&Raster, &Value) -> Option<Vec<u8>>,
}

pub fn detect(image: &Raster, chart: &str, project: Projection, vision: Vision) -> Option<Value> {
    detection::automatic(image, chart, project, vision).ok()
}

pub fn run_full(
    command: &str,
    args: &[OsString],
    project: Option<Projection>,
    vision: Option<Vision>,
) -> Option<u8> {
    let opt = parse(command, args)?;
    let (image, out) = (opt.image?, opt.out?);
    let result = match command {
        "detect-chart" => {
            let chart = opt.chart.unwrap_or("colorchecker24");
            let result = if let Some(corners) = opt.corners {
                detection::manual(image, corners, chart, project, vision.map(|v| v.orient))
            } else {
                raster(image).and_then(|rgb| {
                    let cv = vision.ok_or(Unsupported)?;
                    detection::automatic(&rgb, chart, project.ok_or(Unsupported)?, cv)
                })
            };
            if let (Ok(value), Some(path)) = (&result, opt.preview) {
                if !path.extension()?.eq_ignore_ascii_case("png") || path == out || path == image {
                    return None;
                }
                let png = (vision?.overlay)(&raster(image).ok()?, value)?;
                if let Some(folder) = path.parent() {
                    fs::create_dir_all(folder).ok()?;
                }
                if let Err(e) = fs::write(path, png) {
                    eprint!("ERROR: {e}{EOL}");
                    return Some(2);
                }
            }
            result
        }
        "sample-chart" => sampling::sample(image, opt.detection?, opt.reference?, opt.recipe),
        _ => return None,
    };
    let result = result.and_then(|value| {
        let body = qa_rs::port::dump(&value);
        if let Some(parent) = out.parent() {
            fs::create_dir_all(parent).map_err(|e| file_error(parent, e))?;
        }
        fs::write(out, &body).map_err(|e| file_error(out, e))?;
        Ok(body)
    });
    match result {
        Ok(body) => {
            print!("{body}{EOL}");
            Some(0)
        }
        Err(Error(msg)) => {
            eprint!("ERROR: {msg}{EOL}");
            Some(2)
        }
        Err(Unsupported) => None,
    }
}

/// Sample unquantized development data during the two calibration passes.
pub fn sample_raster(
    image: &Raster,
    detection: &Value,
    reference: &Value,
    recipe: &Value,
) -> Option<Value> {
    sampling::measure(image, detection, reference, recipe).ok()
}
