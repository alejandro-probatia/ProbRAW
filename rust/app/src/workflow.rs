//! Shared scientific-mode checks and capture selection for auto-profile-batch.
//! All calibration writes are staged before a capture is accepted or rejected.
mod measure;
mod outputs;
mod policy;
mod quality;
mod record;
mod workers;
use crate::{cli, develop};
use recipe_rs::port::native;
use serde_json::Value;
use std::{
    collections::BTreeMap,
    ffi::OsString,
    fs,
    path::{Path, PathBuf},
    process::ExitCode,
};
use workflow_rs::port::measurement_recipe;

const REQUIRED: &[&str] = &[
    "--charts",
    "--targets",
    "--recipe",
    "--reference",
    "--profile-out",
    "--profile-report",
    "--out",
    "--workdir",
];

fn parse(args: &[OsString]) -> Option<BTreeMap<&str, PathBuf>> {
    let mut opts = BTreeMap::new();
    let mut it = args.iter();
    while let Some(option) = it.next() {
        let key = option.to_str()?;
        if matches!(
            key,
            "--no-development-calibration" | "--allow-fallback-detection"
        ) {
            continue;
        }
        let (key, value) = match key.split_once('=') {
            Some(pair) => pair,
            None => (key, it.next()?.to_str()?),
        };
        if value.is_empty() && key == "--cache-dir" {
            opts.remove(key);
            continue;
        }
        if value.is_empty() {
            return None;
        }
        match key {
            "--min-confidence" | "--qa-mean-deltae2000-max" | "--qa-max-deltae2000-max" => {
                value.parse::<f64>().ok()?;
            }
            "--profile-workers"
            | "--workers"
            | "--profile-validity-days"
            | "--validation-holdout-count" => {
                value.parse::<i64>().ok()?;
            }
            "--chart-type" if matches!(value, "colorchecker24" | "it8") => {}
            "--profile-artifacts" if matches!(value, "minimal" | "full") => {}
            "--camera" | "--lens" => {
                // These labels can contain slashes and relative-looking text.
                opts.insert(key, PathBuf::from(value));
                continue;
            }
            "--cache-dir"
            | "--validation-report"
            | "--calibrated-recipe-out"
            | "--development-profile-out" => {}
            key if REQUIRED.contains(&key) => {}
            _ => return None,
        }
        let p: PathBuf = Path::new(value)
            .components()
            .filter(|c| *c != std::path::Component::CurDir)
            .collect();
        opts.insert(
            key,
            if p.as_os_str().is_empty() {
                ".".into()
            } else {
                p
            },
        );
    }
    REQUIRED
        .iter()
        .all(|&key| opts.contains_key(key))
        .then_some(opts)
}

fn scientific_fields(recipe: &Value) -> Option<Value> {
    recipe["exposure_compensation"].as_f64()?;
    let channels = recipe["wb_multipliers"].as_array()?;
    // Only use the numeric view for the scientific-mode test. Like the
    // reference, retain a neutral recipe's original spellings in the report.
    let numeric = channels
        .iter()
        .map(crate::white_balance::multiplier)
        .collect::<Option<Vec<_>>>()
        .unwrap_or_default();
    let string = |key: &str| recipe[key].as_str().map(String::from);
    let mut fields = measurement_recipe(
        string("white_balance_mode")?,
        serde_json::json!(numeric),
        recipe["exposure_compensation"].clone(),
        string("denoise")?,
        string("sharpen")?,
        string("tone_curve")?,
        recipe["output_linear"].as_bool()?,
        string("output_space")?,
        recipe["profiling_mode"].as_bool()?,
    )
    .ok()?;
    if !fields["changed_fields"]
        .as_array()?
        .iter()
        .any(|v| v == "wb_multipliers")
    {
        fields["wb_multipliers"] = recipe["wb_multipliers"].clone();
    }
    Some(fields)
}

