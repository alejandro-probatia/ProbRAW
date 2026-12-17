//! ICC validation. Pass measured RGB through Argyll's relative colorimetric
//! lookup and keep the Python patch order for both delta-E reductions.
use crate::{
    cli, develop,
    samples::{self, Use},
};
use color_rs::port::{delta_e76, delta_e2000, summarize};
use serde_json::{Value as V, json};
use std::{
    ffi::OsString,
    io::Write,
    path::Path,
    process::{Command, ExitCode, Stdio},
};

/// CPython formats each device coordinate with ten significant digits.
pub(crate) fn coordinate(value: f64) -> String {
    if value == 0. {
        return if value.is_sign_negative() {
            "-0".into()
        } else {
            "0".into()
        };
    }
    let scientific = format!("{value:.9e}");
    let Some((mantissa, exponent)) = scientific.split_once('e') else {
        return scientific;
    };
    let Ok(power) = exponent.parse::<i32>() else {
        return scientific;
    };
    let trim = |s: &str| s.trim_end_matches('0').trim_end_matches('.').to_owned();
    if !(-4..10).contains(&power) {
        return format!("{}e{power:+03}", trim(mantissa));
    }
    if power == 9 {
        return format!("{value:.0}");
    }
    trim(&format!("{value:.digits$}", digits = (9 - power) as usize))
}

fn triplet(value: &V) -> Option<[f64; 3]> {
    let [a, b, c] = value.as_array()?.as_slice() else {
        return None;
    };
    Some([a.as_f64()?, b.as_f64()?, c.as_f64()?])
}

pub(crate) fn lookup(
    tool: &Path,
    profile: &Path,
    input: String,
) -> Option<Result<Vec<[f64; 3]>, String>> {
    let mut command = Command::new(tool);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000);
    }
    let mut child = command
        .args(["-v0", "-ff", "-ir", "-pl"])
        .arg(profile)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .ok()?;
    let mut pipe = child.stdin.take()?;
    let writer = std::thread::spawn(move || pipe.write_all(input.as_bytes()));
    let output = child.wait_with_output().ok()?;
    let written = writer.join().ok()?;
    if !output.status.success() {
        let bytes = if output.stderr.is_empty() {
            output.stdout
        } else {
            output.stderr
        };
        let detail = String::from_utf8(bytes)
            .ok()?
            .replace("\r\n", "\n")
            .replace('\r', "\n");
        let tail = detail
            .chars()
            .skip(detail.chars().count().saturating_sub(500))
            .collect::<String>();
        return Some(Err(format!(
            "Fallo validando ICC con {}: {tail}",
            tool.file_name()?.to_str()?
        )));
    }
    written.ok()?;
    let mut rows = Vec::new();
    for line in String::from_utf8(output.stdout).ok()?.split(['\r', '\n']) {
        let mut fields = line.split_whitespace();
        let (Some(l), Some(a), Some(b)) = (fields.next(), fields.next(), fields.next()) else {
            continue;
        };
        let [Ok(l), Ok(a), Ok(b)] = [l, a, b].map(str::parse::<f64>) else {
            return Some(Err(format!(
                "Salida inesperada de {}: {}",
                tool.file_name()?.to_str()?,
                line.trim()
            )));
        };
        if ![l, a, b].iter().all(|n| n.is_finite()) {
            return None;
        }
        rows.push([l, a, b]);
    }
    Some(Ok(rows))
}

/// The finalized ICC may still be staged while the session is validated.
pub(crate) fn validate(data: &V, physical: &Path, profile: &Path) -> Option<Result<V, String>> {
    let mut input = String::new();
    let mut reference = Vec::new();
    for row in data["samples"].as_array()? {
        if row["reference_lab"].is_null() {
            continue;
        }
        reference.push((&row["patch_id"], triplet(&row["reference_lab"])?));
        let rgb = triplet(&row["measured_rgb"])?;
        input.push_str(&rgb.map(coordinate).join(" "));
        input.push('\n');
    }
    if reference.is_empty() {
        return Some(Err(
            "No hay parches con reference_lab para construir/validar perfil".into(),
        ));
    }
    let Some(tool) = crate::tools::external_tool_path("xicclu")
        .or_else(|| crate::tools::external_tool_path("icclu"))
    else {
        return Some(Err(
            "No se puede validar ICC: 'xicclu'/'icclu' no esta disponible en PATH.".into(),
        ));
    };
    let predicted = match lookup(&tool, physical, input)? {
        Ok(rgb) => rgb,
        Err(e) => return Some(Err(e)),
    };
    if predicted.len() != reference.len() {
        return Some(Err(format!(
            "{} devolvio {} muestras Lab para {} entradas RGB",
            tool.file_name()?.to_str()?,
            predicted.len(),
            reference.len()
        )));
    }
    let mut de76 = Vec::new();
    let mut de00 = Vec::new();
    let mut errors = Vec::new();
    for ((id, lab), estimate) in reference.into_iter().zip(predicted) {
        let [l, a, b] = estimate;
        let [x, y, z] = lab;
        let v = delta_e76(l, a, b, x, y, z).ok()?;
        let u = delta_e2000(l, a, b, x, y, z).ok()?;
        if !v.is_finite() || !u.is_finite() {
            return None;
        }
        de76.push(v);
        de00.push(u);
        errors.push(json!({"patch_id":id,"delta_e76":v,"delta_e2000":u,"reference_lab":lab,"profile_lab":estimate}));
    }
    let mut summary = json!({});
    for (method, values) in [("76", de76), ("2000", de00)] {
        let stats = summarize(values).ok()?;
        for key in ["mean", "median", "p95", "max"] {
            summary[format!("{key}_delta_e{method}")] = stats[key].clone();
        }
    }
    let result = json!({"profile_path":profile,"error_summary":summary,"patch_errors":errors});
    Some(Ok(result))
}

pub fn run(args: &[OsString]) -> Option<ExitCode> {
    let (src, options) = cli::files(args, &["--profile", "--out"], &[])?;
    let profile = options.get("--profile")?;
    let report = options.get("--out")?;
    if !src.try_exists().ok()? {
        return Some(develop::missing(&src));
    }
    let data = match samples::read(&src, Use::Profile) {
        Ok(data) => data,
        Err(message) => return Some(cli::error(&message)),
    };
    if !profile.try_exists().ok()? {
        return Some(cli::error(&format!(
            "No existe perfil ICC: {}",
            profile.display()
        )));
    }
    let result = match validate(&data, profile, profile)? {
        Ok(report) => report,
        Err(message) => return Some(cli::error(&message)),
    };
    Some(cli::json_report(&result, Some(report), ExitCode::SUCCESS))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn device_coordinates() {
        for (n, text) in [
            (0.0, "0"),
            (-0.0, "-0"),
            (1e-5, "1e-05"),
            (1e-4, "0.0001"),
            (0.234567891278, "0.2345678913"),
            (1e10, "1e+10"),
            (10.0, "10"),
        ] {
            assert_eq!(coordinate(n), text);
        }
    }
}
