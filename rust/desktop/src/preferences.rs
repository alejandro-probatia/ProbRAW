//! Process-local preferences. The secret is deliberately never serialized.
use serde_json::Value;
use std::{path::PathBuf, sync::RwLock};
use zeroize::Zeroize;

#[derive(Default)]
struct Preferences {
    saved: Value,
    secret: String,
    certificate_secret: String,
    revision: u64,
}
static ACTIVE: RwLock<Preferences> = RwLock::new(Preferences {
    saved: Value::Null,
    secret: String::new(),
    certificate_secret: String::new(),
    revision: 0,
});

pub fn setting(key: &str) -> Option<String> {
    let pref = ACTIVE.read().ok()?;
    let value = match key {
        "PROOF_KEY_PASSPHRASE" => pref.secret.as_str(),
        "PROOF_KEY" | "PROOF_PUBLIC_KEY" | "PROOF_SIGNER_NAME" => pref.saved[key].as_str()?,
        _ => return None,
    };
    (!value.is_empty()).then(|| value.to_owned())
}
fn manual_path(auto: bool, file: &str) -> Option<PathBuf> {
    let file = file.trim();
    if auto || file.is_empty() {
        return None;
    }
    let path = std::path::Path::new(file);
    let path = match path.strip_prefix("~") {
        Ok(relative) => std::env::home_dir()?.join(relative),
        Err(_) => path.to_owned(),
    };
    path.exists().then_some(path)
}

pub fn monitor() -> (u64, Option<PathBuf>) {
    let pref = ACTIVE.read().unwrap_or_else(|e| e.into_inner());
    (
        pref.revision,
        manual_path(
            pref.saved["auto"].as_bool().unwrap_or(true),
            pref.saved["monitor"].as_str().unwrap_or_default(),
        ),
    )
}

pub fn active_monitor() -> String {
    monitor()
        .1
        .or_else(crate::screen::monitor_file)
        .map(|p| p.to_string_lossy().into_owned())
        .unwrap_or_default()
}

fn label(file: &std::path::Path) -> String {
    lcms2::Profile::new_file(file)
        .ok()
        .and_then(|p| p.info(lcms2::InfoType::Description, lcms2::Locale::new("en_US")))
        .filter(|s| !s.trim().is_empty())
        .unwrap_or_else(|| {
            file.file_name()
                .unwrap_or_default()
                .to_string_lossy()
                .into_owned()
        })
        .trim()
        .to_owned()
}

pub fn monitor_status(auto: bool, file: &str, detected: &str) -> String {
    if let Some(path) = manual_path(auto, file) {
        format!("Monitor: ICC manual - {}", label(&path))
    } else if !detected.is_empty() {
        format!(
            "Monitor: detectado - {}",
            label(std::path::Path::new(detected))
        )
    } else {
        "Monitor: sin perfil ICC (respaldo visual sRGB)".to_owned()
    }
}
pub fn configure(data: &str, secret: &str, certificate_secret: &str) -> Result<(), String> {
    let mut saved: Value = serde_json::from_str(data).map_err(|e| e.to_string())?;
    let map = saved.as_object_mut().ok_or("Configuración inválida")?;
    map.retain(|key, _| {
        matches!(
            key.as_str(),
            "PROOF_KEY"
                | "PROOF_PUBLIC_KEY"
                | "PROOF_SIGNER_NAME"
                | "C2PA_CERT"
                | "C2PA_KEY"
                | "C2PA_ALG"
                | "C2PA_SIGNER_NAME"
                | "C2PA_TIMESTAMP_URL"
                | "monitor"
                | "language"
                | "auto"
        )
    });
    let mut active = ACTIVE
        .write()
        .map_err(|_| "No se pudo actualizar la configuración")?;
    active.secret.zeroize();
    active.secret = secret.to_string();
    active.certificate_secret.zeroize();
    active.certificate_secret = certificate_secret.to_string();
    active.saved = saved;
    active.revision = active.revision.wrapping_add(1);
    Ok(())
}
pub fn inventory() -> &'static Value {
    static SDK: std::sync::OnceLock<Value> = std::sync::OnceLock::new();
    SDK.get_or_init(|| {
        serde_json::from_str(include_str!(concat!(
            env!("OUT_DIR"),
            "/tools-environment.json"
        )))
        .unwrap_or_default()
    })
}

