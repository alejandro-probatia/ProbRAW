//! Gradient ridge, weighted principal direction and robust line-centre refinement.
use super::{Result, median, pairwise, quantile};
use std::f64::consts::PI;

pub struct Edge {
    pub center: [f64; 2],
    pub normal: [f64; 2],
    pub angle: f64,
}

impl Edge {
    fn new(line: [f64; 2], center: [f64; 2], preferred: [f64; 2]) -> Self {
        let norm = (line[0] * line[0] + line[1] * line[1]).sqrt();
        let [x, y] = line.map(|a| a / norm);
        let mut normal = [-y, x];
        if normal[0] * preferred[0] + normal[1] * preferred[1] < 0. {
            normal = normal.map(|z| -z);
        }
        Self {
            center,
            normal,
            angle: (super::math::direction(y, x) * (180. / PI) + 180.) % 180.,
        }
    }
    pub fn projection(&self, x: usize, y: usize) -> f64 {
        (x as f64 - self.center[0]) * self.normal[0] + (y as f64 - self.center[1]) * self.normal[1]
    }
    pub fn bounds(&self, w: usize, h: usize) -> [f64; 2] {
        let d = [
            self.projection(0, 0),
            self.projection(w - 1, 0),
            self.projection(0, h - 1),
            self.projection(w - 1, h - 1),
        ];
        [
            d.into_iter().fold(f64::INFINITY, f64::min),
            d.into_iter().fold(f64::NEG_INFINITY, f64::max),
        ]
    }
}

pub fn locate(gray: &[f32], w: usize, h: usize) -> Result<Edge> {
    super::prepare_solver()?;
    let (gx, gy) = super::gradients::gradients(gray, w, h);
    let mag: Vec<_> = gx.iter().zip(&gy).map(|(&x, &y)| x.hypot(y)).collect();
    let mut positive: Vec<_> = mag.iter().copied().filter(|v| *v > 1e-6).collect();
    if positive.is_empty() {
        return Err("No se detecta un borde con gradiente suficiente en la ROI.".into());
    }
    positive.sort_unstable_by(f32::total_cmp);
    for p in [98, 97, 95, 92, 90, 85, 80, 70] {
        let i = (p as f64 / 100.) * (positive.len() - 1) as f64;
        let lo = positive[i.floor() as usize];
        let hi = positive[i.ceil() as usize];
        let t = i.fract() as f32;
        let threshold = if t < 0.5 {
            lo + (hi - lo) * t
        } else {
            hi - (hi - lo) * (1. - t)
        };
        if threshold <= 1e-6 {
            continue;
        }
        let mut center = [0.; 2];
        let mut grad = [0.; 2];
        let mut weights = Vec::new();
        let mut samples = Vec::new();
        for (i, &m) in mag.iter().enumerate() {
            if m < threshold {
                continue;
            }
            let point = [(i % w) as f64, (i / w) as f64];
            let weight = m as f64;
            weights.push(weight);
            samples.push(point);
            center[0] += point[0] * weight;
            center[1] += point[1] * weight;
            grad[0] += f64::from(gx[i]) * weight;
            grad[1] += f64::from(gy[i]) * weight;
        }
        if samples.len() < 16 {
            continue;
        }
        let sum = pairwise(&weights);
        let center = center.map(|v| v / sum);
        let (mut xx, mut xy, mut yy) = (0., 0., 0.);
        for ([x, y], weight) in samples.into_iter().zip(weights) {
            let x = x - center[0];
            let y = y - center[1];
            xx += x * weight * x;
            xy += x * weight * y;
            yy += y * weight * y;
        }
        let max_eigen = (xx + yy + (xx - yy).hypot(2. * xy)) * 0.5;
        if max_eigen / sum <= 1e-8 {
            continue;
        }
        // Select the longer of the two equivalent eigenvectors. Keeping the
        // signs of both components also preserves the polarity on falling edges.
        let line = if xx > yy {
            [max_eigen - yy, xy]
        } else {
            [xy, max_eigen - xx]
        };
        if line == [0., 0.] {
            continue;
        }
        let initial = Edge::new(line, center, grad);
        let vertical = initial.normal[0].abs() >= initial.normal[1].abs();
        let refined = if vertical {
            refine(&gx, w, h, true, initial.normal[0])
        } else {
            refine(&gy, h, w, false, initial.normal[1])
        };
        return Ok(refined.unwrap_or(initial));
    }
    Err("No hay suficientes muestras de borde en la ROI seleccionada.".into())
}

