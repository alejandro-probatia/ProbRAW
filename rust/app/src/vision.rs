//! Geometric chart recognition. OpenCV supplies contours and RANSAC, while
//! grouping, thresholds, candidate choice and all policy stay in Rust.
use chart_rs::port::Found;
use core_rs::port::Raster;
use serde_json::Value;
use std::{collections::BTreeMap, ffi::c_void};

mod orientation;
pub(super) use orientation::orient;
unsafe extern "C" {
    #[link_name = "pr_set_threads"]
    pub(crate) fn set_threads(count: i32) -> i32;
    fn pr_board_channels(
        bgr: *mut u8,
        w: i32,
        h: i32,
        matrix: *const f64,
        channels: *mut u8,
    ) -> i32;
    fn pr_candidates(rgb: *mut u8, w: i32, h: i32, out: *mut i32, cap: i32) -> i32;
    fn pr_fit(src: *const f32, dst: *const f32, n: i32, matrix: *mut f64, errors: *mut f32) -> i32;
    fn pr_quad(rgb: *mut u8, w: i32, h: i32, out: *mut f32, geom: *mut f64) -> i32;
    fn pr_overlay(
        rgb: *mut u8,
        w: i32,
        h: i32,
        points: *const i32,
        count: i32,
        output: *mut c_void,
        save: extern "C" fn(*mut c_void, *const u8, usize),
    ) -> i32;
}

fn display(image: &Raster) -> Option<(Vec<u8>, i32, i32)> {
    let (w, h) = (
        i32::try_from(image.width).ok()?,
        i32::try_from(image.height).ok()?,
    );
    if w <= 0 || h <= 0 || (w as usize).checked_mul(h as usize)?.checked_mul(3)? != image.rgb.len()
    {
        return None;
    }
    // Cache by the actual linear sample. Exposure compensation produces
    // nonintegral values, so a 16-bit round trip before the display transfer
    // would change the overlay at sRGB code boundaries.
    let mut lut = vec![(f32::NAN, 0u8); 65536];
    let mut bgr = Vec::with_capacity(image.rgb.len());
    for rgb in image.rgb.chunks_exact(3) {
        for &v in rgb.iter().rev() {
            let x = v.clamp(0., 1.);
            let cell = &mut lut[(65535. * x) as usize];
            if cell.0 != x {
                let y = if x <= 0.0031308 {
                    12.92 * x
                } else {
                    1.055 * x.powf(1. / 2.4) - 0.055
                };
                *cell = (x, (y * 255.) as u8);
            }
            bgr.push(cell.1);
        }
    }
    Some((bgr, w, h))
}

#[derive(Clone, Copy)]
struct Patch {
    point: [f32; 2],
    side: f32,
}

fn cluster(values: &[f32], k: usize) -> Vec<usize> {
    let mut sorted = values.to_vec();
    sorted.sort_by(f32::total_cmp);
    let mut centers: Vec<_> = (0..k)
        .map(|i| {
            let q = (0.05 + 0.90 * i as f64 / (k - 1) as f64) as f32 * (values.len() - 1) as f32;
            let a = sorted[q.floor() as usize];
            let b = sorted[q.ceil() as usize];
            a + (b - a) * q.fract()
        })
        .collect();
    let mut labels = vec![0; values.len()];
    for _ in 0..40 {
        let mut sums = vec![(0f32, 0usize); k];
        let mut changed = false;
        for (label, x) in labels.iter_mut().zip(values) {
            let mut best = 0;
            for i in 1..k {
                if (x - centers[i]).abs() < (x - centers[best]).abs() {
                    best = i;
                }
            }
            changed |= *label != best;
            *label = best;
            sums[best].0 += x;
            sums[best].1 += 1;
        }
        for (c, (sum, n)) in centers.iter_mut().zip(sums) {
            if n > 0 {
                let next = sum / n as f32;
                changed |= (*c - next).abs() > 1e-8 + 1e-5 * next.abs();
                *c = next;
            }
        }
        if !changed {
            break;
        }
    }
    labels
}

fn fit(component: &[Patch]) -> Option<(f64, [f64; 9], usize)> {
    let mut sides: Vec<_> = component.iter().map(|p| p.side).collect();
    sides.sort_by(f32::total_cmp);
    let median = (sides[(sides.len() - 1) / 2] + sides[sides.len() / 2]) * 0.5;
    let group = |axis: usize, k| {
        cluster(
            &component.iter().map(|p| p.point[axis]).collect::<Vec<_>>(),
            k,
        )
    };
    let mut cells = BTreeMap::<(usize, usize), Patch>::new();
    for (key, p) in group(1, 4).into_iter().zip(group(0, 6)).zip(component) {
        let old = cells.entry(key).or_insert(*p);
        if (p.side - median).abs() < (old.side - median).abs() {
            *old = *p;
        }
    }
    if cells.len() < 14
        || (0..4).any(|i| cells.keys().filter(|k| k.0 == i).count() < 2)
        || (0..6).any(|i| cells.keys().filter(|k| k.1 == i).count() < 2)
    {
        return None;
    }
    let src: Vec<_> = cells.values().map(|p| p.point).collect();
    let dst: Vec<_> = cells
        .keys()
        .map(|&(r, c)| [100. * c as f32 + 50., 100. * r as f32 + 50.])
        .collect();
    let mut matrix = [0.; 9];
    let mut errors = [0f32; 24];
    // SAFETY: both point sets have cells.len() pairs (at most 24). The output
    // is one matrix of nine doubles and at most one residual per correspondence.
    let n = unsafe {
        pr_fit(
            src.as_ptr().cast(),
            dst.as_ptr().cast(),
            src.len() as i32,
            matrix.as_mut_ptr(),
            errors.as_mut_ptr(),
        )
    };
    if n < 13 || n > src.len() as i32 {
        return None;
    }
    let rms = (errors[..n as usize].iter().map(|v| v * v).sum::<f32>() / n as f32).sqrt() as f64;
    if !rms.is_finite() || rms > 25. {
        return None;
    }
    let count = cells.len() as f64;
    let score = 0.45 * (count / 24.) + 0.35 * (n as f64 / count) + 0.2 * (1. - rms / 25.);
    Some((score, matrix, n as usize))
}

