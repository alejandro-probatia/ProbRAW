//! Adjustments applied after the base recipe. Preview and export share this
//! path. Keep the linear audit untouched and skip all work on neutral photos.
mod curves;
mod detail;
pub(crate) mod neutral;
pub use curves::tone_plot;
use serde_json::Value;

fn clamp(x: f32) -> f32 {
    x.clamp(0., 1.)
}
fn luminance(p: &[f32]) -> f32 {
    clamp(p[0] * 0.2126 + p[1] * 0.7152 + p[2] * 0.0722)
}
// The reference computes the range of the two scalar edges before casting
// to the float32 sample type. Rounding each endpoint first can change a TIFF.
fn smooth(low: f32, width: f32, x: f32) -> f32 {
    let t = clamp((x - low) / width);
    t * t * (3. - 2. * t)
}
fn power(v: f32, exponent: f32) -> f32 {
    if exponent == 2. {
        return v * v;
    }
    if exponent == 0.5 {
        return v.sqrt();
    }
    #[cfg(all(windows, target_env = "gnu"))]
    {
        // NumPy on Windows uses the Universal CRT. MinGW's default powf
        // differs by one float step for some inputs near a rounding boundary.
        #[link(name = "ucrtbase", kind = "raw-dylib")]
        unsafe extern "C" {
            #[link_name = "powf"]
            fn ucrt_powf(base: f32, power: f32) -> f32;
        }
        // SAFETY: two scalar float arguments and return value, C ABI.
        unsafe { ucrt_powf(v, exponent) }
    }
    #[cfg(not(all(windows, target_env = "gnu")))]
    v.powf(exponent)
}
fn kelvin(t: f64) -> [f32; 3] {
    let t = t.clamp(2000., 12000.);
    let x = if t <= 4000. {
        -0.2661239e9 / t.powi(3) - 0.2343589e6 / t.powi(2) + 0.8776956e3 / t + 0.179910
    } else {
        -3.0258469e9 / t.powi(3) + 2.1070379e6 / t.powi(2) + 0.2226347e3 / t + 0.240390
    };
    let y = if t <= 2222. {
        -1.1063814 * x.powi(3) - 1.34811020 * x * x + 2.18555832 * x - 0.20219683
    } else if t <= 4000. {
        -0.9549476 * x.powi(3) - 1.37418593 * x * x + 2.09137015 * x - 0.16748867
    } else {
        3.0817580 * x.powi(3) - 5.87338670 * x * x + 3.75112997 * x - 0.37001483
    };
    let z = (1. - x - y) / y;
    let x = x / y;
    let g = (-0.9689 * x + 1.8758 + 0.0415 * z).max(1e-4);
    [
        ((3.2406 * x - 1.5372 - 0.4986 * z).max(1e-4) / g) as f32,
        1.,
        ((0.0557 * x - 0.204 + 1.057 * z).max(1e-4) / g) as f32,
    ]
}
fn hue(value: f64) -> [f32; 3] {
    let h = value.rem_euclid(360.) / 60.;
    let x = (1. - (h % 2. - 1.).abs()) as f32;
    let color = match h as usize {
        0 => [1., x, 0.],
        1 => [x, 1., 0.],
        2 => [0., 1., x],
        3 => [0., x, 1.],
        4 => [x, 0., 1.],
        _ => [1., 0., x],
    };
    color.map(|v| v / ((1. + x) / 3.))
}

