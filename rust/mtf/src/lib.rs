//! Native measurements on a full-resolution, linear RGB crop. Distances are
//! signed pixels along the fitted normal, frequencies are cycles per pixel.
use serde_json::{Value, json};
use std::f64::consts::PI;
mod csv;
mod edge;
mod gradients;
mod least_squares;
mod math;
mod report;
mod restore;
pub mod sharp;
mod tables;
pub use csv::render as csv;
pub use report::{Context, payload};
pub use restore::restore;
pub use tables::tables;

type Result<T> = std::result::Result<T, String>;

/// Validate the solver before scoring. The library handle is shared by all
/// measurements in this process, including automatic sharpening.
pub fn prepare_solver() -> Result<()> {
    if !least_squares::available() {
        return Err("No se pudo verificar OpenBLAS para el análisis MTF.".into());
    }
    Ok(())
}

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

fn quantile(v: &[f64], q: f64) -> f64 {
    let mut x = v.to_vec();
    x.sort_unstable_by(f64::total_cmp);
    let at = q * (x.len() - 1) as f64;
    let (a, b) = (x[at.floor() as usize], x[at.ceil() as usize]);
    if at.fract() < 0.5 {
        a + (b - a) * at.fract()
    } else {
        b - (b - a) * (1. - at.fract())
    }
}

fn median(v: &[f64]) -> f64 {
    let mut x = v.to_vec();
    let n = x.len() / 2;
    let even = x.len().is_multiple_of(2);
    let (left, mid, _) = x.select_nth_unstable_by(n, f64::total_cmp);
    if even {
        (*mid + left.iter().copied().fold(f64::NEG_INFINITY, f64::max)) * 0.5
    } else {
        *mid
    }
}

fn integrate(x: &[f64], y: &[f64]) -> f64 {
    pairwise(
        &x.windows(2)
            .zip(y.windows(2))
            .map(|(f, z)| (f[1] - f[0]) * (z[0] + z[1]) / 2.)
            .collect::<Vec<_>>(),
    )
}

fn crossing(xs: &[f64], ys: &[f64], level: f64, falling: bool) -> Option<f64> {
    let mut y0 = *ys.first()?;
    for (i, &sample) in ys.iter().enumerate().skip(1) {
        let y1 = if falling {
            sample.min(y0)
        } else {
            sample.max(y0)
        };
        if (falling && y1 <= level && level <= y0) || (!falling && y0 <= level && level <= y1) {
            if (y1 - y0).abs() <= 1e-12 {
                return Some(xs[i]);
            }
            return Some(xs[i - 1] + ((level - y0) / (y1 - y0)) * (xs[i] - xs[i - 1]));
        }
        y0 = y1;
    }
    None
}

fn smooth(v: &[f64]) -> Vec<f64> {
    let kernel = [1. / 9., 2. / 9., 3. / 9., 2. / 9., 1. / 9.];
    (0..v.len())
        .map(|i| {
            kernel
                .iter()
                .enumerate()
                .map(|(j, k)| k * v[(i + j).saturating_sub(2).min(v.len() - 1)])
                .sum()
        })
        .collect()
}

fn ends(v: &[f64]) -> (f64, f64) {
    let n = 4.max(v.len() / 10);
    (median(&v[..n]), median(&v[v.len() - n..]))
}

fn normalize(v: &mut [f64], low: f64, contrast: f64) {
    for value in v {
        *value = ((*value - low) / contrast).clamp(-0.5, 1.5)
    }
}

struct Profiles {
    distance: Vec<f64>,
    channels: [Vec<f64>; 4],
}

