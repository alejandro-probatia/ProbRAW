//! ProbRAW's neutral picker samples the unadjusted linear preview. Screen
//! transforms, the zoom level and all prior colour edits must be irrelevant.
use super::kelvin;
use core_rs::port::Raster;

#[derive(Debug, PartialEq)]
pub(crate) struct Sample {
    pub rgb: [f32; 3],
    pub count: usize,
}

fn median(values: &mut [f32]) -> f32 {
    values.sort_unstable_by(f32::total_cmp);
    let mid = values.len() / 2;
    if values.len().is_multiple_of(2) {
        (values[mid - 1] + values[mid]) * 0.5
    } else {
        values[mid]
    }
}

pub(crate) fn sample(
    image: &Raster,
    x: f64,
    y: f64,
    source: impl Fn(f32) -> f32,
) -> Result<Sample, String> {
    let (width, height) = (image.width as usize, image.height as usize);
    if width == 0
        || height == 0
        || !x.is_finite()
        || !y.is_finite()
        || width.checked_mul(height).and_then(|n| n.checked_mul(3)) != Some(image.rgb.len())
    {
        return Err("La imagen cargada no contiene datos RGB.".into());
    }
    let cx = x.clamp(0., (width - 1) as f64).round_ties_even() as usize;
    let cy = y.clamp(0., (height - 1) as f64).round_ties_even() as usize;
    let mut channels: [Vec<f32>; 3] = std::array::from_fn(|_| Vec::with_capacity(19 * 19));
    let mut finite = 0;
    for row in cy.saturating_sub(9)..(cy + 10).min(height) {
        for column in cx.saturating_sub(9)..(cx + 10).min(width) {
            let start = (row * width + column) * 3;
            let p = &image.rgb[start..start + 3];
            if !p.iter().all(|v| v.is_finite()) {
                continue;
            }
            finite += 1;
            let pixel = [p[0], p[1], p[2]].map(|v| source(v).clamp(0., 1.));
            let l = super::luminance(&pixel);
            if l > 0.015 && l < 0.98 && pixel.iter().all(|v| *v < 0.995) {
                for (column, value) in channels.iter_mut().zip(pixel) {
                    column.push(value);
                }
            }
        }
    }
    if finite < 4 {
        return Err("La zona muestreada no contiene suficientes pixeles validos.".into());
    }
    let count = channels[0].len();
    if count < 4 {
        return Err(
            "El punto elegido esta demasiado oscuro o saturado; elige un gris/blanco sin clipping."
                .into(),
        );
    }
    Ok(Sample {
        count,
        rgb: channels.map(|mut c| median(&mut c)),
    })
}

impl Sample {
    pub(crate) fn estimate(&self) -> (i32, f64) {
        // Keep float32 whites exactly as in the visual transform. Score
        // candidates in float64 with the same coarse and fine grids as Python.
        let reference = kelvin(5003.).map(f64::from);
        let sample = self.rgb.map(|v| f64::from(v).clamp(1e-6, 1.));
        let best = |temps: std::ops::RangeInclusive<i32>,
                    step,
                    tints: std::ops::RangeInclusive<i32>,
                    pitch: usize| {
            let mut selected = (5000, 0);
            let mut minimum = f64::INFINITY;
            for k in temps.step_by(step) {
                let target = kelvin(f64::from(k)).map(f64::from);
                let ratios: [f64; 3] = std::array::from_fn(|i| reference[i] / target[i].max(1e-4));
                // Express tint in tenths so that endpoints and the result
                // stay on the QDoubleSpinBox grid, including at the limits.
                for units in tints.clone().step_by(pitch) {
                    let tint = f64::from(units) / 1000.;
                    let gains = [1. + 0.06 * tint, 1. - 0.12 * tint, 1. + 0.06 * tint];
                    let rgb: [f64; 3] = std::array::from_fn(|i| {
                        sample[i] * (ratios[i] * gains[i]).clamp(0.35, 2.85)
                    });
                    let mean = ((rgb[0] + rgb[1] + rgb[2]) / 3.).max(1e-6);
                    let cost = rgb
                        .into_iter()
                        .map(|v| (v / mean).max(1e-6).ln().powi(2))
                        .sum::<f64>()
                        / 3.;
                    if cost < minimum {
                        minimum = cost;
                        selected = (k, units);
                    }
                }
            }
            selected
        };
        let (temp, tint) = best(2000..=12000, 100, -1000..=1000, 20);
        let (k, units) = best(
            (temp - 160).max(2000)..=(temp + 160).min(12000),
            10,
            (tint - 50).max(-1000)..=(tint + 50).min(1000),
            2,
        );
        (k, f64::from(units) / 10.)
    }
}

