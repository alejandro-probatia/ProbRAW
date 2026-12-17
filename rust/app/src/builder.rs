//! Build a camera profile with Argyll. Keep ICC evaluation and the diagnostic
//! least-squares fit distinct. Stage all three outputs before publishing any.
use crate::geometry::{Gemm, openblas};
use crate::{
    cli, develop, profile, publication,
    samples::{self, Use},
    tools,
};
use builder_rs::port::{cache_enabled, cache_key, colprof_args, profile_model};
use color_rs::port::{delta_e76, delta_e2000, lab_to_xyz_d50, summarize, xyz_to_lab_d50};
use qa_rs::port::dump;
use recipe_rs::port::native::load_recipe;
use serde_json::{Value as V, json};
use std::{
    env,
    ffi::OsString,
    fs,
    io::{self, Read, Write},
    path::{Path, PathBuf},
    process::{Command, ExitCode, Stdio},
    time::UNIX_EPOCH,
};
use tempfile::NamedTempFile;

type Row = [f64; 3];
type Matrix = [Row; 3];

struct Chart {
    ids: Vec<V>,
    rgb: Vec<Row>,
    lab: Vec<Row>,
    xyz: Vec<Row>,
}

fn row(value: &V) -> Option<Row> {
    let [a, b, c] = value.as_array()?.as_slice() else {
        return None;
    };
    Some([a.as_f64()?, b.as_f64()?, c.as_f64()?])
}

impl Chart {
    fn read(samples: &V) -> Option<Self> {
        let mut chart = Self {
            ids: vec![],
            rgb: vec![],
            lab: vec![],
            xyz: vec![],
        };
        for p in samples["samples"].as_array()? {
            if p["reference_lab"].is_null() {
                continue;
            }
            let [l, a, b] = row(&p["reference_lab"])?;
            let xyz: Row = lab_to_xyz_d50(l, a, b).ok()?.try_into().ok()?;
            if !xyz.iter().all(|v| v.is_finite()) {
                return None;
            }
            chart.ids.push(p["patch_id"].clone());
            chart.rgb.push(row(&p["measured_rgb"])?);
            chart.lab.push([l, a, b]);
            chart.xyz.push(xyz);
        }
        Some(chart)
    }

    fn report(&self, predicted: &[Row]) -> Option<(V, V)> {
        if self.lab.len() != predicted.len() {
            return None;
        }
        let mut e76 = Vec::new();
        let mut e00 = Vec::new();
        let mut patches = Vec::new();
        for ((id, &lab), &estimate) in self.ids.iter().zip(&self.lab).zip(predicted) {
            let [l, a, b] = estimate;
            let [x, y, z] = lab;
            let v = delta_e76(l, a, b, x, y, z).ok()?;
            let u = delta_e2000(l, a, b, x, y, z).ok()?;
            if !v.is_finite() || !u.is_finite() {
                return None;
            }
            e76.push(v);
            e00.push(u);
            patches.push(json!({"patch_id":id,"delta_e76":v,"delta_e2000":u,"reference_lab":lab,"profile_lab":estimate}));
        }
        let mut summary = json!({});
        for (method, values) in [("76", e76), ("2000", e00)] {
            let stats = summarize(values).ok()?;
            for key in ["mean", "median", "p95", "max"] {
                summary[format!("{key}_delta_e{method}")] = stats[key].clone();
            }
        }
        Some((summary, V::Array(patches)))
    }

    fn measurements(&self) -> String {
        let mut input = String::new();
        for rgb in &self.rgb {
            input.push_str(&rgb.map(profile::coordinate).join(" "));
            input.push('\n');
        }
        input
    }
}