pub struct Adjust {
    curves: Option<curves::Curves>,
    noise: [f64; 2],
    ca: [f32; 2],
    sharpen: f32,
    radius: f64,
    factor: [f32; 3],
    offset: f32,
    regions: [f32; 4],
    mid: f32,
    vibrance: f32,
    vibrance_base: f32,
    saturation_gain: f32,
    grade: [([f32; 3], f32); 3],
    grade_edges: [(f32, f32); 2],
}
impl Adjust {
    pub fn read(data: &Value) -> Option<Self> {
        let render = &data["render_adjustments"];
        let detail = &data["detail_adjustments"];
        if !render.is_object() && !detail.is_object() {
            return None;
        }
        let d = |key: &str, initial: f64| detail[key].as_f64().unwrap_or(initial);
        let v = |key: &str, initial: f64| render[key].as_f64().unwrap_or(initial);
        let amount = |key: &str| v(key, 0.).clamp(-1., 1.);
        let bias = amount("grade_balance") * 0.18;
        let soft = 0.08 + 0.28 * v("grade_blending", 0.5).clamp(0., 1.);
        let temp = kelvin(v("temperature_kelvin", 5003.));
        let neutral = kelvin(v("neutral_kelvin", 5003.));
        let tint = (v("tint", 0.) / 100.).clamp(-1., 1.);
        let bp = v("black_point", 0.).clamp(0., 0.95);
        let wp = v("white_point", 1.).clamp(bp + 1e-4, 1.);
        let scale = (1. / (wp - bp)) as f32;
        let contrast = (1. + v("contrast", 0.).clamp(-0.95, 2.)) as f32;
        let gain = 2f64.powf(v("brightness_ev", 0.).clamp(-32., 32.)) as f32;
        let adj = Self {
            curves: curves::Curves::new(render),
            noise: [d("noise_luma", 0.), d("noise_color", 0.)].map(|z| (z / 100.).clamp(0., 1.)),
            ca: [d("ca_red", 0.), d("ca_blue", 0.)]
                .map(|z| (1. + z.clamp(-100., 100.) / 10000.) as f32),
            sharpen: (d("sharpen", 0.) / 100.).clamp(0., 3.) as f32,
            radius: (d("radius", 10.) / 10.).clamp(0.1, 8.),
            factor: std::array::from_fn(|i| {
                let k = if i == 1 { -0.12 } else { 0.06 };
                (neutral[i] / temp[i].max(1e-4) * (1. + k * tint) as f32).clamp(0.35, 2.85)
                    * render["neutral_gains"][i]
                        .as_f64()
                        .unwrap_or(1.)
                        .clamp(0.35, 2.85) as f32
                    * gain
                    * scale
                    * contrast
            }),
            offset: -(bp as f32) * scale * contrast + (0.5 - 0.5 * contrast),
            regions: [
                (amount("shadows") * 0.65) as f32,
                (amount("highlights") * 0.55) as f32,
                (amount("blacks") * 0.75) as f32,
                (amount("whites") * 0.75) as f32,
            ],
            mid: (1. / v("midtone", 1.).clamp(0.25, 4.)) as f32,
            vibrance: amount("vibrance") as f32,
            vibrance_base: (1. + amount("vibrance")) as f32,
            saturation_gain: (1. + amount("saturation")) as f32,
            grade: [("shadows", 240.), ("midtones", 45.), ("highlights", 50.)].map(
                |(key, default)| {
                    (
                        hue(v(&format!("grade_{key}_hue"), default)),
                        amount(&format!("grade_{key}_saturation")) as f32,
                    )
                },
            ),
            grade_edges: [0.42 + bias, 0.58 + bias].map(|center| {
                let left = center - soft;
                (left as f32, (center + soft - left) as f32)
            }),
        };
        (adj.curves.is_some()
            || adj.noise != [0.; 2]
            || adj.ca != [1.; 2]
            || adj.sharpen != 0.
            || adj.factor != [1.; 3]
            || adj.offset != 0.
            || adj.regions != [0.; 4]
            || adj.mid != 1.
            || adj.vibrance != 0.
            || adj.saturation_gain != 1.
            || adj.grade.iter().any(|g| g.1 != 0.))
        .then_some(adj)
    }
    pub(crate) fn apply_tone(&self, rgb: &mut [f32]) {
        let grade = self.grade.iter().any(|v| v.1 != 0.);
        for p in rgb.chunks_exact_mut(3) {
            for (v, f) in p.iter_mut().zip(self.factor) {
                *v = clamp(clamp(*v) * f + self.offset);
            }
            if self.regions != [0.; 4] {
                let y = luminance(p);
                let masks = [
                    power(1. - smooth(0.05, 0.5, y), 1.25),
                    power(smooth(0.45, 0.5, y), 1.25),
                    1. - smooth(0., 0.32, y),
                    smooth(0.68, 0.32, y),
                ];
                for (m, amount) in masks.into_iter().zip(self.regions) {
                    let k = m * amount;
                    for v in &mut *p {
                        *v = *v * (1. - k.abs()) + k.max(0.);
                    }
                }
            }
            if self.mid != 1. {
                for v in &mut *p {
                    *v = power(*v, self.mid);
                }
            }
            if self.vibrance != 0. || self.saturation_gain != 1. {
                let y = luminance(p);
                let range = p[0].max(p[1]).max(p[2]) - p[0].min(p[1]).min(p[2]);
                let k = (self.vibrance_base - self.vibrance * range).clamp(0., 2.5)
                    * self.saturation_gain;
                for v in &mut *p {
                    *v = clamp((*v - y) * k + y);
                }
            }
            if grade {
                let y = luminance(p);
                let [shadow, h] = self.grade_edges.map(|(left, width)| smooth(left, width, y));
                let s = 1. - shadow;
                for ((color, sat), w) in self.grade.iter().zip([s, 1. - s.max(h), h]) {
                    let k = w * sat;
                    if k == 0. {
                        continue;
                    }
                    let gray = luminance(p);
                    for (v, c) in p.iter_mut().zip(color) {
                        let to = if k > 0. { *v * c } else { gray };
                        *v = *v * (1. - k.abs()) + to * k.abs();
                    }
                }
                for v in &mut *p {
                    *v = clamp(*v);
                }
            }
            if let Some(curves) = &self.curves {
                curves.pixel(p);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    #[test]
    fn neutral_is_free_and_black_white_are_bounded() {
        assert!(Adjust::read(&json!({"detail_adjustments":{"radius":10}})).is_none());
        let mut rgb = [0., 0.25, 0.75];
        Adjust::read(&json!({"render_adjustments":{"brightness_ev":1}}))
            .unwrap()
            .apply(&mut rgb, 1);
        assert_eq!(rgb, [0., 0.5, 1.]);
    }
    #[test]
    fn grade_preserves_values_at_quantization_boundaries() {
        let options = json!({"render_adjustments":{
            "grade_midtones_hue":143.0, "grade_midtones_saturation":0.32,
            "grade_shadows_hue":237.0, "grade_shadows_saturation":-0.19,
            "grade_highlights_hue":51.0, "grade_highlights_saturation":0.28,
            "grade_blending":0.67, "grade_balance":-0.22
        }});
        // RGB triplet from the 16-bit permutation in gradacion/precision.py.
        let mut rgb = [170., 43563., 39431.].map(|v| v / 65535.);
        Adjust::read(&options).unwrap().apply_tone(&mut rgb);
        assert_eq!(rgb.map(f32::to_bits), [1014268339, 1062603607, 1057123991]);
        assert_eq!(
            rgb.map(|v| (v * 65535.).round_ties_even() as u16),
            [978, 54795, 33390]
        );
    }
    #[test]
    fn reflect_supports_kernel_larger_than_image() {
        let adj = Adjust::read(
            &json!({"detail_adjustments":{"sharpen":55,"radius":80,"noise_color":8,"ca_red":25}}),
        )
        .unwrap();
        let mut rgb = [0.5; 6];
        adj.apply(&mut rgb, 1);
        assert!(rgb.iter().all(|v| (*v - 0.5).abs() < 1e-5));
    }
}
