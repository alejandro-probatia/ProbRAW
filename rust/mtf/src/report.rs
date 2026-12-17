//! Ordered Python-compatible summary and six curve series, shared by storage,
//! clipboard and CSV. The timestamp comes from the caller at serialization.
use super::{Result, Value, json};

#[derive(Clone, Copy)]
pub struct Context<'a> {
    pub path: &'a std::path::Path,
    pub size: [u32; 2],
    pub display_size: [u32; 2],
    pub display_roi: Option<[u32; 4]>,
    pub pitch: f64,
    pub pitch_source: Option<&'a str>,
    pub measured_at: &'a str,
}

pub fn payload(data: &Value, context: Context<'_>) -> Result<Value> {
    let m = &data["metrics"];
    let roi = &data["roi"];
    if !m.is_object()
        || roi
            .as_array()
            .is_none_or(|a| a.len() != 4 || a.iter().any(|e| e.as_u64().is_none()))
    {
        return Err("No hay medición MTF para guardar".into());
    }
    let arr = |key: &str| {
        data[key]
            .as_array()
            .ok_or_else(|| format!("Curva {key} incompleta"))
    };
    let pitch = (context.pitch > 0. && context.pitch.is_finite()).then_some(context.pitch);
    let mm = |x: &Value| x.as_f64().zip(pitch).map(|(x, p)| x * 1000. / p);
    let d = arr("distance")?;
    let freq = arr("frequency")?;
    let full = arr("frequency_extended")?;
    let ext = full.partition_point(|x| x.as_f64().is_some_and(|x| x <= 1.));
    let ca = arr("difference")?;
    if d.is_empty() || freq.is_empty() || (!ca.is_empty() && ca.len() != d.len()) {
        return Err("Medición MTF incompleta".into());
    }
    let mut summary = json!({
        "roi":roi,"roi_shape":[roi[3],roi[2]],"edge_angle_degrees":m["angle"],"edge_contrast":m["contrast"],
        "overshoot":m["overshoot"],"undershoot":m["undershoot"],"mtf50":m["mtf50"],"mtf50p":m["mtf50p"],
        "mtf30":m["mtf30"],"mtf10":m["mtf10"],"acutance":m["acutance"],
        "frequency_range_cycles_per_pixel":[freq[0],freq.last()],
        "extended_frequency_range_cycles_per_pixel":[full.first(),full.get(..ext).and_then(|v|v.last())],
        "chromatic_aberration":{
            "area_pixels":m["ca_area"],"crossing_pixels":m["ca_crossing"],
            "red_green_shift_pixels":m["ca_red_green"],"blue_green_shift_pixels":m["ca_blue_green"],
            "red_blue_shift_pixels":m["ca_red_blue"],"edge_width_10_90_pixels":m["ca_edge_width"],"samples":ca.len()},
        "warnings":m["warnings"],"source":context.path.to_string_lossy(),"measured_at":context.measured_at,
        "image_dimensions_px":context.size,"display_dimensions_px":context.display_size,
        "display_roi":context.display_roi.map(|r|json!(r)).unwrap_or_else(||roi.clone()),
        "pixel_pitch_um":pitch,"pixel_pitch_source":context.pitch_source,
        "nyquist_cycles_per_pixel":0.5,"nyquist_lp_per_mm":mm(&json!(0.5))
    });
    for name in ["mtf50", "mtf50p", "mtf30", "mtf10"] {
        summary[format!("{name}_lp_per_mm")] = json!(mm(&m[name]));
    }
    summary["esf_samples"] = json!(d.len());
    summary["lsf_samples"] = json!(d.len());
    summary["mtf_samples"] = json!(freq.len());
    summary["mtf_extended_samples"] = json!(ext);
    summary["post_nyquist"] = m["post_nyquist"].clone();
    summary["analysis_source"] = json!("full_resolution_image_data");
    summary["scale_note"] = json!(
        "MTF is calculated from full-resolution image data; lp/mm depends on the pixel pitch value"
    );
    summary["post_nyquist_note"] = json!(
        "values above 0.5 cycles/pixel are exploratory diagnostics for aliasing, harmonics or processing artifacts; they are not physical resolution beyond sampling Nyquist"
    );
    let mut curves = json!({});
    for (name, ordinate) in [("esf", "signal"), ("lsf", "derivative")] {
        let y = arr(name)?;
        if y.len() != d.len() {
            return Err(format!("Curva {name} incompleta"));
        }
        curves[name] = Value::Array(
            d.iter()
                .zip(y)
                .map(|(x, v)| json!({"distance_px":x,(ordinate):v}))
                .collect(),
        );
    }
    for (name, x, take) in [("mtf", freq, freq.len()), ("mtf_extended", full, ext)] {
        let y = arr(name)?;
        if x.len() != y.len() {
            return Err(format!("Curva {name} incompleta"));
        }
        curves[name]=Value::Array(x.iter().zip(y).take(take).map(|(x,v)|{
            let mut item=json!({"frequency_cycles_per_pixel":x,"modulation":v,"frequency_lp_per_mm":mm(x)});
            if name=="mtf_extended"{item["post_nyquist"]=json!(x.as_f64().is_some_and(|x| x>0.5))}
            item
        }).collect());
    }
    let (r, g, b) = (arr("red")?, arr("green")?, arr("blue")?);
    if [r, g, b].iter().any(|v| v.len() != ca.len()) {
        return Err("Curva de aberración cromática incompleta".into());
    }
    curves["chromatic_aberration"] = Value::Array(
        ca.iter()
            .enumerate()
            .map(|(i, diff)| {
                json!({
        "distance_px":d[i],"red":r[i],"green":g[i],"blue":b[i],"difference":diff})
            })
            .collect(),
    );
    let strip = arr("pixels")?;
    if strip
        .iter()
        .any(|p| p.as_array().is_none_or(|p| p.len() != 4))
    {
        return Err("Tira de píxeles incompleta".into());
    }
    curves["chromatic_aberration_pixels"] = Value::Array(
        strip
            .iter()
            .map(|p| {
                json!({
        "distance_px":p[0],"red":p[1],"green":p[2],"blue":p[3]})
            })
            .collect(),
    );
    Ok(json!({"summary":summary,"curves":curves}))
}
