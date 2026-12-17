//! Per-channel trimmed means and medians for probraw.chart.sampling._sample_patch.
#![forbid(unsafe_code)]

// Keep NumPy's pairwise reduction order for a contiguous f32 vector.
fn sum(x: &[f32]) -> f32 {
    if x.len() > 128 {
        let (a, b) = x.split_at(x.len() / 16 * 8);
        return sum(a) + sum(b);
    }
    let mut blocks = x.chunks_exact(8);
    let mut lanes = [-0.; 8];
    for block in &mut blocks {
        for (s, v) in lanes.iter_mut().zip(block) {
            *s += v
        }
    }
    let [a, b, c, d, e, f, g, h] = lanes;
    blocks
        .remainder()
        .iter()
        .fold(((a + b) + (c + d)) + ((e + f) + (g + h)), |s, x| s + x)
}

pub fn sample_pixels(
    rgb: Vec<f64>,
    median: bool,
    trim_percent: f64,
    reject_saturated: bool,
) -> Result<Vec<f64>, String> {
    if !rgb.len().is_multiple_of(3) {
        return Err("ValueError: Se requieren tripletas RGB".into());
    }
    let pixels = rgb
        .chunks_exact(3)
        .map(|p| [p[0] as f32, p[1] as f32, p[2] as f32])
        .collect::<Vec<_>>();
    sample(&pixels, median, trim_percent, reject_saturated)
}

pub fn sample(
    pixels: &[[f32; 3]],
    median: bool,
    trim: f64,
    reject: bool,
) -> Result<Vec<f64>, String> {
    if pixels.is_empty() {
        return Ok(vec![0., 0., 0., 1., 0.]);
    }
    let saturated = |p: &[f32; 3]| p.iter().any(|&v| v >= 0.999);
    let count = pixels.iter().filter(|p| saturated(p)).count();
    let ratio = count as f64 / pixels.len() as f64;
    let excluded = if reject { ratio } else { 0. };
    let trim = trim.clamp(0., 0.49);
    if !median && trim.is_nan() {
        return Err("ValueError: cannot convert float NaN to integer".into());
    }
    let mut values = Vec::with_capacity(5);
    for c in 0..3 {
        // When the entire patch clips the reference keeps every pixel.
        let mut v = pixels
            .iter()
            .filter(|p| !reject || count == pixels.len() || !saturated(p))
            .map(|p| p[c])
            .collect::<Vec<_>>();
        let n = v.len();
        v.sort_unstable_by(|a, b| match (a.is_nan(), b.is_nan()) {
            (true, false) => std::cmp::Ordering::Greater,
            (false, true) => std::cmp::Ordering::Less,
            _ => a.total_cmp(b),
        });
        let value = if median {
            if v[n - 1].is_nan() {
                f32::NAN
            } else if n.is_multiple_of(2) {
                (0. + v[n / 2 - 1] + v[n / 2]) / 2.
            } else {
                0. + v[n / 2]
            }
        } else {
            let k = (n as f64 * trim) as usize;
            (0. + sum(&v[k..n - k])) / (n - k * 2) as f32
        };
        values.push(f64::from(value));
    }
    values.push(if median {
        excluded
    } else {
        (excluded + (1. - excluded) * (2. * trim)).min(1.)
    });
    values.push(ratio);
    Ok(values)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn clipping_and_empty_regions() {
        assert_eq!(sample(&[], false, 0., true), Ok(vec![0., 0., 0., 1., 0.]));
        assert_eq!(
            sample(&[[1., 0., 1.]], true, 0., true),
            Ok(vec![1., 0., 1., 1., 1.])
        );
        assert_eq!(
            sample(&[[1., 0., 1.], [0.5, 0.25, 0.]], false, 0., true),
            Ok(vec![0.5, 0.25, 0., 0.5, 0.5])
        );
    }
}
