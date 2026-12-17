//! Assignment of validation captures and the enforced scientific recipe.
#![forbid(unsafe_code)]
use serde_json::{Value, json};
use std::collections::HashSet;

pub fn partition(
    mut captures: Vec<i64>,
    holdout: i64,
    preferred: Vec<i64>,
) -> Result<Vec<Vec<i64>>, String> {
    let n = (holdout.max(0) as usize).min(captures.len().saturating_sub(1));
    if n == 0 || preferred.is_empty() {
        let tail = captures.split_off(captures.len() - n);
        return Ok(vec![captures, tail]);
    }
    let prefer: HashSet<_> = preferred.into_iter().collect();
    let mut selected = HashSet::new();
    let mut count = 0;
    for &key in captures
        .iter()
        .rev()
        .filter(|v| !prefer.contains(v))
        .take(n)
    {
        selected.insert(key);
        count += 1;
    }
    for &key in captures.iter().rev() {
        if count == n {
            break;
        }
        if selected.insert(key) {
            count += 1;
        }
    }
    if captures.iter().all(|key| selected.contains(key)) {
        return Ok(vec![captures, vec![]]);
    }
    let (validation, training) = captures.into_iter().partition(|key| selected.contains(key));
    Ok(vec![training, validation])
}

fn number(v: &Value) -> Option<f64> {
    v.as_f64().or_else(|| v["$num"].as_str()?.parse().ok())
}
fn strip(s: &str) -> &str {
    s.trim_matches(|c: char| c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c))
}
pub fn measurement_recipe(
    balance: String,
    multipliers: serde_json::Value,
    exposure: serde_json::Value,
    denoise: String,
    sharpen: String,
    curve: String,
    linear: bool,
    space: String,
    profiling: bool,
) -> Result<serde_json::Value, String> {
    let mut fields = Vec::new();
    let mut set = |field: &str, change: bool, value: Value, standard: Value| {
        if change {
            fields.push(field.to_owned());
            standard
        } else {
            value
        }
    };
    let rgb = matches!(
        strip(&space).to_lowercase().as_str(),
        "scene_linear_camera_rgb" | "camera_rgb" | "camera"
    );
    let wb = multipliers
        .as_array()
        .ok_or("Expected white balance multipliers")?;
    let reset = wb.len() != 4
        || wb
            .iter()
            .any(|v| number(v).is_none_or(|v| (v - 1.).abs() > 1e-6));
    let adjust = number(&exposure).ok_or("Expected exposure")?.abs() > 1e-6;
    Ok(json!({
        "white_balance_mode":set("white_balance_mode",!strip(&balance).eq_ignore_ascii_case("fixed"),json!(balance),json!("fixed")),
        "wb_multipliers":set("wb_multipliers",reset,multipliers,json!([1.,1.,1.,1.])),
        "exposure_compensation":set("exposure_compensation",adjust,exposure,json!(0.)),
        "denoise":set("denoise",!denoise.eq_ignore_ascii_case("off"),json!(denoise),json!("off")),
        "sharpen":set("sharpen",!sharpen.eq_ignore_ascii_case("off"),json!(sharpen),json!("off")),
        "tone_curve":set("tone_curve",!curve.eq_ignore_ascii_case("linear"),json!(curve),json!("linear")),
        "output_linear":set("output_linear",!linear,json!(linear),json!(true)),
        "output_space":set("output_space",!rgb,json!(space),json!("scene_linear_camera_rgb")),
        "profiling_mode":set("profiling_mode",!profiling,json!(profiling),json!(true)),
        "changed_fields":fields
    }))
}