fn refine(
    gradient: &[f32],
    across: usize,
    along: usize,
    vertical: bool,
    normal: f64,
) -> Option<Edge> {
    let sign = if normal < 0. { -1. } else { 1. };
    let value = |x: usize, y: usize| {
        let index = if vertical {
            y * across + x
        } else {
            x * along + y
        };
        (f64::from(gradient[index]) * sign).max(0.)
    };
    let peaks = (0..along)
        .map(|y| (0..across).map(|x| value(x, y)).fold(0., f64::max))
        .collect::<Vec<_>>();
    let strong = peaks
        .iter()
        .copied()
        .filter(|x| *x > 1e-8)
        .collect::<Vec<_>>();
    if strong.len() < 8 {
        return None;
    }
    let threshold = (0.35 * quantile(&strong, 0.65)).max(1e-8);
    let radius = ((across as f64 * 0.08).round_ties_even() as usize).clamp(6, 24);
    let mut points = vec![];
    for (j, &peak) in peaks.iter().enumerate() {
        if peak < threshold {
            continue;
        }
        let i = (0..across).find(|&x| value(x, j) == peak)?;
        let start = i.saturating_sub(radius);
        let mut local: Vec<_> = (start..(i + 1 + radius).min(across))
            .map(|x| value(x, j))
            .collect();
        let floor = quantile(&local, 0.2);
        for v in &mut local {
            *v = (*v - floor).max(0.)
        }
        let total = pairwise(&local);
        if total <= 1e-8 {
            continue;
        }
        for (k, v) in local.iter_mut().enumerate() {
            *v *= (k + start) as f64
        }
        points.push([j as f64, pairwise(&local) / total, total.sqrt()]);
    }
    if points.len() < (along / 5).clamp(8, 24)
        || points.last()?[0] - points[0][0] < (along as f64 * 0.35).max(6.)
    {
        return None;
    }
    let (m, b) = fit(&points)?;
    let residuals: Vec<_> = points.iter().map(|p| p[1] - (m * p[0] + b)).collect();
    let med = median(&residuals);
    let dev = residuals
        .iter()
        .map(|r| (r - med).abs())
        .collect::<Vec<_>>();
    let limit = (4. * 1.4826 * median(&dev)).max(1.5);
    let keep = points
        .iter()
        .zip(dev)
        .filter_map(|(&p, d)| (d <= limit).then_some(p))
        .collect::<Vec<_>>();
    let (m, b) = if keep.len() >= 8.max((0.55 * points.len() as f64) as usize) {
        fit(&keep)?
    } else {
        (m, b)
    };
    // Keep the original weights for the centroid, including rejected outliers.
    let sum = |f: fn([f64; 3]) -> f64| pairwise(&points.iter().copied().map(f).collect::<Vec<_>>());
    let weight = sum(|p| p[2]);
    let u = sum(|p| p[0] * p[2]) / weight;
    let v = pairwise(
        &points
            .iter()
            .map(|p| (m * p[0] + b) * p[2])
            .collect::<Vec<_>>(),
    ) / weight;
    Some(if vertical {
        Edge::new([m, 1.], [v, u], [normal, -m])
    } else {
        Edge::new([1., m], [u, v], [-m, normal])
    })
}

fn fit(points: &[[f64; 3]]) -> Option<(f64, f64)> {
    super::least_squares::solve(points)
}
