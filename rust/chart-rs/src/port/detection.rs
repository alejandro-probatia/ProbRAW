//! Manual projection from src/probraw/chart/detection.py.
use super::*;
use serde_json::json;
type Point = [f32; 2];

fn order(points: [Point; 4]) -> [Point; 4] {
    let extreme = |key: fn(Point) -> f32| {
        points
            .into_iter()
            .reduce(|best, p| if key(p) < key(best) { p } else { best })
            .unwrap_or([0.; 2])
    };
    [
        extreme(|[x, y]| x + y),
        extreme(|[x, y]| y - x),
        extreme(|[x, y]| -x - y),
        extreme(|[x, y]| x - y),
    ]
}

// Solve the eight equations with h22 fixed at 1. OpenCV 4.13 uses
// binary32 coordinate products, then partial-pivot LU in binary64.
fn homography(points: [Point; 4], width: f32, height: f32) -> Outcome<[f64; 9]> {
    let mut a = [[0.; 9]; 8];
    let dest = [[0., 0.], [width, 0.], [width, height], [0., height]];
    for (i, [x, y]) in points.into_iter().enumerate() {
        for axis in 0..2 {
            let row = &mut a[i + axis * 4];
            let v = dest[i][axis];
            row[axis * 3..axis * 3 + 3].copy_from_slice(&[x as f64, y as f64, 1.]);
            row[6..].copy_from_slice(&[(-x * v) as f64, (-y * v) as f64, v as f64]);
        }
    }
    for i in 0..8 {
        let mut pivot = i;
        for j in i + 1..8 {
            if a[j][i].abs() > a[pivot][i].abs() {
                pivot = j
            }
        }
        a.swap(i, pivot);
        let row = a[i];
        if row[i].abs() < 100. * f64::EPSILON {
            return Err(Unsupported);
        }
        let scale = -1. / row[i];
        for next in &mut a[i + 1..] {
            let factor = next[i] * scale;
            for k in i + 1..9 {
                next[k] += factor * row[k];
            }
        }
    }
    let mut h = [0.; 9];
    h[8] = 1.;
    for i in (0..8).rev() {
        let mut b = a[i][8];
        for k in i + 1..8 {
            b -= a[i][k] * h[k];
        }
        h[i] = b / a[i][i];
    }
    Ok(h)
}

fn square(x: f32, y: f32, w: f32, h: f32) -> [Point; 4] {
    [[x, y], [w, y], [w, h], [x, h]]
}

fn geometry(
    image: &Raster,
    corners: [Point; 4],
    chart: &str,
    project: Option<Projection>,
    orient: Option<Orientation>,
) -> Outcome<Value> {
    let (cols, rows) = if chart == "it8" { (12, 10) } else { (6, 4) };
    let (w, h) = ((cols * 100) as f32, (rows * 100) as f32);
    let corners = order(corners);
    let m = homography(corners, w, h)?;
    if m.iter().any(|x| !x.is_finite()) || m[0] <= 0. || m[4] <= 0. {
        return Err(Unsupported);
    }
    complete(
        image,
        chart,
        project,
        orient,
        m,
        Some(corners),
        1.,
        1.,
        "manual",
        vec!["deteccion manual por esquinas; revisar overlay antes del muestreo".into()],
    )
}

#[allow(clippy::too_many_arguments)]
fn complete(
    image: &Raster,
    chart: &str,
    project: Option<Projection>,
    orient: Option<Orientation>,
    m: [f64; 9],
    corners: Option<[Point; 4]>,
    confidence: f64,
    ratio: f64,
    mode: &str,
    mut warnings: Vec<String>,
) -> Outcome<Value> {
    let (cols, rows) = if chart == "it8" { (12, 10) } else { (6, 4) };
    let (w, h) = ((cols * 100) as f32, (rows * 100) as f32);
    let diagonal = corners.is_some() && [1, 2, 3, 5, 6, 7].iter().all(|&i| m[i] == 0.);
    if !diagonal {
        // A singular or ill-conditioned quadrilateral can select OpenCV's
        // alternate SVD solution. Decline it before calling any projection.
        if project.is_none() || corners.is_some_and(|points| !regular_quad(points, m, w, h)) {
            return Err(Unsupported);
        }
    }
    let denorm = |[x, y]: Point| [(x * w) as f64, (y * h) as f64];
    let mut polygons = Vec::with_capacity(2 * cols * rows + 1);
    polygons.push(square(0., 0., 1., 1.).map(denorm));
    for r in 0..rows {
        for c in 0..cols {
            let (x, y) = (c as f32 / cols as f32, r as f32 / rows as f32);
            let poly = square(
                x,
                y,
                (c + 1) as f32 / cols as f32,
                (r + 1) as f32 / rows as f32,
            );
            let center: [f32; 2] =
                std::array::from_fn(|i| poly.iter().map(|p| p[i]).sum::<f32>() / 4.);
            let inner =
                poly.map(|p| std::array::from_fn(|i| center[i] + (p[i] - center[i]) * 0.52));
            polygons.push(poly.map(denorm));
            polygons.push(inner.map(denorm));
        }
    }
    if chart == "colorchecker24" && std::env::var("ICC_ENABLE_ROTATION").as_deref() == Ok("1") {
        let k = orient.ok_or(Unsupported)?(image, m, corners.is_none(), &mut polygons)
            .ok_or(Unsupported)?;
        if k != 0 {
            warnings.push(format!(
                "rotacion corregida automaticamente: {} grados",
                u16::from(k) * 90
            ));
        }
    } else if diagonal {
        for [x, y] in polygons.iter_mut().flatten() {
            *x *= 1. / m[0];
            *y *= 1. / m[4];
        }
    } else {
        project.ok_or(Unsupported)?(m, &mut polygons).ok_or(Unsupported)?;
    }
    if !polygons.iter().flatten().flatten().all(|x| x.is_finite()) {
        return Err(Unsupported);
    }
    let m = if corners.is_none() {
        m.map(|x| x as f32 as f64)
    } else {
        m
    };
    let point = |[x, y]: [f64; 2]| json!({"x":x,"y":y});
    let patches = polygons[1..]
        .chunks_exact(2)
        .enumerate()
        .map(|(i, pair)| {
            let id = format!("P{:02}", i + 1);
            json!({"patch_id":id,"polygon":pair[0].map(point),"sample_region":pair[1].map(point)})
        })
        .collect::<Vec<_>>();
    let clipped = image
        .rgb
        .chunks_exact(3)
        .filter(|p| p.iter().any(|&v| v >= 0.999))
        .count() as f64
        / (image.rgb.len() / 3) as f64;
    if clipped > 0.01 {
        warnings.push(format!(
            "clipping detectado: {:.2}% pixeles",
            clipped * 100.
        ))
    }
    Ok(
        json!({"chart_type":chart,"confidence_score":confidence,"valid_patch_ratio":ratio,
        "homography":m,"chart_polygon":polygons[0].map(point),"patches":patches,
        "warnings":warnings,"detection_mode":mode}),
    )
}

