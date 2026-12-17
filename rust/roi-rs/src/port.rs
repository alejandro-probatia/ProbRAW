//! Full-resolution coordinates for the MTF worker. All bounds are half-open.
#![forbid(unsafe_code)]

fn axis(position: i64, extent: i64, limit: i64, scale: f64, pad: i64) -> [i64; 5] {
    let x = (position as f64 * scale).round_ties_even() as i64;
    let w = (extent as f64 * scale).round_ties_even() as i64;
    let start = x.clamp(0, limit - 1);
    let end = x.saturating_add(w.max(1)).clamp(start + 1, limit);
    let lower = (start - pad).max(0);
    let upper = (end + pad).min(limit);
    [start, end - start, lower, upper - lower, start - lower]
}

pub fn geometry(
    x: i64,
    y: i64,
    width: i64,
    height: i64,
    display_width: i64,
    display_height: i64,
    image_width: i64,
    image_height: i64,
    padding: i64,
) -> Result<Vec<i64>, String> {
    let max = i64::from(i32::MAX);
    if ![image_width, image_height]
        .iter()
        .all(|n| (1..=max).contains(n))
    {
        return Err("ValueError: Invalid raster dimensions".into());
    }
    if [x, y, width, height, padding]
        .iter()
        .any(|n| !(-max..=max).contains(n))
    {
        return Err("ValueError: Coordinates outside the supported raster range".into());
    }
    let (sx, sy) = if display_width > 0 && display_height > 0 {
        (
            image_width as f64 / display_width as f64,
            image_height as f64 / display_height as f64,
        )
    } else {
        (1., 1.)
    };
    let [x, w, left, pw, dx] = axis(x, width, image_width, sx, padding.max(0));
    let [y, h, top, ph, dy] = axis(y, height, image_height, sy, padding.max(0));
    Ok(vec![x, y, w, h, left, top, pw, ph, dx, dy, w, h])
}
