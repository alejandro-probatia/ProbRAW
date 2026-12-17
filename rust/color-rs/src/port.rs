//! D50 / 2° and pairwise colour differences for ProbRAW.
//! Keep the evaluation order of Colour 0.4.7 and NumPy's binary64 reductions.
//! The scaffold maps one Lab or XYZ row to three f64 arguments.
#![deny(unsafe_code)]

use d50_rs::{D50, pow};
use serde_json::{Value, json};

// On MinGW, f64 methods can go through a different math implementation in a DLL
// than in a binary. Match the Windows NumPy build's C runtime in both.
#[cfg_attr(windows, link(name = "ucrtbase", kind = "raw-dylib"))]
#[cfg_attr(unix, link(name = "m"))]
#[expect(
    unsafe_code,
    reason = "Use the same C math ABI in binaries and extension modules"
)]
// SAFETY: UCRT's C math functions take one or two doubles and return a
// double. They accept every f64, including NaNs, and have no pointer arguments.
unsafe extern "C" {
    safe fn atan2(y: f64, x: f64) -> f64;
    safe fn sin(angle: f64) -> f64;
    safe fn cos(angle: f64) -> f64;
    safe fn exp(x: f64) -> f64;
}

pub fn delta_e76(l1: f64, a1: f64, b1: f64, l2: f64, a2: f64, b2: f64) -> Result<f64, String> {
    Ok(((l1 - l2).powi(2) + (a1 - a2).powi(2) + (b1 - b2).powi(2)).sqrt())
}

fn chroma_weight(c: f64) -> f64 {
    let p = pow(c, 7.);
    (p / (p + 25f64.powi(7))).sqrt()
}

fn hue(a: f64, b: f64) -> f64 {
    if a == 0. && b == 0. {
        0.
    } else {
        atan2(b, a).to_degrees().rem_euclid(360.)
    }
}

/// CIEDE2000, using the reference weighting factors kL = kC = kH = 1.
pub fn delta_e2000(l1: f64, a1: f64, b1: f64, l2: f64, a2: f64, b2: f64) -> Result<f64, String> {
    let mean = (a1.hypot(b1) + a2.hypot(b2)) / 2.;
    let gain = 1. + 0.5 * (1. - chroma_weight(mean));
    let (a1, a2) = (gain * a1, gain * a2);
    let (c1, c2) = (a1.hypot(b1), a2.hypot(b2));
    let (h1, h2) = (hue(a1, b1), hue(a2, b2));
    let (dc, hs, dh) = (c1 * c2, h1 + h2, h2 - h1);
    // If one patch is grey, the other patch alone defines the mean hue.
    let (angle, h) = if dc == 0. {
        (0., hs)
    } else if dh.abs() <= 180. {
        (dh, hs / 2.)
    } else {
        let wrapped = if hs < 360. { hs + 360. } else { hs - 360. };
        (dh - 360f64.copysign(dh), wrapped / 2.)
    };
    let t = 1. - 0.17 * cos((h - 30.).to_radians())
        + 0.24 * cos((2. * h).to_radians())
        + 0.32 * cos((3. * h + 6.).to_radians())
        - 0.20 * cos((4. * h - 63.).to_radians());
    let theta = 30. * exp(-((h - 275.) / 25.).powi(2));
    let c = (c1 + c2) / 2.;
    let rotation = -sin((2. * theta).to_radians()) * (2. * chroma_weight(c));
    let l = ((l1 + l2) / 2. - 50.).powi(2);
    let dl = (l2 - l1) / (1. + 0.015 * l / (20. + l).sqrt());
    let dchroma = (c2 - c1) / (1. + 0.045 * c);
    let dhue = 2. * dc.sqrt() * sin((angle / 2.).to_radians()) / (1. + 0.015 * c * t);
    Ok((dl * dl + dchroma * dchroma + dhue * dhue + rotation * dchroma * dhue).sqrt())
}

// NumPy sums up to 128 values in eight lanes, then splits at multiples of eight.
fn pairwise(v: &[f64]) -> f64 {
    if v.len() > 128 {
        let (a, b) = v.split_at(v.len() / 16 * 8);
        return pairwise(a) + pairwise(b);
    }
    let mut blocks = v.chunks_exact(8);
    let mut s = [-0.; 8];
    for block in &mut blocks {
        for (acc, x) in s.iter_mut().zip(block) {
            *acc += x;
        }
    }
    let [a, b, c, d, e, f, g, h] = s;
    blocks
        .remainder()
        .iter()
        .fold(((a + b) + (c + d)) + ((e + f) + (g + h)), |sum, x| sum + x)
}

fn stats(values: &mut [f64]) -> [f64; 4] {
    let n = values.len();
    if n == 0 {
        return [0.; 4];
    }
    if values.iter().any(|x| x.is_nan()) {
        return [f64::NAN; 4];
    }
    let mean = (0. + pairwise(values)) / n as f64;
    // NumPy's maximum keeps the right operand on equal values, including ±0.
    let max = values
        .iter()
        .fold(values[0], |a, &b| if a > b { a } else { b });
    values.sort_by(|a, b| a.total_cmp(b));
    let median =
        (0. + pairwise(&values[(n - 1) / 2..=n / 2])) / if n.is_multiple_of(2) { 2. } else { 1. };
    let position = (n - 1) as f64 * 0.95;
    let i = position as usize;
    let (a, b) = (values[i], values[(i + 1).min(n - 1)]);
    let t = if n == 1 { 1. } else { position.fract() };
    let p95 = if t >= 0.5 {
        b - (b - a) * (1. - t)
    } else {
        a + (b - a) * t
    };
    [mean, median, p95, max]
}

pub fn summarize(mut values: Vec<f64>) -> Result<Value, String> {
    // JSON alone cannot carry NaN or infinity. Use the scaffold's number markers.
    let [mean, median, p95, max] = stats(&mut values).map(|x| {
        if x.is_finite() {
            Value::from(x)
        } else {
            json!({"$num": match x {
                x if x.is_nan() => "NaN",
                x if x.is_sign_positive() => "Infinity",
                _ => "-Infinity",
            }})
        }
    });
    Ok(json!({"mean":mean,"median":median,"p95":p95,"max":max}))
}

pub fn lab_to_xyz_d50(lightness: f64, a: f64, b: f64) -> Result<Vec<f64>, String> {
    d50_rs::lab_to_xyz_d50(lightness, a, b)
}

pub fn xyz_to_lab_d50(x: f64, y: f64, z: f64) -> Result<Vec<f64>, String> {
    let f = |v: f64| {
        if v > pow(24. / 116., 3.) {
            pow(v, 1. / 3.)
        } else {
            (841. / 108.) * v + 16. / 116.
        }
    };
    let fy = f(y);
    Ok(vec![
        116. * fy - 16.,
        500. * (f(x / D50[0]) - fy),
        200. * (fy - f(z / D50[2])),
    ])
}
