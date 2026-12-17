//! ExifTool metadata and the camera-linear DCB route.
use core_rs::port::{Raster, sha256_file};
mod cache;
pub(crate) mod camera;
use crate::libraw::Decoded;
pub(crate) use cache::Cache;
use camera::Options;
use raw_rs::port::{canonical_standard_output_space, embedded_profile, white_balance};
use serde_json::{Value as V, json};
use std::{
    fs,
    io::Read,
    path::Path,
    process::{Command, Stdio},
    time::Duration,
};
use wait_timeout::ChildExt;

pub fn exif(path: &Path) -> Option<V> {
    let bytes = read_tags(path, &["-json"], Stdio::inherit(), 16 * 1024 * 1024, 10)?;
    let docs: Vec<V> = serde_json::from_slice(&bytes).ok()?;
    docs.into_iter().next()
}

fn number(v: &V) -> Option<f64> {
    if let Some(x) = v.as_f64() {
        return Some(x);
    }
    let s = v.as_str()?.trim();
    if let Some((a, b)) = s.split_once('/') {
        let b: f64 = b.trim().parse().ok()?;
        if b == 0. {
            return None;
        }
        return Some(a.trim().parse::<f64>().ok()? / b);
    }
    s.parse().ok()
}

pub fn metadata(path: &Path, exif: &V) -> Option<V> {
    // ExifTool may emit numeric IDs. The original's "or" preserves the type
    // of the first truthy value and returns the last value even when false.
    let first = |keys: &[&str]| {
        keys.iter().map(|k| &exif[*k]).find(|v| match v {
            V::Bool(b) => *b,
            V::Null => false,
            V::String(s) => !s.is_empty(),
            V::Number(n) => n.as_f64() != Some(0.),
            V::Array(a) => !a.is_empty(),
            V::Object(o) => !o.is_empty(),
        })
    };
    let field = |keys: &[&str]| first(keys).or_else(|| keys.last().map(|k| &exif[*k]));
    let integer = |key: &str| match &exif[key] {
        V::Bool(b) => Some(i64::from(*b)),
        V::Number(n) => n.as_i64().or_else(|| {
            n.as_f64()
                .filter(|n| n.abs() < i64::MAX as f64)
                .map(|n| n as i64)
        }),
        V::String(s) => s.trim().parse().ok(),
        _ => None,
    };
    let dim = |keys: &[&str]| keys.iter().find_map(|k| integer(k).filter(|i| *i != 0));
    let dimensions = dim(&["RawImageFullWidth", "ImageWidth", "ExifImageWidth"]).zip(dim(&[
        "RawImageFullHeight",
        "ImageHeight",
        "ExifImageHeight",
    ]));
    let description = first(&[
        "ProfileDescription",
        "ICCProfileName",
        "ColorProfile",
        "CurrentICCProfile",
        "EmbeddedProfileName",
    ]);
    let label = |value: Option<&V>| match value {
        None => Some(String::new()),
        Some(V::String(s)) => Some(s.clone()),
        Some(V::Number(n)) => Some(qa_rs::port::python_number(n)),
        _ => None,
    };
    let profile = embedded_profile(label(description)?, label(first(&["ColorSpace"]))?).ok()?;
    let hash = sha256_file(path).ok()?;
    Some(json!({
        "source_file":path,"input_sha256":hash,"camera_model":field(&["Model","CameraModelName"]),
        "cfa_pattern":"unknown","available_white_balance":"unknown","wb_multipliers":null,
        "black_level":null,"white_level":null,"color_matrix_hint":null,"iso":integer("ISO"),
        "exposure_time_seconds":number(&exif["ExposureTime"]),
        "lens_model":field(&["LensModel","LensID","LensType"]),
        "capture_datetime":field(&["DateTimeOriginal","CreateDate"]),"dimensions":dimensions,
        "intermediate_working_space":"scene_linear_camera_rgb","black_level_per_channel":null,
        "embedded_profile_description":profile.first(),"embedded_profile_source":profile.get(1)
    }))
}

pub fn output_color(recipe: &V) -> Option<i32> {
    match canonical_standard_output_space(Some(recipe["output_space"].as_str()?.to_string()))
        .ok()?
        .as_deref()
    {
        None => Some(0),
        Some("srgb") => Some(1),
        Some("adobe_rgb") => Some(2),
        Some("prophoto_rgb") => Some(4),
        _ => None,
    }
}

