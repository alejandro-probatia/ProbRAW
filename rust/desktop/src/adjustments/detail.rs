//! Spatial corrections shared by the viewer, MTF and full-resolution export.
//! Match the reference float32 separable filter, including its scalar borders.
use super::{Adjust, clamp};

fn reflect(x: isize, size: usize) -> usize {
    let i = x.rem_euclid((2 * size) as isize) as usize;
    i.min(2 * size - 1 - i)
}

// The vector kernels in the reference consume interleaved components.
// Each pass below uses one plane to keep the scratch buffer to one float
// per source pixel. The end of a vector block may split a colour triplet.
#[derive(Clone, Copy)]
struct Plane {
    component: usize,
    channels: usize,
}
impl Plane {
    fn grouped_width(self, w: usize, group: usize) -> usize {
        let full = w * self.channels / group * group;
        full.saturating_sub(self.component).div_ceil(self.channels)
    }
}
fn gaussian(sigma: f64) -> Vec<f32> {
    let r = (((sigma * 8. + 1.).round_ties_even() as usize) | 1) / 2;
    let weights: Vec<_> = (0..=2 * r)
        .map(|i| (-0.5 * ((i as f64 - r as f64) / sigma).powi(2)).exp())
        .collect();
    let sum = weights.iter().sum::<f64>();
    weights.into_iter().map(|x| (x / sum) as f32).collect()
}
#[inline(always)]
fn pass<const FUSED: bool>(dst: &mut [f32], src: &[f32], weight: f32) {
    for (v, p) in dst.iter_mut().zip(src) {
        *v = if FUSED {
            p.mul_add(weight, *v)
        } else {
            *v + p * weight
        };
    }
}

#[inline(always)]
fn pair<const FUSED: bool>(dst: &mut [f32], lo: &[f32], hi: &[f32], weight: f32) {
    for ((v, x), y) in dst.iter_mut().zip(lo).zip(hi) {
        let s = x + y;
        *v = if FUSED {
            s.mul_add(weight, *v)
        } else {
            *v + s * weight
        };
    }
}

#[inline(always)]
fn horizontal<const FUSED: bool>(row: &mut [f32], src: &[f32], g: &[f32]) {
    if row.is_empty() {
        return;
    }
    let r = g.len() / 2;
    row.fill(0.);
    if r <= 2 {
        pair::<false>(row, &src[r - 1..], &src[r + 1..], g[r + 1]);
        pass::<FUSED>(row, &src[r..], g[r]);
        if r == 2 {
            pair::<FUSED>(row, src, &src[4..], g[4]);
        }
    } else {
        for (i, &weight) in g.iter().enumerate() {
            pass::<FUSED>(row, &src[i..], weight);
        }
    }
}

#[inline(always)]
fn vertical<const FUSED: bool>(out: &mut [f32], rows: &[f32], w: usize, y: usize, g: &[f32]) {
    if out.is_empty() {
        return;
    }
    // A scalar tail starts within the first row and retains the full stride.
    let h = rows.len().div_ceil(w);
    let r = g.len() / 2;
    for (v, x) in out.iter_mut().zip(&rows[y * w..]) {
        *v = x * g[r];
    }
    for d in 1..=r {
        let prev = reflect(y as isize - d as isize, h) * w;
        let next = reflect((y + d) as isize, h) * w;
        pair::<FUSED>(out, &rows[prev..], &rows[next..], g[r + d]);
    }
}