fn profiles(
    pixels: &[f32],
    gray: &[f32],
    w: usize,
    h: usize,
    edge: &edge::Edge,
) -> Result<Profiles> {
    let [min, max] = edge.bounds(w, h);
    let low = (min * 4.).floor();
    let n = ((max * 4.).ceil() - low) as usize;
    if n < 7 {
        return Err("La ROI no ofrece rango suficiente alrededor del borde.".into());
    }
    let mut bins = vec![[0.; 4]; n];
    let mut counts = vec![0usize; n];
    for (i, p) in pixels.chunks_exact(3).enumerate() {
        let k = ((edge.projection(i % w, i / w) * 4. - low).floor() as usize).min(n - 1);
        counts[k] += 1;
        for (c, &value) in p.iter().enumerate() {
            bins[k][c] += f64::from(value.clamp(0., 1.))
        }
        bins[k][3] += f64::from(gray[i]);
    }
    let indices = (0..n).filter(|&k| counts[k] != 0).collect::<Vec<_>>();
    if indices.len() < 12 {
        return Err("No hay suficientes bins MTF válidos; aumenta la ROI.".into());
    }
    let first = (low + indices[0] as f64 + 0.5) * 0.25;
    let last = (low + *indices.last().unwrap() as f64 + 0.5) * 0.25;
    let step = median(
        &indices
            .windows(2)
            .map(|p| (p[1] - p[0]) as f64 * 0.25)
            .collect::<Vec<_>>(),
    );
    let length = ((last + step * 0.5 - first) / step).ceil() as usize;
    let mut distance = Vec::with_capacity(length);
    let mut channels = std::array::from_fn(|_| Vec::with_capacity(length));
    let mut j = 0;
    for i in 0..length {
        let d = first + i as f64 * step;
        distance.push(d);
        let x = d * 4. - low - 0.5;
        while j + 1 < indices.len() && indices[j + 1] as f64 <= x {
            j += 1
        }
        let a = indices[j];
        let b = indices[(j + 1).min(indices.len() - 1)];
        for (c, v) in channels.iter_mut().enumerate() {
            let y = bins[a][c] / counts[a] as f64;
            v.push(if a == b || x == a as f64 {
                y
            } else {
                let z = bins[b][c] / counts[b] as f64;
                y + (z - y) / (b - a) as f64 * (x - a as f64)
            });
        }
    }
    Ok(Profiles { distance, channels })
}

unsafe extern "C" {
    fn probraw_real_fft(signal: *mut f64, count: usize) -> bool;
}

fn spectrum(lsf: &[f64]) -> Result<(Vec<f64>, Vec<f64>)> {
    let n = lsf.len();
    let dc = median(&lsf[..(n / 20).max(2)]);
    let mut fft: Vec<_> = lsf
        .iter()
        .enumerate()
        .map(|(i, &z)| {
            let x = 2. * i as f64 + 1. - n as f64;
            (z - dc) * (0.54 + 0.46 * math::cos(PI * x / (n - 1) as f64))
        })
        .collect();
    // SAFETY: the C++ plan operates in place on exactly n contiguous doubles.
    if !unsafe { probraw_real_fft(fft.as_mut_ptr(), n) } {
        return Err("Error de transformada MTF.".into());
    }
    let scale = fft[0].abs();
    if scale <= 1e-10 {
        return Err("MTF inválida: la LSF no contiene energía útil.".into());
    }
    let mut mtf = vec![1.];
    let fused = gradients::fused_width() != 0;
    for k in 1..=n / 2 {
        let re = fft[2 * k - 1];
        let im = fft.get(2 * k).copied().unwrap_or_default();
        let (max, min) = (re.abs().max(im.abs()), re.abs().min(im.abs()));
        let r = if max == 0. { 0. } else { min / max };
        let norm = max
            * if fused {
                math::squared_plus_one(r)
            } else {
                r * r + 1.
            }
            .sqrt();
        mtf.push((norm / scale).clamp(0., 2.));
    }
    // The reference uses the nominal oversampling interval for the FFT,
    // even on axis-aligned edges that have empty bins in the measured ESF.
    let freq = (0..mtf.len()).map(|i| i as f64 * (4. / n as f64)).collect();
    Ok((freq, mtf))
}

