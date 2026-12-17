use recipe_rs::port::native::{defaults, guard, load_recipe, save_recipe, scientific_guard};
use serde_json::json;
use std::fs;

#[test]
fn keys_and_values_in_declared_order() {
    let d = defaults();
    let keys: Vec<_> = d.as_object().unwrap().keys().collect();
    assert_eq!(keys[0], "raw_developer");
    assert_eq!(*keys.last().unwrap(), "use_cache");
    assert_eq!(d["wb_multipliers"], json!([1.0, 1.0, 1.0, 1.0]));
    assert_eq!(scientific_guard(&d)["is_scientific_safe"], true);
}

#[test]
fn yaml_precedence_and_lexical_types() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("recipe.yaml");
    fs::write(&path, "sampling_strategy: {mode: median, trim_percent: 0.4}\nsampling_trim_percent: 0.2\ndemosaic_edge_quality: 010\nilluminant_metadata: !!str off\nwb_multipliers: [1e-2,1e-3]\ndenoise: yes\ndenoise: off").unwrap();
    let d = load_recipe(&path).unwrap();
    assert_eq!(d["sampling_trim_percent"], 0.2);
    assert_eq!(d["sampling_strategy"], "median");
    assert_eq!(d["demosaic_edge_quality"], 8);
    assert_eq!(d["wb_multipliers"], json!(["1e-2", "1e-3"]));
    assert_eq!(d["illuminant_metadata"], "off");
    assert_eq!(d["denoise"], "off");
    for extension in ["json", "YML"] {
        let dest = dir
            .path()
            .join("nested")
            .join(format!("recipe.{extension}"));
        save_recipe(&d, &dest).unwrap();
        assert_eq!(d, load_recipe(&dest).unwrap());
    }
}

#[test]
fn coercions_and_nonfinite_fallback() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("recipe.json");
    fs::write(&path, r#"{"demosaic_edge_quality":"1_024","libraw_bright":"1_2.0","libraw_exp_shift":{"$float":"2.3"}}"#).unwrap();
    let d = load_recipe(&path).unwrap();
    assert_eq!(d["demosaic_edge_quality"], 1024);
    assert_eq!(d["libraw_bright"], 12.0);
    assert_eq!(d["libraw_exp_shift"], 1.0);
    for value in ["NaN", "Infinity", "\"NaN\""] {
        fs::write(&path, format!(r#"{{"libraw_bright":{value}}}"#)).unwrap();
        assert!(load_recipe(&path).is_err());
    }
    let yaml = path.with_extension("yaml");
    fs::write(&yaml, "exposure_compensation: .nan").unwrap();
    assert!(load_recipe(&yaml).is_err());
}

#[test]
fn warnings_and_unguarded_mode() {
    assert_eq!(
        guard(&json!({"libraw_bright":1.0000001})).unwrap()["is_scientific_safe"],
        true
    );
    assert_eq!(
        guard(&json!({"libraw_bright":1.000002})).unwrap()["is_scientific_safe"],
        false
    );
    let mut d = json!({"denoise":"soft","sharpen":"strong","tone_curve":"gamma:2.2","white_balance_mode":" Auto ", "output_linear":false,"libraw_auto_bright":true});
    assert_eq!(guard(&d).unwrap()["warnings"].as_array().unwrap().len(), 6);
    d["profiling_mode"] = json!(false);
    assert_eq!(guard(&d).unwrap()["warnings"], json!([]));
    assert!(guard(&json!({"tone_curve":null})).is_err());
}
