//! Describe the actual plug-in inventory of the configured reference environment.
#![forbid(unsafe_code)]
use serde_json::{Value as V, json};

fn truth(value: &V) -> bool {
    match value {
        V::Null => false,
        V::Bool(b) => *b,
        V::Number(n) => n.as_f64() != Some(0.),
        V::String(s) => !s.is_empty(),
        V::Array(a) => !a.is_empty(),
        V::Object(o) => !o.is_empty(),
    }
}

pub fn amaze(
    rawpy: String,
    distribution: String,
    libraw: String,
    flags: serde_json::Value,
) -> Result<serde_json::Value, String> {
    if !flags.is_object() {
        let ty = match &flags {
            V::Array(_) => "list",
            V::String(_) => "str",
            V::Bool(_) => "bool",
            V::Null => "NoneType",
            V::Number(n) if n.is_f64() => "float",
            _ => "int",
        };
        return Err(format!(
            "AttributeError: '{ty}' object has no attribute 'get'"
        ));
    }
    let supported = truth(&flags["DEMOSAIC_PACK_GPL3"]);
    Ok(json!({"status":if supported {"ok"} else {"missing_gpl3"},
        "rawpy":rawpy,"rawpy_distribution":distribution,"libraw":libraw,"rawpy_flags":flags,"amaze_supported":supported}))
}

pub fn c2pa_status(
    distribution: String,
    symbols: Vec<String>,
    mut libraries: Vec<String>,
) -> Result<serde_json::Value, String> {
    let missing: Vec<_> = [
        "Builder",
        "C2paSignerInfo",
        "C2paSigningAlg",
        "Reader",
        "Signer",
    ]
    .into_iter()
    .filter(|&name| !symbols.iter().any(|s| s == name))
    .collect();
    libraries.retain(|s| s.starts_with("c2pa_c.") || s.starts_with("libc2pa_c."));
    libraries.sort();
    let ok = missing.is_empty()
        && libraries.iter().any(|s| {
            [".dll", ".so", ".dylib"]
                .iter()
                .any(|suffix| s.to_lowercase().ends_with(suffix))
        });
    Ok(
        json!({"status":if ok {"ok"}else{"incomplete"},"available":true,
        "c2pa_python_distribution":distribution,"module_path":"__init__.py",
        "native_libraries":libraries,"missing_api":missing,
        "message":if ok {"ok"} else {"c2pa-python instalado, pero faltan API o libreria nativa"}}),
    )
}
