//! The queue writes the full control state, including neutral controls. A
//! missing control and a disabled curve have different meanings on re-open.
use super::{Value, json, native};

pub(crate) fn neutral_render() -> Value {
    // The white balance controls initialize independently of the visible
    // output recipe, which may request the camera's own white balance.
    let settings = native::defaults();
    let mut raw = json!({
        "white_balance_mode":settings["white_balance_mode"],
        "wb_multipliers":settings["wb_multipliers"],
    });
    for (field, value) in settings.as_object().unwrap() {
        if let Some(key) = field.strip_prefix("libraw_") {
            raw[key] = value.clone();
        }
    }
    let curve = json!([[0.0, 0.0], [1.0, 1.0]]);
    let mut channels = json!({});
    let mut presets = json!({});
    for key in ["luminance", "red", "green", "blue"] {
        channels[key] = curve.clone();
        presets[key] = json!("linear");
    }
    json!({
        "illuminant":"D50 (5003 K)", "temperature_kelvin":5003, "tint":0.0,
        "brightness_ev":0.0,"black_point":0.0,"white_point":1.0,
        "contrast":0.0,"highlights":0.0,"shadows":0.0,"whites":0.0,"blacks":0.0,
        "midtone":1.0,"vibrance":0.0,"saturation":0.0,
        "grade_shadows_hue":240.0,"grade_shadows_saturation":0.0,
        "grade_midtones_hue":45.0,"grade_midtones_saturation":0.0,
        "grade_highlights_hue":50.0,"grade_highlights_saturation":0.0,
        "grade_blending":0.5,"grade_balance":0.0,"tone_curve_enabled":false,
        "tone_curve_preset":"linear","tone_curve_channel":"luminance",
        "tone_curve_black_point":0.0,"tone_curve_white_point":1.0,
        "tone_curve_points":curve,"tone_curve_channel_points":channels,
        "tone_curve_channel_presets":presets,"libraw":raw,
        "geometry":{"crop_rect":null,"crop_normalized":null,"rotation_degrees":0.0},
    })
}

// Only fill absent controls. Keep the saved points of a disabled curve,
// custom geometry, and any extension keys from later sidecar versions.
fn overlay(defaults: &mut Value, actual: Value) {
    match (defaults, actual) {
        (Value::Object(target), Value::Object(snapshot)) => {
            for (key, value) in snapshot {
                if let Some(previous) = target.get_mut(&key) {
                    overlay(previous, value);
                } else {
                    target.insert(key, value);
                }
            }
        }
        (target, value) => *target = value,
    }
}

pub(crate) fn normalize_output(recipe: &mut Value) {
    if !super::SPACES
        .iter()
        .any(|entry| recipe["output_space"] == entry.1)
    {
        return;
    }
    recipe["output_linear"] = json!(false);
    recipe["profiling_mode"] = json!(false);
    // Without a camera ICC, a fixed unit multiplier means "as shot"
    // in the original GUI. Do not change a deliberate non-unit balance.
    use crate::white_balance::{Mode, fixed_values, mode};
    // An invalid list must reach the decoder as invalid. Silently dropping
    // extra channels here would make it look like a valid as-shot recipe.
    if mode(recipe) == Some(Mode::Fixed)
        && fixed_values(recipe).is_some_and(|a| a.iter().all(|x| (x - 1.).abs() <= 1e-6))
    {
        recipe["white_balance_mode"] = json!("camera_metadata");
    }
}
pub(crate) fn neutral_detail() -> Value {
    json!({"sharpen":0,"radius":10,"noise_luma":0,"noise_color":0,"ca_red":0,"ca_blue":0})
}

// A manual direct run uses the complete current set of controls. Only
// values actually present in a saved profile override its own defaults.
pub(crate) fn current_controls(data: &Value, recipe: &Value) -> (Value, Value) {
    let mut render = neutral_render();
    render.as_object_mut().unwrap().remove("geometry");
    let mut detail = neutral_detail();
    let raw = render["libraw"].as_object_mut().unwrap();
    for (key, value) in raw {
        let field = if key == "white_balance_mode" || key == "wb_multipliers" {
            key.clone()
        } else {
            format!("libraw_{key}")
        };
        if let Some(setting) = recipe.get(&field) {
            *value = setting.clone();
        }
    }
    for (dst, name) in [
        (&mut render, "render_adjustments"),
        (&mut detail, "detail_adjustments"),
    ] {
        if let Some(fields) = data[name].as_object() {
            let mut selected = fields.clone();
            selected.retain(|key, _| dst.get(key).is_some());
            overlay(dst, Value::Object(selected));
        }
    }
    (render, detail)
}

