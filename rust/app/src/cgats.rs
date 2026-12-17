//! Native export-cgats command. The file contains a UTC instant from the host.
use crate::samples::{self, Use};
use cgats_rs::port::{render, utc_stamp};
use chrono::Utc;
use color_rs::port::lab_to_xyz_d50;
use qa_rs::port::{dump, os_error};
use serde_json::{Value, json};
use std::{
    ffi::OsString,
    fs, io,
    path::{Component, Path, PathBuf},
};

const EOL: &str = if cfg!(windows) { "\r\n" } else { "\n" };

fn parse(args: &[OsString]) -> Option<(&Path, PathBuf)> {
    let (mut src, mut dest) = (None, None);
    let mut options = true;
    let mut iter = args.iter();
    while let Some(word) = iter.next() {
        let s = word.to_str()?;
        if options && s == "--" {
            options = false;
        } else if options && s.starts_with('-') && s != "-" {
            let (opt, arg) = s.split_once('=').map_or((s, None), |(k, v)| (k, Some(v)));
            if !matches!(opt, "--out" | "--ou" | "--o") {
                return None;
            }
            let val = match arg {
                Some(v) => v,
                None => {
                    let v = iter.next()?.to_str()?;
                    if v.starts_with('-') && v != "-" {
                        return None;
                    }
                    v
                }
            };
            dest = Some(
                Path::new(val)
                    .components()
                    .filter(|c| *c != Component::CurDir)
                    .collect(),
            );
        } else if src.replace(Path::new(s)).is_some() {
            return None;
        }
    }
    Some((src?, dest?))
}

fn write_error(path: &Path, error: io::Error) -> Option<u8> {
    let payload = serde_json::from_str::<Value>(&os_error(path, error)).unwrap_or_default();
    let msg = payload["$error"]["message"].as_str().unwrap_or("I/O error");
    eprint!("ERROR: {msg}{EOL}");
    Some(2)
}

/// None leaves the request to argparse and the Python implementation.
/// This decision is final before creating a directory or writing the file.
pub fn run(args: &[OsString]) -> Option<u8> {
    let (src, dest) = parse(args)?;
    let samples = match samples::read(src, Use::Profile).and_then(samples::for_cgats) {
        Ok(v) => v,
        Err(msg) => {
            crate::cli::error(&msg);
            return Some(2);
        }
    };
    let created = utc_stamp(Utc::now().timestamp_micros()).ok()?;
    let output = match render(&samples, &created, lab_to_xyz_d50) {
        Ok(v) => v,
        Err(e) => {
            let msg = e.strip_prefix("RuntimeError: ").unwrap_or(&e);
            eprint!("ERROR: {msg}{EOL}");
            return Some(2);
        }
    };
    if dest.is_dir() {
        crate::cli::directory_error(&dest);
        return Some(2);
    }
    let Some(previous) = crate::publication::snapshot(&dest) else {
        return write_error(&dest, io::ErrorKind::PermissionDenied.into());
    };
    let parent = dest
        .parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or(Path::new("."));
    if let Err(e) = fs::create_dir_all(parent) {
        return write_error(parent, e);
    }
    if let Err(e) = crate::publication::Staged::write(parent, &dest, output.as_bytes(), previous)
        .and_then(|file| crate::publication::publish(vec![file]))
    {
        return write_error(&dest, e);
    }
    let report = dump(&json!({"output_cgats":dest}));
    print!("{report}{EOL}");
    Some(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn export_real_d50_to_a_nested_path() {
        let dir = tempfile::tempdir().unwrap();
        let src = dir.path().join("samples.json");
        let output = dir.path().join("sub").join("carta.ti3");
        let payload = json!({
            "chart_name":"Test", "chart_version":"1", "illuminant":"D50",
            "samples":[{
                "patch_id":"P01", "reference_lab":[50.1234567,-1.2,3.4],
                "measured_rgb":[0.1,0.2,0.3],"reference_rgb":null,
                "excluded_pixel_ratio":0,"saturated_pixel_ratio":0
            }]
        });
        fs::write(&src, payload.to_string()).unwrap();
        let args = [
            "--out".into(),
            output.clone().into_os_string(),
            src.into_os_string(),
        ];
        assert_eq!(run(&args), Some(0));
        let text = fs::read_to_string(output).unwrap();
        assert!(text.contains("P01 17.636231 18.522205 13.955796 10.000000 20.000000 30.000000"));
        assert!(text.contains("SAMPLING_STRATEGY \"trimmed_mean\""));
        assert!(text.contains("+00:00\""));
    }

    #[test]
    fn sample_errors_preserve_new_and_existing_outputs() {
        let dir = tempfile::tempdir().unwrap();
        let src = dir.path().join("samples.json");
        let output = dir.path().join("export.ti3");
        let args = [
            src.clone().into_os_string(),
            "--out".into(),
            output.clone().into_os_string(),
        ];
        fs::write(
            &src,
            r#"{"chart_name":"Test","chart_version":"1","illuminant":"D50","samples":[]}"#,
        )
        .unwrap();
        assert_eq!(run(&args), Some(2));
        assert!(!output.exists());
        fs::write(&src, "{}").unwrap();
        assert_eq!(run(&args), Some(2));
        assert!(!output.exists());
        fs::write(&output, b"original").unwrap();
        let mut data = json!({"chart_name":"Test","chart_version":"1","illuminant":"D50",
            "samples":[{"patch_id":"P01","reference_lab":[50,0,0],"measured_rgb":[0,0,1],
                        "reference_rgb":null,"excluded_pixel_ratio":0,"saturated_pixel_ratio":0}]});
        for id in ["A\nB", "P\r2", "P\0", "Grís"] {
            data["samples"][0]["patch_id"] = json!(id);
            fs::write(&src, data.to_string()).unwrap();
            assert_eq!(run(&args), Some(2));
            assert_eq!(fs::read(&output).unwrap(), b"original");
        }
        data["samples"][0]["patch_id"] = json!("P01");
        data["chart_name"] = json!("Carta\nEND_DATA");
        fs::write(&src, data.to_string()).unwrap();
        assert_eq!(run(&args), Some(2));
        assert_eq!(fs::read(&output).unwrap(), b"original");
    }
}
