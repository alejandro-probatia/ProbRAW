//! Information shown in the two result tables and below the plots.
use super::{Value, json};
pub fn tables(report: &Value) -> Value {
    let s = &report["summary"];
    let mut metrics = Vec::<(&str, String)>::new();
    let mm = |x: Option<f64>| {
        x.zip(s["pixel_pitch_um"].as_f64()).map_or_else(
            || "sin pitch".to_owned(),
            |(f, p)| format!("{:.2} lp/mm", f * 1000. / p),
        )
    };
    for (name, k) in [
        ("MTF50", "mtf50"),
        ("MTF50P", "mtf50p"),
        ("MTF30", "mtf30"),
        ("MTF10", "mtf10"),
    ] {
        let x = s[k].as_f64();
        let cpp = x.map_or_else(|| "no cruza".to_owned(), |v| format!("{v:.6} c/p"));
        metrics.push((name, format!("{cpp} | {}", mm(x))));
    }
    metrics.push(("Nyquist", format!("0.500000 c/p | {}", mm(Some(0.5)))));
    let val = |k: &str| s[k].as_f64().unwrap_or_default();
    metrics.push(("Acutancia", format!("{:.6}", val("acutance"))));
    let ca = &s["chromatic_aberration"];
    for (name, key, signed) in [
        ("CA area", "area_pixels", false),
        ("CA cruce max", "crossing_pixels", false),
        ("CA R-G", "red_green_shift_pixels", true),
        ("CA B-G", "blue_green_shift_pixels", true),
        ("CA R-B", "red_blue_shift_pixels", true),
        ("Borde 10-90 RGB", "edge_width_10_90_pixels", false),
    ] {
        metrics.push((
            name,
            ca[key].as_f64().map_or_else(
                || "sin dato".into(),
                |x| {
                    if signed {
                        format!("{x:+.4} px")
                    } else {
                        format!("{x:.4} px")
                    }
                },
            ),
        ));
    }
    metrics.push((
        "Ángulo de borde",
        format!("{:.3}°", val("edge_angle_degrees")),
    ));
    metrics.push(("Contraste de borde", format!("{:.6}", val("edge_contrast"))));
    let (over, under) = (val("overshoot"), val("undershoot"));
    metrics.push((
        "Sobreimpulso / subimpulso",
        format!("{:.3}% / {:.3}%", over * 100., under * 100.),
    ));
    let post = &s["post_nyquist"];
    let p = |k: &str| post[k].as_f64().unwrap_or_default();
    if p("samples") > 0. {
        metrics.push((
            "Post-Nyquist rango",
            format!(
                "{:.6} - {:.6} c/p ({} muestras)",
                p("min_frequency"),
                p("max_frequency"),
                post["samples"]
            ),
        ));
        metrics.push((
            "Post-Nyquist pico",
            format!(
                "{:.6} @ {:.6} c/p | {}",
                p("peak_modulation"),
                p("peak_frequency"),
                mm(post["peak_frequency"].as_f64())
            ),
        ));
        for (name, k) in [
            ("Post-Nyquist media", "mean_modulation"),
            ("Post-Nyquist RMS", "rms_modulation"),
            ("Energía post/Nyquist", "energy_ratio"),
        ] {
            metrics.push((name, format!("{:.6}", p(k))));
        }
    } else {
        metrics.push(("Post-Nyquist", "sin muestras extendidas".into()))
    }
    let roi = |v: &Value| format!("x={}, y={}, w={}, h={} px", v[0], v[1], v[2], v[3]);
    let dims = |v: &Value| format!("{} x {} px", v[0], v[1]);
    let shape = &s["roi_shape"];
    let n = shape[0]
        .as_u64()
        .unwrap_or_default()
        .saturating_mul(shape[1].as_u64().unwrap_or_default());
    let pitch = s["pixel_pitch_um"].as_f64();
    let range = |key: &str| {
        let a = &s[key];
        match (a[0].as_f64(), a[1].as_f64()) {
            (Some(x), Some(y)) => format!("{x:.6} - {y:.6} c/p"),
            _ => "sin datos".to_owned(),
        }
    };
    let warnings = s["warnings"]
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(Value::as_str)
        .collect::<Vec<_>>();
    let mut context=vec![
        ("Fuente",s["source"].as_str().unwrap_or_default().to_owned()),
        ("Imagen análisis",dims(&s["image_dimensions_px"])),
        ("Imagen visor",dims(&s["display_dimensions_px"])),
        ("ROI",roi(&s["roi"])),
        ("ROI muestras",format!("{} x {} px ({n})",shape[1],shape[0])),
        ("Pitch píxel",pitch.map_or_else(||"sin dato".into(),|x|format!("{x:.6} µm ({})",s["pixel_pitch_source"].as_str().unwrap_or("manual")))),
        ("Muestras ESF",s["esf_samples"].to_string()),("Muestras LSF",s["lsf_samples"].to_string()),
        ("Muestras MTF",s["mtf_samples"].to_string()),("Muestras MTF extendida",s["mtf_extended_samples"].to_string()),
        ("Muestras CA lateral",ca["samples"].to_string()),
        ("Rango frecuencia MTF",range("frequency_range_cycles_per_pixel")),
        ("Rango frecuencia extendida",range("extended_frequency_range_cycles_per_pixel")),
        ("Nota post-Nyquist","diagnóstico exploratorio; no interpretar como resolución real por encima del límite de muestreo".into()),
        ("Advertencias",if warnings.is_empty(){"ninguna".into()}else{warnings.join(" | ")})];
    if s["display_roi"].is_array() && s["display_roi"] != s["roi"] {
        context.insert(4, ("ROI visor", roi(&s["display_roi"])))
    }
    let halo = over.max(under);
    let mut hint = if halo > 0.10 {
        "Sugerencia: reduce acutancia o radio; hay halo/sobreimpulso."
    } else if s["mtf50"].as_f64().is_some_and(|x| x < 0.15) && halo < 0.04 {
        "Sugerencia: puedes probar más acutancia con radio bajo."
    } else {
        "Sugerencia: ajuste equilibrado para esta ROI."
    }
    .to_owned();
    if pitch.is_some() {
        hint.push_str(" lp/mm válido solo si la ROI está a escala 1:1.")
    }
    for v in warnings {
        hint.push(' ');
        hint.push_str(v)
    }
    json!({"metrics":metrics,"context":context,"hint":hint})
}
