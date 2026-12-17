//! Local C2PA verification, using the same verified library as export.
use c2pa_rs::port::{UNSUPPORTED, verify};
use core_rs::port::sha256_file;
use qa_rs::port::{UNHANDLED, dump, read_json};
use serde_json::Value;
use std::{
    ffi::OsString,
    path::{Path, PathBuf},
};
const EOL: &str = if cfg!(windows) { "\r\n" } else { "\n" };

pub(crate) fn read_manifest_store(asset: &Path) -> Option<Result<Value, String>> {
    probraw_c2pa_io::read_manifest_store(crate::tools::inventory(), asset)
}

fn fail(msg: &str) -> Option<u8> {
    eprint!("ERROR: {msg}{EOL}");
    Some(2)
}
fn message(raw: &str) -> Option<String> {
    if raw == UNHANDLED || raw == UNSUPPORTED {
        return None;
    }
    if let Ok(data) = serde_json::from_str::<Value>(raw) {
        Some(data["$error"]["message"].as_str()?.to_owned())
    } else {
        Some(raw.split_once(": ")?.1.to_owned())
    }
}
fn normalized(s: &str) -> PathBuf {
    let path: PathBuf = Path::new(s)
        .components()
        .filter(|c| *c != std::path::Component::CurDir)
        .collect();
    if path.as_os_str().is_empty() {
        ".".into()
    } else {
        path
    }
}

fn verify_files(asset: &Path, raw: &Path, manifest: Option<&Path>) -> Option<u8> {
    if !asset.try_exists().ok()? {
        return fail(&format!("No existe TIFF firmado: {}", asset.display()));
    }
    if !raw.try_exists().ok()? {
        return fail(&format!("No existe RAW fuente: {}", raw.display()));
    }
    let store = match read_manifest_store(asset)? {
        Ok(value) => value,
        Err(error) => return fail(&format!("No se pudo leer/validar manifiesto C2PA: {error}")),
    };
    // Preserve Python's error order. If an input cannot be read, defer so that
    // the original can report a malformed assertion before an I/O error.
    let raw_sha = sha256_file(raw).ok()?;
    let mut state = "absent";
    let mut payload = Value::Null;
    let mut read_error = String::new();
    let mut output_sha = String::new();
    let resolved = asset.canonicalize().ok()?;
    if let Some(path) = manifest {
        if !path.try_exists().ok()? {
            state = "missing"
        } else {
            match read_json(path) {
                Err(error) => {
                    state = "error";
                    read_error = message(&error)?;
                }
                Ok(mut data) => {
                    state = "read";
                    if let Some(entries) = data.get_mut("entries").and_then(Value::as_array_mut) {
                        output_sha = sha256_file(asset).ok()?;
                        for entry in entries {
                            if let Some(out) = entry["output_tiff"].as_str() {
                                let canonical = Path::new(out).canonicalize().ok();
                                let same = canonical.as_ref().is_some_and(|p| *p == resolved);
                                entry["output_tiff"] = if same {
                                    Value::String(resolved.to_str()?.to_owned())
                                } else {
                                    Value::Null
                                };
                            }
                        }
                    }
                    payload = data;
                }
            }
        }
    }
    let result = match verify(
        store,
        raw_sha,
        output_sha,
        payload,
        state.into(),
        read_error,
        resolved.to_str()?.to_owned(),
    ) {
        Ok(value) => value,
        Err(error) => return fail(&message(&error)?),
    };
    print!("{}{EOL}", dump(&result));
    Some(if result["status"] == "ok" { 0 } else { 2 })
}

pub fn run(args: &[OsString]) -> Option<u8> {
    let (mut input, mut raw, mut manifest) = (None, None, None);
    let mut iter = args.iter();
    let mut options = true;
    while let Some(arg) = iter.next() {
        let s = arg.to_str()?;
        if options && s == "--" {
            options = false;
            continue;
        }
        if options && s.starts_with('-') && s != "-" {
            let (key, val) = s.split_once('=').map_or((s, None), |(k, v)| (k, Some(v)));
            if !key.starts_with("--") || key.len() <= 2 {
                return None;
            }
            let dest = if let Some(v) = val {
                v
            } else {
                let v = iter.next()?.to_str()?;
                if v.starts_with('-') && v != "-" {
                    return None;
                }
                v
            };
            if "--raw".starts_with(key) {
                raw = Some(normalized(dest))
            } else if "--manifest".starts_with(key) {
                manifest = (!dest.is_empty()).then(|| normalized(dest))
            } else {
                return None;
            }
        } else if input.replace(normalized(s)).is_some() {
            return None;
        }
    }
    verify_files(&input?, &raw?, manifest.as_deref())
}
