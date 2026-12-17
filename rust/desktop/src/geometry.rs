//! Output geometry from the per-photo sidecar. The linear audit is never transformed.
use core_rs::port::Raster;
use serde_json::Value;

type Result<T> = std::result::Result<T, String>;

// A pixel boundary divided by the preview width can land a few ulps
// either side of an integer when the sidecar is read. Snap only this
// conversion noise, then enclose genuine subpixel selections as before.
fn span(start: f64, end: f64, size: usize) -> (usize, usize) {
    let edge = |v: f64| {
        let nearest = v.round();
        if (v - nearest).abs() <= 8. * f64::EPSILON * (size as f64) {
            nearest
        } else {
            v
        }
    };
    let a = (edge(start).floor() as usize).min(size - 1);
    let b = (edge(end).ceil() as usize).clamp(a + 1, size);
    (a, b - a)
}

// Qt and TIFF export must resolve the same normalized rectangle on each grid.
pub(crate) fn crop_axis(start: f64, length: f64, size: u32) -> crate::ffi::CropAxis {
    if size == 0 {
        return crate::ffi::CropAxis {
            start: 0,
            length: 0,
        };
    }
    let n = f64::from(size);
    let (start, length) = span(start * n, (start + length) * n, size as usize);
    crate::ffi::CropAxis {
        start: start as u32,
        length: length as u32,
    }
}

fn bounds(geom: &Value, w: usize, h: usize) -> Result<[usize; 4]> {
    let (rect, sx, sy) = if !geom["crop_normalized"].is_null() {
        (&geom["crop_normalized"], w as f64, h as f64)
    } else if !geom["crop_rect"].is_null() {
        (&geom["crop_rect"], 1., 1.)
    } else {
        return Ok([0, 0, w, h]);
    };
    let get = |i: usize| {
        rect[i]
            .as_f64()
            .filter(|n| n.is_finite())
            .ok_or("Recorte de imagen no válido")
    };
    let (x, y, dx, dy) = (get(0)?, get(1)?, get(2)?, get(3)?);
    if dx <= 0. || dy <= 0. {
        return Err("Recorte vacío".into());
    }
    let (left, width) = span(x * sx, (x + dx) * sx, w);
    let (top, height) = span(y * sy, (y + dy) * sy, h);
    Ok([left, top, width, height])
}

// Persist the actual sensor rectangle used for the export. A rectangle in
// preview coordinates can refer to a smaller decode of the same photograph.
pub(crate) fn resolve(geom: &mut Value, w: u32, h: u32) -> Result<()> {
    if w == 0 || h == 0 {
        return Err("Dimensiones no válidas".into());
    }
    let (w, h) = (w as usize, h as usize);
    let rect = bounds(geom, w, h)?;
    geom["crop_rect"] = if rect == [0, 0, w, h] {
        Value::Null
    } else {
        serde_json::json!(rect)
    };
    if let Some(angle) = geom["rotation_degrees"].as_f64() {
        geom["rotation_degrees"] = serde_json::json!((angle + 180.).rem_euclid(360.) - 180.);
    }
    Ok(())
}

fn rotated_bounds(w: f64, h: f64, angle: f64) -> [usize; 6] {
    let (sn, cs) = angle.to_radians().sin_cos();
    let (s, c) = (sn.abs(), cs.abs());
    let outer_w = (h * s + w * c).round_ties_even().max(1.);
    let outer_h = (h * c + w * s).round_ties_even().max(1.);
    let half = w.min(h) / 2.;
    let (cw, ch) = if s <= 1e-12 {
        (w, h)
    } else if c <= 1e-12 {
        (h, w)
    } else if half <= s * c * w.max(h) || (s - c).abs() < 1e-12 {
        if w >= h {
            (half / s, half / c)
        } else {
            (half / c, half / s)
        }
    } else {
        let denominator = c * c - s * s;
        ((w * c - h * s) / denominator, (h * c - w * s) / denominator)
    };
    let margin = if ((angle + 45.).rem_euclid(90.) - 45.).abs() <= 1e-6 {
        0.
    } else {
        2.
    };
    let cw = cw.clamp(1., outer_w).floor() - margin;
    let ch = ch.clamp(1., outer_h).floor() - margin;
    let (cw, ch) = if cw < 1. || ch < 1. {
        (outer_w, outer_h)
    } else {
        (cw, ch)
    };
    [
        outer_w as usize,
        outer_h as usize,
        ((outer_w - cw) / 2.).round_ties_even() as usize,
        ((outer_h - ch) / 2.).round_ties_even() as usize,
        cw as usize,
        ch as usize,
    ]
}