fn fixed_balance(recipe: &V) -> Option<Vec<f64>> {
    white_balance(crate::white_balance::fixed_values(recipe)?).ok()?
}

pub fn method_error(recipe: &V) -> Option<String> {
    use crate::methods::{METHODS, supported};
    use core_rs::port::quoted;
    let backend = recipe["raw_developer"].as_str()?;
    let invalid =
        |reason: &str| format!("Receta no ejecutable fielmente por LibRaw/rawpy: {reason}");
    if !matches!(
        backend.trim().to_ascii_lowercase().as_str(),
        "" | "libraw" | "rawpy"
    ) {
        return Some(invalid(&format!(
            "raw_developer no soportado: {}",
            quoted(backend)
        )));
    }
    let name = recipe["demosaic_algorithm"].as_str()?;
    let index = METHODS
        .iter()
        .position(|&s| s.eq_ignore_ascii_case(name.trim()));
    let flags = &crate::tools::inventory()["rawpy_flags"];
    let mut reasons = Vec::new();
    if let Some(i) = index {
        if !flags.as_object()?.is_empty() && !supported(i, flags) {
            let (label, pack) = if i == 10 { ("AMaZE", 3) } else { (name, 2) };
            reasons.push(format!(
                "El algoritmo {label} requiere el demosaic pack GPL{pack} de LibRaw. Instala rawpy-demosaic o compila rawpy/LibRaw con LIBRAW_DEMOSAIC_PACK_GPL{pack}; la build actual informa DEMOSAIC_PACK_GPL{pack}=False."
            ));
        }
    } else {
        let mut valid = METHODS;
        valid.sort_unstable();
        reasons.push(format!(
            "demosaic_algorithm no soportado por LibRaw/rawpy: {}. Valores soportados: {}.",
            quoted(name),
            valid.join(", ")
        ));
    }
    let highlight = recipe["libraw_highlight_mode"].as_str()?;
    if camera::highlight_code(highlight).is_none() {
        reasons.push(format!("libraw_highlight_mode no soportado: {}. Valores soportados: blend, clip, ignore, reconstruct, reconstruct_default.",quoted(highlight)));
    }
    if !reasons.is_empty() {
        return Some(invalid(&reasons.join("; ")));
    }
    // LibRaw parses fixed levels only after validating the decoder options.
    let mode = recipe["black_level_mode"].as_str()?.trim().to_lowercase();
    if mode != "metadata" {
        match mode.split_once(':') {
            Some((kind @ ("fixed" | "white"), raw)) => {
                if crate::usage::nonnegative_integer(raw)
                    .and_then(|n| n.parse::<i32>().ok())
                    .is_none()
                {
                    return Some(format!("Valor invalido para {kind} level: {raw}"));
                }
            }
            _ => {
                return Some(invalid(&format!(
                    "black_level_mode no soportado: {}",
                    quoted(&mode)
                )));
            }
        }
    }
    use crate::white_balance::{INVALID, Mode};
    match crate::white_balance::mode(recipe) {
        Some(Mode::Fixed) if fixed_balance(recipe).is_none() => Some(invalid(INVALID)),
        None => Some(invalid(&format!(
            "white_balance_mode no soportado: {}",
            quoted(recipe["white_balance_mode"].as_str().unwrap_or(""))
        ))),
        _ => None,
    }
}

fn settings(recipe: &V) -> Option<(Option<[f32; 4]>, i32)> {
    if std::env::var("RUST_ANYTHING_UNIT_RAW").is_ok_and(|s| s == "original") {
        return None;
    }
    if !matches!(
        recipe["raw_developer"]
            .as_str()?
            .trim()
            .to_ascii_lowercase()
            .as_str(),
        "" | "rawpy" | "libraw"
    ) {
        return None;
    }
    Options::from_recipe(recipe)?;
    let algorithm = recipe["demosaic_algorithm"].as_str()?.trim();
    let code = crate::methods::METHODS
        .iter()
        .position(|&s| s.eq_ignore_ascii_case(algorithm))?;
    if !crate::methods::supported(code, &crate::tools::inventory()["rawpy_flags"]) {
        return None;
    }
    let method = code as i32;
    use crate::white_balance::Mode;
    let wb = match crate::white_balance::mode(recipe)? {
        Mode::Auto | Mode::Camera => None,
        Mode::Fixed => {
            let values: [f64; 4] = fixed_balance(recipe)?.try_into().ok()?;
            Some(values.map(|v| v as f32))
        }
    };
    Some((wb, method))
}

