use cgats_rs::port::{cgats_text, render, utc_stamp};
use serde_json::json;

const STAMP: &str = "2026-01-02T03:04:05.006007+00:00";

#[test]
fn utc_precision_matches_datetime_isoformat() {
    assert_eq!(utc_stamp(0).unwrap(), "1970-01-01T00:00:00+00:00");
    assert_eq!(utc_stamp(1).unwrap(), "1970-01-01T00:00:00.000001+00:00");
    assert_eq!(utc_stamp(-1).unwrap(), "1969-12-31T23:59:59.999999+00:00");
}

#[test]
fn metadata_is_ascii_and_quotes_are_escaped() {
    assert_eq!(
        cgats_text("lúz 🔬 \"A\" \\ B".into()).unwrap(),
        "lz  'A' / B"
    );
}

#[test]
fn one_transform_per_referenced_patch_in_source_order() {
    let data = json!({
        "chart_name":"Carta", "chart_version":"1", "illuminant":"D50", "strategy":"",
        "samples":[
            {"patch_id":"P03","measured_rgb":[-0.0,1.2,0.25],"reference_lab":[1,2,3]},
            {"patch_id":"omit","reference_lab":null},
            {"patch_id":"P01","measured_rgb":[0.01,0.02,0.03],"reference_lab":[4,5,6]}
        ]
    });
    let mut calls = Vec::new();
    let text = render(&data, STAMP, |l, a, b| {
        calls.push([l, a, b]);
        Ok(vec![l / 100.0, a / 100.0, b / 100.0])
    })
    .unwrap();
    assert_eq!(calls, [[1., 2., 3.], [4., 5., 6.]]);
    assert!(text.contains(&format!("CREATED \"{STAMP}\"")));
    assert!(text.contains("NUMBER_OF_SETS 2"));
    assert!(!text.contains("SAMPLING_STRATEGY"));
    assert!(!text.contains("omit"));
    assert_eq!(
        text.lines().rev().nth(2).unwrap(),
        "P03 1.000000 2.000000 3.000000 -0.000000 120.000000 25.000000"
    );
    assert_eq!(
        text.lines().rev().nth(1).unwrap(),
        "P01 4.000000 5.000000 6.000000 1.000000 2.000000 3.000000"
    );
    assert!(text.ends_with(if cfg!(windows) {
        "END_DATA\r\n"
    } else {
        "END_DATA\n"
    }));
}

#[test]
fn skips_unreferenced_data_but_requires_at_least_one_patch() {
    let samples = json!({"samples":[{"patch_id":"X","reference_lab":null}]});
    let error = render(&samples, STAMP, |_, _, _| panic!("unexpected transform")).unwrap_err();
    assert_eq!(
        error,
        "RuntimeError: No hay parches con reference_lab para construir/validar perfil"
    );
}

#[test]
fn malformed_measurements_are_left_to_the_original() {
    let samples =
        json!({"samples":[{"patch_id":"P01","reference_lab":[0,0,0],"measured_rgb":[0,1]}]});
    let error = render(&samples, STAMP, |_, _, _| panic!("unexpected transform")).unwrap_err();
    assert!(!error.starts_with("RuntimeError: "));
}
