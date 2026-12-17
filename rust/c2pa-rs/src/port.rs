//! ProbRAW verification of a manifest already read by the C2PA SDK.
//! Trust, structural validity, the RAW link and the external report are
//! independent checks. An unreadable manifest never becomes a valid result.
#![forbid(unsafe_code)]

use probraw_canonical::{compact, truthy};
use serde_json::{Value as V, json};
use sha2::{Digest, Sha256};

const LABEL: &str = "org.probatia.probraw.raw-link.v1";
const LABELS: &[&str] = &[
    LABEL,
    "org.probatia.probraw.raw-link",
    "org.probatia.nexoraw.raw-link.v1",
    "org.probatia.nexoraw.raw-link",
    "org.probatia.iccraw.raw-link.v1",
    "org.probatia.iccraw.raw-link",
];
pub const UNSUPPORTED: &str = "Unsupported C2PA representation";

fn kind(value: &V) -> &'static str {
    match value {
        V::Null => "NoneType",
        V::Bool(_) => "bool",
        V::String(_) => "str",
        V::Array(_) => "list",
        V::Object(_) => "dict",
        V::Number(n) if n.is_f64() => "float",
        V::Number(_) => "int",
    }
}
fn active(store: &V) -> Result<&V, String> {
    if !store.is_object() {
        return Err(format!(
            "AttributeError: '{}' object has no attribute 'get'",
            kind(store)
        ));
    }
    if let Some(manifests) = store["manifests"].as_object() {
        if let Some(m) = store["active_manifest"]
            .as_str()
            .and_then(|key| manifests.get(key))
            .filter(|v| v.is_object())
        {
            return Ok(m);
        }
        if let Some(m) = manifests.values().find(|v| v.is_object()) {
            return Ok(m);
        }
    }
    if store.get("assertions").is_some() {
        return Ok(store);
    }
    Err("ValueError: No se encontro manifiesto activo C2PA".into())
}

/// Decline numeric tokens whose decoded Python value would change the signed
/// JSON. A literal "-0" inside a caption is text, not a numeric token.
pub fn exact_json(text: &str) -> Result<V, String> {
    let (mut quoted, mut escaped, mut start) = (false, false, 0);
    for (i, byte) in text.bytes().chain(std::iter::once(b' ')).enumerate() {
        if quoted {
            if !escaped && byte == b'"' {
                quoted = false;
                start = i + 1;
            }
            escaped = !escaped && byte == b'\\';
            continue;
        }
        if byte == b'"' {
            quoted = true;
            continue;
        }
        if !matches!(
            byte,
            b' ' | b'\t' | b'\r' | b'\n' | b',' | b':' | b'[' | b']' | b'{' | b'}'
        ) {
            continue;
        }
        let token = &text[start..i];
        start = i + 1;
        if matches!(token, "-0" | "NaN" | "Infinity" | "-Infinity")
            || (token.len() >= 19
                && token
                    .trim_start_matches('-')
                    .bytes()
                    .all(|b| b.is_ascii_digit())
                && token.parse::<i64>().is_err()
                && token.parse::<u64>().is_err())
        {
            return Err(UNSUPPORTED.into());
        }
    }
    serde_json::from_str(text).map_err(|e| {
        let message = e.to_string();
        if message.starts_with("number out of range")
            || message.starts_with("recursion limit exceeded")
            || message.contains("surrogate")
            || message.contains("unicode code point")
        {
            UNSUPPORTED.into()
        } else {
            "Invalid JSON".into()
        }
    })
}

/// Extract the RAW assertion for display without drawing trust conclusions.
pub fn extract_link(store: &V) -> Result<V, String> {
    raw_link(active(store)?)
}

fn raw_link(active: &V) -> Result<V, String> {
    let assertions = active["assertions"]
        .as_array()
        .ok_or("ValueError: El manifiesto C2PA no contiene aserciones legibles")?;
    for a in assertions.iter().filter(|v| v.is_object()) {
        let data = match &a["data"] {
            V::String(s) => match exact_json(s) {
                Ok(v) => v,
                Err(msg) if msg == UNSUPPORTED => return Err(msg),
                Err(_) => V::Null,
            },
            v => v.clone(),
        };
        let known = |v: &V| v.as_str().is_some_and(|s| LABELS.contains(&s));
        if known(&a["label"]) || known(&data["schema"]) {
            if data.is_object() {
                return Ok(data);
            }
            return Err(format!("ValueError: Asercion {LABEL} sin datos JSON"));
        }
        if data["schema"].is_array() || data["schema"].is_object() {
            return Err(format!(
                "TypeError: unhashable type: '{}'",
                kind(&data["schema"])
            ));
        }
    }
    Err(format!("ValueError: No se encontro asercion {LABEL}"))
}

// The generated pyconv::float transport represents Python negative zero as
// {"$num":"-0"}. Recover the numeric value for the hash only. Native SDK
// JSON never uses this transport and may legitimately contain the same keys.
#[cfg(feature = "python-module")]
fn transport_numbers(value: &mut V) {
    match value {
        V::Object(obj) if obj.len() == 1 && obj.get("$num").and_then(V::as_str) == Some("-0") => {
            *value = json!(-0.0)
        }
        V::Object(obj) if obj.len() == 1 && obj.contains_key("$object") => {
            *value = obj.shift_remove("$object").unwrap_or_default();
            if let Some(obj) = value.as_object_mut() {
                obj.values_mut().for_each(transport_numbers);
            }
        }
        V::Object(obj) => obj.values_mut().for_each(transport_numbers),
        V::Array(items) => items.iter_mut().for_each(transport_numbers),
        _ => {}
    }
}