// SciPy OpenBLAS ILP64 as distributed with the NumPy reference environment.
// Layout and transpose enums are C int. All dimensions are signed 64-bit.
pub(crate) type Gelsd = unsafe extern "C" fn(
    i32,
    i64,
    i64,
    i64,
    *mut f64,
    i64,
    *mut f64,
    i64,
    *mut f64,
    f64,
    *mut i64,
) -> i64;
fn fit(chart: &Chart) -> Option<(Matrix, Vec<Row>)> {
    let n = chart.rgb.len();
    if n < 3 || n != chart.xyz.len() {
        return None;
    }
    let m = i64::try_from(n).ok()?;
    let transpose = |rows: &[Row]| {
        (0..3)
            .flat_map(|i| rows.iter().map(move |r| r[i]))
            .collect::<Vec<_>>()
    };
    let mut a = transpose(&chart.rgb);
    let mut b = transpose(&chart.xyz);
    let mut singular = [0.; 3];
    let mut rank = 0i64;
    let mut xyz = vec![[0.; 3]; n];

    let library = openblas()?;
    // SAFETY: The ILP64 symbol names and signatures match the selected ABI.
    // The library remains loaded until both operations complete.
    // SAFETY: Column-major A and B each contain n*3 doubles. The leading
    // dimension n is at least three, so B can hold the 3x3 solution. There
    // are three singular values. No buffers alias. GEMM reads C-contiguous
    // n*3 and 3*3 arrays and writes n*3 doubles to a separate vector.
    let matrix = unsafe {
        let solve = library.get::<Gelsd>(b"scipy_LAPACKE_dgelsd64_\0").ok()?;
        let multiply = library.get::<Gemm>(b"scipy_cblas_dgemm64_\0").ok()?;
        let info = solve(
            102,
            m,
            3,
            3,
            a.as_mut_ptr(),
            m,
            b.as_mut_ptr(),
            m,
            singular.as_mut_ptr(),
            n as f64 * f64::EPSILON,
            &mut rank,
        );
        if info != 0 {
            return None;
        }
        let matrix: Matrix = std::array::from_fn(|r| std::array::from_fn(|c| b[c * n + r]));
        if !matrix.iter().flatten().all(|x| x.is_finite()) {
            return None;
        }
        multiply(
            101,
            111,
            111,
            m,
            3,
            3,
            1.,
            chart.rgb.as_ptr().cast(),
            3,
            matrix.as_ptr().cast(),
            3,
            0.,
            xyz.as_mut_ptr().cast(),
            3,
        );
        matrix
    };
    let lab = xyz
        .into_iter()
        .map(|[x, y, z]| {
            let row: Row = xyz_to_lab_d50(x, y, z).ok()?.try_into().ok()?;
            row.iter().all(|v| v.is_finite()).then_some(row)
        })
        .collect::<Option<Vec<_>>>()?;
    Some((matrix, lab))
}

fn fingerprint(tool: &Path) -> Option<String> {
    let resolved = tool.canonicalize().ok()?;
    let path = resolved.to_str()?;
    #[cfg(windows)]
    let path = path.strip_prefix(r"\\?\").unwrap_or(path);
    let stat = resolved.metadata().ok()?;
    let ns = stat
        .modified()
        .ok()?
        .duration_since(UNIX_EPOCH)
        .ok()?
        .as_nanos();
    Some(format!("{path}|{ns}|{}", stat.len()))
}

fn variable(name: &str) -> String {
    env::var(name).unwrap_or_default()
}

fn cache_file(tool: &Path, args: &[String], description: &str, chart: &Chart) -> Option<PathBuf> {
    let configured = variable("PROBRAW_ARGYLL_CACHE_DIR");
    let home = env::home_dir()?;
    let base = match configured.trim() {
        "" => home.join(".probraw/argyll_cache"),
        "~" => home,
        value if value.starts_with("~/") || (cfg!(windows) && value.starts_with("~\\")) => {
            home.join(&value[2..])
        }
        value if value.starts_with('~') => return None,
        value => PathBuf::from(value),
    };
    let key = cache_key(
        fingerprint(tool)?,
        args.to_vec(),
        chart.rgb.as_flattened().to_vec(),
        chart.lab.as_flattened().to_vec(),
        chart
            .ids
            .iter()
            .map(samples::cgats_id)
            .collect::<Result<_, _>>()
            .ok()?,
        description.into(),
    )
    .ok()?;
    Some(base.join("colprof").join(format!("{key}.icc")))
}

fn internal_ti3(samples: &V) -> Option<String> {
    // The colprof input uses the default descriptor and lacks the optional
    // chart metadata attached by export-cgats. Share the exact data rows.
    let created = cgats_rs::port::utc_stamp(chrono::Utc::now().timestamp_micros()).ok()?;
    let body = cgats_rs::port::render(samples, &created, lab_to_xyz_d50).ok()?;
    let start = body.find("KEYWORD \"DEVICE_CLASS\"")?;
    let mut file = cli::lines(&format!(
        "CTI3\nDESCRIPTOR \"ProbRAW chart samples\"\nORIGINATOR \"ProbRAW\"\nCREATED \"{created}\"\n"
    ));
    file.push_str(&body[start..]);
    Some(file)
}

/// Argyll options supported by the native recipe editor. Text fields
/// consume exactly one argument, never a path for input or output.
fn supported_flags(flags: &[String]) -> bool {
    let mut args = flags.iter();
    while let Some(key) = args.next() {
        match key.as_str() {
            "-ql" | "-qm" | "-qh" | "-qu" | "-as" | "-ag" | "-am" | "-al" | "-ax" | "-u" | "-R"
            | "-v" => {}
            "-D" | "-M" | "-A" | "-C" => {
                let Some(text) = args.next() else {
                    return false;
                };
                if text.is_empty() || text.starts_with('-') || text.contains('\0') {
                    return false;
                }
            }
            _ => return false,
        }
    }
    true
}

fn colprof(args: &[String], dir: &Path, samples: &V) -> Option<Result<Vec<u8>, String>> {
    fs::write(dir.join("camera_profile.ti3"), internal_ti3(samples)?).ok()?;
    let (reader, writer) = io::pipe().ok()?;
    let mut command = Command::new(&args[0]);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000);
    }
    let mut child = command
        .current_dir(dir)
        .args(&args[1..])
        .arg("camera_profile")
        .stdin(Stdio::null())
        .stdout(writer.try_clone().ok()?)
        .stderr(writer)
        .spawn()
        .ok()?;
    drop(command);
    let mut log = Vec::new();
    let bytes = reader.take(16 * 1024 * 1024 + 1).read_to_end(&mut log);
    let status = child.wait().ok()?;
    if bytes.ok()? > 16 * 1024 * 1024 {
        return None;
    }
    let stdout = String::from_utf8(log)
        .ok()?
        .replace("\r\n", "\n")
        .replace('\r', "\n");
    if !status.success() {
        let tail = stdout
            .chars()
            .skip(stdout.chars().count().saturating_sub(500))
            .collect::<String>();
        return Some(Err(format!("colprof retorno {}: {tail}", status.code()?)));
    }
    for filename in ["camera_profile.icc", "camera_profile.icm"] {
        let path = dir.join(filename);
        if path.is_file() {
            return Some(Ok(fs::read(path).ok()?));
        }
    }
    Some(Err("colprof no produjo fichero .icc/.icm".into()))
}

