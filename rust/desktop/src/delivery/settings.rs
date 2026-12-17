//! Serialize the controls actually used by the desktop, in the units of
//! _detail_adjustment_kwargs_from_state and _render_adjustment_kwargs_from_state.
use serde_json::{Value, json};
pub(super) fn detail(state: &Value, apply: bool) -> Value {
    let value = |k: &str, default: f64| {
        if apply {
            state[k].as_f64().unwrap_or(default)
        } else {
            0.
        }
    };
    json!({
        "applied":apply,
        "denoise_luminance":value("noise_luma",0.)/100.,
        "denoise_color":value("noise_color",0.)/100.,
        "sharpen_amount":value("sharpen",0.)/100.,
        "sharpen_radius":value("radius",10.)/10.,
        "lateral_ca_red_scale":1.+value("ca_red",0.)/10000.,
        "lateral_ca_blue_scale":1.+value("ca_blue",0.)/10000.
    })
}
pub(super) fn geometry(state: &Value) -> Value {
    let value = &state["geometry"];
    json!({"crop_normalized":value["crop_normalized"],"crop_rect":value["crop_rect"],
        "rotation_degrees":value["rotation_degrees"].as_f64().unwrap_or(0.)})
}
// Sidecars preserve insertion order. Proof serialisation has its own order.
pub(super) fn sidecar_geometry(value: &Value) -> Value {
    json!({"crop_rect":value["crop_rect"],"crop_normalized":value["crop_normalized"],
        "rotation_degrees":value["rotation_degrees"]})
}

pub(super) fn render(state: &Value, geometry: &Value, apply: bool) -> Value {
    if !apply {
        return json!({"applied":false});
    }
    let mut result = json!({"applied":true,"geometry":geometry,"neutral_kelvin":5003.0});
    for (name, default) in [
        ("temperature_kelvin", 5003.),
        ("tint", 0.),
        ("brightness_ev", 0.),
        ("black_point", 0.),
        ("contrast", 0.),
        ("shadows", 0.),
        ("highlights", 0.),
        ("whites", 0.),
        ("blacks", 0.),
        ("midtone", 1.),
        ("vibrance", 0.),
        ("saturation", 0.),
        ("grade_shadows_hue", 240.),
        ("grade_shadows_saturation", 0.),
        ("grade_midtones_hue", 45.),
        ("grade_midtones_saturation", 0.),
        ("grade_highlights_hue", 50.),
        ("grade_highlights_saturation", 0.),
        ("grade_blending", 0.5),
        ("grade_balance", 0.),
        ("tone_curve_black_point", 0.),
        ("tone_curve_white_point", 1.),
    ] {
        result[name] = json!(state[name].as_f64().unwrap_or(default));
    }
    let minimum = state["black_point"].as_f64().unwrap_or(0.) + 0.001;
    result["white_point"] = json!(state["white_point"].as_f64().unwrap_or(1.).max(minimum));
    for name in ["tone_curve_points", "tone_curve_channel_points"] {
        result[name] = if state["tone_curve_enabled"] == true {
            state[name].clone()
        } else {
            Value::Null
        };
    }
    result
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn report_uses_applied_units_and_omits_inactive_curve_points() {
        let state = json!({"noise_luma":43,"ca_red":25,"radius":15,"sharpen":85,
            "tone_curve_enabled":false,"tone_curve_points":[[0,0],[1,1]],"black_point":0.1});
        let d = detail(&state, true);
        assert_eq!(d["denoise_luminance"], 0.43);
        assert_eq!(d["sharpen_amount"], 0.85);
        assert_eq!(d["sharpen_radius"], 1.5);
        assert_eq!(d["lateral_ca_red_scale"], 1.0025);
        assert_eq!(detail(&state, false)["sharpen_radius"], 0.0);
        let g = geometry(&state);
        assert_eq!(g["rotation_degrees"], 0.0);
        let r = render(&state, &g, true);
        assert!(r["tone_curve_points"].is_null());
        assert_eq!(r["black_point"], 0.1);
        assert_eq!(render(&state, &g, false), json!({"applied":false}));
    }
}

#[cfg(test)]
mod sidecar_tests {
    use super::*;
    #[test]
    fn sidecar_keeps_pixel_bounds_before_normalized_crop() {
        let state = json!({"geometry":{"crop_normalized":[0.125,0.125,0.75,0.75],
            "crop_rect":[45,30,270,180],"rotation_degrees":90}});
        let mut region = geometry(&state);
        crate::geometry::resolve(&mut region, 720, 480).unwrap();
        assert_eq!(
            sidecar_geometry(&region).to_string(),
            r#"{"crop_rect":[90,60,540,360],"crop_normalized":[0.125,0.125,0.75,0.75],"rotation_degrees":90.0}"#
        );
    }
}