fn post_nyquist(freq: &[f64], mtf: &[f64], n: usize) -> Value {
    let end = freq.partition_point(|f| *f <= 1.);
    if end == n {
        return json!({"samples":0});
    }
    let f = &freq[n..end];
    let m = &mtf[n..end];
    let peak = (1..m.len()).fold(0, |p, k| if m[k] > m[p] { k } else { p });
    let nyquist = integrate(&freq[..n], &mtf[..n]);
    let energy = integrate(f, m);
    let power = pairwise(&m.iter().map(|x| x * x).collect::<Vec<_>>());
    json!({"samples":f.len(),"min_frequency":f[0],"max_frequency":f.last(),
        "peak_frequency":f[peak],"peak_modulation":m[peak],"mean_modulation":pairwise(m)/m.len() as f64,
        "rms_modulation":(power/m.len() as f64).sqrt(),"energy":energy,
        "energy_ratio":if nyquist>1e-12{energy/nyquist}else{0.}})
}

fn pixel_strip(
    pixels: &[f32],
    w: usize,
    h: usize,
    edge: &edge::Edge,
    flipped: bool,
) -> Vec<[f64; 4]> {
    let mut e = edge::Edge { ..*edge };
    let [a, b] = e.normal;
    let norm = (a * a + b * b).sqrt();
    e.normal = e.normal.map(|x| if flipped { -x / norm } else { x / norm });
    let [min, max] = e.bounds(w, h);
    let mut points = vec![];
    for i in min.ceil() as i64..=max.floor() as i64 {
        let d = i as f64;
        let pos = |k: usize| (e.center[k] + e.normal[k] * d).round_ties_even() as i64;
        let (x, y) = (pos(0), pos(1));
        if x >= 0 && y >= 0 && x < w as i64 && y < h as i64 {
            let at = (y as usize * w + x as usize) * 3;
            let sample = |k: usize| f64::from(pixels[at + k].clamp(0., 1.));
            points.push([
                if flipped && i == 0 { -0. } else { d },
                sample(0),
                sample(1),
                sample(2),
            ]);
        }
    }
    points
}

