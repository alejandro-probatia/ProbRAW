//! Read the public SampleSet format before starting an ICC tool or opening an output.
use core_rs::port::quoted;
use serde_json::Value as V;
use std::{collections::HashSet, path::Path};

const REQUIRED: [&str; 6] = [
    "patch_id",
    "measured_rgb",
    "reference_rgb",
    "reference_lab",
    "excluded_pixel_ratio",
    "saturated_pixel_ratio",
];

pub(crate) fn kind(value: &V) -> &'static str {
    match value {
        V::Null => "NoneType",
        V::Bool(_) => "bool",
        V::Array(_) => "list",
        V::Object(_) => "dict",
        V::String(_) => "str",
        V::Number(n) if n.is_f64() => "float",
        V::Number(_) => "int",
    }
}

fn schema(row: &V) -> Result<(), String> {
    let Some(fields) = row.as_object() else {
        return Err(format!(
            "probraw.core.models.PatchSample() argument after ** must be a mapping, not {}",
            kind(row)
        ));
    };
    for key in fields.keys() {
        if !REQUIRED.contains(&key.as_str())
            && !matches!(key.as_str(), "sample_center" | "sampling_parameters")
        {
            return Err(format!(
                "PatchSample.__init__() got an unexpected keyword argument {}",
                quoted(key)
            ));
        }
    }
    let missing: Vec<_> = REQUIRED
        .iter()
        .filter(|&&key| !fields.contains_key(key))
        .map(|key| quoted(key))
        .collect();
    let Some((last, rest)) = missing.split_last() else {
        return Ok(());
    };
    let names = match rest {
        [] => format!("argument: {last}"),
        [first] => format!("arguments: {first} and {last}"),
        _ => format!("arguments: {}, and {last}", rest.join(", ")),
    };
    Err(format!(
        "PatchSample.__init__() missing {} required positional {names}",
        missing.len()
    ))
}

fn finite(value: &mut V, field: &str, id: &str) -> Result<f64, String> {
    let n = match value {
        V::String(s) => s
            .trim()
            .parse::<f64>()
            .map_err(|_| format!("could not convert string to float: {}", quoted(s)))?,
        _ => value.as_f64().ok_or_else(|| {
            format!(
                "float() argument must be a string or a real number, not '{}'",
                kind(value)
            )
        })?,
    };
    if !n.is_finite() {
        return Err(format!(
            "Parche {}: {field} requiere valores finitos",
            quoted(id)
        ));
    }
    if value.is_string() {
        *value = V::from(n);
    }
    Ok(n)
}

pub(crate) fn id_text(id: &V) -> Result<String, String> {
    let s = match id {
        V::String(s) => s.clone(),
        V::Number(n) if !n.is_f64() => n.to_string(),
        _ => return Err("patch_id debe ser texto o un entero".into()),
    };
    if s.trim().is_empty() || s.chars().any(char::is_control) {
        return Err(format!(
            "patch_id vacío o con caracteres de control: {}",
            quoted(&s)
        ));
    }
    Ok(s)
}

// Quote just the CTI3 token. The original value and type are needed for JSON reports.
pub(crate) fn cgats_id(value: &V) -> Result<String, String> {
    let id = id_text(value)?;
    if !id.is_ascii() {
        return Err(format!("CGATS requiere un patch_id ASCII: {}", quoted(&id)));
    }
    if id.contains([' ', '#', '"']) {
        return Ok(format!("\"{}\"", id.replace('"', "\"\"")));
    }
    Ok(id)
}

pub(crate) fn for_cgats(mut data: V) -> Result<V, String> {
    for field in ["chart_name", "chart_version", "illuminant", "strategy"] {
        if data[field].is_number() {
            data[field] = V::String(data[field].to_string());
        }
        if let Some(text) = data[field].as_str()
            && text.chars().any(char::is_control)
        {
            return Err(format!("CGATS no admite caracteres de control en {field}"));
        }
    }
    for row in data["samples"]
        .as_array_mut()
        .ok_or("Falta la lista de muestras")?
    {
        if !row["reference_lab"].is_null() {
            row["patch_id"] = V::String(cgats_id(&row["patch_id"])?);
        }
    }
    Ok(data)
}

#[derive(PartialEq)]
pub(crate) enum Use {
    Calibration,
    Profile,
}

