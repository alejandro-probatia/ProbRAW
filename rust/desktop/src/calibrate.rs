//! Single-exposure RAW chart, manual or automatic. A fallback grid requires opt-in.
use crate::{delivery::invoke, editor::native_cli, photo::is_raw};
use core_rs::port::sha256_file;
use recipe_rs::port::native;
use serde_json::{Value, json};
use std::{
    fs,
    path::{Path, PathBuf},
};
type Result<T> = std::result::Result<T, String>;

pub struct ChartJob {
    pub input: PathBuf,
    pub output: PathBuf,
    pub catalogue: PathBuf,
    pub corners: Vec<f64>,
    pub it8: bool,
    pub minimum: f64,
    pub fallback: bool,
    pub base: Value,
}
fn accept(samples: &Value, count: usize) -> Result<()> {
    let entries = samples["samples"]
        .as_array()
        .ok_or("Muestreo sin resultados")?;
    if entries.len() != count || count < 6 {
        return Err("Los parches no coinciden con la referencia".into());
    }
    for row in entries {
        let id = row["patch_id"].as_str().ok_or("Parche sin identificador")?;
        let neutral = matches!(id, "P19" | "P20" | "P21" | "P22" | "P23" | "P24");
        let limit = if neutral { 0.02 } else { 0.20 };
        if row["saturated_pixel_ratio"]
            .as_f64()
            .is_none_or(|v| v > limit)
        {
            return Err(format!(
                "Parche {id} saturado. Revise la exposición y la posición de la carta."
            ));
        }
        if row["reference_lab"].as_array().is_none_or(|a| a.len() != 3) {
            return Err(format!("El parche {id} no tiene referencia Lab."));
        }
    }
    Ok(())
}

