//! src/probraw/core/recipe.py and the two dataclasses from core/models.py.
use serde_json::{Value, json};
use std::{fs, path::Path};

mod format;
pub use format::save_recipe;

/// Field order is part of the file format, even for a recipe with only one override.
pub fn defaults() -> Value {
    json!({
        "raw_developer": "libraw", "demosaic_algorithm": "dcb",
        "demosaic_edge_quality": 0, "false_color_suppression_steps": 0,
        "four_color_rgb": false,
        "libraw_auto_bright": false, "libraw_auto_bright_thr": 0.01,
        "libraw_adjust_maximum_thr": 0.75, "libraw_bright": 1.0,
        "libraw_highlight_mode": "clip", "libraw_exp_shift": 1.0,
        "libraw_exp_preserve_highlights": 0.0, "libraw_no_auto_scale": false,
        "libraw_gamma_power": 1.0, "libraw_gamma_slope": 1.0,
        "libraw_chromatic_aberration_red": 1.0, "libraw_chromatic_aberration_blue": 1.0,
        "black_level_mode": "metadata", "white_balance_mode": "fixed",
        "wb_multipliers": [1.0, 1.0, 1.0, 1.0], "exposure_compensation": 0.0,
        "tone_curve": "linear", "output_linear": true, "denoise": "off", "sharpen": "off",
        "input_color_assumption": "camera_native", "working_space": "scene_linear_camera_rgb",
        "output_space": "scene_linear_camera_rgb", "chart_reference": null,
        "illuminant_metadata": null, "sampling_strategy": "trimmed_mean",
        "sampling_trim_percent": 0.1, "sampling_reject_saturated": true,
        "profiling_mode": true, "profile_engine": "argyll", "argyll_colprof_args": null,
        "use_cache": false
    })
}

fn truthy(v: &Value) -> bool {
    match v {
        Value::Bool(b) => *b,
        Value::String(s) => !s.is_empty(),
        Value::Number(n) => n.as_f64() != Some(0.0),
        Value::Array(a) => !a.is_empty(),
        Value::Object(m) => !m.is_empty(),
        Value::Null => false,
    }
}

fn as_float(v: &Value) -> Result<f64, String> {
    if let Some(n) = v.as_f64().or_else(|| v.as_bool().map(f64::from)) {
        return Ok(n);
    }
    if let Some(s) = v.as_str() {
        let repr = format::quoted(s);
        return digits(s)
            .parse()
            .map_err(|_| format!("ValueError: could not convert string to float: {repr}"));
    }
    let kind = typename(v);
    Err(format!(
        "TypeError: float() argument must be a string or a real number, not '{kind}'"
    ))
}

fn digits(s: &str) -> String {
    let s = s.trim();
    for (i, _) in s.match_indices('_') {
        let digit = |j| s.as_bytes().get(j).is_some_and(u8::is_ascii_digit);
        if i == 0 || !digit(i - 1) || !digit(i + 1) {
            return s.into();
        }
    }
    s.replace('_', "")
}

fn integer(v: &Value) -> Value {
    if let Some(i) = v.as_u64() {
        return json!(i);
    }
    let i = match v {
        Value::Bool(b) => i64::from(*b),
        Value::Number(n) => n.as_f64().map(|f| f as i64).unwrap_or(0),
        Value::String(s) => digits(s).parse::<i64>().unwrap_or(0),
        _ => 0,
    };
    json!(i.max(0))
}

fn typename(v: &Value) -> &'static str {
    match v {
        Value::Null => "NoneType",
        Value::String(_) => "str",
        Value::Bool(_) => "bool",
        Value::Array(_) => "list",
        Value::Number(n) if n.is_f64() => "float",
        Value::Number(_) => "int",
        Value::Object(_) => "dict",
    }
}

pub(super) fn attr_error(v: &Value, attr: &str) -> String {
    let kind = typename(v);
    format!("AttributeError: '{kind}' object has no attribute '{attr}'")
}

fn mode(v: &Value, default: &Value) -> String {
    match v {
        Value::Bool(true) => "on".into(),
        Value::Bool(false) => "off".into(),
        Value::Null => format::string(default),
        _ => format::string(v),
    }
}

