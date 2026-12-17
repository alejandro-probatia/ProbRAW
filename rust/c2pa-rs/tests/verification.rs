use c2pa_rs::port::{UNSUPPORTED, exact_json, verify};
use serde_json::{Value, json};

fn assess(store: Value, external: Value) -> Result<Value, String> {
    verify(
        store,
        "raw".into(),
        "out".into(),
        external,
        "read".into(),
        "".into(),
        "final.tif".into(),
    )
}

fn claim() -> Value {
    json!({"assertions":[{"label":"org.probatia.nexoraw.raw-link",
        "data":{"raw_identity":{"sha256":"raw"},"render_settings":{
            "settings_sha256":"44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a"}}}]})
}

#[test]
fn a_missing_claim_is_never_a_success() {
    assert!(assess(json!({}), json!({})).is_err());
    assert!(assess(json!({"assertions":[]}), json!({})).is_err());
    assert!(
        assess(
            json!({"assertions":[{"label":"org.probatia.probraw.raw-link","data":"invalid"}]}),
            json!({})
        )
        .is_err()
    );
    assert_eq!(
        exact_json(r#"{"n":98765432101234567890123}"#).unwrap_err(),
        UNSUPPORTED
    );
}

#[test]
fn unsupported_numbers_are_never_rehashed_as_different_values() {
    for token in [
        "-0",
        "NaN",
        "Infinity",
        "-Infinity",
        "1e9999",
        "18446744073709551616",
    ] {
        let mut store = claim();
        store["assertions"][0]["data"] =
            json!(format!(r#"{{"render_settings":{{"number":{token}}}}}"#));
        assert_eq!(assess(store, json!({})).unwrap_err(), UNSUPPORTED);
    }
    let valid = r#"{"name":"quote \" -0 Infinity -Infinity NaN 💡", "gain":-0.0}"#;
    assert_eq!(exact_json(valid).unwrap()["gain"].to_string(), "-0.0");
}

#[test]
fn local_trust_and_external_file_are_independent() {
    let mut store = claim();
    store["validation_status"] = json!([{"code":"signingCredential.untrusted"}]);
    let missing = assess(store.clone(), json!({})).unwrap();
    assert_eq!(missing["status"], "failed");
    assert_eq!(missing["c2pa_signature_valid"], true);
    assert_eq!(
        missing["c2pa_trust_status"]["untrusted_signing_credential_only"],
        true
    );
    let report = json!({"entries":[{"source_sha256":"raw","output_sha256":"wrong"},{"output_tiff":"final.tif","output_sha256":"out"}]});
    assert_eq!(
        assess(store.clone(), report.clone()).unwrap()["status"],
        "ok"
    );
    store["validation_status"] =
        json!(["signingCredential.untrusted", "assertion.dataHash.mismatch"]);
    let rejected = assess(store, report).unwrap();
    assert_eq!(rejected["status"], "failed");
    assert_eq!(rejected["c2pa_signature_valid"], false);
    assert_eq!(
        rejected["c2pa_trust_status"]["fatal_codes"],
        json!(["assertion.dataHash.mismatch"])
    );
}

#[test]
fn invalid_settings_and_changed_raw_both_fail() {
    let mut store = claim();
    let link = &mut store["assertions"][0]["data"];
    link["raw_identity"]["sha256"] = json!("changed");
    link["render_settings"]["field"] = json!([1.0, 1e-7, "cámara"]);
    let result = assess(
        store,
        json!({"entries":[{"source_sha256":"raw","output_sha256":"out"}]}),
    )
    .unwrap();
    assert_eq!(result["raw_matches_c2pa_assertion"], false);
    assert_eq!(result["render_settings_hash"]["ok"], false);
    assert_eq!(result["external_manifest"]["ok"], true);
    assert_eq!(result["status"], "failed");
}
