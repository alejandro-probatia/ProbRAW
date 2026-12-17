//! Command line boundary for build-develop-profile. Parse and validate before I/O.
use crate::publication;
use crate::samples::{self, Use};
use calibration_rs::port::profile;
use qa_rs::port::dump;
use recipe_rs::port::native::{load_recipe, save_recipe};
use std::{ffi::OsString, fs, path::Path};

const EOL: &str = if cfg!(windows) { "\r\n" } else { "\n" };

fn parse(args: &[OsString]) -> Option<[&Path; 4]> {
    let mut paths = [None; 4];
    let mut iter = args.iter();
    let mut options = true;
    while let Some(arg) = iter.next() {
        let s = arg.to_str()?;
        if options && s == "--" {
            options = false;
            continue;
        }
        if options && s.starts_with('-') && s != "-" {
            let (name, value) = s.split_once('=').map_or((s, None), |(k, v)| (k, Some(v)));
            let i = match name {
                "--recipe" => 1,
                "--out" => 2,
                "--calibrated-recipe" => 3,
                _ => return None,
            };
            let val = match value {
                Some(v) => v,
                None => {
                    let v = iter.next()?.to_str()?;
                    if v.starts_with('-') && v != "-" {
                        return None;
                    }
                    v
                }
            };
            paths[i] = Some(Path::new(val));
        } else if paths[0].replace(Path::new(s)).is_some() {
            return None;
        }
    }
    let [a, b, c, d] = paths;
    Some([a?, b?, c?, d?])
}

fn error(msg: &str) -> Option<u8> {
    eprint!("ERROR: {msg}{EOL}");
    Some(2)
}

pub(crate) fn writable_path(path: &Path) -> bool {
    !path.as_os_str().is_empty()
        && path.ancestors().skip(1).all(|p| !p.is_file())
        && !path.is_dir()
        && !path.metadata().is_ok_and(|m| m.permissions().readonly())
}

// A profile and its calibrated recipe describe the same calculation. Prepare
// both in their respective directories before publishing either document.
fn save_pair(
    output: &Path,
    calibrated: &Path,
    result: &serde_json::Value,
    text: &str,
) -> Result<(), String> {
    let snapshot = |path: &Path| {
        publication::snapshot(path)
            .ok_or_else(|| format!("No se puede escribir el archivo: {}", path.display()))
    };
    let old_profile = snapshot(output)?;
    let old_recipe = snapshot(calibrated)?;
    let dir = tempfile::tempdir().map_err(|e| e.to_string())?;
    let private = dir.path().join(
        calibrated
            .file_name()
            .ok_or("Falta el nombre de la receta")?,
    );
    save_recipe(&result["calibrated_recipe"], &private)?;
    let recipe = fs::read(private).map_err(|e| e.to_string())?;
    let mut staged = Vec::new();
    for (path, data, previous) in [
        (output, text.as_bytes(), old_profile),
        (calibrated, &recipe, old_recipe),
    ] {
        let parent = path
            .parent()
            .filter(|p| !p.as_os_str().is_empty())
            .unwrap_or(Path::new("."));
        fs::create_dir_all(parent).map_err(|e| e.to_string())?;
        staged.push(
            publication::Staged::write(parent, path, data, previous).map_err(|e| e.to_string())?,
        );
    }
    publication::publish(staged).map_err(|e| e.to_string())
}

/// Arguments follow the command name. None always precedes any write.
pub fn run(args: &[OsString]) -> Option<u8> {
    let [src, recipe, output, calibrated] = parse(args)?;
    if !src.try_exists().ok()? {
        crate::develop::missing(src);
        return Some(2);
    }
    let samples = match samples::read(src, Use::Calibration) {
        Ok(v) => v,
        Err(msg) => return error(&msg),
    };
    if !recipe.try_exists().ok()? {
        crate::develop::missing(recipe);
        return Some(2);
    }
    let base = match load_recipe(recipe) {
        Ok(recipe) => recipe,
        Err(message) => return error(&message),
    };
    let profile = match profile(&samples, &base) {
        Ok(v) => v,
        Err(msg) => return error(msg.strip_prefix("RuntimeError: ")?),
    };
    let text = dump(&profile);
    if let Err(e) = save_pair(output, calibrated, &profile, &text) {
        return error(&e);
    }
    print!("{text}{EOL}");
    Some(0)
}

#[cfg(test)]
mod tests {
    use super::run;
    use recipe_rs::port::native::load_recipe;
    use serde_json::{Value, json};
    use std::{ffi::OsString, fs};

