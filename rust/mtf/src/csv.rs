//! CSV rows already end in CRLF. Writing bytes avoids Windows text-mode translation.
use json_rs::number as python_number;
use serde_json::{Value, json};

fn compact(v: &Value) -> String {
    match v {
        Value::Array(a) => format!("[{}]", a.iter().map(compact).collect::<Vec<_>>().join(", ")),
        Value::Object(o) => format!(
            "{{{}}}",
            o.iter()
                .map(|(k, v)| format!("{}: {}", json!(k), compact(v)))
                .collect::<Vec<_>>()
                .join(", ")
        ),
        Value::Number(n) => python_number(n),
        _ => v.to_string(),
    }
}
fn field(v: &Value) -> String {
    match v {
        Value::Null => String::new(),
        Value::Bool(b) => if *b { "True" } else { "False" }.into(),
        Value::String(s) => s.clone(),
        _ => compact(v),
    }
}
fn row(out: &mut String, values: [&str; 6]) {
    for (i, s) in values.iter().enumerate() {
        if i != 0 {
            out.push(',');
        }
        if s.contains([',', '"', '\r', '\n']) {
            out.push('"');
            out.push_str(&s.replace('"', "\"\""));
            out.push('"');
        } else {
            out.push_str(s);
        }
    }
    out.push_str("\r\n");
}

pub fn render(payload: &Value) -> String {
    let mut out = String::new();
    row(&mut out, ["section", "index", "x", "y", "key", "value"]);
    if let Some(summary) = payload["summary"].as_object() {
        for (k, v) in summary {
            row(&mut out, ["summary", "", "", "", k, &compact(v)]);
        }
    }
    for (key, x, y, extra) in [
        ("esf", "distance_px", "signal", ""),
        ("lsf", "distance_px", "derivative", ""),
        (
            "mtf",
            "frequency_cycles_per_pixel",
            "modulation",
            "frequency_lp_per_mm",
        ),
        (
            "mtf_extended",
            "frequency_cycles_per_pixel",
            "modulation",
            "post_nyquist",
        ),
        ("chromatic_aberration", "distance_px", "difference", "rgb"),
        ("chromatic_aberration_pixels", "distance_px", "", "rgb"),
    ] {
        let Some(points) = payload["curves"][key].as_array() else {
            continue;
        };
        for (i, p) in points.iter().enumerate() {
            let v = if extra == "rgb" {
                compact(&json!({"red":p["red"],"green":p["green"],"blue":p["blue"]}))
            } else {
                field(&p[extra])
            };
            row(
                &mut out,
                [key, &i.to_string(), &field(&p[x]), &field(&p[y]), extra, &v],
            );
        }
    }
    out
}

#[test]
fn python_csv_bytes() {
    let input = include_str!("../../plataformas/mtf.json");
    let csv = render(&serde_json::from_str(input).unwrap());
    let expected = include_str!("../../plataformas/mtf.expected.json");
    let text: String = serde_json::from_str(expected).unwrap();
    assert_eq!(csv, text);
    assert!(!csv.contains("\r\r\n"));
}