impl ChartJob {
    pub fn run(self) -> Result<Value> {
        if !is_raw(&self.input) {
            return Err("Seleccione un RAW o DNG original con carta".into());
        }
        if (!self.corners.is_empty() && self.corners.len() != 8)
            || !self.corners.iter().all(|v| v.is_finite() && *v >= 0.)
        {
            return Err("Marque cuatro esquinas de la carta antes de generar el perfil.".into());
        }
        let ext = self
            .output
            .extension()
            .and_then(|s| s.to_str())
            .unwrap_or_default()
            .to_lowercase();
        if !matches!(ext.as_str(), "icc" | "icm") || !self.output.is_absolute() {
            return Err("Indique una ruta absoluta de perfil .icc o .icm".into());
        }
        if self.output.exists() || self.output.with_extension("profile.json").exists() {
            return Err("El perfil ya existe. Elija otro nombre para conservarlo.".into());
        }
        let work = self.output.with_extension("mediciones");
        fs::create_dir_all(work.parent().ok_or("Carpeta de perfiles no válida")?)
            .map_err(|e| e.to_string())?;
        fs::create_dir(&work)
            .map_err(|e| format!("Elija un nombre nuevo para las mediciones · {e}"))?;
        let original_hash = sha256_file(&self.input).map_err(|e| e.to_string())?;
        let reference = work.join("referencia.json");
        if self.catalogue.as_os_str().is_empty() {
            fs::write(&reference,include_bytes!("../../../src/probraw/resources/references/colorchecker24_colorchecker2005_d50.json")).map_err(|e|e.to_string())?;
        } else {
            fs::copy(&self.catalogue, &reference).map_err(|e| e.to_string())?;
        }
        let catalogue: Value =
            serde_json::from_slice(&fs::read(&reference).map_err(|e| e.to_string())?)
                .map_err(|e| e.to_string())?;
        let count = catalogue["patches"]
            .as_array()
            .ok_or("No hay parches en la referencia")?
            .len();
        let mut base = native::defaults();
        for key in [
            "demosaic_algorithm",
            "four_color_rgb",
            "demosaic_edge_quality",
            "false_color_suppression_steps",
            "black_level_mode",
            "sampling_strategy",
            "sampling_trim_percent",
            "sampling_reject_saturated",
            "argyll_colprof_args",
        ] {
            base[key] = self.base[key].clone();
        }
        base["chart_reference"] = json!(catalogue["chart_name"]);
        let recipe = work.join("receta.json");
        native::save_recipe(&base, &recipe)?;
        let initial = work.join("lineal.tiff");
        let develop = |settings: &Path, dest: &Path| {
            invoke(
                native_cli()?
                    .arg("develop")
                    .arg(&self.input)
                    .arg("--recipe")
                    .arg(settings)
                    .arg("--out")
                    .arg(dest),
            )
        };
        develop(&recipe, &initial)?;
        let geometry = work.join("esquinas.json");
        let points = self
            .corners
            .chunks_exact(2)
            .map(|p| format!("{},{}", p[0], p[1]));
        let mut detect = native_cli()?;
        detect
            .arg("detect-chart")
            .arg(&initial)
            .arg("--out")
            .arg(&geometry)
            .arg("--chart-type")
            .arg(if self.it8 { "it8" } else { "colorchecker24" });
        if !self.corners.is_empty() {
            detect.arg("--manual-corners").args(points);
        }
        let detected = invoke(&mut detect)?;
        if detected["detection_mode"] == "fallback" && !self.fallback {
            return Err("La detección automática solo encontró una rejilla de respaldo. Marque cuatro esquinas o habilite el respaldo.".into());
        }
        if detected["confidence_score"]
            .as_f64()
            .is_none_or(|v| v < self.minimum)
        {
            return Err("La carta no alcanza la confianza seleccionada".into());
        }
        let sample = |image: &Path, settings: &Path, dest: &Path| {
            let result = invoke(
                native_cli()?
                    .arg("sample-chart")
                    .arg(image)
                    .arg("--detection")
                    .arg(&geometry)
                    .arg("--reference")
                    .arg(&reference)
                    .arg("--recipe")
                    .arg(settings)
                    .arg("--out")
                    .arg(dest),
            )?;
            accept(&result, count)
        };
        let patches = work.join("muestras.json");
        sample(&initial, &recipe, &patches)?;
        let calibrated = work.join("calibrada.json");
        invoke(
            native_cli()?
                .arg("build-develop-profile")
                .arg(&patches)
                .arg("--recipe")
                .arg(&recipe)
                .arg("--out")
                .arg(work.join("revelado.json"))
                .arg("--calibrated-recipe")
                .arg(&calibrated),
        )?;
        let measured = work.join("calibrada.tiff");
        develop(&calibrated, &measured)?;
        let final_samples = work.join("muestras_calibradas.json");
        sample(&measured, &calibrated, &final_samples)?;
        if sha256_file(&self.input).map_err(|e| e.to_string())? != original_hash {
            return Err("El original cambió durante el perfilado.".into());
        }
        let report = work.join("informe.json");
        // Keep the candidate private to the measurements until the training
        // residuals pass the application's existing thresholds.
        let candidate = work.join("candidato.icc");
        let result = invoke(
            native_cli()?
                .arg("build-profile")
                .arg(&final_samples)
                .arg("--recipe")
                .arg(&calibrated)
                .arg("--out")
                .arg(&candidate)
                .arg("--report")
                .arg(&report),
        )?;
        let stats = &result["error_summary"];
        let mean = stats["mean_delta_e2000"]
            .as_f64()
            .ok_or("Falta la media ΔE00")?;
        let max = stats["max_delta_e2000"]
            .as_f64()
            .ok_or("Falta el máximo ΔE00")?;
        let ok = mean <= 5.0 && max <= 10.0;
        let summary = json!({"source":self.input,"source_sha256":original_hash,"reference_sha256":sha256_file(&reference).map_err(|e|e.to_string())?,
            "output_icc":self.output,"icc_sha256":sha256_file(&candidate).map_err(|e|e.to_string())?,
            "recipe":calibrated,"report":report,"mean_delta_e2000":mean,"max_delta_e2000":max,
            "training_accepted":ok,"independent_validation":false});
        fs::write(
            work.join("control.json"),
            qa_rs::port::dump_unicode(&summary),
        )
        .map_err(|e| e.to_string())?;
        if !ok {
            return Err(format!(
                "Perfil rechazado · ΔE00 medio {mean:.3}, máximo {max:.3}. Revise {}",
                report.display()
            ));
        }
        lcms2::Profile::new_file(&candidate).map_err(|e| e.to_string())?;
        let publish = |p: &Path, to: &Path| -> Result<()> {
            let mut f = tempfile::NamedTempFile::new_in(work.parent().unwrap())
                .map_err(|e| e.to_string())?;
            std::io::copy(&mut fs::File::open(p).map_err(|e| e.to_string())?, &mut f)
                .map_err(|e| e.to_string())?;
            f.persist_noclobber(to).map_err(|e| e.to_string())?;
            Ok(())
        };
        let side = self.output.with_extension("profile.json");
        publish(&candidate.with_extension("profile.json"), &side)?;
        if let Err(e) = publish(&candidate, &self.output) {
            let _ = fs::remove_file(side);
            return Err(e);
        }
        Ok(summary)
    }
}

