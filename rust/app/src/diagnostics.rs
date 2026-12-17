//! Query the same plug-in inventory selected at build time. Enumerate C2PA's
//! native libraries afresh, so removed or incomplete installations are visible.
use crate::cli;
use diagnostics_rs::port::{amaze, c2pa_status};
use serde_json::{Value as V, json};
use std::{ffi::OsString, path::PathBuf, process::ExitCode};

fn check_amaze(inventory: &V) -> Option<V> {
    let packages: V =
        serde_json::from_str(include_str!(concat!(env!("OUT_DIR"), "/dependencies.json"))).ok()?;
    let version = |name: &str| {
        packages.as_array()?.iter().find(|p| p["name"] == name)?["version"]
            .as_str()
            .map(str::to_owned)
    };
    let flags = inventory.get("rawpy_flags")?;
    amaze(
        version("rawpy")?,
        version("rawpy-distribution")?,
        version("libraw")?,
        flags.clone(),
    )
    .ok()
}

#[cfg(feature = "standalone")]
fn check_c2pa(inventory: &V) -> Option<V> {
    let package = &inventory["c2pa"];
    let Some(path) = probraw_c2pa_io::installed_sdk(inventory) else {
        return Some(json!({
            "status":"not_available",
            "available":false,
            "c2pa_python_distribution":package["version"],
            "module_path":null,
            "native_libraries":[],
            "missing_api":[],
            "message":"Biblioteca C2PA no disponible o incompatible"
        }));
    };
    let symbols = serde_json::from_value(package.get("symbols")?.clone()).ok()?;
    let mut result = c2pa_status(
        package["version"].as_str()?.to_owned(),
        symbols,
        vec![path.file_name()?.to_str()?.to_owned()],
    )
    .ok()?;
    result["module_path"] = json!(path);
    result["native_libraries"] = json!([path]);
    Some(result)
}

#[cfg(not(feature = "standalone"))]
fn check_c2pa(inventory: &V) -> Option<V> {
    use std::{fs, path::Path};
    let package = &inventory["c2pa"];
    let module = Path::new(package["module_path"].as_str()?);
    if !module.is_file() {
        return None;
    }
    let libs = module.parent()?.join("libs");
    let symbols = serde_json::from_value(package.get("symbols")?.clone()).ok()?;
    let mut names = Vec::new();
    if libs.is_dir() {
        for entry in fs::read_dir(&libs).ok()? {
            let name = entry.ok()?.file_name().into_string().ok()?;
            if cfg!(windows)
                && (name.to_lowercase().starts_with("c2pa_c.")
                    || name.to_lowercase().starts_with("libc2pa_c."))
                && !name.starts_with("c2pa_c.")
                && !name.starts_with("libc2pa_c.")
            {
                return None;
            }
            names.push(name)
        }
    }
    let mut result = c2pa_status(package["version"].as_str()?.to_owned(), symbols, names).ok()?;
    result["module_path"] = json!(module);
    for name in result["native_libraries"].as_array_mut()? {
        *name = json!(libs.join(name.as_str()?));
    }
    Some(result)
}

pub fn run(command: &str, args: &[OsString]) -> Option<ExitCode> {
    let mut out = None;
    let mut args = args.iter();
    while let Some(arg) = args.next() {
        let value = if arg == "--out" {
            args.next()?.to_str()?
        } else {
            arg.to_str()?.strip_prefix("--out=")?
        };
        out = Some(PathBuf::from(value));
    }
    let inventory: V = serde_json::from_str(include_str!(concat!(
        env!("OUT_DIR"),
        "/tools-environment.json"
    )))
    .ok()?;
    let result = match command {
        "check-amaze" => check_amaze(&inventory)?,
        "check-c2pa" => check_c2pa(&inventory)?,
        _ => return None,
    };
    let status = if result["status"] == "ok" {
        ExitCode::SUCCESS
    } else {
        2.into()
    };
    Some(cli::json_report(
        &result,
        out.as_deref().filter(|p| !p.as_os_str().is_empty()),
        status,
    ))
}