/// Private, disposable half-size scene. Fall through to the ordinary
/// decoder for small cameras, unsupported adapters or processing errors.
pub(super) fn overview(path: &Path, recipe: &V, color: i32) -> Option<Raster> {
    let (wb, method) = settings(recipe)?;
    let opt = Options::from_recipe(recipe)?;
    let image = crate::libraw::overview(path, wb, method, color, opt)?;
    // Prefer a full decode to upsampling the active area of a cropped sensor.
    if image.width.max(image.height) < 2600 {
        return None;
    }
    opt.finish(image)
}

/// Chart measurements use linear camera pixels. Decode before consulting
/// optional metadata so a malformed image becomes a skipped capture.
pub fn chart(path: &Path, recipe: &V, cache: Option<&Cache>) -> Option<Result<Raster, String>> {
    measurement(path, recipe, 0, cache)
}

/// Both charts and MTF decode the original at full resolution, without
/// depending on ExifTool. MTF can also request a standard output space.
pub fn measurement(
    path: &Path,
    recipe: &V,
    color: i32,
    cache: Option<&Cache>,
) -> Option<Result<Raster, String>> {
    if let Some(message) = method_error(recipe) {
        return Some(Err(message));
    }
    let (wb, method) = settings(recipe)?;
    let opt = Options::from_recipe(recipe)?;
    let decode = || {
        let result = crate::libraw::decode_file(path, wb, method, color, opt)?;
        if result.is_ok()
            && !crate::libraw::adapter_available()
            && let Some(exif) = exif(path)
            && let Some(orientation) = exif["Orientation"].as_str()
            && orientation != "Horizontal (normal)"
        {
            return None;
        }
        match result {
            Ok(mut frame) => {
                frame.image = opt.finish(frame.image)?;
                Some(Ok(frame))
            }
            Err(e) => Some(Err(e)),
        }
    };
    match cache.filter(|_| recipe["use_cache"] == true) {
        Some(store) => store.resolve(path, recipe, color, None, decode),
        None => decode(),
    }
    .map(|r| r.map(|frame| frame.image))
}

// None indicates an unavailable backend. A rejected RAW is an ordinary
// application error and must carry the actual LibRaw diagnostic to the caller.
pub fn develop(
    path: &Path,
    recipe: &V,
    color: i32,
    cache: Option<&Cache>,
) -> Option<Result<(Decoded, V), String>> {
    if let Some(message) = method_error(recipe) {
        return Some(Err(message));
    }
    let (wb, method) = settings(recipe)?;
    let exif = exif(path).unwrap_or_else(|| json!({}));
    if !crate::libraw::adapter_available() && exif["Orientation"] != "Horizontal (normal)" {
        return None;
    }
    let metadata = metadata(path, &exif)?;
    let opt = Options::from_recipe(recipe)?;
    let decode = || {
        // An EXIF thumbnail can have different dimensions from the sensor.
        // EXIF may also be absent. Keep the two sources of dimensions separate.
        match crate::libraw::decode(path, wb, method, color, opt)? {
            Ok(mut frame) => {
                frame.image = opt.finish(frame.image)?;
                Some(Ok(frame))
            }
            Err(reason) => Some(Err(reason)),
        }
    };
    let frame = match cache.filter(|_| recipe["use_cache"] == true) {
        Some(store) => store.resolve(
            path,
            recipe,
            color,
            metadata["input_sha256"].as_str(),
            decode,
        ),
        None => decode(),
    }?;
    Some(frame.map(|decoded| (decoded, metadata)))
}

pub fn info(path: &Path) -> Option<V> {
    if !fs::metadata(path).ok()?.is_file() {
        return None;
    }
    // _read_exif returns no tags when ExifTool is absent or rejects
    // the file. The reference still computes a digest of the original.
    let data = exif(path).filter(V::is_object).unwrap_or_else(|| json!({}));
    metadata(path, &data)
}

