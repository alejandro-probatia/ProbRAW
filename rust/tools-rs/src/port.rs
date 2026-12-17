//! Construct the same report as probraw.reporting.check_external_tools.
//! Observed process output, file paths and package versions come from the host.
#![forbid(unsafe_code)]

use serde_json::{Value as V, json};

pub fn tool_specs() -> Result<Vec<V>, String> {
    Ok(vec![
        json!({"name":"argyll-colprof","commands":["colprof"],"version_args":["-?"],"required":true}),
        json!({"name":"argyll-xicclu","commands":["xicclu","icclu"],"version_args":[],"required":true}),
        json!({"name":"argyll-cctiff","commands":["cctiff"],"version_args":["-?"],"required":true}),
        json!({"name":"exiftool","commands":["exiftool"],"version_args":["-ver"],"required":true}),
    ])
}

pub fn profile_specs() -> Result<Vec<V>, String> {
    Ok(vec![
        json!({"key":"srgb","label":"sRGB",
            "preferred":["sRGB Color Space Profile.icm","sRGB.icm","sRGB.icc","sRGB Profile.icc"],"compatible":[]}),
        json!({"key":"adobe_rgb","label":"Adobe RGB (1998)",
            "preferred":["AdobeRGB1998.icc","Adobe RGB (1998).icc","Adobe RGB 1998.icc"],"compatible":["ClayRGB1998.icm"]}),
        json!({"key":"prophoto_rgb","label":"ProPhoto RGB",
            "preferred":["ProPhoto.icm","ProPhoto RGB.icc","ProPhotoRGB.icc","ProPhoto.icc"],"compatible":["ProPhoto.icm"]}),
    ])
}

pub fn profile_match(description: String) -> Result<Vec<bool>, String> {
    let text: String = description
        .to_lowercase()
        .replace('ſ', "s")
        .replace('ß', "ss")
        .chars()
        .filter(|c| c.is_alphanumeric())
        .collect();
    Ok(vec![
        text.contains("srgb"),
        false,
        text.contains("adobergb1998"),
        text.contains("clayrgb1998"),
        !text.contains("linear") && (text.contains("prophotorgb") || text.contains("rommrgb")),
        false,
    ])
}

pub fn split_xdg(value: String) -> Result<Vec<String>, String> {
    let mut parts = vec![];
    let mut start = 0;
    for (i, _) in value.match_indices(':') {
        let token = &value[start..i];
        let drive = token.chars().count() == 1
            && token.starts_with(char::is_alphabetic)
            && value[i + 1..].starts_with(['/', '\\']);
        if !drive {
            parts.push(token.to_owned());
            start = i + 1;
        }
    }
    parts.push(value[start..].into());
    Ok(parts)
}

fn version(output: &str, failure: &str) -> (String, String) {
    if !failure.is_empty() {
        return (
            "unknown".into(),
            format!("no se pudo leer version: {failure}"),
        );
    }
    let first = output
        .split([
            '\n', '\r', '\x0b', '\x0c', '\x1c', '\x1d', '\x1e', '\u{85}', '\u{2028}', '\u{2029}',
        ])
        .map(|s| s.trim_matches(|c: char| c.is_whitespace() || c == '\x1f'))
        .find(|s| !s.is_empty());
    match first {
        Some(line) => (line.into(), "ok".into()),
        None => (
            "unknown".into(),
            "herramienta disponible; version no detectada".into(),
        ),
    }
}

fn at(items: &[String], index: usize) -> &str {
    items.get(index).map_or("", String::as_str)
}

fn status(missing: &[String]) -> &'static str {
    if missing.is_empty() {
        "ok"
    } else {
        "missing_required"
    }
}

pub fn report(
    paths: Vec<String>,
    outputs: Vec<String>,
    failures: Vec<String>,
    profiles: Vec<String>,
    digests: Vec<String>,
    versions: Vec<String>,
    flag_keys: Vec<String>,
    flag_values: Vec<bool>,
) -> Result<V, String> {
    let mut tools = vec![];
    let mut missing = vec![];
    let mut offset = 0;
    for spec in tool_specs()? {
        let commands = spec["commands"]
            .as_array()
            .ok_or("Invalid tool specification")?;
        let chosen = commands
            .iter()
            .enumerate()
            .find(|(i, _)| !at(&paths, offset + i).is_empty());
        let available = chosen.is_some();
        let mut cmd = vec![];
        let (selected, path, version, message) = if let Some((i, name)) = chosen {
            let path = &paths[offset + i];
            let slot = paths.iter().position(|s| s == path).unwrap_or(offset + i);
            let (ver, msg) = version(at(&outputs, slot), at(&failures, slot));
            cmd.push(json!(path));
            cmd.extend_from_slice(
                spec["version_args"]
                    .as_array()
                    .ok_or("Invalid version args")?,
            );
            (Some(name), Some(path), ver, msg)
        } else {
            missing.push(spec["name"].as_str().unwrap_or_default().to_string());
            (
                None,
                None,
                "not-available".into(),
                "herramienta no encontrada en PATH".into(),
            )
        };
        offset += commands.len();
        tools.push(json!({"name":spec["name"],"commands":commands,"selected_command":selected,"path":path,
            "available":available,"required":true,"version":version,"version_command":available.then_some(cmd),
            "ok":available,"message":message}));
    }
    let hashes: std::collections::HashMap<_, _> = profiles.iter().zip(&digests).collect();
    let mut absent = vec![];
    let mut checks = vec![];
    for (i, spec) in profile_specs()?.iter().enumerate() {
        let name = format!(
            "standard-profile-{}",
            spec["key"].as_str().unwrap_or_default()
        );
        let path = profiles.get(i).filter(|s| !s.is_empty());
        let ok = path.is_some();
        if !ok {
            absent.push(name.clone());
        }
        let digest = path.and_then(|p| hashes.get(p)).filter(|s| !s.is_empty());
        checks.push(json!({"name":name,"key":spec["key"],"label":spec["label"],"available":ok,"required":true,
            "path":path,"sha256":digest,"ok":ok,"message":if ok {"ok"}else{"perfil ICC estandar no encontrado"}}));
    }
    let mut flags = json!({});
    for (key, flag) in flag_keys.into_iter().zip(flag_values) {
        flags[key] = json!(flag);
    }
    missing.extend_from_slice(&absent);
    let component = |i: usize| versions.get(i).map_or("not-available", String::as_str);
    Ok(
        json!({"status":status(&missing),"missing_required":missing,"failing_required":missing,"tools":tools,
        "standard_profiles":{"status":status(&absent),"missing_required":absent,"profiles":checks},
        "python_runtime":{"rawpy":component(0),"rawpy_distribution":component(1),"libraw":component(2),
            "rawpy_flags":flags,"amaze_supported":flags["DEMOSAIC_PACK_GPL3"]==true}}),
    )
}
