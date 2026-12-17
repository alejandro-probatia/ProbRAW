use qa_rs::port::compare_qa_reports;
use serde_json::json;
use std::path::{Path, PathBuf};

#[test]
fn python_text_serialization() {
    let data = json!({"é":"📷", "ev":1e-5, "n":-0.0});
    let expected = "{\n  \"é\": \"📷\",\n  \"ev\": 1e-05,\n  \"n\": -0.0\n}"
        .replace('\n', if cfg!(windows) { "\r\n" } else { "\n" });
    assert_eq!(qa_rs::port::dump_unicode(&data), expected);
    assert_eq!(
        qa_rs::port::dump(&data),
        expected
            .replace('é', r"\u00e9")
            .replace('📷', r"\ud83d\udcf7")
    );
}

fn fixture(file: &str) -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("tests")
        .join(file)
}

#[test]
fn report_count_precedes_file_access() {
    let err = compare_qa_reports(vec![fixture("missing")]).unwrap_err();
    assert_eq!(
        err,
        "RuntimeError: Se necesitan al menos dos reportes QA para comparar sesiones."
    );
}

#[test]
fn stable_extremes_and_session_order() {
    let baseline = fixture("initial.json");
    let current = fixture("current.json");
    let summary = compare_qa_reports(vec![baseline, current]).unwrap();
    assert_eq!(
        summary["best_validation_mean_delta_e2000"]["label"],
        "tests/initial"
    );
    assert_eq!(
        summary["worst_validation_mean_delta_e2000"]["label"],
        "tests/current"
    );
    assert_eq!(summary["sessions"][0]["validation_mean_delta_e2000"], 2.5);
    assert_eq!(
        summary["sessions"][0]["validation_patch_outliers"],
        json!(["P02"])
    );
    assert_eq!(
        summary["sessions"][0]["capture_quality"]["min_median_luma"],
        0.15
    );
    assert_eq!(
        summary["sessions"][1]["capture_quality"]["capture_count"],
        2
    );
    assert_eq!(
        summary["sessions"][1]["worst_validation_patches"]
            .as_array()
            .unwrap()
            .len(),
        4
    );
}

#[test]
fn duplicates_count_but_delta_ids_are_unique() {
    let report =
        compare_qa_reports(vec![fixture("initial.json"), fixture("current.json")]).unwrap();
    let change = &report["deltas_vs_baseline"][0];
    assert_eq!(change["new_failed_checks"], json!(["B", "ñ"]));
    assert_eq!(change["resolved_failed_checks"], json!(["A"]));
    assert_eq!(change["failed_warning_count_delta"], -1);
    assert_eq!(change["failed_error_count_delta"], 3);
    assert_eq!(change["validation_mean_delta_e2000_delta"], 0.0);
    assert!(change["validation_max_delta_e2000_delta"].is_null());
}

#[test]
fn missing_path_is_identified_in_exception() {
    let paths = vec![fixture("initial.json"), fixture("missing.json")];
    let err = compare_qa_reports(paths).unwrap_err();
    let detail: serde_json::Value = serde_json::from_str(&err).unwrap();
    assert_eq!(detail["$error"]["type"], "FileNotFoundError");
    assert_eq!(detail["$error"]["filename"], json!(fixture("missing.json")));
}
