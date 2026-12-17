//! src/probraw/profile/development.py, with ordered binary64 arithmetic.
#![deny(unsafe_code)]

use serde_json::{Value as V, json};
use std::array::from_fn;

/// Native entry point for fully decoded SampleSet and Recipe fields.
pub fn profile(samples: &V, base_recipe: &V) -> Result<V, String> {
    calibrate(samples, base_recipe, &IDS, 4.0, 0.92, 0.02)
}

#[cfg(all(windows, target_env = "gnu"))]
#[link(name = "ucrtbase", kind = "raw-dylib")]
#[expect(unsafe_code, reason = "Match the CPython Windows math ABI")]
// SAFETY: UCRT's scalar math entry points accept only doubles, with no
// pointers or other preconditions. MinGW's libm can round differently.
unsafe extern "C" {
    safe fn pow(base: f64, exponent: f64) -> f64;
    safe fn log2(x: f64) -> f64;
    safe fn log10(x: f64) -> f64;
}
#[cfg(not(all(windows, target_env = "gnu")))]
fn pow(x: f64, n: f64) -> f64 {
    x.powf(n)
}
#[cfg(not(all(windows, target_env = "gnu")))]
fn log2(x: f64) -> f64 {
    x.log2()
}
#[cfg(not(all(windows, target_env = "gnu")))]
fn log10(x: f64) -> f64 {
    x.log10()
}

const UNSUPPORTED: &str = "Unsupported input for native calibration";
const IDS: [&str; 6] = ["P19", "P20", "P21", "P22", "P23", "P24"];
type Row = [f64; 3];

fn scalar(v: &V) -> Result<f64, String> {
    let n = v
        .as_f64()
        .or_else(|| v.as_bool().map(f64::from))
        .or_else(|| v.as_str()?.trim().parse().ok());
    n.filter(|x| x.is_finite())
        .ok_or_else(|| UNSUPPORTED.to_owned())
}

fn row(v: &V) -> Result<Row, String> {
    if v.as_array().map(Vec::len) != Some(3) {
        return Err(UNSUPPORTED.into());
    }
    Ok([scalar(&v[0])?, scalar(&v[1])?, scalar(&v[2])?])
}

fn mean(values: &[f64]) -> f64 {
    values.iter().sum::<f64>() / values.len() as f64
}

// All callers have at least three observations.
fn median(mut values: Vec<f64>) -> f64 {
    values.sort_unstable_by(f64::total_cmp);
    let mid = values.len() / 2;
    if values.len().is_multiple_of(2) {
        (values[mid - 1] + values[mid]) / 2.0
    } else {
        values[mid]
    }
}

fn gains(wb: &V, medians: Row) -> Result<(Row, Row), String> {
    if medians.iter().any(|&c| c <= 1e-6) {
        return Err(
            "RuntimeError: No se puede estimar balance de blancos: canal neutro sin señal".into(),
        );
    }
    let values = if wb.is_null() {
        Vec::new()
    } else {
        wb.as_array()
            .ok_or(UNSUPPORTED)?
            .iter()
            .map(scalar)
            .collect::<Result<Vec<_>, _>>()?
    };
    let base: Row = match values.as_slice() {
        [r, g, b, ..] => [*r, *g, *b],
        _ => [1.0; 3],
    };
    let gray = mean(&medians);
    let relative: Row = from_fn(|i| base[i] * (gray / medians[i]));
    let balanced = relative.map(|v| v / relative[1].max(1e-6));
    Ok((balanced, from_fn(|i| balanced[i] / base[i].max(1e-6))))
}

struct Patch<'a> {
    id: &'a V,
    rgb: Row,
    lab: Row,
    y: f64,
    signal: bool,
}