/// Measure a contiguous RGB crop. The desktop supplies its position separately.
pub fn analyze(pixels: &[f32], w: usize, h: usize) -> Result<Value> {
    if w < 24 || h < 24 {
        return Err("La ROI MTF debe medir al menos 24x24 píxeles.".into());
    }
    if w > i32::MAX as usize
        || h > i32::MAX as usize
        || w.checked_mul(h).and_then(|n| n.checked_mul(3)) != Some(pixels.len())
    {
        return Err("Dimensiones de imagen MTF no válidas.".into());
    }
    let gray: Vec<_> = pixels
        .chunks_exact(3)
        .map(|p| {
            let v = 0.2126 * p[0].clamp(0., 1.)
                + 0.7152 * p[1].clamp(0., 1.)
                + 0.0722 * p[2].clamp(0., 1.);
            if v.is_nan() { 0. } else { v.clamp(0., 1.) }
        })
        .collect();
    let mut sorted = gray.clone();
    sorted.sort_unstable_by(f32::total_cmp);
    let at = |q: f64| {
        let t = (sorted.len() - 1) as f64 * q;
        let (x, y) = (sorted[t.floor() as usize], sorted[t.ceil() as usize]);
        if t.fract() < 0.5 {
            x + (y - x) * t.fract() as f32
        } else {
            y - (y - x) * (1. - t.fract()) as f32
        }
    };
    if at(0.95) - at(0.05) < 0.03 {
        return Err("La ROI seleccionada tiene demasiado poco contraste para estimar MTF.".into());
    }
    drop(sorted);
    let line = edge::locate(&gray, w, h)?;
    let Profiles {
        mut distance,
        mut channels,
    } = profiles(pixels, &gray, w, h, &line)?;
    let (a, b) = ends(&channels[3]);
    let flipped = b < a;
    if flipped {
        for v in &mut channels {
            v.reverse()
        }
        distance.reverse();
        for x in &mut distance {
            *x = -*x
        }
    }
    let contrast = (b - a).abs();
    if contrast < 0.03 {
        return Err("No se pudo separar un lado oscuro y uno claro del borde seleccionado.".into());
    }
    let [red, green, blue, mut y] = channels;
    normalize(&mut y, a.min(b), contrast);
    let overshoot = (y.iter().copied().fold(1., f64::max) - 1.).max(0.);
    let undershoot = (-y.iter().copied().fold(0., f64::min)).max(0.0);
    let undershoot = if undershoot == 0. { 0. } else { undershoot };
    let esf = smooth(&y);
    let n = esf.len();
    let step = distance[1] - distance[0];
    let lsf: Vec<_> = (0..n)
        .map(|i| {
            (esf[(i + 1).min(n - 1)] - esf[i.saturating_sub(1)])
                / if i == 0 || i == n - 1 {
                    step
                } else {
                    2. * step
                }
        })
        .collect();
    let (freq, mtf) = spectrum(&lsf)?;
    let count = freq.partition_point(|f| *f <= 0.5);
    let peak = mtf[..count].iter().copied().fold(0., f64::max);
    let measure = |level| crossing(&freq[..count], &mtf[..count], level, true);
    let acutance = integrate(
        &freq[..count],
        &mtf[..count].iter().map(|z| z.min(1.5)).collect::<Vec<_>>(),
    ) / 0.5;
    let mut warnings = vec![];
    let angle = line.angle;
    let bearing = angle % 90.;
    if bearing.min(90. - bearing) < 2. {
        warnings.push("El borde está casi alineado con la rejilla; una inclinación de 3-7° suele ser más estable.")
    }
    if overshoot > 0.10 || undershoot > 0.10 {
        warnings.push("Se detecta sobreimpulso visible; puede indicar exceso de nitidez.")
    }
    let mut channels = [red, green, blue].map(|mut v| {
        let (a, b) = ends(&v);
        if (b - a).abs() <= 1e-6 || !a.is_finite() || !b.is_finite() {
            return Vec::new();
        }
        normalize(&mut v, a, b - a);
        smooth(&v)
    });
    let valid = channels
        .iter()
        .all(|v| v.len() == n && v.iter().all(|f| f.is_finite()));
    let (diff, strip, area) = if valid {
        let diff: Vec<_> = (0..n)
            .map(|i| {
                let [r, g, b] = channels.each_ref().map(|v| v[i]);
                r.max(g).max(b) - r.min(g).min(b)
            })
            .collect();
        let area = integrate(&distance, &diff);
        (diff, pixel_strip(pixels, w, h, &line, flipped), Some(area))
    } else {
        channels.iter_mut().for_each(Vec::clear);
        (vec![], vec![], None)
    };
    let [r, g, b] = channels
        .each_ref()
        .map(|v| crossing(&distance, v, 0.5, false));
    let green_level = |level| crossing(&distance, &channels[1], level, false);
    let width = green_level(0.9)
        .zip(green_level(0.1))
        .map(|(a, b)| (a - b).abs());
    let rg = r.zip(g).map(|(r, g)| r - g);
    let bg = b.zip(g).map(|(b, g)| b - g);
    let rb = r.zip(b).map(|(r, b)| r - b);
    let maximum = rg.into_iter().chain(bg).map(f64::abs).reduce(f64::max);
    let metrics = json!({"angle":angle,"contrast":contrast,"overshoot":overshoot,"undershoot":undershoot,
        "mtf50":measure(0.5),"mtf50p":measure(peak*0.5),"mtf30":measure(0.3),"mtf10":measure(0.1),"acutance":acutance,
        "ca_area":area,"ca_crossing":maximum,"ca_red_green":rg,"ca_blue_green":bg,"ca_red_blue":rb,"ca_edge_width":width,
        "post_nyquist":post_nyquist(&freq,&mtf,count),"warnings":warnings});
    Ok(
        json!({"metrics":metrics,"roi":[0,0,w,h],"distance":distance,"esf":esf,"lsf":lsf,
        "frequency":&freq[..count],"mtf":&mtf[..count],"frequency_extended":freq,"mtf_extended":mtf,
        "red":channels[0],"green":channels[1],"blue":channels[2],"difference":diff,"pixels":strip}),
    )
}
