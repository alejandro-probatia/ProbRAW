//! Float32 Gaussian (sigma 0.6) and 3x3 Sobel. Match the reference's SIMD
//! multiply-add blocks, scalar tail, reflected borders and kernel symmetry.
pub fn fused_width() -> usize {
    #[cfg(target_arch = "x86_64")]
    if is_x86_feature_detected!("avx2") && is_x86_feature_detected!("fma") {
        return 8;
    }
    if cfg!(target_arch = "aarch64") { 4 } else { 0 }
}

fn index(i: usize, k: isize, len: usize) -> usize {
    let pos = (i as isize + k).unsigned_abs();
    if pos < len { pos } else { 2 * len - 2 - pos }
}

pub fn gradients(gray: &[f32], w: usize, h: usize) -> (Vec<f32>, Vec<f32>) {
    let lanes = fused_width();
    let end = w.checked_div(lanes).unwrap_or(0) * lanes;
    // The Linux x64 build processes one final group of four horizontal
    // taps with FMA. The vertical pass uses full AVX2 blocks only.
    let row_end = if cfg!(all(target_os = "linux", target_arch = "x86_64")) && lanes == 8 {
        w / 4 * 4
    } else {
        end
    };
    let weights: [f64; 7] = std::array::from_fn(|i| (-0.5 * ((i as f64 - 3.) / 0.6).powi(2)).exp());
    let total = weights.iter().sum::<f64>();
    let kernel = weights.map(|v| (v / total) as f32);
    let add = |fuse: bool, a: f32, k: f32, s: f32| {
        if fuse {
            super::math::madd(a, k, s)
        } else {
            a * k + s
        }
    };
    let mut rows = vec![0f32; gray.len()];
    let mut smoothed = vec![0f32; gray.len()];
    for (row, input) in rows.chunks_exact_mut(w).zip(gray.chunks_exact(w)) {
        for (x, v) in row.iter_mut().enumerate() {
            for (j, &k) in kernel.iter().enumerate() {
                *v = add(x < row_end, input[index(x, j as isize - 3, w)], k, *v);
            }
        }
    }
    for y in 0..h {
        for x in 0..w {
            let mut s = rows[y * w + x] * kernel[3];
            for j in 1..=3 {
                let pair = rows[index(y, -(j as isize), h) * w + x]
                    + rows[index(y, j as isize, h) * w + x];
                s = add(x < end, pair, kernel[3 + j], s);
            }
            smoothed[y * w + x] = s;
        }
    }
    // A vectorised Sobel adds the outer samples first. The scalar row
    // kernel handles pairs left to right, then one unpaired pixel.
    let vector_width = if lanes == 0 { 4 } else { lanes };
    let vector_end = w / vector_width * vector_width;
    let mut gx = rows;
    let mut gy = vec![0f32; gray.len()];
    for y in 0..h {
        for x in 0..w {
            let at = |i, j| smoothed[index(y, j, h) * w + index(x, i, w)];
            let dx = |j| at(1, j) - at(-1, j);
            let sum = |j| {
                if x >= vector_end && x < (w / 2) * 2 {
                    at(-1, j) + at(0, j) * 2. + at(1, j)
                } else {
                    (at(-1, j) + at(1, j)) + at(0, j) * 2.
                }
            };
            gx[y * w + x] = if x >= vector_end {
                dx(-1) + 2. * dx(0) + dx(1)
            } else {
                (dx(-1) + dx(1)) + 2. * dx(0)
            };
            gy[y * w + x] = sum(1) - sum(-1);
        }
    }
    (gx, gy)
}