impl<'a> Patch<'a> {
    fn read(p: &'a V) -> Result<Self, String> {
        let rgb = row(&p["measured_rgb"])?;
        let lab = row(&p["reference_lab"])?;
        let l = lab[0];
        let y = if l > 8.0 {
            pow((l + 16.0) / 116.0, 3.0)
        } else {
            l / 903.3
        };
        let signal = rgb.iter().any(|&v| v > 1e-5);
        Ok(Self {
            id: &p["patch_id"],
            rgb,
            lab,
            y,
            signal,
        })
    }
    fn density(&self) -> bool {
        self.signal && self.y > 0.03
    }
}

fn attrs(v: &V) -> &V {
    if v["$object"].is_string() {
        &v["attrs"]
    } else {
        v
    }
}

fn calibrate(
    samples: &V,
    base: &V,
    ids: &[&str],
    max_ev: f64,
    headroom: f64,
    limit: f64,
) -> Result<V, String> {
    let rows = samples["samples"].as_array().ok_or(UNSUPPORTED)?;
    let neutral: Vec<_> = ids
        .iter()
        .filter_map(|&id| rows.iter().rev().map(attrs).find(|p| p["patch_id"] == id))
        .filter(|p| !p["reference_lab"].is_null())
        .collect();
    if neutral.len() < 3 {
        return Err("RuntimeError: Se necesitan al menos 3 parches neutros con referencia Lab para calibrar revelado".into());
    }
    let mut patches = Vec::new();
    let mut saturated = Vec::new();
    let mut warn_saturation = false;
    for p in neutral {
        let ratio = scalar(&p["saturated_pixel_ratio"])?;
        warn_saturation |= ratio > 0.001;
        if ratio > limit {
            saturated.push(p["patch_id"].as_str().ok_or(UNSUPPORTED)?);
        } else {
            patches.push(Patch::read(p)?);
        }
    }
    if patches.len() < 3 {
        return Err("RuntimeError: Los parches neutros validos estan saturados; repite la captura con menos exposicion".into());
    }
    if patches.iter().filter(|p| p.density()).count() < 3 {
        return Err(
            "RuntimeError: Los parches neutros no tienen señal suficiente para calibrar densidad"
                .into(),
        );
    }
    let mut balance: Vec<_> = patches
        .iter()
        .filter(|p| p.signal && p.lab[0] >= 35.0)
        .collect();
    if balance.len() < 3 {
        balance = patches.iter().filter(|p| p.density()).collect();
    }
    let medians = from_fn(|i| median(balance.iter().map(|p| p.rgb[i]).collect()));
    let (wb, gain) = gains(&base["wb_multipliers"], medians)?;
    let apply = |rgb: Row| -> Row { from_fn(|i| rgb[i] * gain[i]) };
    let mut eligible = Vec::new();
    let mut errors = Vec::new();
    let mut reports = Vec::new();
    for patch in &patches {
        let balanced = apply(patch.rgb);
        let luma = mean(&balanced);
        let (y, m) = (patch.y.max(1e-6), luma.max(1e-6));
        let ev = log2(y / m);
        let density = log10(m / y);
        if !ev.is_finite() || !density.is_finite() {
            return Err(UNSUPPORTED.into());
        }
        if patch.density() {
            eligible.push(ev);
        }
        errors.push(ev);
        reports.push(json!({
            "patch_id":patch.id,"measured_rgb":patch.rgb,"balanced_rgb":balanced,
            "reference_lab":patch.lab,"reference_y":patch.y,"measured_luma":luma,
            "ev_correction":ev,"density_error_log10":density
        }));
    }
    if !max_ev.is_finite() || headroom <= 0.0 {
        return Err(UNSUPPORTED.into());
    }
    let mut correction = median(eligible).clamp(-max_ev.abs(), max_ev.abs());
    let mut warnings = Vec::new();
    if !saturated.is_empty() {
        warnings.push(format!(
            "parches neutros saturados excluidos de la calibracion: {}",
            saturated.join(", ")
        ));
    }
    if correction.abs() >= max_ev.abs() {
        warnings.push(format!(
            "correccion EV limitada a +/-{max_ev:?}; revisar exposicion de captura"
        ));
    }
    let mut peak = 0.0f64;
    for p in rows.iter().map(attrs) {
        peak = apply(row(&p["measured_rgb"])?)
            .into_iter()
            .fold(peak, f64::max);
    }
    if peak > 1e-6 {
        let maximum = log2(headroom / peak);
        if correction > maximum {
            warnings.push(format!("correccion EV limitada por preservacion de altas luces de carta: {correction:.3} -> {maximum:.3}"));
            correction = maximum;
        }
    }
    let exposure = base["exposure_compensation"].as_f64().ok_or(UNSUPPORTED)? + correction;
    if !exposure.is_finite() {
        return Err(UNSUPPORTED.into());
    }
    if warn_saturation {
        warnings.push(
            "hay saturacion en parches neutros; la calibracion densitometrica puede degradarse"
                .into(),
        );
    }
    if !base["white_balance_mode"]
        .as_str()
        .ok_or(UNSUPPORTED)?
        .trim()
        .eq_ignore_ascii_case("fixed")
    {
        warnings.push("la receta base no usaba WB fijo; el perfil de revelado fija multiplicadores reproducibles".into());
    }
    let multipliers = [wb[0], wb[1], wb[2], wb[1]];
    let mut recipe = base.clone();
    recipe["white_balance_mode"] = json!("fixed");
    recipe["wb_multipliers"] = json!(multipliers);
    recipe["exposure_compensation"] = json!(exposure);
    recipe["tone_curve"] = json!("linear");
    recipe["output_linear"] = json!(true);
    if base["profiling_mode"].as_bool().ok_or(UNSUPPORTED)? {
        recipe["denoise"] = json!("off");
        recipe["sharpen"] = json!("off");
    }
    let ids: Vec<_> = patches.iter().map(|p| p.id).collect();
    let max_abs = errors.iter().map(|v| v.abs()).fold(0.0, f64::max);
    Ok(json!({
        "model":"neutral_row_wb_density_v1","chart_name": samples["chart_name"],
        "chart_version":samples["chart_version"],"illuminant":samples["illuminant"],
        "neutral_patch_ids":ids,"white_balance_multipliers":multipliers,
        "exposure_compensation":exposure,"density_error_ev_mean":mean(&errors),
        "density_error_ev_max_abs":max_abs,"warnings":warnings,
        "calibrated_recipe":recipe,"neutral_patches":reports
    }))
}

