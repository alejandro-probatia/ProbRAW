//! RGB8 reduction shared by the browser and the isolated camera preview reader.
const ONE: i64 = 1 << 22;
fn taps(input: usize, extent: f64, output: usize) -> Vec<(usize, Vec<i64>)> {
    let scale = extent / output as f64;
    let support = scale.max(1.);
    let sinc = |x: f64| {
        if x == 0. {
            1.
        } else {
            let v = x * std::f64::consts::PI;
            v.sin() / v
        }
    };
    (0..output)
        .map(|p| {
            let center = (p as f64 + 0.5) * scale;
            let start = (center - 3. * support + 0.5) as usize;
            let stop = input.min((center + 3. * support + 0.5) as usize);
            let kernel: Vec<_> = (start..stop)
                .map(|j| {
                    let x = (j as f64 + 0.5 - center) / support;
                    if x.abs() >= 3. {
                        0.
                    } else {
                        sinc(x) * sinc(x / 3.)
                    }
                })
                .collect();
            let sum: f64 = kernel.iter().sum();
            (
                start,
                kernel
                    .iter()
                    .map(|x| (x / sum * ONE as f64).round() as i64)
                    .collect(),
            )
        })
        .collect()
}
fn filter(buf: &[[u8; 3]], base: usize, stride: usize, weights: &[i64]) -> [u8; 3] {
    let mut sums = [ONE / 2; 3];
    for (j, &k) in weights.iter().enumerate() {
        let pixel = buf[base + stride * j];
        for c in 0..3 {
            sums[c] += k * i64::from(pixel[c]);
        }
    }
    sums.map(|v| (v >> 22).clamp(0, 255) as u8)
}
pub fn resize(pixels: &[u8], w: usize, h: usize, side: usize) -> probraw_jpeg12::Decoded {
    let mut rows = pixels.chunks_exact(w * 3);
    resize_rows(w, h, side, |line| {
        line.copy_from_slice(rows.next()?);
        Some(())
    })
    .expect("complete RGB8 frame")
}

// A browser thumbnail can come from a TIFF larger than a single decode buffer.
// Read all input rows once in order. Keep only a row and the reduced grid.
pub fn resize_rows(
    w: usize,
    h: usize,
    side: usize,
    mut read: impl FnMut(&mut [u8]) -> Option<()>,
) -> Option<probraw_jpeg12::Decoded> {
    let scale = (side as f64 / w.max(h) as f64).min(1.);
    let width = ((w as f64 * scale).round() as usize).max(1);
    let height = ((h as f64 * scale).round() as usize).max(1);
    let dx = (w / (width * 2)).max(1);
    let dy = (h / (height * 2)).max(1);
    let nx = w.div_ceil(dx);
    let ny = h.div_ceil(dy);
    let horizontal = taps(nx, w as f64 / dx as f64, width);
    let vertical = taps(ny, h as f64 / dy as f64, height);
    let mut rows = Vec::with_capacity(ny * width);
    let mut line = vec![[0u8; 3]; nx];
    let mut input = vec![0; w * 3];
    let mut sums = vec![[0u64; 3]; nx];
    for j in 0..ny {
        let y = j * dy;
        let end = h.min(y + dy);
        sums.fill([0; 3]);
        for _ in y..end {
            read(&mut input)?;
            for (sum, block) in sums.iter_mut().zip(input.chunks(3 * dx)) {
                for pixel in block.chunks_exact(3) {
                    for c in 0..3 {
                        sum[c] += u64::from(pixel[c]);
                    }
                }
            }
        }
        for (i, p) in line.iter_mut().enumerate() {
            let area = (dx.min(w - i * dx) * (end - y)) as u64;
            // The reference uses an integer reciprocal in the area pass.
            // Dividing directly rounds some half-way blocks one unit higher.
            let reciprocal = (1u64 << 24) / area;
            *p = sums[i].map(|s| (((s + area / 2) * reciprocal) >> 24) as u8);
        }
        for (start, weights) in &horizontal {
            rows.push(filter(&line, *start, 1, weights));
        }
    }
    let mut rgb = Vec::with_capacity(width * height * 3);
    for (start, weights) in vertical {
        for i in 0..width {
            rgb.extend(filter(&rows, start * width + i, width, &weights));
        }
    }
    Some(probraw_jpeg12::Decoded {
        width: width as u32,
        height: height as u32,
        rgb,
    })
}
