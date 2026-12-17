//! Automatic sharpening. Compare every candidate against the halo, peak
//! boost and effective resolution of the unsharpened image.
use crate::{Result, Value, analyze, ends, gradients::fused_width, json, math};

#[derive(Debug, Clone, Copy)]
pub struct Choice {
    pub amount: i32,
    pub radius: i32,
    score: f64,
    effective: f64,
    gap: f64,
    peak: f64,
    bright: f64,
    dark: f64,
    halo: f64,
}

pub fn candidates(amount: i32, radius: i32) -> Vec<(i32, i32)> {
    let mut amounts = vec![
        0,
        20,
        40,
        60,
        80,
        100,
        120,
        140,
        160,
        180,
        210,
        240,
        amount.clamp(0, 300),
    ];
    let radius = radius.clamp(1, 80);
    let mut radii = vec![4, 6, 8, 10, 12, 15, 18, 22, 28, 35, radius];
    amounts.sort_unstable();
    amounts.dedup();
    radii.sort_unstable();
    radii.dedup();
    let mut options = vec![(0, radius)];
    for a in amounts.into_iter().skip(1) {
        for &r in &radii {
            options.push((a, r))
        }
    }
    options
}

impl Choice {
    pub fn from_measurement(v: &Value, amount: i32, radius: i32) -> Self {
        let m = &v["metrics"];
        let value = |k: &str| m[k].as_f64().unwrap_or_default();
        let mtf50 = value("mtf50");
        let effective = if value("mtf50p") == 0. {
            mtf50
        } else {
            value("mtf50p")
        };
        let gap = (mtf50 - effective).max(0.);
        let peak = (v["mtf"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(Value::as_f64)
            .fold(0., f64::max)
            - 1.05)
            .max(0.);
        let esf: Vec<_> = v["esf"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(Value::as_f64)
            .collect();
        let (mut bright, mut dark) = (value("overshoot").max(0.), value("undershoot").max(0.));
        if esf.len() >= 12 {
            let (low, high) = ends(&esf);
            let d = |i: usize| esf[i + 1] - esf[i];
            let j = 1 + (1..esf.len() - 1).fold(0, |p, k| if d(k) > d(p) { k } else { p });
            bright = bright.max(esf[j..].iter().copied().fold(f64::NEG_INFINITY, f64::max) - high);
            dark = dark.max(low - esf[..j].iter().copied().fold(f64::INFINITY, f64::min));
        }
        let halo = bright + dark;
        let post = |k: &str| m["post_nyquist"][k].as_f64().unwrap_or_default();
        let resolution = 1.15 * effective
            + 0.35 * mtf50
            + 0.35 * value("mtf30")
            + 0.12 * value("mtf10")
            + 0.08 * value("acutance").clamp(0., 2.);
        let mut penalty = 4. * halo + 24. * (halo - 0.025).max(0.);
        penalty += 2.2 * gap + 0.65 * peak;
        penalty += 0.12 * post("peak_modulation") + 0.08 * post("energy_ratio");
        penalty += 0.020 * (amount as f64 / 100. - 1.20).max(0.);
        penalty += 0.004 * (radius as f64 / 10. - 1.50).max(0.);
        Choice {
            amount,
            radius,
            score: resolution - penalty,
            effective,
            gap,
            peak,
            bright,
            dark,
            halo,
        }
    }
    pub fn summary(&self) -> Value {
        json!({"amount_slider":self.amount,"radius_slider":self.radius,"score":self.score,"effective_mtf50":self.effective,
            "mtf50_gap":self.gap,"mtf_peak_boost":self.peak,"bright_halo":self.bright,"dark_halo":self.dark,"halo":self.halo})
    }
    fn acceptable(&self, base: &Self) -> bool {
        (self.amount == 0 || self.effective >= base.effective * 1.01)
            && self.halo <= (base.halo + 0.010).max(0.025)
            && self.bright <= (base.bright + 0.008).max(0.020)
            && self.dark <= (base.dark + 0.008).max(0.020)
            && self.gap <= (base.gap + 0.020).max(0.035)
            && self.peak <= (base.peak + 0.060).max(0.100)
    }
}

pub fn best(options: &[Choice]) -> Option<Choice> {
    let baseline = options.iter().min_by(|a, b| {
        let key = |v: &Choice| (v.amount != 0, v.halo, v.amount, v.radius);
        key(a).partial_cmp(&key(b)).unwrap()
    })?;
    let rank = |v: &Choice| (v.score, v.effective, -v.halo, -v.amount, -v.radius);
    let optimum = |filter: bool| {
        options
            .iter()
            .copied()
            .filter(|v| !filter || v.acceptable(baseline))
            .max_by(|a, b| rank(a).partial_cmp(&rank(b)).unwrap())
    };
    optimum(true).or_else(|| optimum(false))
}

fn reflect(i: isize, n: usize) -> usize {
    let j = i.rem_euclid(2 * n as isize) as usize;
    j.min(2 * n - j - 1)
}

fn gaussian(rgb: &[f32], w: usize, sigma: f64) -> Vec<f32> {
    let h = rgb.len() / (3 * w);
    let n = ((sigma * 8. + 1.).round_ties_even() as usize) | 1;
    let r = n / 2;
    let weights: Vec<_> = (0..n)
        .map(|k| (-0.5 * ((k as f64 - r as f64) / sigma).powi(2)).exp())
        .collect();
    let sum = weights.iter().sum::<f64>();
    let kernel = weights.iter().map(|t| (t / sum) as f32).collect::<Vec<_>>();
    let stride = w * 3;
    let lanes = fused_width();
    let end = stride.checked_div(lanes).unwrap_or_default() * lanes;
    let horizontal = if cfg!(all(target_os = "linux", target_arch = "x86_64")) && lanes == 8 {
        stride / 4 * 4
    } else {
        end
    };
    let mut row = vec![0.; rgb.len()];
    let mut out = vec![0.; rgb.len()];
    let mut line = vec![0.; stride + 6 * r];
    for (input, dest) in rgb.chunks_exact(stride).zip(row.chunks_exact_mut(stride)) {
        for (i, p) in line.chunks_exact_mut(3).enumerate() {
            let at = 3 * reflect(i as isize - r as isize, w);
            p.copy_from_slice(&input[at..at + 3]);
        }
        if n <= 5 {
            for (i, v) in dest.iter_mut().enumerate() {
                let j = i + 3 * r;
                *v = if r == 0 {
                    line[j]
                } else if i < end {
                    let pair = (line[j - 3] + line[j + 3]) * kernel[r + 1];
                    let partial = math::madd(line[j], kernel[r], pair);
                    if r == 2 {
                        math::madd(line[j - 6] + line[j + 6], kernel[r + 2], partial)
                    } else {
                        partial
                    }
                } else {
                    let mut sum = line[j] * kernel[r];
                    for k in 1..=r {
                        sum += (line[j - 3 * k] + line[j + 3 * k]) * kernel[r + k];
                    }
                    sum
                };
            }
        } else {
            for (k, &weight) in kernel.iter().enumerate() {
                for (i, (dst, &sample)) in dest.iter_mut().zip(&line[k * 3..]).enumerate() {
                    *dst = if i < horizontal {
                        math::madd(sample, weight, *dst)
                    } else {
                        sample * weight + *dst
                    };
                }
            }
        }
    }
    for (y, dest) in out.chunks_exact_mut(stride).enumerate() {
        for (i, v) in dest.iter_mut().enumerate() {
            *v = row[y * stride + i] * kernel[r];
        }
        for k in 1..=r {
            let a = reflect(y as isize - k as isize, h) * stride;
            let b = reflect(y as isize + k as isize, h) * stride;
            for (i, v) in dest.iter_mut().enumerate() {
                let s = row[a + i] + row[b + i];
                *v = if i < end {
                    math::madd(s, kernel[r + k], *v)
                } else {
                    s * kernel[r + k] + *v
                };
            }
        }
    }
    out
}

/// The 128-pixel halo is the same as the full-resolution ROI worker. The
/// blur must be evaluated before clipping to the selected rectangle.
pub struct Patch {
    pub pixels: Vec<f32>,
    pub width: usize,
    pub origin: [usize; 2],
    pub roi: [usize; 4],
    pub size: [usize; 2],
}

impl Patch {
    pub fn new(image: &[f32], size: [usize; 2], roi: [usize; 4]) -> Result<Self> {
        let [w, h] = size;
        let [x, y, rw, rh] = roi;
        if rw < 24
            || rh < 24
            || x.checked_add(rw).is_none_or(|z| z > w)
            || y.checked_add(rh).is_none_or(|z| z > h)
            || w.checked_mul(h).and_then(|n| n.checked_mul(3)) != Some(image.len())
        {
            return Err("La ROI MTF debe medir al menos 24x24 píxeles.".into());
        }
        let x0 = x.saturating_sub(128);
        let y0 = y.saturating_sub(128);
        let x1 = (x + rw + 128).min(w);
        let y1 = (y + rh + 128).min(h);
        let mut pixels = Vec::with_capacity((x1 - x0) * (y1 - y0) * 3);
        for j in y0..y1 {
            pixels.extend_from_slice(&image[3 * (j * w + x0)..3 * (j * w + x1)])
        }
        for v in &mut pixels {
            *v = v.clamp(0., 1.);
        }
        Ok(Self {
            pixels,
            width: x1 - x0,
            origin: [x0, y0],
            roi,
            size,
        })
    }

    pub fn render(&self, amount: i32, radius: i32, tone: impl FnOnce(&mut [f32])) -> Vec<f32> {
        let [x, y, w, h] = self.roi;
        let [px, py] = self.origin;
        let mut rgb = Vec::with_capacity(w * h * 3);
        let gain = amount.clamp(0, 300) as f32 / 100.;
        let blurred = (amount > 0)
            .then(|| gaussian(&self.pixels, self.width, radius.clamp(1, 80) as f64 / 10.));
        for j in y - py..y - py + h {
            let start = (j * self.width + x - px) * 3;
            for k in start..start + w * 3 {
                let base = self.pixels[k];
                let v = if let Some(s) = &blurred {
                    base + gain * (base - s[k])
                } else {
                    base
                };
                rgb.push(v.clamp(0., 1.));
            }
        }
        tone(&mut rgb);
        for v in &mut rgb {
            *v = if *v <= 0.0031308 {
                12.92 * *v
            } else {
                math::gamma(*v) * 1.055 - 0.055
            }
            .clamp(0., 1.);
        }
        rgb
    }

    pub fn measure(
        &self,
        amount: i32,
        radius: i32,
        tone: impl FnOnce(&mut [f32]),
    ) -> Result<Value> {
        let rgb = self.render(amount, radius, tone);
        let mut result = analyze(&rgb, self.roi[2], self.roi[3])?;
        result["roi"] = json!(self.roi);
        Ok(result)
    }
}
