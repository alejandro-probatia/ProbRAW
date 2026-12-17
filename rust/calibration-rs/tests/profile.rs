use calibration_rs::port::profile;
use serde_json::{Value, json};

fn inputs() -> (Value, Value) {
    let rows: Vec<_> = (19..=24)
        .map(|id| {
            json!({
                "patch_id": format!("P{id}"),
                "measured_rgb": [0.25, 0.5, 0.125], "reference_lab": [50, 0, 0],
                "saturated_pixel_ratio": 0.0,
            })
        })
        .collect();
    let samples = json!({
        "chart_name":"Test", "chart_version":"1",
        "illuminant":"D50", "samples": rows,
    });
    let recipe = json!({
        "exposure_compensation": 0.0, "wb_multipliers": [1.0, 1.0],
        "profiling_mode": true, "white_balance_mode": "fixed",
        "denoise": "mild", "sharpen": "strong",
    });
    (samples, recipe)
}

#[test]
fn calibration_uses_last_patch_and_preserves_the_inputs() {
    let (mut samples, recipe) = inputs();
    let mut duplicate = samples["samples"][0].clone();
    duplicate["saturated_pixel_ratio"] = json!(0.5);
    samples["samples"].as_array_mut().unwrap().push(duplicate);
    let output = profile(&samples, &recipe).unwrap();
    assert_eq!(output["model"], "neutral_row_wb_density_v1");
    assert_eq!(output["neutral_patch_ids"].as_array().unwrap().len(), 5);
    assert_eq!(
        output["white_balance_multipliers"],
        json!([2.0, 1.0, 4.0, 1.0])
    );
    assert_eq!(
        output["neutral_patches"][0]["balanced_rgb"],
        json!([0.5, 0.5, 0.5])
    );
    assert_eq!(output["calibrated_recipe"]["sharpen"], "off");
    assert_eq!(recipe["sharpen"], "strong");
    let warnings = output["warnings"].as_array().unwrap();
    assert_eq!(warnings.len(), 2);
    assert!(warnings[0].as_str().unwrap().ends_with("P19"));
}

#[test]
fn exposure_limit_includes_non_neutral_patches() {
    let (mut samples, mut recipe) = inputs();
    samples["samples"].as_array_mut().unwrap().push(json!({
        "patch_id":"P01","measured_rgb":[10.0,0.1,0.1]
    }));
    recipe["profiling_mode"] = json!(false);
    let result = profile(&samples, &recipe).unwrap();
    assert_eq!(result["calibrated_recipe"]["sharpen"], "strong");
    assert!(result["exposure_compensation"].as_f64().unwrap() < -4.0);
    assert!(
        result["warnings"][0]
            .as_str()
            .unwrap()
            .contains("altas luces")
    );
}

#[test]
fn excluded_neutrals_are_not_reintroduced() {
    let (mut samples, recipe) = inputs();
    for row in samples["samples"].as_array_mut().unwrap() {
        row["saturated_pixel_ratio"] = json!(0.02000001);
    }
    assert!(
        profile(&samples, &recipe)
            .unwrap_err()
            .contains("saturados")
    );
    samples["samples"] = json!([]);
    assert!(
        profile(&samples, &recipe)
            .unwrap_err()
            .contains("al menos 3")
    );
}

#[test]
fn signal_and_balance_masks_are_distinct() {
    let (mut samples, recipe) = inputs();
    for row in samples["samples"].as_array_mut().unwrap() {
        row["reference_lab"][0] = json!(28.0);
    }
    assert!(profile(&samples, &recipe).is_ok());
    for row in samples["samples"].as_array_mut().unwrap() {
        row["measured_rgb"][0] = json!(0.0);
    }
    assert!(
        profile(&samples, &recipe)
            .unwrap_err()
            .contains("canal neutro")
    );
    for row in samples["samples"].as_array_mut().unwrap() {
        row["reference_lab"][0] = json!(6.0);
    }
    assert!(
        profile(&samples, &recipe)
            .unwrap_err()
            .contains("calibrar densidad")
    );
}