#[inline(always)]
fn blur<const FUSED: bool>(rgb: &mut [f32], w: usize, c: usize, sigma: f64, amount: f64) {
    let h = rgb.len() / (3 * w);
    let g = gaussian(sigma);
    let r = g.len() / 2;
    let plane = if amount < 0. {
        Plane {
            component: c,
            channels: 3,
        }
    } else if c == 0 {
        Plane {
            component: 0,
            channels: 1,
        }
    } else {
        Plane {
            component: c - 1,
            channels: 2,
        }
    };
    // The pinned Linux build vectorizes the scalar epilogue for pairs
    // (small kernels) or groups of four. Its 3-tap scalar case is fused
    // with the centre product rounded first.
    let three_tap_tail = FUSED && cfg!(target_os = "linux") && r == 1;
    let hgroup = if cfg!(target_os = "linux") {
        if r <= 2 { 2 } else { 4 }
    } else {
        8
    };
    let hw = if FUSED {
        plane.grouped_width(w, hgroup)
    } else {
        0
    };
    let vw = if three_tap_tail {
        w
    } else if FUSED {
        plane.grouped_width(w, 8)
    } else {
        0
    };
    let mut rows = vec![0f32; w * h];
    let mut line = vec![0f32; w + 2 * r];
    for (y, row) in rows.chunks_exact_mut(w).enumerate() {
        if w == 1 {
            row[0] = rgb[3 * y + c];
            continue;
        }
        for (x, v) in line.iter_mut().enumerate() {
            *v = rgb[(y * w + reflect(x as isize - r as isize, w)) * 3 + c];
        }
        horizontal::<true>(&mut row[..hw], &line, &g);
        if three_tap_tail && hw < w {
            row[hw] = (line[hw] + line[hw + 2]).mul_add(g[0], line[hw + 1] * g[1]);
        } else if FUSED && cfg!(target_os = "linux") && r >= 3 && g.len() % 4 == 3 && hw < w {
            // In the scalar remainder, the reference consumes the centre
            // coefficient count modulo four with two final fused operations.
            row[hw..].fill(0.);
            let end = g.len() - 2;
            for (i, &weight) in g[..end].iter().enumerate() {
                pass::<false>(&mut row[hw..], &line[hw + i..], weight);
            }
            pass::<true>(&mut row[hw..], &line[hw + end..], g[end]);
            pass::<true>(&mut row[hw..], &line[hw + end + 1..], g[end + 1]);
        } else {
            horizontal::<false>(&mut row[hw..], &line[hw..], &g);
        }
    }
    let blend = amount as f32;
    let remain = (1. - amount) as f32;
    for y in 0..h {
        if h == 1 {
            line[..w].copy_from_slice(&rows);
        } else {
            vertical::<true>(&mut line[..vw], &rows, w, y, &g);
            vertical::<false>(&mut line[vw..w], &rows[vw..], w, y, &g);
        }
        for (x, p) in line[..w].iter().enumerate() {
            let v = &mut rgb[(y * w + x) * 3 + c];
            *v = if blend < 0. {
                *v + (-blend) * (*v - p)
            } else {
                remain * (*v) + blend * p
            };
        }
    }
}

#[inline(always)]
fn ycc<const FUSED: bool>(rgb: &mut [f32], w: usize, reverse: bool) {
    for row in rgb.chunks_exact_mut(w * 3) {
        for (x, p) in row.chunks_exact_mut(3).enumerate() {
            let vector = x < w / 8 * 8;
            let single_round = FUSED && (vector || cfg!(target_os = "linux"));
            if reverse {
                let (y, r, b) = (p[0], p[1] - 0.5, p[2] - 0.5);
                let out = if single_round {
                    [
                        r.mul_add(1.403, y),
                        r.mul_add(-0.714, b.mul_add(-0.344, y)),
                        b.mul_add(1.773, y),
                    ]
                } else {
                    [y + r * 1.403, y - b * 0.344 - r * 0.714, y + b * 1.773]
                };
                p.copy_from_slice(&out);
            } else {
                let (r, g, b) = (p[0], p[1], p[2]);
                let out = if single_round {
                    let y = if vector {
                        r.mul_add(0.299, g.mul_add(0.587, b * 0.114))
                    } else {
                        b.mul_add(0.114, r.mul_add(0.299, g * 0.587))
                    };
                    [y, (r - y).mul_add(0.713, 0.5), (b - y).mul_add(0.564, 0.5)]
                } else {
                    let y = 0.299 * r + 0.587 * g + 0.114 * b;
                    [y, (r - y) * 0.713 + 0.5, (b - y) * 0.564 + 0.5]
                };
                p.copy_from_slice(&out);
            }
        }
    }
}

fn radial(rgb: &mut [f32], w: usize, c: usize, scale: f32, origin: [usize; 2], size: [usize; 2]) {
    let h = rgb.len() / 3 / w;
    let plane: Vec<_> = rgb.chunks_exact(3).map(|p| p[c]).collect();
    let locate = |i: usize, n: usize, axis: usize| {
        let mid = (size[axis] - 1) as f32 * 0.5;
        let start = origin[axis] as f32;
        let z = (((i as f32 + start - mid) / scale + mid - start) * 32.).round_ties_even() / 32.;
        let a = z.floor() as isize;
        (reflect(a, n), reflect(a + 1, n), z - z.floor())
    };
    let xs: Vec<_> = (0..w).map(|x| locate(x, w, 0)).collect();
    for y in 0..h {
        let (top, bottom, v) = locate(y, h, 1);
        for (x, &(a, b, u)) in xs.iter().enumerate() {
            // INTER_LINEAR rounds each of the four 2D weights before
            // accumulating the products in scan order.
            rgb[(y * w + x) * 3 + c] = plane[top * w + a] * ((1. - u) * (1. - v))
                + plane[top * w + b] * (u * (1. - v))
                + plane[bottom * w + a] * ((1. - u) * v)
                + plane[bottom * w + b] * (u * v);
        }
    }
}