fn stage(path: &Path, data: &[u8]) -> io::Result<NamedTempFile> {
    let parent = path
        .parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or(Path::new("."));
    fs::create_dir_all(parent)?;
    let mut file = NamedTempFile::new_in(parent)?;
    file.write_all(data)?;
    file.flush()?;
    Ok(file)
}

// An existing triplet is reusable only when the two JSON documents describe
// one another and the selected ICC. No unrelated destination is claimed.
pub(crate) type ProfileFiles = std::collections::HashMap<PathBuf, publication::Previous>;

pub(crate) fn profile_files(out: &Path, report: &Path) -> Option<ProfileFiles> {
    let side = out.with_extension("profile.json");
    let mut files = ProfileFiles::new();
    for path in [out, side.as_path(), report] {
        let key = publication::key(path)?;
        if files.insert(key, publication::snapshot(path)?).is_some() {
            return None;
        }
    }
    if files.values().all(Option::is_none) {
        return Some(files);
    }
    let bytes = |path: &Path| files.get(&publication::key(path)?)?.as_deref();
    let icc = bytes(out)?;
    if icc.len() < 128 || &icc[36..40] != b"acsp" {
        return None;
    }
    let document: V = serde_json::from_slice(bytes(report)?).ok()?;
    let metadata: V = serde_json::from_slice(bytes(&side)?).ok()?;
    if document["metadata"] != metadata
        || !metadata["algorithm_version"].is_string()
        || !metadata["recipe"].is_object()
        || !metadata["chart_name"].is_string()
        || !document["patch_errors"].is_array()
        || !document["error_summary"].is_object()
    {
        return None;
    }
    for (field, path) in [("output_icc", out), ("output_profile_json", side.as_path())] {
        if publication::key(Path::new(document[field].as_str()?))? != publication::key(path)? {
            return None;
        }
    }
    Some(files)
}

fn publish(files: [(&Path, &[u8]); 3], mut previous: ProfileFiles) -> io::Result<()> {
    let mut staged = vec![];
    for (path, data) in files {
        let key =
            publication::key(path).ok_or_else(|| io::Error::other("Ruta de perfil no válida"))?;
        let old = previous
            .remove(&key)
            .ok_or_else(|| io::Error::other("Ruta de perfil inesperada"))?;
        staged.push(publication::Staged::from_file(
            stage(path, data)?,
            path,
            old,
        ));
    }
    publication::publish(staged)
}

