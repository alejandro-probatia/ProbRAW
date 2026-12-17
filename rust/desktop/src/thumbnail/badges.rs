//! Adjustment markers under RAW thumbnails. Reading a sidecar to paint an
//! icon must never start a full RAW decode or write to the session.
use crate::photo::is_raw;
use recipe_rs::port::native;
use serde_json::Value;
use std::path::{Path, PathBuf};

fn present(v: &Value) -> bool {
    v.as_str().is_some_and(|s| !s.trim().is_empty())
}
fn changed(v: &Value, base: &Value) -> bool {
    if v.is_null() {
        return false;
    }
    match base {
        Value::String(s) => !s.eq_ignore_ascii_case(v.as_str().unwrap_or("").trim()),
        Value::Number(n) => v
            .as_f64()
            .or_else(|| v.as_str()?.parse().ok())
            .is_none_or(|x| (x - n.as_f64().unwrap_or_default()).abs() > 1e-4),
        Value::Array(values) => v.as_array().is_none_or(|actual| {
            actual.len() != values.len() || actual.iter().zip(values).any(|(x, b)| changed(x, b))
        }),
        _ => v != base,
    }
}
fn curve(v: &Value) -> bool {
    v.as_array().is_some_and(|points| {
        !points.is_empty() && (points.len() != 2 || points.iter().any(|pt| changed(&pt[0], &pt[1])))
    })
}
fn color(render: &Value, defaults: &Value) -> bool {
    let temp = render["temperature_kelvin"].as_f64().unwrap_or(5003.);
    if (temp - 5003.).abs() > 0.5 {
        return true;
    }
    let fields = [
        "tint",
        "brightness_ev",
        "black_point",
        "white_point",
        "contrast",
        "highlights",
        "shadows",
        "whites",
        "blacks",
        "vibrance",
        "saturation",
        "midtone",
        "grade_shadows_saturation",
        "grade_midtones_saturation",
        "grade_highlights_saturation",
    ];
    if fields.iter().any(|k| {
        changed(
            &render[*k],
            &serde_json::json!(if matches!(*k, "white_point" | "midtone") {
                1.
            } else {
                0.
            }),
        )
    }) {
        return true;
    }
    let raw = &render["libraw"];
    if let Some(fields) = raw.as_object()
        && fields.iter().any(|(k, v)| {
            let key = if k == "white_balance_mode" || k == "wb_multipliers" {
                k.clone()
            } else {
                format!("libraw_{k}")
            };
            defaults.get(&key).is_some_and(|b| changed(v, b))
        })
    {
        return true;
    }
    if render["tone_curve_enabled"] != true {
        return false;
    }
    if changed(&render["tone_curve_black_point"], &Value::from(0))
        || changed(&render["tone_curve_white_point"], &Value::from(1))
    {
        return true;
    }
    let channels = &render["tone_curve_channel_points"];
    if channels.is_object() {
        ["luminance", "red", "green", "blue"]
            .iter()
            .any(|k| curve(&channels[*k]))
    } else {
        curve(&render["tone_curve_points"])
    }
}

fn flags(data: &Value) -> u8 {
    let profiles = &data["adjustment_profiles"];
    let named = |k: &str| present(&profiles[k]["id"]) || present(&profiles[k]["name"]);
    // The effect indicator uses the default of the colour controls. The
    // stored recipe may instead initialize with a fixed white balance.
    let mut defaults = native::defaults();
    defaults["white_balance_mode"] = Value::from("camera_metadata");
    let mut mask = 0;
    if named("icc") || present(&data["color_management"]["icc_profile_path"]) {
        mask |= 1;
    }
    if named("color_contrast") || color(&data["render_adjustments"], &defaults) {
        mask |= 2;
    }
    let detail = &data["detail_adjustments"];
    if named("detail")
        || [
            "sharpen",
            "radius",
            "noise_luma",
            "noise_color",
            "ca_red",
            "ca_blue",
        ]
        .iter()
        .any(|k| {
            changed(
                &detail[*k],
                &Value::from(if *k == "radius" { 10 } else { 0 }),
            )
        })
    {
        mask |= 4;
    }
    if named("raw_export")
        || [
            "raw_developer",
            "demosaic_algorithm",
            "demosaic_edge_quality",
            "false_color_suppression_steps",
            "four_color_rgb",
            "black_level_mode",
        ]
        .iter()
        .any(|k| changed(&data["recipe"][*k], &defaults[*k]))
    {
        mask |= 8;
    }
    mask
}

pub fn thumbnail_badges(path: &str) -> u8 {
    if !is_raw(Path::new(path)) {
        return 0;
    }
    for ext in [".probraw.json", ".nexoraw.json", ".iccraw.json"] {
        let p = PathBuf::from(format!("{path}{ext}"));
        if p.is_symlink() {
            return 0;
        }
        if p.is_file() {
            return qa_rs::port::read_json(&p).map_or(0, |v| flags(&v));
        }
    }
    0
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    #[test]
    fn neutral_and_enabled_markers() {
        assert_eq!(
            flags(
                &json!({"recipe":native::defaults(),"render_adjustments":{"tone_curve_enabled":false,"tone_curve_points":[[0,1],[1,0]]},"detail_adjustments":{"radius":10}})
            ),
            0
        );
        assert_eq!(
            flags(
                &json!({"render_adjustments":{"brightness_ev":0.5},"detail_adjustments":{"radius":14}})
            ),
            6
        );
        assert_eq!(
            flags(
                &json!({"color_management":{"icc_profile_path":"input.icc"},"recipe":{"four_color_rgb":true},"render_adjustments":{"tone_curve_enabled":true,"tone_curve_channel_points":{"blue":[[0,0],[1,0.5]]}}})
            ),
            11
        );
        assert_eq!(
            flags(
                &json!({"adjustment_profiles":{"icc":{"name":"ICC"},"detail":{"id":"a"},"color_contrast":{"id":"b"},"raw_export":{"name":"RAW"}}})
            ),
            15
        );
    }

    #[test]
    fn distinguish_camera_balance_from_fixed_and_only_render_active_adjustments() {
        let mut data = json!({"render_adjustments":{"libraw":{"white_balance_mode":"camera_metadata"}},
            "detail_adjustments":{"radius":10}});
        assert_eq!(flags(&data), 0);
        data["render_adjustments"]["libraw"]["white_balance_mode"] = json!("fixed");
        assert_eq!(flags(&data), 2);
        data["detail_adjustments"]["radius"] = json!(12);
        data["adjustment_profiles"] = json!({"raw_export":{"id":"a"},"icc":{"name":"ICC"}});
        assert_eq!(flags(&data), 15);
    }
}
