use diagnostics_rs::port::{amaze, c2pa_status};
use serde_json::json;

#[test]
fn missing_components_are_reported_in_dependency_order() {
    let status = c2pa_status(
        "1".into(),
        vec!["Builder".into(), "Signer".into()],
        vec!["c2pa_c.dll".into()],
    )
    .unwrap();
    assert_eq!(status["status"], "incomplete");
    assert_eq!(
        status["missing_api"],
        json!(["C2paSignerInfo", "C2paSigningAlg", "Reader"])
    );
}

#[test]
fn amaze_requires_gpl3() {
    let report = |flags| amaze("1".into(), "v1".into(), "0.22".into(), flags).unwrap();
    assert_eq!(
        report(json!({"DEMOSAIC_PACK_GPL2":true}))["status"],
        "missing_gpl3"
    );
    assert_eq!(
        report(json!({"DEMOSAIC_PACK_GPL3":true}))["amaze_supported"],
        true
    );
}
