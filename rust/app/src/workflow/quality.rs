//! Quality report for the training set and held-out captures. Keep patch
//! ordering and independent validation separate from training acceptance.
use super::{PathBuf, Value, policy::Limits};
use crate::geometry::openblas;
use libloading::Library;
use serde_json::json;

fn is_neutral(row: &Value) -> bool {
    matches!(
        row["patch_id"].as_str(),
        Some("P19" | "P20" | "P21" | "P22" | "P23" | "P24")
    )
}

pub(super) fn neutrals(errors: &Value) -> Option<Value> {
    let mut patches = vec![];
    for row in errors.as_array()?.iter().filter(|p| is_neutral(p)) {
        let delta =
            |i: usize| Some(row["profile_lab"][i].as_f64()? - row["reference_lab"][i].as_f64()?);
        let (l, a, b) = (delta(0)?, delta(1)?, delta(2)?);
        let residual = (a.powf(2.) + b.powf(2.)).powf(0.5);
        patches.push(json!({"patch_id":row["patch_id"], "delta_l":l, "delta_a":a, "delta_b":b,"ab_residual":residual}));
    }
    if patches.is_empty() {
        return Some(Value::Null);
    }
    let values = |key: &str| {
        patches
            .iter()
            .map(|p| p[key].as_f64())
            .collect::<Option<Vec<_>>>()
    };
    let mean = |k: &str| Some(values(k)?.iter().sum::<f64>() / patches.len() as f64);
    let maxabs = |k: &str| values(k)?.into_iter().map(f64::abs).reduce(f64::max);
    Some(json!({"patch_count":patches.len(),
        "mean_ab_residual":mean("ab_residual")?,"max_ab_residual":maxabs("ab_residual")?,
        "mean_delta_a":mean("delta_a")?,"mean_delta_b":mean("delta_b")?,
        "max_abs_delta_a":maxabs("delta_a")?,"max_abs_delta_b":maxabs("delta_b")?,
        "patches":patches}))
}

type Dot = unsafe extern "C" fn(i64, *const f64, i64, *const f64, i64) -> f64;
type Gemv = unsafe extern "C" fn(
    i32,
    i32,
    i64,
    i64,
    f64,
    *const f64,
    i64,
    *const f64,
    i64,
    f64,
    *mut f64,
    i64,
);

fn gradient(lib: &Library, neutral: &[Value]) -> Option<Option<f64>> {
    let mut rows: Vec<[f64; 3]> = Vec::new();
    let mut rhs = vec![];
    for patch in neutral {
        if let Some([x, y]) = patch["sample_center"].as_array().map(Vec::as_slice) {
            rows.push([x.as_f64()?, y.as_f64()?, 1.]);
            rhs.push(patch["residual_ev"].as_f64()?);
        }
    }
    if rows.len() < 3 {
        return Some(None);
    }
    let n = i64::try_from(rows.len()).ok()?;
    let mut design = (0..3)
        .flat_map(|i| rows.iter().map(move |r| r[i]))
        .collect::<Vec<_>>();
    let mut singular = [0.; 3];
    let mut rank = 0_i64;
    let mut predicted = vec![0_f64; rows.len()];
    // SAFETY: The project's ILP64 library stays loaded. DGELSD receives
    // column-major n x 3 A, n x 1 B with n>=3 and three singular values.
    // GEMV reads the original row-major design, and the first three entries
    // of the solution. All writable buffers are separate.
    unsafe {
        let solve = lib
            .get::<crate::builder::Gelsd>(b"scipy_LAPACKE_dgelsd64_\0")
            .ok()?;
        let gemv = lib.get::<Gemv>(b"scipy_cblas_dgemv64_\0").ok()?;
        if solve(
            102,
            n,
            3,
            1,
            design.as_mut_ptr(),
            n,
            rhs.as_mut_ptr(),
            n,
            singular.as_mut_ptr(),
            n as f64 * f64::EPSILON,
            &mut rank,
        ) != 0
        {
            return Some(None);
        }
        gemv(
            101,
            111,
            n,
            3,
            1.,
            rows.as_ptr().cast(),
            3,
            rhs.as_ptr(),
            1,
            0.,
            predicted.as_mut_ptr(),
            1,
        );
    }
    Some(Some(spread(&predicted)?))
}

fn spread(v: &[f64]) -> Option<f64> {
    Some(v.iter().copied().reduce(f64::max)? - v.iter().copied().reduce(f64::min)?)
}
fn median(v: &[f64]) -> Option<f64> {
    super::measure::median(v.iter().copied().map(Some))
}
fn luma(lib: &Library, row: &Value) -> Option<f64> {
    let rgb = &row["measured_rgb"];
    let channel = |i: usize| Some(rgb[i].as_f64()?.clamp(0., 1.));
    let v = [channel(0)?, channel(1)?, channel(2)?];
    let weights = [0.2126, 0.7152, 0.0722];
    // SAFETY: DDOT reads two contiguous arrays of three doubles, stride 1.
    let y = unsafe {
        let dot = lib.get::<Dot>(b"scipy_cblas_ddot64_\0").ok()?;
        dot(3, v.as_ptr(), 1, weights.as_ptr(), 1)
    };
    y.is_finite().then_some(y)
}