fn validate(mut data: V, purpose: Use) -> Result<V, String> {
    if !data.is_object() {
        return Err(match &data {
            V::Array(_) => "list indices must be integers or slices, not str".into(),
            V::String(_) => "string indices must be integers, not 'str'".into(),
            _ => format!("'{}' object is not subscriptable", kind(&data)),
        });
    }
    let samples = data.get("samples").ok_or("'samples'")?;
    let Some(rows) = samples.as_array() else {
        return Err(match samples {
            V::String(_) | V::Object(_) => {
                "probraw.core.models.PatchSample() argument after ** must be a mapping, not str"
                    .into()
            }
            _ => format!("'{}' object is not iterable", kind(samples)),
        });
    };
    // PatchSample construction precedes SampleSet construction in the reference.
    for row in rows {
        schema(row)?;
    }
    let count = rows
        .iter()
        .filter(|r| purpose == Use::Calibration || !r["reference_lab"].is_null())
        .count();
    for key in ["chart_name", "chart_version", "illuminant"] {
        let v = data.get(key).ok_or_else(|| quoted(key))?;
        if !v.is_string() && !v.is_number() {
            return Err(format!("Valor de {key} no válido"));
        }
    }
    if data.get("strategy").is_none() {
        data["strategy"] = V::from("trimmed_mean");
    } else if !(data["strategy"].is_string() || data["strategy"].is_null()) {
        return Err("Valor de strategy no válido".into());
    }
    let mut ids = HashSet::new();
    for row in data["samples"].as_array_mut().ok_or("'samples'")? {
        let id = id_text(&row["patch_id"])?;
        if !ids.insert(id.clone()) {
            return Err(format!("patch_id duplicado: {}", quoted(&id)));
        }
        for field in ["excluded_pixel_ratio", "saturated_pixel_ratio"] {
            let n = finite(&mut row[field], field, &id)?;
            if !(0.0..=1.0).contains(&n) {
                return Err(format!(
                    "Parche {}: {field} debe estar entre 0 y 1",
                    quoted(&id)
                ));
            }
        }
        if purpose == Use::Profile && row["reference_lab"].is_null() {
            continue;
        }
        let rgb = &mut row["measured_rgb"];
        if purpose == Use::Profile && !rgb.is_array() {
            return Err(format!("'{}' object is not iterable", kind(rgb)));
        }
        let Some(values) = rgb.as_array_mut().filter(|v| v.len() == 3) else {
            return Err(format!(
                "setting an array element with a sequence. The requested array has an inhomogeneous shape after 1 dimensions. The detected shape was ({count},) + inhomogeneous part."
            ));
        };
        for v in values {
            finite(v, "measured_rgb", &id)?;
        }
        // Development uses only the neutral row as a reference. Other Lab entries
        // do not enter that calculation, even on charts with no color references.
        if purpose == Use::Calibration
            && !matches!(id.as_str(), "P19" | "P20" | "P21" | "P22" | "P23" | "P24")
        {
            continue;
        }
        if row["reference_lab"].is_null() {
            continue;
        }
        let lab = row["reference_lab"].as_array_mut().ok_or_else(|| {
            format!(
                "Parche {}: reference_lab requiere tres componentes",
                quoted(&id)
            )
        })?;
        if lab.len() < 3 {
            return Err(format!(
                "not enough values to unpack (expected 3, got {})",
                lab.len()
            ));
        }
        if lab.len() > 3 {
            return Err("too many values to unpack (expected 3)".into());
        }
        for v in lab {
            finite(v, "reference_lab", &id)?;
        }
    }
    Ok(data)
}

pub(crate) fn read(path: &Path, purpose: Use) -> Result<V, String> {
    let data = qa_rs::port::read_json(path).map_err(|s| {
        let payload = serde_json::from_str::<V>(&s).unwrap_or_default();
        payload["$error"]["message"]
            .as_str()
            .or_else(|| s.strip_prefix("json.decoder.JSONDecodeError: "))
            .map(str::to_owned)
            .unwrap_or_else(|| format!("Archivo de muestras no válido: {}", path.display()))
    })?;
    validate(data, purpose)
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn sample() -> V {
        json!({"chart_name":"Carta","chart_version":2,"illuminant":"D50",
            "samples":[{"patch_id":1,"measured_rgb":["0.02",0.5,1],"reference_rgb":null,
               "reference_lab":[30,"-2","0.25"],"excluded_pixel_ratio":0,"saturated_pixel_ratio":"0.0"}]})
    }

    #[test]
    fn conversion_preserves_report_identifiers_and_declared_metadata() {
        let v = validate(sample(), Use::Profile).unwrap();
        assert_eq!(v["samples"][0]["patch_id"], 1);
        assert_eq!(v["samples"][0]["reference_lab"][1], -2.);
        assert_eq!(v["samples"][0]["measured_rgb"][0], 0.02);
        assert_eq!(v["strategy"], "trimmed_mean");
        assert_eq!(v["chart_version"], 2);
        let table = for_cgats(v).unwrap();
        assert_eq!(table["chart_version"], "2");
        assert_eq!(table["samples"][0]["patch_id"], "1");
        assert_eq!(
            validate(sample(), Use::Calibration).unwrap()["chart_version"],
            2
        );
    }

    #[test]
    fn reject_ambiguous_ids_and_non_finite_samples() {
        let mut v = sample();
        let mut row = v["samples"][0].clone();
        row["patch_id"] = json!("1");
        v["samples"].as_array_mut().unwrap().push(row);
        assert!(validate(v, Use::Profile).unwrap_err().contains("duplicado"));
        for bad in ["NaN", "-inf", "1e999"] {
            let mut v = sample();
            v["samples"][0]["measured_rgb"][2] = json!(bad);
            assert!(validate(v, Use::Profile).unwrap_err().contains("finitos"));
        }
    }

    #[test]
    fn one_id_one_token() {
        assert_eq!(cgats_id(&json!("A 1")).unwrap(), "\"A 1\"");
        assert_eq!(cgats_id(&json!("A#1")).unwrap(), "\"A#1\"");
        assert_eq!(cgats_id(&json!("A\"1")).unwrap(), "\"A\"\"1\"");
        for id in ["", "  ", "P01\nP02", "P\r3", "P\0", "á"] {
            assert!(cgats_id(&json!(id)).is_err());
        }
    }
}