pub fn c2pa(photo: &crate::photo::Photo) -> Result<Option<probraw_c2pa_io::Config>, String> {
    use probraw_c2pa_io::Config;
    use std::collections::BTreeMap;
    let pref = ACTIVE
        .read()
        .map_err(|_| "No se pudo leer la configuración")?;
    let value = |key: &str| {
        pref.saved[key]
            .as_str()
            .map(str::trim)
            .filter(|s| !s.is_empty())
    };
    let mut opts = BTreeMap::new();
    let manual = value("C2PA_CERT").is_some() || value("C2PA_KEY").is_some();
    if manual {
        for (k, arg) in [("C2PA_CERT", "--c2pa-cert"), ("C2PA_KEY", "--c2pa-key")] {
            opts.insert(
                arg,
                PathBuf::from(value(k).ok_or(
                    "Configura certificado y clave privada C2PA, o deja ambos campos vacios.",
                )?),
            );
        }
    }
    let signer = value("C2PA_SIGNER_NAME")
        .or_else(|| {
            if manual {
                None
            } else {
                value("PROOF_SIGNER_NAME")
            }
        })
        .unwrap_or("ProbRAW");
    opts.insert("--c2pa-signer-name", signer.into());
    if let Some(alg) = value("C2PA_ALG") {
        opts.insert("--c2pa-alg", alg.into());
    }
    if let Some(ts) = value("C2PA_TIMESTAMP_URL") {
        opts.insert("--c2pa-timestamp-url", ts.into());
    } else if manual {
        opts.insert("--c2pa-timestamp-url", PathBuf::new());
    }
    if !photo.root.as_os_str().is_empty() {
        opts.insert("--session-id", photo.root.clone());
        if let Some(path) = ["00_configuraciones/session.json", "config/session.json"]
            .map(|p| photo.root.join(p))
            .into_iter()
            .find(|p| p.is_file())
        {
            opts.insert("--c2pa-technical-manifest", path);
        }
    } else if !photo.session.is_empty() {
        opts.insert("--session-id", photo.session.clone().into());
    }
    let config = Config::from_options(inventory(), &opts)?;
    Ok(if manual {
        config.map(|c| c.with_passphrase(&pref.certificate_secret))
    } else {
        config
    })
}

pub fn detected_monitor() -> String {
    crate::screen::monitor_file()
        .map(|p| p.to_string_lossy().into_owned())
        .unwrap_or_default()
}
pub fn identity_files(passphrase: &str) -> Result<String, String> {
    let root = crate::delivery::proof_directory()?;
    let (private, public, fingerprint) = proof_rs::port::create_local(&root, passphrase)
        .map_err(|error| probraw_c2pa_io::credentials::local_proof_error(&root, error))?;
    Ok(
        serde_json::json!({"PROOF_KEY":private,"PROOF_PUBLIC_KEY":public,
        "public_key_sha256":fingerprint})
        .to_string(),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn only_a_selected_existing_profile_overrides_the_system() {
        let path = concat!(env!("CARGO_MANIFEST_DIR"), "/Cargo.toml");
        assert_eq!(manual_path(false, path), Some(path.into()));
        assert_eq!(manual_path(true, path), None);
        assert_eq!(manual_path(false, ""), None);
        assert_eq!(manual_path(false, &format!("{path}.absent")), None);
        assert_eq!(
            monitor_status(false, path, ""),
            "Monitor: ICC manual - Cargo.toml"
        );
        assert_eq!(
            monitor_status(true, path, ""),
            "Monitor: sin perfil ICC (respaldo visual sRGB)"
        );
    }
}
