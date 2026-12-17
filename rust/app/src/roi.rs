//! Full-resolution, padded RGB regions for the MTF process.
use crate::{cli, npz};
use core_rs::port::Raster;
use recipe_rs::port::native;
use roi_rs::port::geometry;
use serde_json::Value as V;
use std::{ffi::OsString, fs, io, path::Path, process::ExitCode};

fn repr(v: &V) -> String {
    match v {
        V::Null => "None".into(),
        V::Bool(true) => "True".into(),
        V::Bool(false) => "False".into(),
        V::Number(n) => qa_rs::port::python_number(n),
        V::String(s) => core_rs::port::quoted(s),
        V::Array(items) => format!(
            "[{}]",
            items.iter().map(repr).collect::<Vec<_>>().join(", ")
        ),
        V::Object(fields) => format!(
            "{{{}}}",
            fields
                .iter()
                .map(|(k, v)| format!("{}: {}", core_rs::port::quoted(k), repr(v)))
                .collect::<Vec<_>>()
                .join(", ")
        ),
    }
}

fn coord(value: &V) -> Result<i64, String> {
    let v = match value {
        V::Number(_) => value.as_f64().unwrap(),
        V::Bool(b) => return Ok(i64::from(*b)),
        V::String(s) => crate::usage::decimal(s)
            .ok_or_else(|| format!("could not convert string to float: {}", repr(value)))?,
        _ => {
            return Err(format!(
                "float() argument must be a string or a real number, not '{}'",
                crate::samples::kind(value)
            ));
        }
    };
    if !v.is_finite() {
        return Err(if v.is_nan() {
            "cannot convert float NaN to integer"
        } else {
            "cannot convert float infinity to integer"
        }
        .into());
    }
    let n = v.round_ties_even();
    if n.abs() > i32::MAX as f64 {
        return Err("Coordinates outside the supported raster range".into());
    }
    Ok(n as i64)
}

struct Region {
    display_roi: [i64; 4],
    dimensions: (i64, i64),
    padding: i64,
    key: String,
}

impl Region {
    fn from_request(request: &V) -> Result<Self, String> {
        let dimensions = match request["display_dimensions"].as_array() {
            Some(v) if v.len() >= 2 => (coord(&v[0])?, coord(&v[1])?),
            _ => (0, 0),
        };
        let value = request.get("display_roi").ok_or("'display_roi'")?;
        let roi = value
            .as_array()
            .filter(|a| a.len() >= 4)
            .ok_or_else(|| format!("ROI MTF inválida: {}", repr(value)))?;
        let display_roi = [
            coord(&roi[0])?,
            coord(&roi[1])?,
            coord(&roi[2])?,
            coord(&roi[3])?,
        ];
        let padding = match request.get("padding") {
            None => 0,
            Some(V::Bool(v)) => i64::from(*v),
            Some(V::Number(n)) => n.as_f64().unwrap().trunc() as i64,
            Some(v @ V::String(s)) => crate::usage::signed_integer(s)
                .and_then(|n| n.parse().ok())
                .ok_or_else(|| format!("invalid literal for int() with base 10: {}", repr(v)))?,
            Some(v) => {
                return Err(format!(
                    "int() argument must be a string, a bytes-like object or a real number, not '{}'",
                    crate::samples::kind(v)
                ));
            }
        };
        if padding.unsigned_abs() > i32::MAX as u64 {
            return Err("Coordinates outside the supported raster range".into());
        }
        let key = match &request["source_key"] {
            V::Null | V::Bool(false) => String::new(),
            V::String(s) => s.clone(),
            V::Array(items) if items.is_empty() => String::new(),
            V::Object(fields) if fields.is_empty() => String::new(),
            V::Number(n) if n.as_f64() == Some(0.) => String::new(),
            v => repr(v),
        };
        Ok(Self {
            display_roi,
            dimensions,
            padding,
            key,
        })
    }
}