#[cfg(test)]
mod tests {
    use super::{Raster, Sample};
    fn sample(image: &Raster, x: f64, y: f64) -> Result<Sample, String> {
        super::sample(image, x, y, |v| v)
    }
    fn solid(w: u32, h: u32, colour: [f32; 3]) -> Raster {
        Raster {
            width: w,
            height: h,
            rgb: colour.repeat((w * h) as usize),
            icc: None,
            software: None,
        }
    }

    #[test]
    fn warm_illuminants_match_the_reference_float32_whites() {
        // The second Kang polynomial term matters near the half-unit
        // thresholds of 8-bit previews, even when both labels agree.
        for (k, bits) in [
            (2856., [1074678270, 1065353216, 1049686403]),
            (2906., [1074472975, 1065353216, 1050147364]),
            (5003., [1067543322, 1065353216, 1061905408]),
            (7504., [1065076420, 1065353216, 1066933863]),
        ] {
            assert_eq!(super::kelvin(k).map(f32::to_bits), bits);
        }
    }
    #[test]
    fn two_pass_estimate_matches_reference_for_real_and_clipped_limits() {
        for (rgb, result) in [
            ([0.4; 3], (5000, 0.)),
            ([0.3, 0.7, 0.5], (6430, 100.)),
            ([0.4, 0.39, 0.2], (3730, 100.)),
            ([0.4, 0.21, 0.9], (9810, -100.)),
            ([0.16, 0.85, 0.66], (12000, 100.)),
            (
                [26000. / 65535., 24000. / 65535., 21000. / 65535.],
                (4530, 1.),
            ),
            (
                [19000. / 65535., 21000. / 65535., 24500. / 65535.],
                (5740, 1.6),
            ),
        ] {
            assert_eq!(Sample { rgb, count: 361 }.estimate(), result);
        }
    }

    #[test]
    fn patch_uses_source_coordinates_clips_at_edges_and_omits_nonfinite_or_saturated_pixels() {
        let mut raster = solid(29, 29, [0.3, 0.4, 0.5]);
        for (j, pixel) in [
            [0.; 3],
            [1.; 3],
            [0.995, 0.4, 0.5],
            [0.4, f32::NAN, 0.4],
            [f32::INFINITY; 3],
        ]
        .into_iter()
        .enumerate()
        {
            raster.rgb[3 * j..3 * j + 3].copy_from_slice(&pixel);
        }
        assert_eq!(
            sample(&raster, -3., 0.5).unwrap(),
            Sample {
                count: 95,
                rgb: [0.3, 0.4, 0.5]
            }
        );
        assert_eq!(sample(&raster, 1.5, 0.).unwrap().count, 115);
        assert_eq!(sample(&raster, 14., 14.).unwrap().count, 361);
        assert_eq!(sample(&raster, 80., 80.).unwrap().count, 100);
        assert!(
            sample(&solid(2, 2, [0.; 3]), 0., 0.)
                .unwrap_err()
                .contains("oscuro")
        );
        assert!(
            sample(&solid(3, 1, [0.5; 3]), 1., 0.)
                .unwrap_err()
                .contains("suficientes")
        );
    }

    #[test]
    fn median_is_computed_independently_per_channel() {
        let mut raster = solid(2, 2, [0.3; 3]);
        raster.rgb = vec![0.4, 0.6, 0.3, 0.1, 0.2, 0.7, 0.6, 0.1, 0.1, 0.2, 0.8, 0.1];
        assert_eq!(sample(&raster, 0., 0.).unwrap().rgb, [0.3, 0.4, 0.2]);
    }
}