fn captures(path: &Path) -> Option<Vec<PathBuf>> {
    let mut files = Vec::new();
    for entry in fs::read_dir(path).ok()? {
        let p = entry.ok()?.path();
        if p.is_file()
            && let Some(ext) = p.extension()
            && matches!(
                ext.to_str()?.to_ascii_lowercase().as_str(),
                "raw" | "cr2" | "cr3" | "nef" | "arw" | "dng" | "raf" | "rw2" | "orf" | "pef"
            )
        {
            files.push(p);
        }
    }
    // Match pathlib when the order determines the validation subset.
    #[cfg(windows)]
    files.sort_by_cached_key(|p| p.to_string_lossy().to_lowercase());
    #[cfg(not(windows))]
    files.sort();
    Some(files)
}

pub fn run(args: &[OsString]) -> Option<ExitCode> {
    if ["RECIPE", "CHART_PIXELS"]
        .iter()
        .any(|k| std::env::var(format!("RUST_ANYTHING_UNIT_{k}")).as_deref() == Ok("original"))
    {
        return None;
    }
    let opts = parse(args)?;
    let recipe = &opts["--recipe"];
    if !recipe.try_exists().ok()? {
        return Some(develop::missing(recipe));
    }
    let mut profile = match native::load_recipe(recipe) {
        Ok(v) => v,
        Err(e) => return Some(cli::error(&e)),
    };
    let original = profile.clone();
    let catalog = match chart_rs::port::load_reference(&opts["--reference"]) {
        Ok(v) => v,
        Err(e) => return Some(cli::error(&e)),
    };
    for (key, value) in scientific_fields(&profile)?.as_object()? {
        if key != "changed_fields" {
            profile[key] = value.clone();
        }
    }
    let guard = crate::white_balance::guard(&profile).ok()?;
    let issues = guard["warnings"]
        .as_array()?
        .iter()
        .map(Value::as_str)
        .collect::<Option<Vec<_>>>()?;
    if !issues.is_empty() {
        return Some(cli::error(&format!(
            "receta de perfilado inicial no apta para perfilado cientifico: {}",
            issues.join("; ")
        )));
    }
    let charts = &opts["--charts"];
    let work = &opts["--workdir"];
    if work.is_file() {
        #[cfg(windows)]
        let e = std::io::Error::from_raw_os_error(183);
        #[cfg(not(windows))]
        let e = std::io::ErrorKind::AlreadyExists.into();
        return Some(cli::error(&cli::directory_message(work, e)));
    }
    // No partial writes or retries when the caller supplied captures.
    let error = if !charts.is_dir() {
        // Python creates the workspace first. Decline ambiguous aliases of
        // the captures directory before the first filesystem mutation.
        if charts
            .components()
            .chain(work.components())
            .any(|p| matches!(p, std::path::Component::ParentDir))
            || charts
                .ancestors()
                .chain(work.ancestors())
                .any(Path::is_symlink)
        {
            return None;
        }
        let resolve = |p: &Path| {
            let abs = std::path::absolute(p).ok()?;
            Some(if cfg!(windows) {
                PathBuf::from(abs.to_str()?.to_lowercase())
            } else {
                abs
            })
        };
        let (a, b) = (resolve(charts)?, resolve(work)?);
        if b.starts_with(&a) || a.starts_with(&b) {
            return None;
        }
        format!("Directorio inválido: {}", charts.display())
    } else {
        let files = captures(charts)?;
        if !files.is_empty() {
            return measure::run(&opts, args, &files, &catalog, &profile, original);
        }
        format!(
            "No se encontraron capturas de carta en: {}",
            charts.display()
        )
    };
    let dirs = ["chart_developed", "detections", "samples", "overlays"].map(|part| work.join(part));
    if dirs.iter().any(|p| p.ancestors().any(Path::is_file)) {
        return None;
    }
    for dir in dirs {
        if let Err(e) = fs::create_dir_all(dir) {
            return Some(cli::error(&e.to_string()));
        }
    }
    Some(cli::error(&error))
}