fn block(raster: &Raster, region: &Region) -> Option<(Vec<u8>, Vec<u8>)> {
    let display_roi = region.display_roi;
    let (dw, dh) = region.dimensions;
    let display = if dw > 0 && dh > 0 {
        format!("[{dw}, {dh}]")
    } else {
        "null".to_owned()
    };
    let pad = region.padding;
    let key = serde_json::to_string(&region.key).ok()?;
    let [x, y, w, h] = display_roi;
    let (width, height) = (i64::from(raster.width), i64::from(raster.height));
    let regions = geometry(x, y, w, h, dw, dh, width, height, pad).ok()?;
    let [analysis, padded, relative] = regions.as_chunks::<4>().0 else {
        return None;
    };
    let [left, top, px, py] = padded.map(|v| v as usize);
    let mut pixels = npz::header("<f4", format_args!("{py}, {px}, 3"))?;
    pixels
        .try_reserve(px.checked_mul(py)?.checked_mul(12)?)
        .ok()?;
    let stride = raster.width as usize * 3;
    for row in top..top + py {
        let start = row * stride + left * 3;
        for v in raster.rgb.get(start..start + px * 3)? {
            pixels.extend(v.clamp(0., 1.).to_le_bytes());
        }
    }
    // The original uses sort_keys=True and one space after commas and colons.
    let meta = format!(
        "{{\"analysis_dimensions\": [{width}, {height}], \"analysis_roi\": {analysis:?}, \"display_dimensions\": {display}, \"display_roi\": {display_roi:?}, \"padded_roi\": {padded:?}, \"padding\": {pad}, \"relative_roi\": {relative:?}, \"source_key\": {key}}}"
    );
    let mut text = npz::header(&format!("<U{}", meta.chars().count()), "")?;
    for c in meta.chars() {
        text.extend((c as u32).to_le_bytes());
    }
    Some((pixels, text))
}

fn save(path: &Path, image: &[u8], meta: &[u8]) -> io::Result<()> {
    let parent = path.parent().ok_or(io::ErrorKind::InvalidInput)?;
    fs::create_dir_all(parent)?;
    let mut tmp = tempfile::NamedTempFile::new_in(if parent.as_os_str().is_empty() {
        Path::new(".")
    } else {
        parent
    })?;
    npz::write(tmp.as_file_mut(), image, meta)?;
    tmp.persist(path).map_err(|e| e.error)?;
    Ok(())
}

// tifffile reports the lexical absolute path, while Pillow keeps the
// request path. This is only for diagnostics: do not resolve links or
// change case here, and never use this spelling for collision checks.
fn missing_image(input: &Path) -> ExitCode {
    let mut name = std::path::PathBuf::new();
    if matches!(
        chart_rs::raster::format(input),
        Some(chart_rs::raster::Format::Tiff)
    ) && let Ok(absolute) = std::path::absolute(input)
    {
        for part in absolute.components() {
            match part {
                std::path::Component::ParentDir => {
                    name.pop();
                }
                std::path::Component::CurDir => {}
                _ => name.push(part),
            }
        }
        return crate::develop::missing(&name);
    }
    crate::develop::missing(
        &input
            .components()
            .filter(|p| !matches!(p, std::path::Component::CurDir))
            .collect::<std::path::PathBuf>(),
    )
}

