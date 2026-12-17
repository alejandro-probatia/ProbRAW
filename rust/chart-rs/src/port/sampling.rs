//! src/probraw/chart/sampling.py. A rectangular OpenCV fill includes both endpoints.
use super::*;
use serde_json::json;
use std::collections::HashMap;

fn read(path: &Path) -> Outcome<Value> {
    let contents = fs::read_to_string(path).map_err(|err| file_error(path, err))?;
    serde_json::from_str(&contents).map_err(|_| Unsupported)
}

fn numbers(v: &Value) -> Outcome<Vec<f64>> {
    v.as_array()
        .ok_or(Unsupported)?
        .iter()
        .map(|x| x.as_f64().ok_or(Unsupported))
        .collect()
}

fn points(v: &Value) -> Outcome<Vec<[f32; 2]>> {
    v.as_array()
        .ok_or(Unsupported)?
        .iter()
        .map(|p| {
            if p.as_object().ok_or(Unsupported)?.len() != 2 {
                return Err(Unsupported);
            }
            let pt = [
                p["x"].as_f64().ok_or(Unsupported)? as f32,
                p["y"].as_f64().ok_or(Unsupported)? as f32,
            ];
            if pt.iter().any(|x| x.abs() > 1e8) {
                return Err(Unsupported);
            }
            Ok(pt)
        })
        .collect()
}

fn strip(s: &str) -> &str {
    s.trim_matches(|c: char| c.is_whitespace() || ('\u{001c}'..='\u{001f}').contains(&c))
}

pub(super) fn catalogue(payload: &Value) -> Outcome<HashMap<&str, &Value>> {
    let mut issues = Vec::new();
    let name = payload
        .get("chart_name")
        .map_or(Some("unknown"), Value::as_str)
        .ok_or(Unsupported)?;
    let version = payload
        .get("chart_version")
        .map_or(Some("unknown"), Value::as_str)
        .ok_or(Unsupported)?;
    if name == "unknown" {
        issues.push("chart_name ausente".to_owned())
    }
    if version == "unknown" {
        issues.push("chart_version ausente".to_owned())
    }
    let light = payload
        .get("illuminant")
        .map_or(Some("unknown"), Value::as_str)
        .ok_or(Unsupported)?;
    if !strip(light).eq_ignore_ascii_case("D50") {
        issues.push(format!(
            "illuminant debe ser D50 para el pipeline ICC actual: {}",
            quoted(light)
        ));
    }
    if let Some(observer) = payload.get("observer") {
        let s = observer.as_str().ok_or(Unsupported)?;
        if !matches!(
            strip(s).to_lowercase().replace(' ', "").as_str(),
            "2" | "2degrees" | "2degree" | "2deg" | "2°"
        ) {
            issues.push(format!(
                "observer debe ser 2 grados para el pipeline actual: {}",
                quoted(s)
            ));
        }
    }
    if !["reference_source", "source"]
        .into_iter()
        .any(|k| payload[k].as_str().is_some_and(|s| !s.is_empty()))
    {
        if ["reference_source", "source"]
            .into_iter()
            .any(|k| !payload[k].is_null() && !payload[k].is_string())
        {
            return Err(Unsupported);
        }
        issues.push("reference_source/source ausente".to_owned());
    }
    let patches = payload["patches"].as_array().ok_or(Unsupported)?;
    let mut map = HashMap::new();
    let mut duplicate = false;
    let mut missing = false;
    let mut ordered = Vec::new();
    for patch in patches {
        if !patch.is_object() {
            return Err(Unsupported);
        }
        if let Some(id) = patch.get("patch_id") {
            let id = id.as_str().ok_or(Unsupported)?;
            if map.insert(id, patch).is_some() {
                duplicate = true
            } else {
                ordered.push(id)
            }
        } else {
            missing = true
        }
    }
    if duplicate {
        issues.push("patch_id duplicado".to_owned())
    }
    if missing {
        issues.push("todos los parches deben incluir patch_id".to_owned())
    }
    if name.to_lowercase().contains("colorchecker") && patches.len() != 24 {
        issues.push(format!(
            "ColorChecker requiere 24 parches de referencia, encontrados {}",
            patches.len()
        ))
    }
    for id in ordered {
        let lab = &map[id]["reference_lab"];
        if lab.is_null() {
            issues.push(format!("{id}: reference_lab ausente"));
        } else if lab.as_array().is_none_or(|v| v.len() != 3) {
            issues.push(format!("{id}: reference_lab debe tener 3 valores"));
        } else {
            let Ok(vals) = numbers(lab) else {
                issues.push(format!("{id}: reference_lab contiene valores no numericos"));
                continue;
            };
            if !(0.0..=100.0).contains(&vals[0]) {
                issues.push(format!("{id}: L* fuera de rango 0..100"))
            }
            if vals[1..].iter().any(|v| v.abs() > 160.) {
                issues.push(format!("{id}: a*/b* fuera de rango esperado"))
            }
        }
    }
    if issues.is_empty() {
        Ok(map)
    } else {
        Err(Error(format!(
            "Referencia de carta invalida: {}",
            issues.join("; ")
        )))
    }
}