fn sample_quality(lib: &Library, set: &Value) -> Option<Value> {
    let rows = set["samples"].as_array()?;
    let series = |k: &str| {
        rows.iter()
            .map(|row| row[k].as_f64())
            .collect::<Option<Vec<_>>>()
    };
    let sat = series("saturated_pixel_ratio")?;
    let excl = series("excluded_pixel_ratio")?;
    let lumas = rows
        .iter()
        .map(|row| luma(lib, row))
        .collect::<Option<Vec<_>>>()?;
    let peak = |v: &[f64]| v.iter().copied().reduce(f64::max);
    Some(json!({"patch_count":rows.len(),
        "max_saturated_pixel_ratio":peak(&sat)?,"median_saturated_pixel_ratio":median(&sat)?,
        "max_excluded_pixel_ratio":peak(&excl)?,"median_excluded_pixel_ratio":median(&excl)?,
        "min_patch_luma":lumas.iter().copied().reduce(f64::min)?,"median_patch_luma":median(&lumas)?,
        "max_patch_luma":peak(&lumas)?}))
}

fn capture(lib: &Library, set: &Value) -> Option<Value> {
    let mut lumas = vec![];
    let mut neutral_lumas = vec![];
    let mut densities = vec![];
    let mut neutral = vec![];
    for patch in set["samples"].as_array()? {
        let lum = luma(lib, patch)?;
        lumas.push(lum);
        if !is_neutral(patch) {
            continue;
        }
        let Some(l) = patch["reference_lab"][0].as_f64() else {
            continue;
        };
        neutral_lumas.push(lum);
        let y = (l + 16.) / 116.;
        let reference = if y > 6. / 29. {
            y.powf(3.)
        } else {
            l / 903.2962962962963
        }
        .max(1e-6);
        let measured = lum.max(1e-6);
        let density = (measured / reference).log2();
        densities.push(density);
        neutral.push(
            json!({"patch_id":patch["patch_id"],"measured_luma":measured,
            "reference_y":reference,"density_ev":density,"sample_center":patch["sample_center"]}),
        );
    }
    let mut residuals = vec![];
    if !densities.is_empty() {
        let mid = median(&densities)?;
        for (item, d) in neutral.iter_mut().zip(densities) {
            item["residual_ev"] = json!(d - mid);
            residuals.push(d - mid);
        }
    }
    let range = if residuals.len() < 3 {
        None
    } else {
        spread(&residuals)
    };
    let high = |v: &[f64]| v.iter().copied().reduce(f64::max);
    let low = |v: &[f64]| v.iter().copied().reduce(f64::min);
    Some(
        json!({"chart_name":set["chart_name"],"patch_count":lumas.len(),
        "min_luma":low(&lumas)?,"median_luma":median(&lumas)?,"max_luma":high(&lumas)?,
        "brightest_neutral_luma":high(&neutral_lumas),"darkest_neutral_luma":low(&neutral_lumas),
        "neutral_density_spread_ev":range,"neutral_illumination_gradient_ev":crate::geometry::least_squares(|| gradient(lib,&neutral))?,
        "neutral_density_residuals_ev":neutral}),
    )
}

fn captures(lib: &Library, sets: &[Value]) -> Option<Value> {
    if sets.is_empty() {
        return Some(Value::Null);
    }
    let rows = sets
        .iter()
        .map(|s| capture(lib, s))
        .collect::<Option<Vec<_>>>()?;
    let reduce =
        |k: &str, f: fn(f64, f64) -> f64| rows.iter().filter_map(|r| r[k].as_f64()).reduce(f);
    Some(json!({"capture_count":rows.len(),"captures":rows,
        "min_brightest_neutral_luma":reduce("brightest_neutral_luma",f64::min),
        "min_median_luma":reduce("median_luma",f64::min),
        "max_neutral_density_spread_ev":reduce("neutral_density_spread_ev",f64::max),
        "max_neutral_illumination_gradient_ev":reduce("neutral_illumination_gradient_ev",f64::max)}))
}

pub(super) struct Data<'a> {
    pub files: &'a [PathBuf],
    pub samples: &'a Value,
    pub images: &'a [Value],
    pub evaluation: &'a Value,
}

struct Assessment {
    quality: Value,
    captures: Value,
    worst: Vec<Value>,
    outliers: Vec<Value>,
    neutral: Value,
}

