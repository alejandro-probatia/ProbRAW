//! Recover full-resolution measurements without reprocessing or overwriting
//! the persisted document. Missing optional curves stay empty.
use super::{Value, json, post_nyquist};

pub fn restore(payload: &Value, size: [u32; 2]) -> Option<Value> {
    let s = &payload["summary"];
    let roi: [u32; 4] = serde_json::from_value(s["roi"].clone()).ok()?;
    if roi[2] == 0 || roi[3] == 0 {
        return None;
    }
    let analysis: [u32; 2] =
        serde_json::from_value(s["image_dimensions_px"].clone()).unwrap_or(size);
    if analysis.contains(&0)
        || size.contains(&0)
        || roi[0].checked_add(roi[2])? > analysis[0]
        || roi[1].checked_add(roi[3])? > analysis[1]
    {
        return None;
    }
    let display = if s["display_dimensions_px"] == json!(size) {
        serde_json::from_value::<[u32; 4]>(s["display_roi"].clone()).ok()
    } else {
        None
    };
    let display = display.unwrap_or_else(|| {
        std::array::from_fn(|i| {
            let k = i % 2;
            let scale = f64::from(size[k]) / f64::from(analysis[k]);
            ((f64::from(roi[i]) * scale).round_ties_even() as u32).max(u32::from(i > 1))
        })
    });
    if display[2] == 0
        || display[3] == 0
        || display[0].checked_add(display[2])? > size[0]
        || display[1].checked_add(display[3])? > size[1]
    {
        return None;
    }
    let curves = &payload["curves"];
    let column = |key: &str, item: &str| {
        curves[key]
            .as_array()
            .into_iter()
            .flatten()
            .map(|p| p[item].as_f64())
            .collect::<Option<Vec<f64>>>()
    };
    let d = column("esf", "distance_px")?;
    let freq = column("mtf", "frequency_cycles_per_pixel")?;
    let extended = column("mtf_extended", "frequency_cycles_per_pixel")?;
    let mtf = column("mtf_extended", "modulation")?;
    if d.is_empty()
        || d != column("lsf", "distance_px")?
        || freq.is_empty()
        || extended.windows(2).any(|p| p[1] <= p[0])
    {
        return None;
    }
    let ca = "chromatic_aberration";
    let diff = column(ca, "difference")?;
    if !diff.is_empty() && column(ca, "distance_px")? != d {
        return None;
    }
    let rgb = &s[ca];
    let pixels = curves["chromatic_aberration_pixels"]
        .as_array()
        .into_iter()
        .flatten()
        .map(|p| {
            Some([
                p["distance_px"].as_f64()?,
                p["red"].as_f64()?,
                p["green"].as_f64()?,
                p["blue"].as_f64()?,
            ])
        })
        .collect::<Option<Vec<_>>>()?;
    let count = extended.partition_point(|f| *f <= 0.5);
    let post = post_nyquist(&extended, &mtf, count);
    let metrics = json!({"angle":s["edge_angle_degrees"],"contrast":s["edge_contrast"],
        "overshoot":s["overshoot"].as_f64().unwrap_or_default(),"undershoot":s["undershoot"].as_f64().unwrap_or_default(),
        "mtf50":s["mtf50"],"mtf50p":s["mtf50p"],"mtf30":s["mtf30"],"mtf10":s["mtf10"],"acutance":s["acutance"],
        "ca_area":rgb["area_pixels"],"ca_crossing":rgb["crossing_pixels"],"ca_red_green":rgb["red_green_shift_pixels"],
        "ca_blue_green":rgb["blue_green_shift_pixels"],"ca_red_blue":rgb["red_blue_shift_pixels"],"ca_edge_width":rgb["edge_width_10_90_pixels"],
        "post_nyquist":post,"warnings":s["warnings"].as_array().cloned().unwrap_or_default()});
    Some(
        json!({"metrics":metrics,"roi":roi,"display_roi":display,"analysis_size":analysis,
        "pitch":s["pixel_pitch_um"],"pitch_source":s["pixel_pitch_source"],
        "distance":d,"esf":column("esf","signal")?,"lsf":column("lsf","derivative")?,
        "frequency":freq,"mtf":column("mtf","modulation")?,"frequency_extended":extended,"mtf_extended":mtf,
        "red":column(ca,"red")?,"green":column(ca,"green")?,"blue":column(ca,"blue")?,
        "difference":diff,"pixels":pixels}),
    )
}