// For a convex quadrilateral, fillPoly with LINE_8 fills the span between
// the outermost outline pixels in each row. Walk every edge left to right
// to reproduce the tie breaker when the ideal line bisects two pixels.
fn convex_spans(p: &[[i32; 2]], top: i32, bottom: i32) -> Outcome<Vec<(i32, i32)>> {
    let mut sign = 0;
    let mut spans = vec![(i32::MAX, i32::MIN); (bottom - top + 1) as usize];
    for i in 0..4 {
        let [mut x, mut y] = p[i];
        let [mut u, mut v] = p[(i + 1) % 4];
        let [s, t] = p[(i + 2) % 4];
        let cross = i64::from(u - x) * i64::from(t - v) - i64::from(v - y) * i64::from(s - u);
        if cross == 0 || (i > 0 && sign != cross.signum()) {
            return Err(Unsupported);
        }
        sign = cross.signum();
        if x > u {
            std::mem::swap(&mut x, &mut u);
            std::mem::swap(&mut y, &mut v);
        }
        let dx = u - x;
        let sy = (v - y).signum();
        let dy = (v - y).abs();
        let major = dx.max(dy);
        let minor = dx.min(dy);
        let mut error = major - 2 * minor;
        for _ in 0..=major {
            let (left, right) = &mut spans[(y - top) as usize];
            *left = (*left).min(x);
            *right = (*right).max(x);
            if dx >= dy || error < 0 {
                x += 1
            }
            if dx < dy || error < 0 {
                y += sy
            }
            if error < 0 {
                error += 2 * major
            }
            error -= 2 * minor;
        }
    }
    Ok(spans)
}

fn pixels(image: &Raster, poly: &[[f32; 2]]) -> Outcome<Vec<[f32; 3]>> {
    let mut p = poly
        .iter()
        .map(|p| p.map(|x| x.round_ties_even() as i32))
        .collect::<Vec<_>>();
    if p.len() != 4 {
        return Err(Unsupported);
    }
    let min = |i: usize| p.iter().map(|q| q[i]).min().unwrap_or(0);
    let max = |i: usize| p.iter().map(|q| q[i]).max().unwrap_or(0);
    let (x, y, r, b) = (min(0), min(1), max(0), max(1));
    let spans = if (0..4).any(|i| p[i][0] != p[(i + 1) % 4][0] && p[i][1] != p[(i + 1) % 4][1]) {
        // The clipped line endpoints and rounding of very long 16.16 edges
        // need the general rasterizer. Defer those uncommon inputs.
        if x < 0 || y < 0 || r >= image.width as i32 || b >= image.height as i32 || b - y > 32767 {
            return Err(Unsupported);
        }
        Some(convex_spans(&p, y, b)?)
    } else {
        p.sort_unstable();
        if p != [[x, y], [x, b], [r, y], [r, b]] {
            return Err(Unsupported);
        }
        None
    };
    let mut out = vec![];
    let width = image.width as i32;
    let x = x.max(0);
    let end = (r + 1).min(width);
    if x < end {
        for row in y.max(0)..(b + 1).min(image.height as i32) {
            let (x, end) = match &spans {
                Some(rows) => {
                    let (left, right) = rows[(row - y) as usize];
                    (left, right + 1)
                }
                None => (x, end),
            };
            let start = row as usize * width as usize;
            let row = &image.rgb[(start + x as usize) * 3..(start + end as usize) * 3];
            out.extend(row.chunks_exact(3).map(|p| [p[0], p[1], p[2]]));
        }
    }
    Ok(out)
}