/// Dataclass boundary used by the rust-anything Python bridge.
pub fn build_development_profile(
    samples: serde_json::Value,
    base_recipe: serde_json::Value,
    neutral_patch_ids: Option<serde_json::Value>,
    max_abs_ev: f64,
    highlight_headroom: f64,
    max_neutral_saturated_pixel_ratio: f64,
) -> Result<serde_json::Value, String> {
    if samples["$object"] != "SampleSet" {
        let kind = match samples {
            V::Null => "NoneType",
            V::Bool(_) => "bool",
            V::String(_) => "str",
            V::Array(_) => "list",
            V::Object(_) => "dict",
            V::Number(n) if n.is_f64() => "float",
            V::Number(_) => "int",
        };
        return Err(format!(
            "AttributeError: '{kind}' object has no attribute 'samples'"
        ));
    }
    let ids = match &neutral_patch_ids {
        None => IDS.to_vec(),
        Some(v) => v
            .get("$tuple")
            .unwrap_or(v)
            .as_array()
            .ok_or(UNSUPPORTED)?
            .iter()
            .map(|s| s.as_str().ok_or(UNSUPPORTED))
            .collect::<Result<Vec<_>, _>>()?,
    };
    calibrate(
        attrs(&samples),
        attrs(&base_recipe),
        &ids,
        max_abs_ev,
        highlight_headroom,
        max_neutral_saturated_pixel_ratio,
    )
}