fn normalize(mut raw: Value) -> Result<Value, String> {
    let mut recipe = defaults();
    if !truthy(&raw) {
        return Ok(recipe);
    }
    if !raw.is_object() {
        raw = format::mapping(raw)?;
    }
    for (k, default) in recipe.as_object_mut().into_iter().flatten() {
        let nested = k
            .strip_prefix("sampling_")
            .and_then(|f| raw["sampling_strategy"].get(f));
        let Some(v) = raw.get(k).or(nested) else {
            continue;
        };
        *default = match k.as_str() {
            "black_level_mode" | "tone_curve" | "sampling_strategy" if v.is_object() => {
                let mut name = format::string(v.get("mode").unwrap_or(default));
                if k == "tone_curve" && name == "gamma" {
                    let gamma = v.get("gamma").map_or_else(|| "2.2".into(), format::string);
                    name = format!("gamma:{gamma}");
                }
                json!(name)
            }
            "libraw_highlight_mode" => json!(mode(v, default).trim().to_lowercase()),
            "demosaic_edge_quality" | "false_color_suppression_steps" => integer(v),
            "four_color_rgb" | "libraw_auto_bright" | "libraw_no_auto_scale" => json!(matches!(
                format::string(v).trim().to_lowercase().as_str(),
                "true" | "yes" | "on" | "si" | "sí" | "1"
            )),
            _ if k.starts_with("libraw_") => match as_float(v) {
                Ok(n) if n.is_finite() => json!(n),
                Ok(_) => return Err(format!("ValueError: non-finite {k}")),
                Err(_) => continue,
            },
            _ if default.is_string() => json!(mode(v, default)),
            _ => v.clone(),
        }
    }
    Ok(recipe)
}

pub(super) fn read(path: &Path) -> Result<Value, String> {
    let text = fs::read_to_string(path).map_err(|e| format::file_error(path, e))?;
    let text = text.replace("\r\n", "\n").replace('\r', "\n");
    let raw = match format::suffix(path).as_str() {
        "json" => format::parse_json(&text),
        "yml" | "yaml" => format::parse_yaml(&text),
        _ => format::parse_yaml(&text).or_else(|_| format::parse_json(&text)),
    }?;
    normalize(raw)
}

/// Error text for the CLI, without the exception class used by the PyO3 bridge.
pub fn load_recipe(path: &Path) -> Result<Value, String> {
    read(path).map_err(|e| {
        if let Ok(details) = serde_json::from_str::<Value>(&e)
            && let Some(msg) = details["$error"]["message"].as_str()
        {
            return msg.to_owned();
        }
        e.split_once(": ")
            .map_or(e.clone(), |(_, text)| text.to_owned())
    })
}

pub fn guard(recipe: &Value) -> Result<Value, String> {
    let default = defaults();
    let field = |k: &str| recipe.get(k).unwrap_or(&default[k]);
    let string = |k: &str, attr| field(k).as_str().ok_or_else(|| attr_error(field(k), attr));
    let mut warnings = Vec::new();
    if truthy(field("profiling_mode")) {
        for (key, neutral, message) in [
            ("denoise", "off", "denoise habilitado en profiling_mode"),
            ("sharpen", "off", "sharpen habilitado en profiling_mode"),
            (
                "tone_curve",
                "linear",
                "tone_curve no lineal en profiling_mode",
            ),
        ] {
            if !string(key, "lower")?.eq_ignore_ascii_case(neutral) {
                warnings.push(message);
            }
        }
        if !truthy(field("output_linear")) {
            warnings.push("output_linear=false en profiling_mode");
        }
        let wb = string("white_balance_mode", "strip")?;
        if wb.trim().eq_ignore_ascii_case("auto") {
            warnings.push("balance automatico LibRaw habilitado en profiling_mode");
        }
        let mut changed = false;
        for (k, neutral) in default.as_object().into_iter().flatten() {
            if k.starts_with("libraw_")
                && let Some(n) = neutral.as_f64()
            {
                let v = field(k);
                changed |= (as_float(v.get("$num").unwrap_or(v))? - n).abs() > 1e-6;
            }
        }
        let highlights = field("libraw_highlight_mode");
        let non_clip = !format::string(highlights)
            .trim()
            .eq_ignore_ascii_case("clip");
        if changed
            || truthy(field("libraw_auto_bright"))
            || truthy(field("libraw_no_auto_scale"))
            || (truthy(highlights) && non_clip)
        {
            warnings.push("ajustes de render LibRaw no neutros en profiling_mode");
        }
    }
    Ok(json!({"is_scientific_safe": warnings.is_empty(), "warnings": warnings}))
}

/// For a normalized, loaded recipe. Call guard() for raw dataclass fields.
pub fn scientific_guard(recipe: &Value) -> Value {
    guard(recipe).unwrap_or_else(|e| json!({"is_scientific_safe": false, "warnings": [e]}))
}
