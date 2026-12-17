//! src/probraw/metadata_viewer.py. The manifest selector consumes already decoded
//! JSON. It does not parse containers or establish signature validity.
#![forbid(unsafe_code)]

use serde_json::{Value, json};

fn strip(s: &str) -> &str {
    s.trim_matches(|c: char| c.is_whitespace() || ('\u{001c}'..='\u{001f}').contains(&c))
}

fn split(key: &str) -> (&str, &str) {
    let text = strip(key);
    let pair = text
        .strip_prefix('[')
        .and_then(|s| s.split_once(']'))
        .or_else(|| text.split_once(':'));
    let (group, name) = pair.unwrap_or(("", text));
    let (group, name) = (strip(group), strip(name));
    (
        if group.is_empty() { "Ungrouped" } else { group },
        if name.is_empty() { text } else { name },
    )
}

pub fn split_grouped_key(key: String) -> Result<Vec<String>, String> {
    let (group, name) = split(&key);
    Ok(vec![group.into(), name.into()])
}

fn missing_method(v: &Value, method: &str) -> String {
    let kind = match v {
        Value::Null => "NoneType",
        Value::Array(_) => "list",
        Value::String(_) => "str",
        Value::Bool(_) => "bool",
        Value::Number(n) if n.is_f64() => "float",
        _ => "int",
    };
    format!("AttributeError: '{kind}' object has no attribute '{method}'")
}

pub fn exif_groups(raw: Value) -> Result<Value, String> {
    let mut groups = json!({});
    let mut gps = json!({});
    let mut exif = json!({});
    for (key, value) in raw
        .as_object()
        .ok_or_else(|| missing_method(&raw, "items"))?
    {
        let (group, name) = split(key);
        groups[group][name] = value.clone();
        let label = format!("{group}:{name}");
        let search = label.to_lowercase();
        if [
            "gps",
            "latitude",
            "longitude",
            "altitude",
            "geotag",
            "position",
        ]
        .iter()
        .any(|s| search.contains(s))
        {
            gps[label] = value.clone();
        } else if matches!(
            group.to_lowercase().as_str(),
            "exif" | "exififd" | "ifd0" | "ifd1" | "subifd" | "composite" | "makernotes"
        ) {
            exif[label] = value.clone();
        }
    }
    Ok(json!({"groups":groups,"exif":exif,"gps":gps}))
}

pub fn active_manifest(store: Value) -> Result<Value, String> {
    if !store.is_object() {
        return Err(missing_method(&store, "get"));
    }
    if let Some(items) = store["manifests"].as_object() {
        if let Some(id) = store["active_manifest"].as_str()
            && let Some(item) = items.get(id)
        {
            return Ok(if item.is_object() {
                item.clone()
            } else {
                json!({})
            });
        }
        if let Some(item) = items.values().find(|s| s.is_object()) {
            return Ok(item.clone());
        }
    }
    Ok(store)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn grouped_keys_preserve_colons_and_partition_gps() {
        let groups =
            exif_groups(json!({" [EXIF] ISO ": 100,"exif:GPSPosition":"lat","[XMP] dc:title":"a"}))
                .unwrap();
        assert_eq!(groups["exif"], json!({"EXIF:ISO":100}));
        assert_eq!(groups["gps"], json!({"exif:GPSPosition":"lat"}));
        assert_eq!(groups["groups"]["XMP"]["dc:title"], "a");
    }
    #[test]
    fn selection_distinguishes_unknown_id_and_invalid_manifest() {
        let mut store =
            json!({"active_manifest":"invalid","manifests":{"invalid":false,"other":{"v":1}}});
        assert_eq!(active_manifest(store.clone()).unwrap(), json!({}));
        store["active_manifest"] = json!("missing");
        assert_eq!(active_manifest(store).unwrap(), json!({"v":1}));
    }
}
