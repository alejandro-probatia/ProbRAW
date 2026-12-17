//! Monotone cubic Hermite interpolation as used by the Python tone-curve editor.
use serde_json::Value;
type Lut = Vec<f32>;
pub struct Curves([Option<Lut>; 4]);

fn slope(h: f32, k: f32, d: f32, e: f32) -> f32 {
    let x = ((2. * h + k) * d - h * e) / (h + k).max(1e-6);
    if d <= 0. || x <= 0. {
        0.
    } else if e <= 0. {
        x.min(3. * d)
    } else {
        x
    }
}

fn lut(points: &Value, size: usize, black: f64, white: f64, luminance: bool) -> Option<Lut> {
    let mut p: Vec<_> = points
        .as_array()?
        .iter()
        .filter_map(|v| {
            Some((
                v[0].as_f64()?.clamp(0., 1.) as f32,
                v[1].as_f64()?.clamp(0., 1.) as f32,
            ))
        })
        .collect();
    p.extend([(0., 0.), (1., 1.)]);
    p.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let mut pts: Vec<(f32, f32)> = Vec::new();
    for xy in p {
        if pts.last().is_some_and(|q| (q.0 - xy.0).abs() < 1e-4) {
            pts.pop();
        }
        pts.push(xy);
    }
    let n = pts.len();
    let black = black.clamp(0., 0.95);
    let white = white.clamp(black + 0.0001, 1.);
    let position = |index: usize| {
        let x = index as f32 / (size - 1) as f32;
        ((x - black as f32) / (white - black) as f32).clamp(0., 1.)
    };
    if n <= 2 {
        // RGB identity channels are removed before the range is applied.
        return (luminance && (black > 1e-6 || white < 1. - 1e-6))
            .then(|| (0..size).map(position).collect());
    }
    pts[0] = (0., 0.);
    pts[n - 1] = (1., 1.);
    for i in 1..n {
        pts[i].1 = pts[i].1.max(pts[i - 1].1);
    }
    let h: Vec<_> = pts.windows(2).map(|p| p[1].0 - p[0].0).collect();
    let d: Vec<_> = pts
        .windows(2)
        .zip(&h)
        .map(|(p, h)| (p[1].1 - p[0].1) / h)
        .collect();
    let mut m = vec![0.; n];
    m[0] = slope(h[0], h[1], d[0], d[1]);
    m[n - 1] = slope(h[n - 2], h[n - 3], d[n - 2], d[n - 3]);
    for i in 1..n - 1 {
        if d[i] > 0. && d[i - 1] > 0. {
            let a = 2. * h[i] as f64 + h[i - 1] as f64;
            let b = h[i] as f64 + 2. * h[i - 1] as f64;
            m[i] = ((a + b) / (a / d[i - 1] as f64 + b / d[i] as f64)) as f32;
        }
    }
    let mut out = Vec::with_capacity(size);
    let mut i = 0;
    let mut last = 0f32;
    for j in 0..size {
        let x = position(j);
        while i < n - 2 && x >= pts[i + 1].0 {
            i += 1;
        }
        let t = (x - pts[i].0) / h[i];
        let t2 = t * t;
        let t3 = t2 * t;
        let y = (2. * t3 - 3. * t2 + 1.) * pts[i].1
            + (t3 - 2. * t2 + t) * h[i] * m[i]
            + (-2. * t3 + 3. * t2) * pts[i + 1].1
            + (t3 - t2) * h[i] * m[i + 1];
        last = y.clamp(last, 1.);
        out.push(last);
    }
    out[size - 1] = 1.;
    Some(out)
}

pub fn tone_plot(data: &str, black: f64, white: f64, dragging: bool) -> Vec<f32> {
    let n = if dragging { 96 } else { 256 };
    let points: Value = serde_json::from_str(data).unwrap_or_default();
    if black.is_finite()
        && white.is_finite()
        && let Some(values) = lut(&points, n, black, white, true)
    {
        return values;
    }
    (0..n).map(|p| p as f32 / (n - 1) as f32).collect()
}

impl Curves {
    pub fn new(state: &Value) -> Option<Self> {
        if state["tone_curve_enabled"] != true {
            return None;
        }
        let channels = &state["tone_curve_channel_points"];
        let black = state["tone_curve_black_point"].as_f64().unwrap_or(0.);
        let white = state["tone_curve_white_point"].as_f64().unwrap_or(1.);
        let channel = |key: &str| lut(&channels[key], 4096, black, white, false);
        let y = if channels["luminance"].is_array() {
            &channels["luminance"]
        } else {
            &state["tone_curve_points"]
        };
        let curves = [
            lut(y, 4096, black, white, true),
            channel("red"),
            channel("green"),
            channel("blue"),
        ];
        curves.iter().any(Option::is_some).then_some(Self(curves))
    }
    pub fn pixel(&self, p: &mut [f32]) {
        let index = |x: f32| (x.clamp(0., 1.) * 4095.).round_ties_even() as usize;
        if let Some(t) = &self.0[0] {
            let y = super::luminance(p);
            if y > 1e-6 {
                let ratio = t[index(y)] / y;
                for v in p.iter_mut() {
                    *v = (*v * ratio).clamp(0., 1.);
                }
            }
        }
        for (x, c) in p.iter_mut().zip(&self.0[1..]) {
            if let Some(t) = c {
                *x = t[index(*x)];
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn reference_tables() {
        use sha2::{Digest, Sha256};
        let points = serde_json::json!([[0, 0], [0.24, 0.18], [0.5, 0.5], [0.76, 0.84], [1, 1]]);
        for (size, lo, hi, sha) in [
            (
                256,
                0.,
                1.,
                "cd881211734329082cebd50f3074404f95178a0004f736bba52a31832e1e6c68",
            ),
            (
                4096,
                0.,
                1.,
                "114bb40b9edf5fca7b43d818ed44984d20ce240a39841b22984f925877a69b5c",
            ),
            (
                256,
                0.04,
                0.93,
                "8f2a18803c1fb33fb156daf0e49c62562936214c8c62e2d57e8437624c4063f2",
            ),
            (
                4096,
                0.04,
                0.93,
                "899e5c8a8c43d5bd8ef644c9f9e1fbd07b0e19777fd2e9011d21d7d469ea83cf",
            ),
        ] {
            let table = lut(&points, size, lo, hi, true).unwrap();
            let bytes = table
                .iter()
                .flat_map(|x| x.to_le_bytes())
                .collect::<Vec<_>>();
            assert_eq!(
                format!("{:x}", Sha256::digest(bytes)),
                sha,
                "{size} {lo} {hi}"
            );
        }
        let linear = serde_json::json!([[0, 0], [1, 1]]);
        assert!(lut(&linear, 4096, 0.04, 0.93, false).is_none());
        let array = lut(&linear, 4096, 0.04, 0.93, true).unwrap();
        let data = array
            .iter()
            .flat_map(|v| v.to_le_bytes())
            .collect::<Vec<_>>();
        assert_eq!(
            format!("{:x}", Sha256::digest(data)),
            "18f5cb25f3c77c391e1c8ee7c152ab83f64ec8e951c38251cea8e3b73805f362"
        );
    }
    #[test]
    fn monotone_endpoints() {
        let v = serde_json::json!([[0.6, 0.1], [0.25, 0.7], [0.25, 0.5]]);
        let table = lut(&v, 4096, 0., 1., true).unwrap();
        assert_eq!(table[0], 0.);
        assert_eq!(table[4095], 1.);
        assert!(table.windows(2).all(|p| p[1] >= p[0]));
    }
}