pub fn apply(image: &mut Raster, geom: &Value) -> Result<()> {
    let (iw, ih) = (image.width as usize, image.height as usize);
    if iw == 0
        || ih == 0
        || iw.checked_mul(ih).and_then(|n| n.checked_mul(3)) != Some(image.rgb.len())
    {
        return Err("Dimensiones no válidas".into());
    }
    let [x, y, w, h] = bounds(geom, iw, ih)?;
    let angle = if geom["rotation_degrees"].is_null() {
        0.
    } else {
        geom["rotation_degrees"]
            .as_f64()
            .filter(|a| a.is_finite())
            .ok_or("Rotación no válida")?
    };
    let angle = (angle + 180.).rem_euclid(360.) - 180.;
    if angle.abs() <= 1e-6 {
        if w == iw && h == ih {
            return Ok(());
        }
        for row in 0..h {
            let first = ((row + y) * iw + x) * 3;
            image.rgb.copy_within(first..first + w * 3, row * w * 3);
        }
        image.rgb.truncate(w * h * 3);
        image.width = w as u32;
        image.height = h as u32;
        return Ok(());
    }
    // Qt's positive angle is clockwise in screen coordinates. Right angles
    // are permutations of samples, including the last row and column.
    if angle == 90. || angle == -90. || angle == -180. {
        let (ow, oh) = if angle == -180. { (w, h) } else { (h, w) };
        let mut rgb = Vec::with_capacity(w * h * 3);
        for row in 0..oh {
            for col in 0..ow {
                let (sx, sy) = if angle == 90. {
                    (row, h - 1 - col)
                } else if angle == -90. {
                    (w - 1 - row, col)
                } else {
                    (w - 1 - col, h - 1 - row)
                };
                let index = ((sy + y) * iw + sx + x) * 3;
                rgb.extend_from_slice(&image.rgb[index..index + 3]);
            }
        }
        image.rgb = rgb;
        image.width = ow as u32;
        image.height = oh as u32;
        return Ok(());
    }
    let [ow, oh, x0, y0, cw, ch] = rotated_bounds(w as f64, h as f64, angle);
    // Inverse map between pixel centres, not between the outer edges of
    // the input and output rectangles. The source crop precedes rotation.
    let (b, a) = (-angle).to_radians().sin_cos();
    let (cx, cy) = ((ow - 1) as f64 * 0.5, (oh - 1) as f64 * 0.5);
    let u = (w - 1) as f64 * 0.5 - a * cx + b * cy;
    let v = (h - 1) as f64 * 0.5 - b * cx - a * cy;
    // OpenCV warpAffine INTER_LINEAR quantizes the inverse map to 1/32 px.
    let fix = |n: f64| (n * 1024.).round_ties_even() as i64;
    let offsets: Vec<_> = (x0..x0 + cw)
        .map(|i| (fix(i as f64 * a), fix(i as f64 * b)))
        .collect();
    let mut result = Vec::with_capacity(cw * ch * 3);
    for row in y0..y0 + ch {
        let left = fix(-b * row as f64 + u) + 16;
        let top = fix(a * row as f64 + v) + 16;
        for &(dx, dy) in &offsets {
            let (ix, iy) = ((left + dx) >> 5, (top + dy) >> 5);
            let (fx, fy) = ((ix & 31) as f32 / 32., (iy & 31) as f32 / 32.);
            let (px, py) = (ix >> 5, iy >> 5);
            let sample = |xx: i64, yy: i64, k: usize| {
                if xx < 0 || yy < 0 || xx >= w as i64 || yy >= h as i64 {
                    0.
                } else {
                    image.rgb[((y + yy as usize) * iw + x + xx as usize) * 3 + k]
                }
            };
            for k in 0..3 {
                result.push(
                    (sample(px, py, k) * ((1. - fx) * (1. - fy))
                        + sample(px + 1, py, k) * (fx * (1. - fy))
                        + sample(px, py + 1, k) * ((1. - fx) * fy)
                        + sample(px + 1, py + 1, k) * (fx * fy))
                        .clamp(0., 1.),
                );
            }
        }
    }
    image.width = cw as u32;
    image.height = ch as u32;
    image.rgb = result;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    fn pattern(w: u32, h: u32) -> Raster {
        Raster {
            width: w,
            height: h,
            icc: Some(vec![4, 3, 2, 1]),
            software: Some("test".into()),
            rgb: (0..w * h * 3).map(|v| (v + 1) as f32 / 4096.).collect(),
        }
    }

    #[test]
    fn pixel_boundaries_survive_sidecar_and_preview_scaling() {
        for n in [480, 720, 4031, 8288] {
            for i in 0..n - 1 {
                let length = (n - i).min(155);
                let x = f64::from(i) / f64::from(n);
                let delta = f64::from(length) / f64::from(n);
                let roi = crop_axis(x, delta, n);
                assert_eq!((roi.start, roi.length), (i, length));
                let full = crop_axis(x, delta, n * 2);
                assert_eq!((full.start, full.length), (2 * i, length * 2));
            }
        }
        let selection = json!({"crop_normalized":[126./720.,123./480.,179./720.,133./480.]});
        let mut json: Value = serde_json::from_str(&selection.to_string()).unwrap();
        resolve(&mut json, 720, 480).unwrap();
        assert_eq!(json["crop_rect"], json!([126, 123, 179, 133]));
        assert_eq!(
            bounds(
                &json!({"crop_normalized":[0.249999,0.249999,0.500002,0.500002]}),
                20,
                12
            )
            .unwrap(),
            [4, 2, 12, 8]
        );
    }

    #[test]
    fn quarter_turns_permute_the_cropped_rgb_triplets_without_borders() {
        let source = pattern(6, 5);
        for (angle, dims, indexes) in [
            (90, (2, 3), [13, 7, 14, 8, 15, 9]),
            (-90, (2, 3), [9, 15, 8, 14, 7, 13]),
            (180, (3, 2), [15, 14, 13, 9, 8, 7]),
            (270, (2, 3), [9, 15, 8, 14, 7, 13]),
        ] {
            let mut image = pattern(6, 5);
            apply(
                &mut image,
                &json!({"crop_rect":[1,1,3,2],"rotation_degrees":angle}),
            )
            .unwrap();
            assert_eq!((image.width, image.height), dims);
            let expected: Vec<_> = indexes
                .into_iter()
                .flat_map(|i: usize| source.rgb[3 * i..3 * i + 3].iter().copied())
                .collect();
            assert_eq!(image.rgb, expected);
            assert_eq!(image.icc, source.icc);
            assert_eq!(image.software, source.software);
        }
    }

    #[test]
    fn four_clockwise_turns_restore_every_pixel_even_on_a_strip() {
        for (w, h) in [(1, 12), (11, 1), (5, 8), (6, 8), (7, 9)] {
            let mut image = pattern(w, h);
            for _ in 0..4 {
                apply(&mut image, &json!({"rotation_degrees":90})).unwrap();
            }
            assert_eq!((image.width, image.height), (w, h));
            assert_eq!(image.rgb, pattern(w, h).rgb);
        }
    }

    #[test]
    fn non_right_angles_rotate_the_ramp_in_the_viewer_direction() {
        let mut image = pattern(39, 25);
        for row in image.rgb.chunks_exact_mut(39 * 3) {
            for (i, pixel) in row.chunks_exact_mut(3).enumerate() {
                pixel.fill((i + 1) as f32 / 40.);
            }
        }
        apply(&mut image, &json!({"rotation_degrees":12})).unwrap();
        let w = image.width as usize;
        let h = image.height as usize;
        assert!(image.rgb.iter().all(|v| *v > 0. && *v <= 1.));
        // A left-to-right ramp tilted clockwise brightens down the column.
        assert!(image.rgb[3 * (w * (h - 1) + w / 2)] > image.rgb[3 * (w / 2)]);
    }

    #[test]
    fn exported_region_records_full_sensor_pixels_and_signed_rotation() {
        let mut state = json!({"crop_rect":[2,1,6,5],"crop_normalized":[0.125,0.25,0.5,0.5],"rotation_degrees":270.});
        resolve(&mut state, 25, 17).unwrap();
        assert_eq!(state["crop_rect"], json!([3, 4, 13, 9]));
        assert_eq!(state["rotation_degrees"], -90.);
        assert_eq!(state["crop_normalized"], json!([0.125, 0.25, 0.5, 0.5]));
        state["crop_normalized"] = json!([0., 0., 1., 1.]);
        resolve(&mut state, 25, 17).unwrap();
        assert_eq!(state["crop_rect"], Value::Null);
        assert!(resolve(&mut state, 0, 17).is_err());
    }
    #[test]
    fn normalized_crop_uses_sensor_dimensions() {
        assert_eq!(
            bounds(&json!({"crop_normalized":[0.125,0.25,0.5,0.5]}), 24, 16).unwrap(),
            [3, 4, 12, 8]
        );
        assert!(bounds(&json!({"crop_rect":[1,-1,0,3]}), 24, 16).is_err());
        assert_eq!(rotated_bounds(24., 16., 90.), [16, 24, 0, 0, 16, 24]);
    }
}