pub(super) fn for_queue(mut data: Value, apply: bool) -> Value {
    let detail = neutral_detail();
    // An explicitly saved subset is itself the state. Do not populate
    // missing sliders inside it with values from an unrelated photograph.
    if data["detail_adjustments"]
        .as_object()
        .is_none_or(|v| v.is_empty())
    {
        data["detail_adjustments"] = detail;
    }
    if data["render_adjustments"]
        .as_object()
        .is_none_or(|v| v.is_empty())
    {
        data["render_adjustments"] = neutral_render();
    } else if apply && data["render_adjustments"]["geometry"].is_null() {
        data["render_adjustments"]["geometry"] =
            json!({"crop_rect":null,"crop_normalized":null,"rotation_degrees":0.0});
    }
    let mut profiles = json!({"icc":null,"color_contrast":null,"detail":null,"raw_export":null});
    overlay(&mut profiles, data["adjustment_profiles"].take());
    data["adjustment_profiles"] = profiles;
    data["session"] =
        json!({"name":data["session"]["name"],"root_path":data["session"]["root_path"]});
    let mut ordered = serde_json::Map::new();
    let fields = data.as_object_mut().unwrap();
    for key in [
        "schema",
        "schema_version",
        "software",
        "status",
        "created_at",
        "updated_at",
        "session",
        "source",
        "development_profile",
        "adjustment_profiles",
        "recipe",
        "detail_adjustments",
        "render_adjustments",
        "color_management",
        "outputs",
        "raw_processing",
        "mtf_analysis",
        "color_samples",
    ] {
        if let Some(value) = fields.shift_remove(key) {
            ordered.insert(key.into(), value);
        }
    }
    ordered.append(fields);
    Value::Object(ordered)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn neutral_controls_are_explicit_and_separate_from_the_recipe() {
        let v = for_queue(
            json!({"detail_adjustments":{},"render_adjustments":{},"recipe":{"white_balance_mode":"camera_metadata"}}),
            true,
        );
        assert_eq!(v["detail_adjustments"]["radius"], 10);
        assert_eq!(
            v["render_adjustments"]["libraw"]["white_balance_mode"],
            "fixed"
        );
        assert_eq!(v["recipe"]["white_balance_mode"], "camera_metadata");
        assert_eq!(
            v["render_adjustments"]["tone_curve_channel_points"]["blue"][1][1],
            1.0
        );
    }
    #[test]
    fn saved_edits_and_extension_blocks_survive_queue_defaults() {
        let data = json!({"render_adjustments":{"tone_curve_enabled":false,"tone_curve_points":[[0.0,0.3],[1.0,1.0]],
          "geometry":{"rotation_degrees":90},"libraw":{"bright":1.25}},
          "detail_adjustments":{"radius":23},"extension":{"used":true},"mtf_analysis":{"test":2},
          "outputs":[{"tiff_path":"primera.tiff"}],"adjustment_profiles":{"detail":{"id":"d1"}}});
        let v = for_queue(data.clone(), true);
        for key in ["outputs", "extension", "mtf_analysis"] {
            assert_eq!(v[key], data[key]);
        }
        assert_eq!(v["detail_adjustments"]["radius"], 23);
        assert_eq!(v["render_adjustments"]["geometry"]["rotation_degrees"], 90);
        assert_eq!(v["render_adjustments"]["libraw"]["bright"], 1.25);
        assert_eq!(
            v["render_adjustments"]["tone_curve_points"],
            data["render_adjustments"]["tone_curve_points"]
        );
        assert_eq!(v["adjustment_profiles"]["detail"]["id"], "d1");
        assert_eq!(v, for_queue(v.clone(), true));
    }
}

#[cfg(test)]
mod white_balance_tests {
    use super::*;
    #[test]
    fn keep_a_deliberate_fixed_balance_and_camera_space() {
        let mut recipe = json!({"output_space":"srgb","white_balance_mode":"fixed","wb_multipliers":[1.25,1.0,1.0,1.0]});
        normalize_output(&mut recipe);
        assert_eq!(recipe["white_balance_mode"], "fixed");
        recipe["wb_multipliers"] = json!([1., 1., 1.]);
        recipe["output_space"] = json!("scene_linear_camera_rgb");
        normalize_output(&mut recipe);
        assert_eq!(recipe["white_balance_mode"], "fixed");
        recipe["output_space"] = json!("srgb");
        normalize_output(&mut recipe);
        assert_eq!(recipe["white_balance_mode"], "camera_metadata");
    }

    #[test]
    fn standard_output_interprets_numeric_strings_but_never_hides_invalid_channels() {
        for (wb, camera) in [
            (json!([" 1.0 ", 1, "1e0"]), true),
            (json!([1, "1.000", 1, "0.9999999"]), true),
            (json!([1, 1, 1, "0.998"]), false),
            (json!([1, 1, 1, 1, 0.75]), false),
            (json!([1, 1, 1, "NaN"]), false),
            (json!([1, 1]), false),
        ] {
            let mut recipe = json!({"output_space":"prophoto_rgb","white_balance_mode":" FiXeD ","wb_multipliers":wb});
            normalize_output(&mut recipe);
            let expected = if camera { "camera_metadata" } else { " FiXeD " };
            assert_eq!(recipe["white_balance_mode"], expected, "{wb}");
            assert_eq!(recipe["wb_multipliers"], wb);
        }
    }
}