/// An evaluated profile. Its public paths refer to the requested outputs, even
/// while the profile is private to a longer session calibration.
pub(crate) struct Prepared {
    pub(crate) icc: Vec<u8>,
    pub(crate) report: V,
    cache_file: Option<PathBuf>,
}

impl Prepared {
    pub(crate) fn cache(&self) {
        if let Some(path) = &self.cache_file
            && let Ok(file) = stage(path, &self.icc)
        {
            let _ = file.persist(path);
        }
    }
}

pub(crate) fn prepare(
    samples: &V,
    recipe: &V,
    out: &Path,
    args: &[OsString],
) -> Option<Result<Prepared, String>> {
    let side = out.with_extension("profile.json");
    // The common parser normalizes paths. Camera and lens strings may contain
    // a slash (e.g. f/2.8) and must retain their original spelling on Windows.
    let label = |key: &str| {
        args.iter().enumerate().rev().find_map(|(i, arg)| {
            let s = arg.to_str()?;
            if s == key {
                args.get(i + 1)?.to_str()
            } else {
                s.strip_prefix(key)?.strip_prefix('=')
            }
        })
    };
    let chart = Chart::read(samples)?;
    if chart.ids.is_empty() {
        return Some(Err(
            "No hay parches con reference_lab para construir/validar perfil".into(),
        ));
    }
    let engine = recipe["profile_engine"].as_str()?;
    if !engine.is_empty() && !engine.eq_ignore_ascii_case("argyll") {
        return Some(Err(format!(
            "profile_engine no soportado: {engine}. Este proyecto usa exclusivamente ArgyllCMS ('argyll')."
        )));
    }
    let cgats = match samples::for_cgats(samples.clone()) {
        Ok(v) => v,
        Err(e) => return Some(Err(e)),
    };
    let Some(tool) = tools::external_tool_path("colprof") else {
        return Some(Err("colprof no esta en PATH".into()));
    };
    let lookup =
        tools::external_tool_path("xicclu").or_else(|| tools::external_tool_path("icclu"))?;
    let given = match &recipe["argyll_colprof_args"] {
        V::Null => vec![],
        V::Array(args) => args
            .iter()
            .map(|s| Some(s.as_str()?.to_owned()))
            .collect::<Option<Vec<_>>>()?,
        _ => return None,
    };
    let flags = colprof_args(&given, &variable("ICC_ARGYLL_COLPROF_ARGS"));
    if !supported_flags(&flags) {
        return None;
    }
    let model = profile_model(flags.clone(), String::new()).ok()?;
    let flag = (!model[1].is_empty()).then_some(&model[1]);
    let description = format!(
        "ProbRAW {} {}",
        cgats["chart_name"].as_str()?,
        cgats["chart_version"].as_str()?
    );
    let mut argv = vec![
        tool.to_str()?.to_owned(),
        "-v".into(),
        "-D".into(),
        description.clone(),
    ];
    argv.extend(flags);
    let cache = if cache_enabled(variable("PROBRAW_ARGYLL_COLPROF_CACHE")).ok()? {
        Some(cache_file(&tool, &argv, &description, &chart)?)
    } else {
        None
    };
    let (matrix, diagnostic) = crate::geometry::least_squares(|| fit(&chart))?;
    let (d_summary, d_errors) = chart.report(&diagnostic)?;
    let temp = tempfile::Builder::new()
        .prefix("probraw_argyll_")
        .tempdir()
        .ok()?;
    let cached = cache
        .as_ref()
        .and_then(|p| fs::read(p).ok())
        .filter(|b| b.len() >= 128);
    let generate = cached.is_none();
    let payload = match cached {
        Some(b) => b,
        None => match colprof(&argv, temp.path(), &cgats)? {
            Ok(b) => b,
            Err(e) => return Some(Err(e)),
        },
    };
    let staged = temp.path().join("evaluated.icc");
    fs::write(&staged, &payload).ok()?;
    let predicted = profile::lookup(&lookup, &staged, chart.measurements())?.ok()?;
    let (summary, errors) = chart.report(&predicted)?;
    let metadata = json!({
        "camera_model":label("--camera"),"lens_model":label("--lens"),
        "illuminant":samples["illuminant"],"chart_name":samples["chart_name"],"chart_version":samples["chart_version"],
        "algorithm_version":env!("CARGO_PKG_VERSION"),"profile_engine_requested":"argyll","profile_engine_used":"argyll",
        "engine_warning":null,"profile_model":model[0],"argyll_profile_model_flag":flag,"recipe":recipe,
        "matrix_camera_to_xyz":matrix,"trc_gamma":1.0,
        "diagnostic_matrix_error_summary":d_summary,"diagnostic_matrix_patch_errors":d_errors,"error_summary":summary
    });
    let result = json!({"output_icc":out,"output_profile_json":side,"model":model[0],"matrix_camera_to_xyz":matrix,
                      "trc_gamma":1.0,"error_summary":summary,"patch_errors":errors,"metadata":metadata});
    Some(Ok(Prepared {
        icc: payload,
        report: result,
        cache_file: cache.filter(|_| generate),
    }))
}