pub fn run(args: &[OsString]) -> Option<ExitCode> {
    let [request, output] = args else {
        return None;
    };
    if request.to_str()?.starts_with('-') || output.to_str()?.starts_with('-') {
        return None;
    }
    let output = Path::new(output);
    let request = Path::new(request);
    let req = match qa_rs::port::read_json(request) {
        Ok(data) => data,
        Err(e) => {
            return Some(cli::error(
                &cli::input_message(&e).unwrap_or_else(|| "Solicitud MTF no válida".into()),
            ));
        }
    };
    if !req.is_object() {
        let message = match &req {
            V::Array(_) => "list indices must be integers or slices, not str".to_owned(),
            V::String(_) => "string indices must be integers, not 'str'".to_owned(),
            _ => format!(
                "'{}' object is not subscriptable",
                crate::samples::kind(&req)
            ),
        };
        return Some(cli::error(&message));
    }
    let Some(path) = req.get("path") else {
        return Some(cli::error("'path'"));
    };
    let name = path
        .as_str()
        .map(str::to_owned)
        .unwrap_or_else(|| repr(path));
    let input = Path::new(&name);
    let expanded;
    let input = if let Ok(rest) = input.strip_prefix("~") {
        expanded = std::env::home_dir()?.join(rest);
        expanded.as_path()
    } else if name.starts_with('~') {
        return Some(cli::error("Could not determine home directory."));
    } else {
        input
    };
    // The NPZ cache is disposable. Never publish it over the image or
    // the JSON request, including aliases reached through existing links.
    if let Err(reason) = crate::usage::check_outputs(&[request, input], &[output.to_owned()]) {
        return Some(cli::error(&reason));
    }
    let mut recipe = native::defaults();
    if let Some(fields) = req["recipe"].as_object() {
        for (key, value) in fields {
            if recipe.get(key).is_none() {
                return Some(cli::error(&format!(
                    "Recipe.__init__() got an unexpected keyword argument {}",
                    core_rs::port::quoted(key)
                )));
            }
            recipe[key] = value.clone();
        }
    }
    let region = match Region::from_request(&req) {
        Ok(region) => region,
        Err(reason) => return Some(cli::error(&reason)),
    };
    if output.is_dir() {
        return Some(cli::directory_error(output));
    }
    let raster = match input
        .extension()
        .and_then(|v| v.to_str())
        .unwrap_or_default()
        .to_ascii_lowercase()
        .as_str()
    {
        "nef" | "dng" | "cr2" | "cr3" | "arw" | "raf" | "rw2" | "orf" | "pef" | "raw" => {
            let color = crate::raw::output_color(&recipe)?;
            let mut image = match crate::raw::measurement(input, &recipe, color, None)? {
                Ok(image) => image,
                Err(reason) => return Some(cli::error(&reason)),
            };
            crate::develop::transform(&mut image, &recipe)?;
            image
        }
        // Rendered inputs skip recipe processing even when the editor sent settings.
        _ if !input.try_exists().ok()? => return Some(missing_image(input)),
        _ if input.is_dir() => return Some(cli::directory_error(input)),
        _ => {
            let image = if chart_rs::raster::format(input).is_some() {
                chart_rs::raster::read(input)
            } else {
                chart_rs::raster::read_encoded(input)
            };
            match image {
                Ok(image) => image,
                Err(reason) => return Some(cli::error(&reason)),
            }
        }
    };
    let (pixels, meta) = block(&raster, &region)?;
    Some(match save(output, &pixels, &meta) {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => cli::error(&e.to_string()),
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn region_uses_reference_rounding_for_display_and_source_values() {
        let value = json!({"display_roi":["２.５",3.5,-4.5,5.5],"display_dimensions":["8",12.5],"padding":"0_3","source_key":123});
        let region = Region::from_request(&value).unwrap();
        assert_eq!(region.dimensions, (8, 12));
        assert_eq!(region.display_roi, [2, 4, -4, 6]);
        assert_eq!(region.padding, 3);
        assert_eq!(region.key, "123");
    }

    #[test]
    fn invalid_regions_have_actionable_errors() {
        for (value, expected) in [
            (json!({}), "'display_roi'"),
            (
                json!({"display_roi":[1,"x",null]}),
                "ROI MTF inválida: [1, 'x', None]",
            ),
            (
                json!({"display_roi":[1,"wrong",2,4]}),
                "could not convert string to float: 'wrong'",
            ),
            (
                json!({"display_roi":["NaN",2,4,7]}),
                "cannot convert float NaN to integer",
            ),
            (
                json!({"display_roi":[1,2,3,4],"padding":"x"}),
                "invalid literal for int() with base 10: 'x'",
            ),
        ] {
            assert_eq!(Region::from_request(&value).err().unwrap(), expected);
        }
    }

    #[test]
    fn cache_never_replaces_the_input_or_request() {
        let dir = tempfile::tempdir().unwrap();
        let image = dir.path().join("test.tiff");
        let request = dir.path().join("roi.json");
        fs::copy(
            concat!(env!("CARGO_MANIFEST_DIR"), "/../fixtures/images/ramp.tiff"),
            &image,
        )
        .unwrap();
        let before = fs::read(&image).unwrap();
        let data = json!({"path":image,"display_roi":[1,2,14,12]}).to_string();
        fs::write(&request, &data).unwrap();
        let invoke =
            |out: &Path| run(&[request.clone().into_os_string(), out.as_os_str().to_owned()]);
        for input in [&image, &request] {
            let alias = input.with_extension("npz");
            fs::hard_link(input, &alias).unwrap();
            for out in [
                input,
                &alias,
                &dir.path().join("later/..").join(input.file_name().unwrap()),
            ] {
                assert_eq!(invoke(out), Some(ExitCode::from(2)));
                assert_eq!(fs::read(&image).unwrap(), before);
                assert_eq!(fs::read_to_string(&request).unwrap(), data);
                assert!(!dir.path().join("later").exists());
                assert_eq!(fs::read(&alias).unwrap(), fs::read(input).unwrap());
            }
        }
        let dest = dir.path().join("cache/ok.npz");
        assert_eq!(invoke(&dest), Some(ExitCode::SUCCESS));
        assert!(fs::read(dest).unwrap().starts_with(b"PK"));
    }
}
