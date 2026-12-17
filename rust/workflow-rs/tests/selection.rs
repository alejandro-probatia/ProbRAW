use workflow_rs::port::{measurement_recipe, partition};
#[test]
fn preferred_file_stays_in_training() {
    assert_eq!(
        partition(vec![1, 2, 3], 1, vec![3]).unwrap(),
        vec![vec![1, 3], vec![2]]
    );
    assert_eq!(
        partition(vec![9], 2, vec![]).unwrap(),
        vec![vec![9], vec![]]
    );
}
#[test]
fn guard_is_ordered() {
    let profile = measurement_recipe(
        "auto".into(),
        serde_json::json!([1., 1., 1., 1.]),
        serde_json::json!(0.5),
        "off".into(),
        "off".into(),
        "linear".into(),
        true,
        "camera".into(),
        true,
    )
    .unwrap();
    assert_eq!(
        profile["changed_fields"],
        serde_json::json!(["white_balance_mode", "exposure_compensation"])
    );
    assert_eq!(profile["exposure_compensation"], 0.);
}