fn settings(link: &V) -> V {
    let Some(settings) = link["render_settings"].as_object() else {
        return json!({"ok":false,"reason":"render_settings_missing"});
    };
    let declared = settings
        .get("settings_sha256")
        .filter(|v| truthy(v))
        .unwrap_or(&link["probraw"]["render_settings_sha256"]);
    if !truthy(declared) {
        return json!({"ok":false,"reason":"render_settings_sha256_missing"});
    }
    let mut value = settings.clone();
    value.shift_remove("settings_sha256");
    #[cfg(feature = "python-module")]
    value.values_mut().for_each(transport_numbers);
    let payload = compact(&V::Object(value), false);
    let actual = format!("{:x}", Sha256::digest(payload.as_bytes()));
    json!({"ok":*declared==actual,"declared_sha256":declared,"actual_sha256":actual})
}

fn external_check(
    payload: &V,
    state: &str,
    read_error: &str,
    asset: &str,
    raw_sha: &str,
    output_sha: &str,
) -> V {
    let failed = |reason: &str| json!({"checked":state!="absent","ok":false,"reason":reason});
    match state {
        "absent" => return failed("external_manifest_not_provided"),
        "missing" => return failed("external_manifest_missing"),
        "error" => return failed(&format!("external_manifest_unreadable: {read_error}")),
        _ => {}
    }
    let Some(entries) = payload["entries"].as_array() else {
        return failed("external_manifest_without_entries");
    };
    let mut selected = None;
    for entry in entries.iter().filter(|v| v.is_object()) {
        if entry["output_tiff"]
            .as_str()
            .is_some_and(|s| s == asset && !s.contains('\0'))
        {
            selected = Some(entry);
            break;
        }
        if entry["source_sha256"] == raw_sha {
            selected = Some(entry)
        }
    }
    let Some(entry) = selected else {
        return failed("external_manifest_entry_not_found");
    };
    json!({"checked":true,"ok":entry["output_sha256"]==output_sha,"declared_output_sha256":entry["output_sha256"],
        "actual_output_sha256":output_sha,"source_sha256":entry["source_sha256"]})
}

fn evaluate(status: &V) -> Result<V, String> {
    let empty = !truthy(status);
    let mut fatal = vec![];
    if !empty {
        let values = status
            .as_array()
            .map_or_else(|| std::slice::from_ref(status), Vec::as_slice);
        for item in values {
            let code = if item.is_object() {
                &item["code"]
            } else {
                item
            };
            let text = match code {
                V::String(s) => s.clone(),
                V::Null => "None".into(),
                V::Bool(b) => {
                    if *b {
                        "True".into()
                    } else {
                        "False".into()
                    }
                }
                V::Number(_) => compact(code, false),
                _ => return Err(UNSUPPORTED.into()),
            };
            if text != "signingCredential.untrusted" {
                fatal.push(text)
            }
        }
    }
    let local = !empty && fatal.is_empty();
    let trust = if empty {
        "c2pa_trusted_or_no_warnings"
    } else if local {
        "local_self_issued_or_untrusted_c2pa_signer"
    } else {
        "c2pa_validation_failed"
    };
    Ok(
        json!({"technical_signature_ok":fatal.is_empty(),"trust_model":trust,"untrusted_signing_credential_only":local,"fatal_codes":fatal}),
    )
}

/// The caller resolves each external output_tiff with the same normalization as
/// asset. The first path match wins over the last match by source hash.
pub fn verify(
    store: serde_json::Value,
    raw_sha: String,
    output_sha: String,
    external: serde_json::Value,
    state: String,
    read_error: String,
    asset: String,
) -> Result<serde_json::Value, String> {
    match state.as_str() {
        "missing_asset" => {
            return Err(format!(
                "FileNotFoundError: No existe TIFF firmado: {asset}"
            ));
        }
        "missing_source" => {
            return Err(format!(
                "FileNotFoundError: No existe RAW fuente: {asset}.raw"
            ));
        }
        "reader_error" => {
            return Err(format!(
                "ValueError: No se pudo leer/validar manifiesto C2PA: {read_error}"
            ));
        }
        _ => {}
    }
    let active = active(&store)?;
    let link = raw_link(active)?;
    let declared = &link["raw_identity"]["sha256"];
    let matched = *declared == raw_sha;
    let render = settings(&link);
    let external = external_check(
        &external,
        &state,
        &read_error,
        &asset,
        &raw_sha,
        &output_sha,
    );
    let validation = store
        .get("validation_status")
        .filter(|v| truthy(v))
        .or_else(|| active.get("validation_status").filter(|v| truthy(v)))
        .cloned()
        .unwrap_or_else(|| json!([]));
    let trust = evaluate(&validation)?;
    let valid = trust["technical_signature_ok"] == true;
    let ok = matched && external["ok"] == true && valid && render["ok"] == true;
    Ok(
        json!({"status":if ok{"ok"}else{"failed"},"c2pa_manifest_present":true,"c2pa_validation_status":validation,
        "c2pa_signature_valid":valid,"c2pa_trust_status":trust,"raw_sha256_declared":declared,"raw_sha256_actual":raw_sha,
        "raw_matches_c2pa_assertion":matched,"render_settings_hash":render,"external_manifest":external,"raw_link_assertion":link}),
    )
}