// Equivalent to the Python strategy label's .6g for the clipped range 0..0.49.
fn trim_label(trim: f64) -> Outcome<String> {
    if trim == 0. {
        return Ok(trim.to_string());
    }
    let s = format!("{trim:.5e}");
    let (m, e) = s.split_once('e').ok_or(Unsupported)?;
    let exponent = e.parse::<i32>().map_err(|_| Unsupported)?;
    if exponent < -4 {
        Ok(format!(
            "{}e{exponent:+03}",
            m.trim_end_matches('0').trim_end_matches('.')
        ))
    } else {
        Ok(format!("{:.*}", (5 - exponent) as usize, trim)
            .trim_end_matches('0')
            .to_owned())
    }
}

// File lookup takes priority even when a user catalogue has a bundled name.
pub(super) fn reference_payload(reference: &Path) -> Outcome<Value> {
    let mut payload: Value = if !reference
        .try_exists()
        .map_err(|e| file_error(reference, e))?
        && matches!(
            reference.file_name().and_then(|s| s.to_str()),
            Some("colorchecker24_colorchecker2005_d50.json" | "colorchecker2005_d50.json")
        ) {
        serde_json::from_str(include_str!(
            "../../../../src/probraw/resources/references/colorchecker24_colorchecker2005_d50.json"
        ))
        .map_err(|_| Unsupported)?
    } else {
        qa_rs::port::read_json(reference).map_err(|s| {
            let detail = serde_json::from_str::<Value>(&s).unwrap_or_default();
            Error(
                detail["$error"]["message"]
                    .as_str()
                    .or_else(|| s.strip_prefix("json.decoder.JSONDecodeError: "))
                    .map(str::to_owned)
                    .unwrap_or_else(|| {
                        format!("Referencia de carta no válida: {}", reference.display())
                    }),
            )
        })?
    };
    if let Some(obj) = payload.as_object_mut() {
        if let Some(v) = obj.get_mut("observer").filter(|v| v.is_number()) {
            *v = Value::String(v.to_string());
        }
        if let Some(patches) = obj
            .entry("patches")
            .or_insert_with(|| json!([]))
            .as_array_mut()
        {
            for patch in patches {
                for key in ["reference_lab", "reference_rgb"] {
                    if let Some(values) = patch.get_mut(key).and_then(Value::as_array_mut) {
                        for channel in values {
                            if let Some(value) = channel
                                .as_str()
                                .and_then(|s| s.trim().parse::<f64>().ok())
                                .filter(|v| v.is_finite())
                            {
                                *channel = json!(value);
                            }
                        }
                    }
                }
            }
        }
    }
    catalogue(&payload)?;
    Ok(payload)
}

pub(super) fn sample(
    image: &Path,
    det: &Path,
    reference: &Path,
    recipe: Option<&Path>,
) -> Outcome<Value> {
    let d = read(det)?;
    validate_detection(&d)?;
    let payload = reference_payload(reference)?;
    let recipe = match recipe {
        None => recipe_rs::port::native::defaults(),
        Some(path) => recipe_rs::port::native::load_recipe(path).map_err(|_| Unsupported)?,
    };
    measure(&raster(image)?, &d, &payload, &recipe)
}