pub fn run(args: &[OsString]) -> Option<ExitCode> {
    let (src, options) = cli::files(
        args,
        &["--recipe", "--out", "--report", "--camera", "--lens"],
        &[],
    )?;
    let out = options.get("--out")?;
    let report = options.get("--report")?;
    let recipe_path = options.get("--recipe")?;
    let side = out.with_extension("profile.json");
    if !src.try_exists().ok()? {
        return Some(develop::missing(&src));
    }
    let samples = match samples::read(&src, Use::Profile) {
        Ok(data) => data,
        Err(message) => return Some(cli::error(&message)),
    };
    if !recipe_path.try_exists().ok()? {
        return Some(develop::missing(recipe_path));
    }
    let recipe = match load_recipe(recipe_path) {
        Ok(recipe) => recipe,
        Err(message) => return Some(cli::error(&message)),
    };
    let Some(previous) = profile_files(out, report) else {
        return Some(cli::error(
            "No se puede guardar el perfil ICC. Compruebe los destinos del perfil, sus metadatos y el informe.",
        ));
    };
    let output = match prepare(&samples, &recipe, out, args)? {
        Ok(output) => output,
        Err(reason) => return Some(cli::error(&reason)),
    };
    let result = &output.report;
    let metadata = &result["metadata"];
    let payload = &output.icc;
    let text = dump(result);
    if let Err(e) = publish(
        [
            (out, payload),
            (&side, dump(metadata).as_bytes()),
            (report, text.as_bytes()),
        ],
        previous,
    ) {
        return Some(cli::error(&e.to_string()));
    }
    output.cache();
    print!("{text}{}", cli::lines("\n"));
    Some(ExitCode::SUCCESS)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn collision_during_publication_preserves_existing_contents() {
        let work = tempfile::tempdir().unwrap();
        let a = work.path().join("camera.icc");
        let b = work.path().join("camera.profile.json");
        let c = work.path().join("report.json");
        let previous = profile_files(&a, &c).unwrap();
        fs::write(&c, b"original").unwrap();
        assert!(profile_files(&a, &c).is_none());
        assert!(publish([(&a, b"icc"), (&b, b"metadata"), (&c, b"result")], previous).is_err());
        assert_eq!(fs::read(&c).unwrap(), b"original");
        assert!(!a.exists() && !b.exists());
        assert_eq!(fs::read_dir(work.path()).unwrap().count(), 1);
    }

    #[test]
    fn internal_cgats_uses_plain_chart_descriptor() {
        let sample = json!({"chart_name":"Test", "chart_version":"1", "illuminant":"D50",
            "samples":[{"patch_id":"P01","reference_lab":[0,0,0],"measured_rgb":[0.1,0.2,0.3]}]});
        let file = internal_ti3(&sample).unwrap();
        assert!(file.contains("DESCRIPTOR \"ProbRAW chart samples\""));
        assert!(!file.contains("CHART_VERSION"));
        assert!(file.contains("P01 0.000000 0.000000 0.000000 10.000000 20.000000 30.000000"));
    }
}

#[cfg(test)]
mod profile_arguments {
    use super::*;
    #[test]
    fn text_cannot_consume_another_option_or_set_the_destination() {
        let ok = |flags: &[&str]| {
            supported_flags(&flags.iter().map(|s| s.to_string()).collect::<Vec<_>>())
        };
        assert!(ok(&["-qm", "-al", "-D", "Perfil Museo", "-u", "-R"]));
        assert!(ok(&[
            "-ql", "-am", "-C", "ProbRAW", "-A", "Marca", "-M", "Cámara"
        ]));
        assert!(!ok(&["-D", "-R"]));
        assert!(!ok(&["-M"]));
        assert!(!ok(&["-D", "nombre", "otra_salida"]));
    }
}
