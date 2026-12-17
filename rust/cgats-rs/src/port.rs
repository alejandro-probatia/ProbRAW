//! CTI3 serialization from probraw.profile.builder._write_ti3.
#![forbid(unsafe_code)]

use serde_json::Value as V;

const UNSUPPORTED: &str = "Unsupported CGATS input";
const HEADER: &str = "KEYWORD \"DEVICE_CLASS\"
DEVICE_CLASS \"INPUT\"
KEYWORD \"COLOR_REP\"
COLOR_REP \"XYZ_RGB\"
NUMBER_OF_FIELDS 7
BEGIN_DATA_FORMAT
SAMPLE_ID XYZ_X XYZ_Y XYZ_Z RGB_R RGB_G RGB_B
END_DATA_FORMAT";

fn ascii(s: &str) -> String {
    s.replace('\\', "/")
        .replace('"', "'")
        .chars()
        .filter(char::is_ascii)
        .collect()
}

pub fn cgats_text(text: String) -> Result<String, String> {
    Ok(ascii(&text))
}

fn triplet(v: &V) -> Result<[f64; 3], String> {
    let [a, b, c] = v.as_array().ok_or(UNSUPPORTED)?.as_slice() else {
        return Err(UNSUPPORTED.into());
    };
    // PyO3 marks signed zero to distinguish it from integer zero.
    let number = |n: &V| match n {
        n if n["$num"] == "-0" => Ok(-0.0),
        _ => n.as_f64().ok_or(UNSUPPORTED),
    };
    Ok([number(a)?, number(b)?, number(c)?])
}

/// The caller supplies the UTC instant and D50 transform. Each referenced
/// patch is converted once and the original measurement order is retained.
pub fn render(
    samples: &V,
    created: &str,
    mut lab_to_xyz: impl FnMut(f64, f64, f64) -> Result<Vec<f64>, String>,
) -> Result<String, String> {
    let mut rows = Vec::new();
    for p in samples["samples"].as_array().ok_or(UNSUPPORTED)? {
        if p["reference_lab"].is_null() {
            continue;
        }
        let id = p["patch_id"]
            .as_str()
            .filter(|s| s.is_ascii())
            .ok_or(UNSUPPORTED)?;
        let [l, a, b] = triplet(&p["reference_lab"])?;
        let [r, g, blue] = triplet(&p["measured_rgb"])?.map(|v| v * 100.0);
        let xyz: [f64; 3] = lab_to_xyz(l, a, b)?.try_into().map_err(|_| UNSUPPORTED)?;
        let [x, y, z] = xyz.map(|v| v * 100.0);
        if ![x, y, z, r, g, blue].into_iter().all(f64::is_finite) {
            return Err(UNSUPPORTED.into());
        }
        rows.push(format!("{id} {x:.6} {y:.6} {z:.6} {r:.6} {g:.6} {blue:.6}"));
    }
    if rows.is_empty() {
        return Err(
            "RuntimeError: No hay parches con reference_lab para construir/validar perfil".into(),
        );
    }
    let name = samples["chart_name"].as_str().ok_or(UNSUPPORTED)?;
    let version = samples["chart_version"].as_str().ok_or(UNSUPPORTED)?;
    let descriptor = ascii(&format!("ProbRAW {name} {version} samples"));
    let mut lines = vec![
        "CTI3".to_owned(),
        format!("DESCRIPTOR \"{descriptor}\""),
        "ORIGINATOR \"ProbRAW\"".into(),
        format!("CREATED \"{created}\""),
    ];
    for (key, v) in [
        ("CHART_NAME", &samples["chart_name"]),
        ("CHART_VERSION", &samples["chart_version"]),
        ("ILLUMINANT", &samples["illuminant"]),
        ("SAMPLING_STRATEGY", &samples["strategy"]),
    ] {
        if v.is_null() || v == "" {
            continue;
        }
        let text = ascii(v.as_str().ok_or(UNSUPPORTED)?);
        lines.push(format!("KEYWORD \"{key}\""));
        lines.push(format!("{key} \"{text}\""));
    }
    lines.push(HEADER.into());
    lines.push(format!("NUMBER_OF_SETS {}\nBEGIN_DATA", rows.len()));
    lines.extend(rows);
    lines.push("END_DATA\n".into());
    let file = lines.join("\n");
    Ok(if cfg!(windows) {
        file.replace('\n', "\r\n")
    } else {
        file
    })
}

/// UTC clock shared between export-cgats and the comparison bridge.
pub fn utc_stamp(micros: i64) -> Result<String, String> {
    use chrono::{DateTime, SecondsFormat};
    let t =
        DateTime::from_timestamp_micros(micros).ok_or("OverflowError: date value out of range")?;
    let precision = if t.timestamp_subsec_micros() == 0 {
        SecondsFormat::Secs
    } else {
        SecondsFormat::Micros
    };
    Ok(t.to_rfc3339_opts(precision, false))
}

/// Serialized SampleSet and an independent UTC clock. The Rust conversion
/// receives the original Lab coordinates, exactly as in the application.
pub fn cgats_bytes(mut samples: serde_json::Value, created_us: i64) -> Result<String, String> {
    if samples.get("samples").is_none() {
        let msg = match samples {
            V::Null => "TypeError: 'NoneType' object is not subscriptable",
            V::Bool(_) => "TypeError: 'bool' object is not subscriptable",
            V::Number(n) if n.is_f64() => "TypeError: 'float' object is not subscriptable",
            V::Number(_) => "TypeError: 'int' object is not subscriptable",
            V::Array(_) => "TypeError: list indices must be integers or slices, not str",
            V::String(_) => "TypeError: string indices must be integers, not 'str'",
            V::Object(_) => "KeyError: 'samples'",
        };
        return Err(msg.into());
    }
    for k in ["chart_name", "chart_version", "illuminant"] {
        if samples.get(k).is_none() {
            return Err(format!("KeyError: '{k}'"));
        }
    }
    if samples.get("strategy").is_none() {
        // Default supplied by sampleset_from_json in probraw/chart/sampling.py.
        samples["strategy"] = V::from("trimmed_mean");
    }
    render(&samples, &utc_stamp(created_us)?, d50_rs::lab_to_xyz_d50)
}