fn regular_quad(p: [Point; 4], m: [f64; 9], w: f32, h: f32) -> bool {
    for (i, [u, v]) in square(0., 0., w, h).into_iter().enumerate() {
        let [x, y] = p[i];
        let [a, b] = p[(i + 1) % 4];
        let [c, d] = p[(i + 2) % 4];
        if (a - x) * (d - y) <= (b - y) * (c - x) {
            return false;
        }
        for (row, k) in [(0, u), (3, v)] {
            let error = m[row] * x as f64 + m[row + 1] * y as f64 + m[row + 2]
                - m[6] * (k * x) as f64
                - m[7] * (k * y) as f64
                - k as f64;
            if !error.is_finite() || error.abs() > 1e-10 {
                return false;
            }
        }
    }
    true
}

pub(super) fn manual(
    image: &Path,
    corners: [Point; 4],
    chart: &str,
    project: Option<Projection>,
    orient: Option<Orientation>,
) -> Outcome<Value> {
    geometry(&raster(image)?, corners, chart, project, orient)
}

/// Diagnostic grid for full-frame charts. This is not automatic detection.
pub fn full_frame_grid(image: &Raster, it8: bool) -> Result<Value, String> {
    let corners = square(0., 0., image.width as f32, image.height as f32);
    geometry(
        image,
        corners,
        if it8 { "it8" } else { "colorchecker24" },
        None,
        None,
    )
    .map_err(|_| "El encuadre no admite la proyección manual nativa".to_owned())
}

pub(super) fn automatic(
    image: &Raster,
    chart: &str,
    project: Projection,
    vision: Vision,
) -> Outcome<Value> {
    let (w, h) = if chart == "it8" {
        (1200., 1000.)
    } else {
        (600., 400.)
    };
    let mut warnings = Vec::new();
    match (vision.detect)(image, chart).ok_or(Unsupported)? {
        Found::Grid {
            matrix,
            score,
            count,
        } => {
            let ratio = count as f64 / 24.;
            if ratio < 0.9 {
                warnings.push(format!(
                    "deteccion automatica por patron de parches parcial: {count}/24 parches"
                ));
            }
            complete(
                image,
                chart,
                Some(vision.grid),
                Some(vision.orient),
                matrix,
                None,
                score,
                ratio,
                "automatic",
                warnings,
            )
        }
        Found::Quad { points, score } => {
            let q = order(points);
            complete(
                image,
                chart,
                Some(project),
                Some(vision.orient),
                homography(q, w, h)?,
                Some(q),
                score,
                1.,
                "automatic",
                warnings,
            )
        }
        Found::Fallback => {
            let (x, y) = (image.width as f64, image.height as f64);
            let q = square(
                (0.05 * x) as f32,
                (0.05 * y) as f32,
                (0.95 * x) as f32,
                (0.95 * y) as f32,
            );
            warnings.push("no se detecto contorno de carta; usando bbox de fallback".into());
            complete(
                image,
                chart,
                Some(project),
                Some(vision.orient),
                homography(q, w, h)?,
                Some(q),
                0.05,
                0.,
                "fallback",
                warnings,
            )
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn diagonal_and_degenerate_homographies() {
        let corners = order([[23., 15.], [0., 0.], [0., 15.], [23., 0.]]);
        assert_eq!(corners, square(0., 0., 23., 15.));
        let h = homography(corners, 600., 400.).unwrap();
        assert_eq!(h, [600. / 23., 0., 0., 0., 400. / 15., 0., 0., 0., 1.]);
        assert!(matches!(
            homography([[0., 0.]; 4], 600., 400.),
            Err(Unsupported)
        ));
    }
}