    fn session() -> (tempfile::TempDir, Vec<OsString>) {
        let dir = tempfile::tempdir().unwrap();
        let file = |name: &str| dir.path().join(name).into_os_string();
        let samples = file("samples.json");
        let recipe = file("recipe.json");
        let profile = file("sub/profile.json");
        let calibrated = file("sub/calibrated.yml");
        let rows: Vec<_> = (0..6)
            .map(|i| {
                json!({
                    "patch_id":format!("P{}",19+i), "reference_rgb":null,
                    "measured_rgb":[0.16,0.32,0.08], "reference_lab":[90-i*12,0,0],
                    "excluded_pixel_ratio":0,"saturated_pixel_ratio":if i==0{0.6}else{0.02}
                })
            })
            .collect();
        let data =
            json!({"chart_name":"carta","chart_version":"test","illuminant":"D50","samples":rows});
        fs::write(&samples, data.to_string()).unwrap();
        fs::write(
            &recipe,
            r#"{"white_balance_mode":"auto","tone_curve":"gamma:2.2","denoise":"mild"}"#,
        )
        .unwrap();
        let args = vec![
            samples,
            "--recipe".into(),
            recipe,
            "--out".into(),
            profile,
            "--calibrated-recipe".into(),
            calibrated,
        ];
        (dir, args)
    }

    #[test]
    fn excluded_patch_and_white_balance() {
        let (_dir, args) = session();
        assert_eq!(run(&args), Some(0));
        let profile: Value = serde_json::from_slice(&fs::read(&args[4]).unwrap()).unwrap();
        assert_eq!(
            profile["neutral_patch_ids"],
            json!(["P20", "P21", "P22", "P23", "P24"])
        );
        assert_eq!(
            profile["white_balance_multipliers"],
            json!([2.0, 1.0, 4.0, 1.0])
        );
        assert!(profile["warnings"][0].as_str().unwrap().contains("P19"));
        let recipe = load_recipe(args[6].as_os_str().as_ref()).unwrap();
        assert_eq!(recipe, profile["calibrated_recipe"]);
        assert_eq!(recipe["denoise"], "off");
        assert_eq!(recipe["tone_curve"], "linear");
        assert_eq!(recipe["white_balance_mode"], "fixed");
    }

    #[test]
    fn invalid_recipe_destination_preserves_previous_profile() {
        let (dir, args) = session();
        fs::create_dir_all(&args[6]).unwrap();
        fs::write(&args[4], b"original").unwrap();
        assert_eq!(run(&args), Some(2));
        assert_eq!(fs::read(&args[4]).unwrap(), b"original");
        assert_eq!(fs::read_dir(dir.path().join("sub")).unwrap().count(), 2);
    }

    #[test]
    fn failure_precedes_writes() {
        let (dir, args) = session();
        fs::write(
            &args[0],
            r#"{"chart_name":"c","chart_version":"1","illuminant":"D50","samples":[]}"#,
        )
        .unwrap();
        assert_eq!(run(&args), Some(2));
        assert!(!dir.path().join("sub").exists());
    }

    #[test]
    fn invalid_recipe_is_rejected_before_writing_either_file() {
        let (dir, args) = session();
        for recipe in [
            r#"{"libraw_bright":"NaN"}"#,
            r#"{"libraw_bright":"-inf"}"#,
            r#"{"q":]"#,
        ] {
            fs::write(&args[2], recipe).unwrap();
            assert_eq!(run(&args), Some(2));
            assert!(!dir.path().join("sub").exists());
        }
        fs::create_dir(dir.path().join("sub")).unwrap();
        for f in [&args[4], &args[6]] {
            fs::write(f, b"prior").unwrap();
        }
        assert_eq!(run(&args), Some(2));
        for f in [&args[4], &args[6]] {
            assert_eq!(fs::read(f).unwrap(), b"prior");
        }
    }

    #[test]
    fn delegation_precedes_writes() {
        let (dir, mut args) = session();
        args.push("--help".into());
        assert_eq!(run(&args), None);
        assert!(!dir.path().join("sub").exists());
    }

    #[test]
    fn reject_malformed_patch_fields_before_writing() {
        let (dir, args) = session();
        let original: Value = serde_json::from_slice(&fs::read(&args[0]).unwrap()).unwrap();
        for (field, bad) in [
            ("patch_id", json!([])),
            ("patch_id", json!({})),
            ("saturated_pixel_ratio", json!("NaN")),
            ("saturated_pixel_ratio", json!(1.01)),
            ("excluded_pixel_ratio", json!(-0.1)),
        ] {
            let mut data = original.clone();
            data["samples"][0][field] = bad;
            fs::write(&args[0], data.to_string()).unwrap();
            assert_eq!(run(&args), Some(2));
            assert!(!dir.path().join("sub").exists());
        }
    }
}