impl Data<'_> {
    fn assess(&self, lib: &Library, limit: f64) -> Option<Assessment> {
        if self.images.is_empty() {
            return Some(Assessment {
                quality: Value::Null,
                captures: Value::Null,
                worst: vec![],
                outliers: vec![],
                neutral: Value::Null,
            });
        }
        let errors = &self.evaluation["patch_errors"];
        let mut worst = vec![];
        for row in errors.as_array()? {
            worst.push(
                json!({"patch_id":row["patch_id"],"delta_e76":row["delta_e76"].as_f64()?,
                "delta_e2000":row["delta_e2000"].as_f64()?}),
            );
        }
        worst.sort_by(|a, b| {
            b["delta_e2000"]
                .as_f64()
                .partial_cmp(&a["delta_e2000"].as_f64())
                .unwrap_or(std::cmp::Ordering::Equal)
        });
        let outliers = worst
            .iter()
            .filter(|p| p["delta_e2000"].as_f64().is_some_and(|v| v > limit))
            .cloned()
            .collect();
        worst.truncate(8);
        Some(Assessment {
            quality: sample_quality(lib, self.samples)?,
            captures: captures(lib, self.images)?,
            worst,
            outliers,
            neutral: neutrals(errors)?,
        })
    }
}

fn check(id: &str, severity: &str, value: f64, limit: f64) -> Value {
    json!({"id":id,"severity":severity,"value":value,"limit":limit,"passed":value<=limit})
}

fn signal(label: &str, values: &Value, checks: &mut Vec<Value>) {
    if values.is_null() {
        return;
    }
    let bright = values["min_brightest_neutral_luma"].as_f64();
    let mid = values["min_median_luma"].as_f64();
    checks.push(
        json!({"id":format!("{label}_low_signal"),"severity":"warning",
        "brightest_neutral_luma_min":bright,"brightest_neutral_luma_limit":0.25,
        "median_luma_min":mid,"median_luma_limit":0.05,
        "passed":bright.is_some_and(|b|b>=0.25)&&mid.is_some_and(|m|m>=0.05)}),
    );
    if let Some(v) = values["max_neutral_density_spread_ev"].as_f64() {
        checks.push(check(
            &format!("{label}_neutral_density_spread"),
            "warning",
            v,
            0.35,
        ));
    }
    if let Some(v) = values["max_neutral_illumination_gradient_ev"].as_f64() {
        let mut item = check(
            &format!("{label}_neutral_illumination_gradient"),
            "warning",
            v,
            0.25,
        );
        item["message"] = json!("estimacion por fila neutra; no sustituye una medicion flat-field");
        checks.push(item);
    }
}

pub(super) fn report(
    train: Data<'_>,
    reserved: Data<'_>,
    skipped: &[Value],
    limits: Limits,
) -> Option<Value> {
    let lib = openblas()?;
    let present = reserved.evaluation.is_object();
    let mut checks = vec![
        json!({"id":"validation_samples_available","severity":"warning","passed":present,
        "message": if present {"hay muestras independientes de validacion"} else {"no hay muestras independientes validas; la validacion independiente queda como diagnostico no concluyente"}}),
    ];
    let error = &reserved.evaluation["error_summary"];
    if present {
        for (name, lim) in [
            ("mean_delta_e2000", limits.mean),
            ("max_delta_e2000", limits.max),
        ] {
            checks.push(check(
                &format!("validation_{name}"),
                "error",
                error[name].as_f64()?,
                lim,
            ));
        }
    }
    let a = train.assess(&lib, limits.max)?;
    let b = reserved.assess(&lib, limits.max)?;
    let pairs = [("training", &a), ("validation", &b)];
    for (label, q) in pairs {
        if let Some(max) = q.quality["max_saturated_pixel_ratio"].as_f64() {
            checks.push(check(
                &format!("{label}_max_saturation"),
                "warning",
                max,
                0.02,
            ));
        }
    }
    for (label, q) in pairs {
        signal(label, &q.captures, &mut checks);
    }
    for (label, q) in pairs {
        if !q.outliers.is_empty() {
            let ids = q
                .outliers
                .iter()
                .map(|v| &v["patch_id"])
                .collect::<Vec<_>>();
            checks.push(
                json!({"id":format!("{label}_patch_delta_e2000_outliers"),"severity":"warning",
                "value":q.outliers.len(),"limit":limits.max,"passed":false,"patch_ids":ids}),
            );
        }
    }
    for (label, q) in pairs {
        if let Some(v) = q.neutral["max_ab_residual"].as_f64() {
            let mut item = check(&format!("{label}_neutral_axis_residual"), "warning", v, 3.);
            item["message"] = json!(
                "deriva a*/b* en fila neutra; aviso de dominantes sin bloquear la generacion"
            );
            checks.push(item);
        }
    }
    let state = if !present {
        "not_validated"
    } else if checks
        .iter()
        .any(|c| c["severity"] == "error" && c["passed"] == false)
    {
        "rejected"
    } else {
        "validated"
    };
    Some(json!({
        "status":state,"training_captures":train.files,"validation_captures":reserved.files,
        "thresholds":limits.thresholds(),"training_error_summary":train.evaluation["error_summary"],
        "validation_error_summary":error,
        "training_sample_quality":a.quality,"validation_sample_quality":b.quality,
        "training_capture_quality":a.captures,"validation_capture_quality":b.captures,
        "training_worst_patches":a.worst,"validation_worst_patches":b.worst,
        "training_patch_outliers":a.outliers,"validation_patch_outliers":b.outliers,
        "training_neutral_axis_error":a.neutral,"validation_neutral_axis_error":b.neutral,
        "validation_skipped":skipped,"checks":checks
    }))
}