impl Adjust {
    fn spatial(
        &self,
        rgb: &mut [f32],
        w: usize,
        origin: [usize; 2],
        size: [usize; 2],
        sharpen: bool,
    ) {
        if rgb.is_empty() || w == 0 {
            return;
        }
        #[cfg(any(target_arch = "x86", target_arch = "x86_64"))]
        if is_x86_feature_detected!("avx2") && is_x86_feature_detected!("fma") {
            // SAFETY: both features are checked for this CPU before dispatch.
            unsafe {
                self.spatial_avx(rgb, w, origin, size, sharpen);
            }
            return;
        }
        self.spatial_inner::<false>(rgb, w, origin, size, sharpen)
    }

    #[cfg(any(target_arch = "x86", target_arch = "x86_64"))]
    #[target_feature(enable = "avx2,fma")]
    unsafe fn spatial_avx(
        &self,
        rgb: &mut [f32],
        w: usize,
        origin: [usize; 2],
        size: [usize; 2],
        sharpen: bool,
    ) {
        self.spatial_inner::<true>(rgb, w, origin, size, sharpen)
    }

    #[inline(always)]
    fn spatial_inner<const FUSED: bool>(
        &self,
        rgb: &mut [f32],
        w: usize,
        origin: [usize; 2],
        size: [usize; 2],
        sharpen: bool,
    ) {
        if self.noise != [0.; 2] {
            ycc::<FUSED>(rgb, w, false);
            for (c, amount) in [self.noise[0], self.noise[1], self.noise[1]]
                .into_iter()
                .enumerate()
            {
                if amount > 0. {
                    blur::<FUSED>(
                        rgb,
                        w,
                        c,
                        0.2 + amount * if c == 0 { 3.2 } else { 3.8 },
                        amount,
                    );
                }
            }
            ycc::<FUSED>(rgb, w, true);
        }
        if self.ca != [1.; 2] {
            for v in &mut *rgb {
                *v = clamp(*v);
            }
            for (channel, scale) in [(0, self.ca[0]), (2, self.ca[1])] {
                if scale != 1. {
                    radial(rgb, w, channel, scale, origin, size);
                }
            }
        }
        if sharpen && self.sharpen > 0. {
            for c in 0..3 {
                blur::<FUSED>(rgb, w, c, self.radius, -f64::from(self.sharpen));
            }
        }
    }

    pub(crate) fn prepare_detail(
        &self,
        rgb: &mut [f32],
        w: usize,
        origin: [usize; 2],
        size: [usize; 2],
    ) {
        self.spatial(rgb, w, origin, size, false)
    }
    pub fn apply(&self, rgb: &mut [f32], w: usize) {
        if w == 0 {
            return;
        }
        self.spatial(rgb, w, [0, 0], [w, rgb.len() / 3 / w], true);
        self.apply_tone(rgb);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn patch() -> Vec<f32> {
        let mut v: Vec<_> = (0..117)
            .flat_map(|i| {
                [
                    (i * 73 + 1291) % 65536,
                    (i * 251 + 893) % 65536,
                    (i * 4087 + 1) % 65536,
                ]
            })
            .map(|x| x as f32 / 65535.)
            .collect();
        v[..3].copy_from_slice(&[0., 1., 0.5]);
        v[348..].copy_from_slice(&[1., 0., 0.]);
        v
    }

    #[test]
    fn corrects_red_and_blue_with_separate_bilinear_weights() {
        let mut v = patch();
        let a = Adjust::read(&json!({"detail_adjustments":{"ca_red":43,"ca_blue":-56}})).unwrap();
        a.apply(&mut v, 13);
        assert!(
            v.iter()
                .skip(1)
                .step_by(3)
                .eq(patch().iter().skip(1).step_by(3))
        );
        assert_eq!(v[0].to_bits(), 987675488);
        assert_eq!(v[348].to_bits(), 1064466554);
        assert_eq!(v[58 * 3 + 2].to_bits(), 1058928542);
    }

    #[test]
    fn odd_width_follows_the_reference_at_both_borders() {
        let a=Adjust::read(&json!({"detail_adjustments":{"sharpen":135,"radius":16,"noise_luma":36,"noise_color":28,"ca_red":43,"ca_blue":-56}})).unwrap();
        let mut v = patch();
        a.apply(&mut v, 13);
        let sample = |i: usize| {
            [v[i * 3], v[i * 3 + 1], v[i * 3 + 2]].map(|x| (x * 65535.).round_ties_even() as u16)
        };
        assert_eq!(
            [0, 12, 31, 58, 101, 115, 116].map(sample),
            [
                [0, 65535, 25900],
                [1400, 1221, 60555],
                [2821, 7531, 65535],
                [5429, 15363, 45064],
                [6691, 29071, 12835],
                [6965, 34582, 688],
                [65535, 0, 0]
            ]
        );
    }
}