pub fn flags(options: &crate::ffi::ProfileSetup) -> Result<Value> {
    if !matches!(
        options.model.as_str(),
        "-al" | "-ax" | "-as" | "-am" | "-ag"
    ) || !matches!(options.quality.as_str(), "l" | "m" | "h" | "u")
        || !(0.0..=1.0).contains(&options.minimum)
    {
        return Err("Opciones de perfil no válidas".into());
    }
    let mut args = vec![format!("-q{}", options.quality), options.model.clone()];
    let extra =
        shlex::split(&options.extra).ok_or("Revise las comillas de los argumentos de colprof")?;
    let mut params = extra.iter();
    while let Some(p) = params.next() {
        match p.as_str() {
            "-v" | "-u" | "-R" => {}
            "-D" | "-M" | "-A" | "-C" => {
                let value = params
                    .next()
                    .ok_or("Falta el texto de los metadatos de colprof")?;
                if value.is_empty() || value.starts_with('-') || value.contains('\0') {
                    return Err("Valor de metadatos de colprof no válido".into());
                }
            }
            _ => {
                return Err(format!(
                    "Argumento de colprof no disponible en el motor nativo: {p}"
                ));
            }
        }
    }
    args.extend(extra);
    for flag in ["-u", "-R"] {
        if !args.iter().any(|a| a == flag) {
            args.push(flag.to_owned());
        }
    }
    Ok(json!(args))
}

/// Keep all three results private until detection has finished. The sidecar
/// and source file stay read-only. Publish the JSON after both companions.
pub fn manual(
    input: &Path,
    recipe: &Value,
    output: &Path,
    points: Vec<f64>,
    it8: bool,
) -> Result<Value> {
    if !output.is_absolute()
        || !output
            .extension()
            .is_some_and(|s| s.eq_ignore_ascii_case("json"))
    {
        return Err("Seleccione un archivo JSON de destino".into());
    }
    let target = output.with_extension("developed.tiff");
    let overlay = output.with_extension("overlay.png");
    let paths = [target.as_path(), overlay.as_path(), output];
    if paths.iter().any(|p| p.exists() || p.is_symlink()) {
        return Err("La detección o sus imágenes ya existen. Elija otro nombre.".into());
    }
    let dir = output.parent().ok_or("Directorio no válido")?;
    fs::create_dir_all(dir).map_err(|e| e.to_string())?;
    let tmp = tempfile::tempdir_in(dir).map_err(|e| e.to_string())?;
    let files = paths.map(|p| tmp.path().join(p.file_name().unwrap()));
    let settings = tmp.path().join("recipe.json");
    // Manual chart detection is performed in camera RGB, independently
    // of the profile applied to the monitor preview.
    let mut scene = recipe.clone();
    scene["output_space"] = json!("scene_linear_camera_rgb");
    native::save_recipe(&scene, &settings)?;
    let linear = tmp.path().join("linear.tiff");
    let source = sha256_file(input).map_err(|e| e.to_string())?;
    let developed = invoke(
        native_cli()?
            .arg("develop")
            .arg(input)
            .arg("--recipe")
            .arg(&settings)
            .arg("--out")
            .arg(&files[0])
            .arg("--audit-linear")
            .arg(&linear),
    )?;
    let raster = developed["develop"]["output_tiff"]
        .as_str()
        .map(PathBuf::from)
        .unwrap_or_else(|| files[0].clone());
    if !raster.is_file() || raster.parent() != Some(tmp.path()) {
        return Err("Revelado incompleto".into());
    }
    // The overlay is drawn on the floating-point rendering. Reading back
    // the final 16-bit TIFF can change sRGB display codes at quantization edges.
    // The camera audit retains the original 16-bit samples from LibRaw.
    let preview = tmp.path().join("render.tiff");
    {
        let options = crate::ffi::Settings::from_recipe(&scene)?;
        let gain = 2_f64.powf(options.exposure) as f32;
        let curve = options.curve();
        let mut pixels = core_rs::port::read_tiff(&linear)?;
        for v in &mut pixels.rgb {
            *v = core_rs::port::render_sample(*v, gain, curve);
        }
        let f = fs::File::create(&preview).map_err(|e| e.to_string())?;
        let mut encoder = tiff::encoder::TiffEncoder::new(f).map_err(|e| e.to_string())?;
        encoder
            .write_image::<tiff::encoder::colortype::RGB32Float>(
                pixels.width,
                pixels.height,
                &pixels.rgb,
            )
            .map_err(|e| e.to_string())?;
    }
    let detection = invoke(
        native_cli()?
            .arg("detect-chart")
            .arg(&preview)
            .arg("--out")
            .arg(&files[2])
            .arg("--preview")
            .arg(&files[1])
            .arg("--chart-type")
            .arg(if it8 { "it8" } else { "colorchecker24" })
            .arg("--manual-corners")
            .args(points.chunks_exact(2).map(|p| format!("{},{}", p[0], p[1]))),
    )?;
    if sha256_file(input).map_err(|e| e.to_string())? != source {
        return Err("El RAW cambió durante la detección".into());
    }
    for (i, p) in [raster.as_path(), &files[1], &files[2]]
        .into_iter()
        .enumerate()
    {
        if let Err(e) = fs::hard_link(p, paths[i]) {
            for file in &paths[..i] {
                let _ = fs::remove_file(file);
            }
            return Err(e.to_string());
        }
    }
    Ok(
        json!({"detection_json":output,"overlay":overlay,"image":target,"source_raw":input,"detection":detection,
              "corners":points.chunks_exact(2).collect::<Vec<_>>()}),
    )
}
