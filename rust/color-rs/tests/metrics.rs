use color_rs::port::*;
use serde_json::json;

#[test]
fn euclidean_distance_and_neutral_lightness() {
    assert_eq!(delta_e76(0., 0., 0., 3., 4., 12.), Ok(13.));
    assert_eq!(delta_e2000(40., 0., 0., 60., 0., 0.), Ok(20.));
    assert_eq!(delta_e2000(60., 0., 0., 40., 0., 0.), Ok(20.));
}

#[test]
fn hue_wraparound_and_equal_colours() {
    let seam = delta_e2000(48., 14., -0.01, 48., 14., 0.01);
    assert_eq!(seam, delta_e2000(48., 14., 0.01, 48., 14., -0.01));
    assert!(seam.is_ok_and(|d| d > 0. && d < 0.02));
    assert_eq!(delta_e2000(71., -6., 11., 71., -6., 11.), Ok(0.));
}

#[test]
fn white_and_black_use_d50() {
    let white = [0.9642956764295677, 1., 0.8251046025104605];
    assert_eq!(lab_to_xyz_d50(100., 0., 0.), Ok(white.to_vec()));
    assert_eq!(
        xyz_to_lab_d50(white[0], white[1], white[2]),
        Ok(vec![100., 0., 0.])
    );
    assert_eq!(lab_to_xyz_d50(0., 0., 0.), Ok(vec![0.; 3]));
    assert_eq!(xyz_to_lab_d50(0., 0., 0.), Ok(vec![0.; 3]));
}

#[test]
fn reduction_order_and_linear_percentile() -> Result<(), String> {
    let empty = summarize(vec![])?;
    assert_eq!(empty, json!({"mean":0.0,"median":0.0,"p95":0.0,"max":0.0}));
    let summary = summarize(vec![4., 2., 1., 3.])?;
    assert_eq!(summary["median"], 2.5);
    assert_eq!(summary["p95"], 3.8499999999999996);
    assert_eq!(
        summarize([1e16, 1., -1e16, 1.].repeat(33))?["mean"],
        1. / 132.
    );
    Ok(())
}

#[test]
fn maximum_keeps_last_of_signed_zeros() -> Result<(), String> {
    for last in [0.0f64, -0.0] {
        let summary = summarize(vec![-last, -1., last])?;
        assert_eq!(
            summary["max"].as_f64().map(f64::to_bits),
            Some(last.to_bits())
        );
    }
    Ok(())
}
