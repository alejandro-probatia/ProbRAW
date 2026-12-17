//! Common Colour 0.4.7 D50 / 2° conversion. Retain binary64 operation order.
#![deny(unsafe_code)]

#[cfg_attr(windows, link(name = "ucrtbase", kind = "raw-dylib"))]
#[cfg_attr(unix, link(name = "m"))]
#[expect(unsafe_code, reason = "Use the platform math ABI consistently")]
// SAFETY: pow takes and returns C doubles and has no pointer arguments.
unsafe extern "C" {
    pub safe fn pow(base: f64, exponent: f64) -> f64;
}

pub const D50: [f64; 3] = [0.3457 / 0.3585, 1., (1. - (0.3457 + 0.3585)) / 0.3585];

pub fn lab_to_xyz_d50(lightness: f64, a: f64, b: f64) -> Result<Vec<f64>, String> {
    let f = (lightness + 16.) / 116.;
    Ok([a / 500. + f, f, f - b / 200.]
        .into_iter()
        .zip(D50)
        .map(|(v, white)| {
            if v > 24. / 116. {
                white * pow(v, 3.)
            } else {
                white * (v - 16. / 116.) * (108. / 841.)
            }
        })
        .collect())
}