fn grid(boxes: &[[i32; 4]]) -> Option<Found> {
    if boxes.len() < 12 {
        return None;
    }
    let points: Vec<_> = boxes
        .iter()
        .map(|&[x, y, w, h]| Patch {
            point: [x as f32 + w as f32 / 2., y as f32 + h as f32 / 2.],
            side: (w + h) as f32 / 2.,
        })
        .collect();
    let mut seen = vec![false; points.len()];
    let mut groups = Vec::new();
    for start in 0..points.len() {
        if seen[start] {
            continue;
        }
        seen[start] = true;
        let mut stack = vec![start];
        let mut component = vec![];
        while let Some(i) = stack.pop() {
            let p = points[i];
            component.push(p);
            for (j, q) in points.iter().enumerate() {
                if seen[j] {
                    continue;
                }
                let dx = p.point[0] - q.point[0];
                let dy = p.point[1] - q.point[1];
                let t = (2.45 * f64::from(p.side.max(q.side))).max(45.);
                if f64::from((dx * dx + dy * dy).sqrt()) <= t {
                    stack.push(j);
                    seen[j] = true;
                }
            }
        }
        if component.len() >= 12 {
            groups.push(component);
        }
    }
    groups.sort_by_key(|g| std::cmp::Reverse(g.len()));
    let mut best = None;
    let mut threshold = 0.35;
    for g in groups {
        if let Some((score, matrix, count)) = fit(&g)
            && (score > threshold || (best.is_none() && score == threshold))
        {
            best = Some(Found::Grid {
                matrix,
                score,
                count,
            });
            threshold = score;
        }
    }
    best
}

pub(super) fn detect(image: &Raster, chart: &str) -> Option<Found> {
    let (mut bgr, w, h) = display(image)?;
    if chart == "colorchecker24" {
        let mut boxes = vec![[0i32; 4]; 8192];
        // SAFETY: display() validated the contiguous image. The callee checks
        // capacity before each box and never retains references.
        let n = unsafe {
            pr_candidates(
                bgr.as_mut_ptr(),
                w,
                h,
                boxes.as_mut_ptr().cast(),
                boxes.len() as i32,
            )
        };
        if n < 0 {
            return None;
        }
        if let Some(found) = grid(&boxes[..n as usize]) {
            return Some(found);
        }
    }
    let mut points = [[0f32; 2]; 4];
    let mut geometry = [0f64; 2];
    // SAFETY: four pairs and two doubles for the chosen quadrilateral.
    match unsafe {
        pr_quad(
            bgr.as_mut_ptr(),
            w,
            h,
            points.as_mut_ptr().cast(),
            geometry.as_mut_ptr(),
        )
    } {
        0 => Some(Found::Fallback),
        1 => {
            let expected = if chart == "it8" { 1.2 } else { 1.5 };
            let score = 0.5 * (geometry[0] / 0.3).min(1.)
                + 0.5 * (1. - (geometry[1] - expected).abs()).max(0.);
            Some(Found::Quad { points, score })
        }
        _ => None,
    }
}

pub(super) fn overlay(image: &Raster, det: &Value) -> Option<Vec<u8>> {
    let (mut bgr, w, h) = display(image)?;
    let mut points = Vec::<[i32; 2]>::new();
    for shape in std::iter::once(&det["chart_polygon"]).chain(
        det["patches"]
            .as_array()?
            .iter()
            .map(|p| &p["sample_region"]),
    ) {
        let poly = shape.as_array()?;
        if poly.len() != 4 {
            return None;
        }
        for p in poly {
            points.push([p["x"].as_f64()? as i32, p["y"].as_f64()? as i32]);
        }
    }
    extern "C" fn copy(dest: *mut c_void, data: *const u8, n: usize) {
        // SAFETY: pr_overlay calls this synchronously once with the vector and
        // the PNG bytes, which remain valid until we return.
        unsafe {
            (*dest.cast::<Vec<u8>>()).extend_from_slice(std::slice::from_raw_parts(data, n));
        }
    }
    let mut out = Vec::<u8>::new();
    // SAFETY: every polygon contains exactly four pairs. Destination outlives the callback.
    let ok = unsafe {
        pr_overlay(
            bgr.as_mut_ptr(),
            w,
            h,
            points.as_ptr().cast(),
            (points.len() / 4) as i32,
            (&mut out as *mut Vec<u8>).cast(),
            copy,
        )
    };
    (ok == 1).then_some(out)
}