/// Mirror the settings of the validated C-API subset only. The executable's
/// inventory describes the linked LibRaw ABI and feature flags, never a case.
pub fn processing_settings(recipe: &V) -> Option<V> {
    let env = crate::tools::inventory();
    let opt = Options::from_recipe(recipe)?;
    let camera = opt.ints[7] == 1;
    let multipliers = if opt.ints[7] != 0 {
        V::Null
    } else {
        json!(fixed_balance(recipe)?)
    };
    let (output, label) = match output_color(recipe)? {
        0 => ("camera_raw", "raw"),
        1 => ("srgb", "sRGB"),
        2 => ("adobe_rgb", "Adobe"),
        4 => ("prophoto_rgb", "ProPhoto"),
        _ => return None,
    };
    let mut report = json!({
        "backend":"LibRaw/rawpy", "raw_developer":recipe["raw_developer"],"output_color_space":output,
        "half_size":false,"postprocess_kwargs":{
            "adjust_maximum_thr":0.75,"auto_bright_thr":0.01,"bright":1.0,"chromatic_aberration":[1.0,1.0],
            "demosaic_algorithm":recipe["demosaic_algorithm"].as_str()?.trim().to_uppercase(),
            "exp_preserve_highlights":0.0,"exp_shift":1.0,"four_color_rgb":false,
            "gamma":[1.0,1.0],"half_size":false,"highlight_mode":"Clip","no_auto_bright":true,"no_auto_scale":false,
            "output_bps":16,"output_color":label,"use_auto_wb":false,"use_camera_wb":camera,"user_flip":0,"user_wb":multipliers
        },
        "local_postprocess":{"demosaic_edge_crop_pixels":0,"false_color_suppression_steps":0,"false_color_suppression_implementation":"none"},
        "rawpy":{"version":env["rawpy_version"].as_str()?,"libraw_version":env["libraw_version"].as_str()?,"feature_flags":env["rawpy_flags"]}
    });
    opt.describe(&mut report);
    Some(report)
}

pub(crate) fn read_tags(
    path: &Path,
    args: &[&str],
    stderr: Stdio,
    limit: u64,
    timeout: u64,
) -> Option<Vec<u8>> {
    let exe = crate::tools::external_tool_path("exiftool")?;
    let mut command = Command::new(exe);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000);
    }
    let mut child = command
        .args(args)
        .arg("--")
        .arg(path)
        .stdout(Stdio::piped())
        .stderr(stderr)
        .stdin(Stdio::null())
        .spawn()
        .ok()?;
    let pipe = child.stdout.take()?;
    let reader = std::thread::spawn(move || {
        let mut data = Vec::new();
        pipe.take(limit).read_to_end(&mut data).ok()?;
        Some(data)
    });
    let status = match child.wait_timeout(Duration::from_secs(timeout)) {
        Ok(Some(s)) => s,
        _ => {
            let _ = child.kill();
            let _ = child.wait();
            return None;
        }
    };
    let bytes = reader.join().ok()??;
    if !status.success() {
        return None;
    }
    Some(bytes)
}

#[cfg(test)]
mod recipe_tests {
    use super::*;

    #[test]
    fn quoted_multipliers_are_numbers_for_libraw_only() {
        let recipe = json!({"wb_multipliers":[" 1.125 ", 1, "8.75e-1"]});
        assert_eq!(fixed_balance(&recipe), Some(vec![1.125, 1., 0.875, 1.]));
        assert_eq!(recipe["wb_multipliers"][0], " 1.125 ");
        let four = json!({"wb_multipliers":[1.5,1.0,1.2,"0.98"]});
        assert_eq!(fixed_balance(&four), Some(vec![1.5, 1., 1.2, 0.98]));
    }

    #[test]
    fn unusable_fixed_balance_never_reaches_the_decoder() {
        for values in [
            json!(null),
            json!([]),
            json!([1, 2]),
            json!([1, 2, 3, 4, 5]),
            json!([1, 0, 1]),
            json!([1, 1, 1, -1]),
            json!([1, 1, true]),
            json!([1, "NaN", 1]),
            json!(["1e100", 1, 1]),
            json!(["1e-100", 1, 1]),
            json!([1, "bad", 1]),
        ] {
            assert!(
                fixed_balance(&json!({"wb_multipliers":values})).is_none(),
                "{values}"
            );
        }
    }
}