fn validate_detection(d: &Value) -> Outcome<()> {
    points(&d["chart_polygon"])?;
    numbers(&d["homography"])?;
    d["chart_type"].as_str().ok_or(Unsupported)?;
    d["confidence_score"].as_f64().ok_or(Unsupported)?;
    d["valid_patch_ratio"].as_f64().ok_or(Unsupported)?;
    if d.get("warnings").is_some_and(|v| !v.is_array()) {
        return Err(Unsupported);
    }
    Ok(())
}
pub(super) fn measure(
    image: &Raster,
    d: &Value,
    payload: &Value,
    recipe: &Value,
) -> Outcome<Value> {
    let map = catalogue(payload)?;
    let mut patches = Vec::new();
    for p in d["patches"].as_array().ok_or(Unsupported)? {
        points(&p["polygon"])?;
        patches.push((
            p["patch_id"].as_str().ok_or(Unsupported)?,
            points(&p["sample_region"])?,
        ));
    }
    let mode = recipe["sampling_strategy"].as_str().ok_or(Unsupported)?;
    if !matches!(mode, "median" | "trimmed_mean") {
        return Err(Unsupported);
    }
    let trim = recipe["sampling_trim_percent"]
        .as_f64()
        .ok_or(Unsupported)?
        .clamp(0., 0.49);
    let reject = recipe["sampling_reject_saturated"]
        .as_bool()
        .ok_or(Unsupported)?;
    let params = json!({"strategy":mode,"trim_percent":trim,"reject_saturated":reject});
    let strategy = if mode == "median" {
        format!("median(reject_saturated={reject})")
    } else {
        format!(
            "{mode}(trim_percent={},reject_saturated={reject})",
            trim_label(trim)?
        )
    };
    let mut missing = vec![];
    let mut samples = vec![];
    for (id, poly) in patches {
        let Some(r) = map.get(id) else {
            missing.push(id);
            continue;
        };
        let region = pixels(image, &poly)?;
        let center: [f64; 2] = std::array::from_fn(|i| {
            (poly.iter().map(|p| p[i]).sum::<f32>() / poly.len() as f32) as f64
        });
        let rgb = chart_pixels::port::sample(&region, mode == "median", trim, reject)
            .map_err(|_| Unsupported)?;
        let reference_rgb = if r["reference_rgb"].is_null() {
            None
        } else {
            Some(numbers(&r["reference_rgb"])?)
        };
        samples.push(
            json!({"patch_id":id,"measured_rgb":&rgb[..3],"reference_rgb":reference_rgb,
            "reference_lab":numbers(&r["reference_lab"])?,"excluded_pixel_ratio":rgb[3],
            "saturated_pixel_ratio":rgb[4],"sample_center":center,"sampling_parameters":params}),
        );
    }
    if samples.is_empty() {
        return Err(Error("no se pudo muestrear ningun parche".into()));
    }
    Ok(
        json!({"chart_name":payload["chart_name"],"chart_version":payload["chart_version"],
        "illuminant":payload["illuminant"],"strategy":strategy,"samples":samples,
        "missing_reference_patches":missing}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn mask_includes_endpoints_and_clips_rectangles() {
        let raster = Raster {
            width: 5,
            height: 5,
            rgb: (0..75).map(|v| v as f32).collect(),
            icc: None,
            software: None,
        };
        let rect = [[-1., 0.5], [2.5, 0.5], [2.5, 1.5], [-1., 1.5]];
        let region = pixels(&raster, &rect).unwrap();
        assert_eq!(region.len(), 9);
        assert_eq!(region[8], [36., 37., 38.]);
        let empty = [[6., 0.], [8., 0.], [8., 1.], [6., 1.]];
        assert!(pixels(&raster, &empty).unwrap().is_empty());
        let diamond = [[2., 0.], [4., 2.], [2., 4.], [0., 2.]];
        assert_eq!(pixels(&raster, &diamond).unwrap().len(), 13);
        assert!(pixels(&raster, &[diamond[0], diamond[2], diamond[3], diamond[1]]).is_err());
    }

    #[test]
    fn six_significant_digits() {
        assert_eq!(trim_label(-0.).unwrap(), "-0");
        assert_eq!(trim_label(1.2345678e-6).unwrap(), "1.23457e-06");
        assert_eq!(trim_label(0.0001).unwrap(), "0.0001");
        assert_eq!(trim_label(0.4987656).unwrap(), "0.498766");
    }
}
