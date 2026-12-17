//! Run the two profiling passes over the sensor data. Never substitute a
//! successful profile for a rejected capture. Leave existing work untouched.
use super::*;
use crate::{geometry, raw};
use qa_rs::port::dump;
use serde_json::json;

pub(super) fn median(input: impl Iterator<Item = Option<f64>>) -> Option<f64> {
    let mut v: Vec<_> = input.collect::<Option<_>>()?;
    if v.is_empty() || !v.iter().all(|x| x.is_finite()) {
        return None;
    }
    v.sort_by(f64::total_cmp);
    Some((v[(v.len() - 1) / 2] + v[v.len() / 2]) * 0.5)
}

fn aggregate(sets: &[Value]) -> Option<Value> {
    let mut result = sets.first()?.clone();
    let mut by_id = BTreeMap::<&str, Vec<&Value>>::new();
    for set in sets {
        for p in set["samples"].as_array()? {
            by_id.entry(p["patch_id"].as_str()?).or_default().push(p);
        }
    }
    let mut grouped = Vec::new();
    for values in by_id.values() {
        let mut p = (*values[0]).clone();
        for (key, n) in [("measured_rgb", 3), ("sample_center", 2)] {
            for i in 0..n {
                p[key][i] = json!(median(values.iter().map(|row| row[key][i].as_f64()))?);
            }
        }
        for key in ["saturated_pixel_ratio", "excluded_pixel_ratio"] {
            p[key] = json!(median(values.iter().map(|row| row[key].as_f64()))?);
        }
        p["sampling_parameters"] = Value::Null;
        grouped.push(p);
    }
    grouped.sort_by_key(|p| {
        p["patch_id"]
            .as_str()
            .and_then(|s| s.strip_prefix('P')?.parse::<usize>().ok())
    });
    result["strategy"] = json!(format!(
        "aggregate_median({})",
        result["strategy"].as_str()?
    ));
    result["samples"] = Value::Array(grouped);
    Some(result)
}

fn saturation(samples: &Value) -> Option<Option<Value>> {
    let mut reason = None;
    let mut worst = 1.;
    for p in samples["samples"].as_array()? {
        let id = p["patch_id"].as_str()?;
        let value = p["saturated_pixel_ratio"].as_f64()?;
        let neutral = matches!(id, "P19" | "P20" | "P21" | "P22" | "P23" | "P24");
        let limit = if neutral { 0.02 } else { 0.20 };
        if value > limit && value / limit > worst {
            worst = value / limit;
            reason = Some(
                json!({"reason":if neutral {"neutral_patch_saturation"}else{"patch_saturation"},
                "patch_id":id,"saturated_pixel_ratio":value,"limit":limit,
                "excluded_pixel_ratio":p["excluded_pixel_ratio"],"sample_center":p["sample_center"]}),
            );
        }
    }
    Some(reason)
}

#[derive(Clone, Copy, PartialEq)]
enum Pass {
    Source,
    Calibrated,
    Geometry,
    Validation,
}

#[derive(Default)]
struct Capture {
    detection: Option<Value>,
    skipped: Option<Value>,
    samples: Option<Value>,
}

struct Session<'a> {
    workers: Option<i64>,
    folder: &'a Path,
    work: &'a Path,
    full: bool,
    minimum: f64,
    fallback: bool,
    chart: &'a str,
    reference: &'a Value,
    cache: Option<raw::Cache>,
    detections: Vec<Option<Value>>,
    skipped: Vec<Value>,
}

impl Session<'_> {
    fn pass(&mut self, paths: &[PathBuf], recipe: &Value, phase: Pass) -> Option<Vec<Value>> {
        let vision = geometry::vision()?;
        let (suffix, pass_name, note) = match phase {
            Pass::Source => ("", "development_profile_source", ""),
            Pass::Calibrated => (
                "_calibrated",
                "icc_profile_source",
                "geometria de carta reutilizada desde pasada de perfil de revelado",
            ),
            Pass::Geometry => ("_validation_geometry", "validation_geometry_source", ""),
            Pass::Validation => (
                "_validation",
                "icc_validation_source",
                "geometria de carta reutilizada desde pasada base de validacion",
            ),
        };
        let geometry_only = phase == Pass::Geometry;
        let full = self.full || geometry_only;
        if note.is_empty() {
            self.detections.clear();
        }
        for name in ["chart_developed", "detections", "samples", "overlays"] {
            if !(geometry_only && name == "samples") {
                fs::create_dir(self.folder.join(format!("{name}{suffix}"))).ok()?;
            }
        }
        let process = |i: usize| {
            let path = &paths[i];
            let mut capture = Capture::default();
            let stem = format!("{:03}_{}", i + 1, path.file_stem()?.to_str()?);
            let file = |name: &str, ext: &str| {
                PathBuf::from(format!("{name}{suffix}")).join(format!("{stem}.{ext}"))
            };
            let mut image = match raw::chart(path, recipe, self.cache.as_ref())? {
                Ok(image) => image,
                Err(error) => {
                    if !geometry_only {
                        capture.skipped = Some(
                            json!({"pass":pass_name,"capture":path,"reason":"processing_error","error":error}),
                        );
                    }
                    return Some(capture);
                }
            };
            develop::transform(&mut image, recipe)?;
            if full {
                fs::write(
                    self.folder.join(file("chart_developed", "tiff")),
                    develop::render_bytes(&image)?,
                )
                .ok()?;
            }
            let existing = if note.is_empty() {
                None
            } else {
                self.detections.get(i)?.as_ref()
            };
            let det = if let Some(cached) = existing {
                let mut d = cached.clone();
                d["warnings"].as_array_mut()?.push(json!(note));
                d
            } else {
                chart_rs::port::detect(&image, self.chart, geometry::project, vision)?
            };
            let detection_path = file("detections", "json");
            let sample_path = file("samples", "json");
            fs::write(self.folder.join(&detection_path), dump(&det)).ok()?;
            if full {
                fs::write(
                    self.folder.join(file("overlays", "png")),
                    (vision.overlay)(&image, &det)?,
                )
                .ok()?;
            }
            let mode = det["detection_mode"].as_str()?;
            let score = det["confidence_score"].as_f64()?;
            let mut reason = if mode == "fallback" && !self.fallback {
                Some(json!({"reason":"fallback_detection"}))
            } else if score < self.minimum {
                Some(json!({"reason":"low_confidence"}))
            } else {
                None
            };
            if geometry_only {
                // A failed geometry must be redetected with the calibrated recipe.
                capture.detection = reason.is_none().then_some(det);
                return Some(capture);
            }
            if phase == Pass::Source {
                capture.detection = Some(det.clone());
            }
            let sampled = reason.is_none();
            if sampled {
                let samples = chart_rs::port::sample_raster(&image, &det, self.reference, recipe)?;
                fs::write(self.folder.join(&sample_path), dump(&samples)).ok()?;
                reason = saturation(&samples)?;
                if reason.is_none() {
                    capture.samples = Some(samples);
                }
            }
            if let Some(issue) = reason {
                let mut item = json!({"pass":pass_name,"capture":path});
                item.as_object_mut()?.extend(issue.as_object()?.clone());
                item["confidence"] = json!(score);
                if item["reason"] == "low_confidence" {
                    item["min_confidence"] = json!(self.minimum);
                }
                item["detection_mode"] = json!(mode);
                item["warnings"] = det["warnings"].clone();
                item["detection_json"] = json!(self.work.join(detection_path));
                if sampled {
                    item["sample_json"] = json!(self.work.join(sample_path));
                }
                capture.skipped = Some(item);
            }
            Some(capture)
        };
        // Geometry-only discovery is a serial pass in the original.
        let count = if geometry_only {
            1
        } else {
            workers::count(paths.len(), self.workers)
        };
        let rows = crate::libraw::chart_pass(|| workers::ordered(paths.len(), count, process))?;
        let mut measured = Vec::new();
        for row in rows {
            if note.is_empty() {
                self.detections.push(row.detection)
            }
            self.skipped.extend(row.skipped);
            measured.extend(row.samples);
        }
        Some(measured)
    }

    fn error(&self, second: bool) -> Option<String> {
        let mut details = vec![];
        for d in self.skipped.iter().take(5) {
            let name = Path::new(d["capture"].as_str()?).file_name()?.to_str()?;
            if let Some(error) = d["error"].as_str() {
                details.push(format!("{name}: processing_error, error={error}"));
                continue;
            }
            let mut item = format!(
                "{}: {}, modo={}, confianza={:.3}",
                name,
                d["reason"].as_str()?,
                d["detection_mode"].as_str()?,
                d["confidence"].as_f64()?
            );
            if let Some(v) = d["min_confidence"].as_f64() {
                item.push_str(&format!(", min={v:.3}"));
            }
            if let Some(id) = d["patch_id"].as_str() {
                item.push_str(&format!(
                    ", parche={id}, saturacion={:.3}, limite={:.3}",
                    d["saturated_pixel_ratio"].as_f64()?,
                    d["limit"].as_f64()?
                ));
            }
            if let Some(w) = d["warnings"][0].as_str() {
                item.push_str(&format!(", aviso={w}"));
            }
            details.push(item);
        }
        if self.skipped.len() > 5 {
            details.push(format!("+{} capturas omitidas", self.skipped.len() - 5));
        }
        let msg = if second {
            "No hubo capturas válidas tras aplicar el perfil de revelado. Revisa el JSON de desarrollo y los overlays calibrados."
        } else {
            "No hubo capturas de carta válidas para construir perfil. Revisa exposición, encuadre de carta y min_confidence."
        };
        Some(format!("{msg} Detalle: {}", details.join(" | ")))
    }
}

fn split_captures(paths: &[PathBuf], count: usize) -> (&[PathBuf], &[PathBuf]) {
    let reserved = count.min(paths.len().saturating_sub(1));
    paths.split_at(paths.len() - reserved)
}

pub(super) fn run(
    opts: &BTreeMap<&str, PathBuf>,
    args: &[OsString],
    paths: &[PathBuf],
    reference: &Value,
    profile: &Value,
    original: Value,
) -> Option<ExitCode> {
    let get = |s: &str| opts.get(s).and_then(|p| p.to_str());
    let home = crate::batch::home()?;
    let mut options = opts.clone();
    if let Some(dir) = record::active(opts, &home) {
        options.insert("--workdir", dir);
    }
    let opts = &options;
    let work = &opts["--workdir"];
    let journal = match record::Record::open(&home, work, &opts["--profile-out"]) {
        Ok(record) => record,
        Err(e) => return Some(cli::error(&e)),
    };
    let mut inputs = vec![opts["--recipe"].clone(), opts["--reference"].clone()];
    inputs.extend_from_slice(paths);
    inputs.extend(crate::batch::selection(&opts["--targets"]).unwrap_or_default());
    let Some(mut outputs) = outputs::Outputs::new(work, journal, inputs) else {
        return Some(cli::error(&format!(
            "Directorio de trabajo inválido: {}",
            work.display()
        )));
    };
    let limits = policy::Limits::parse(opts)?;
    let count = get("--validation-holdout-count")
        .unwrap_or("0")
        .parse::<i64>()
        .ok()?
        .max(0);
    let (training, validation) = split_captures(paths, usize::try_from(count).ok()?);
    for key in ["--development-profile-out", "--calibrated-recipe-out"] {
        if !args.iter().any(|a| a == "--no-development-calibration")
            && let Some(path) = opts.get(key)
        {
            if path.is_dir() {
                return Some(cli::directory_error(path));
            }
            if path.ancestors().any(Path::is_symlink) || !crate::calibration::writable_path(path) {
                return Some(cli::error(&format!(
                    "Destino no válido para el perfilado: {}",
                    path.display()
                )));
            }
        }
    }
    let profile_path = &opts["--profile-out"];
    let report_path = &opts["--profile-report"];
    let validation_path = opts
        .get("--validation-report")
        .cloned()
        .unwrap_or_else(|| work.join("qa_session_report.json"));
    if outputs
        .session_profile(
            profile_path,
            report_path,
            (!validation.is_empty()).then_some(validation_path.as_path()),
        )
        .is_none()
    {
        return Some(cli::error(
            "No se pueden actualizar el perfil y sus informes sin perder datos. Compruebe los destinos seleccionados.",
        ));
    }
    let folder = outputs.folder.clone();
    let mut session = Session {
        workers: get("--profile-workers").and_then(|s| s.parse().ok()),
        folder: &folder,
        work,
        reference,
        cache: opts.get("--cache-dir").map(|dir| raw::Cache::new(dir)),
        chart: get("--chart-type").unwrap_or("colorchecker24"),
        full: get("--profile-artifacts") != Some("minimal"),
        minimum: get("--min-confidence").unwrap_or("0.35").parse().ok()?,
        fallback: args.iter().any(|a| a == "--allow-fallback-detection"),
        detections: vec![],
        skipped: vec![],
    };
    let mut measured = session.pass(training, profile, Pass::Source)?;
    if measured.is_empty() {
        return outputs.reject(&session.error(false)?);
    }
    let initial = aggregate(&measured)?;
    fs::write(
        folder.join("samples_aggregated_development_source.json"),
        dump(&initial),
    )
    .ok()?;
    let target =
        |key: &str, default: &str| opts.get(key).cloned().unwrap_or_else(|| work.join(default));
    let scientific = "recipe_profile_scientific.yml";
    let mut calibrated = profile.clone();
    let mut render = original.clone();
    let mut development = Value::Null;
    let mut development_path = None;
    let mut master_path = None;
    let mut batch_recipe = original.clone();
    if !args.iter().any(|a| a == "--no-development-calibration") {
        development = match calibration_rs::port::profile(&initial, profile) {
            Ok(value) => value,
            Err(message) => return outputs.reject(message.strip_prefix("RuntimeError: ")?),
        };
        calibrated = development["calibrated_recipe"].clone();
        for key in ["wb_multipliers", "exposure_compensation"] {
            render[key] = calibrated[key].clone();
        }
        render["white_balance_mode"] = json!("fixed");
        render["tone_curve"] = json!("linear");
        render["output_linear"] = json!(true);
        for key in ["working_space", "output_space"] {
            render[key] = json!("scene_linear_camera_rgb");
        }
        let master = target("--calibrated-recipe-out", "recipe_calibrated.yml");
        let details = target("--development-profile-out", "development_profile.json");
        native::save_recipe(&calibrated, &folder.join(scientific)).ok()?;
        let physical = outputs.extra(&master)?;
        native::save_recipe(&render, &physical).ok()?;
        batch_recipe = native::load_recipe(&physical).ok()?;
        development["profile_calibrated_recipe"] = calibrated.clone();
        development["render_calibrated_recipe"] = render.clone();
        development["calibrated_recipe"] = render.clone();
        development["profile_recipe_path"] = json!(work.join(scientific));
        development["render_recipe_path"] = json!(master);
        outputs.json(&details, &development)?;
        development_path = Some(details);
        master_path = Some(master);
        measured = session.pass(training, &calibrated, Pass::Calibrated)?;
        if measured.is_empty() {
            return outputs.reject(&session.error(true)?);
        }
    }
    let final_samples = aggregate(&measured)?;
    let aggregates = "samples_aggregated.json";
    fs::write(folder.join(aggregates), dump(&final_samples)).ok()?;
    native::save_recipe(&calibrated, &folder.join(scientific)).ok()?;
    let mut built = match crate::builder::prepare(&final_samples, &calibrated, profile_path, args)?
    {
        Ok(v) => v,
        Err(message) => return outputs.reject(&message),
    };
    let physical = outputs.extra(profile_path)?;
    fs::write(&physical, &built.icc).ok()?;
    let report = &mut built.report;
    let neutral = quality::neutrals(&report["patch_errors"])?;
    if !neutral.is_null() {
        report["metadata"]["neutral_axis_error"] = neutral.clone();
    }

    let mut validation_data = Value::Null;
    let mut qa_path = Value::Null;
    let mut used = 0;
    if !validation.is_empty() {
        let skip = session.skipped.len();
        session.pass(validation, &original, Pass::Geometry)?;
        let reserved = session.pass(validation, &calibrated, Pass::Validation)?;
        let mut evaluated = Value::Null;
        let mut aggregated = Value::Null;
        let mut samples_path = Value::Null;
        used = reserved.len();
        if used > 0 {
            aggregated = aggregate(&reserved)?;
            let name = "samples_aggregated_validation.json";
            fs::write(folder.join(name), dump(&aggregated)).ok()?;
            samples_path = json!(work.join(name));
            evaluated = match crate::profile::validate(&aggregated, &physical, profile_path)? {
                Ok(v) => v,
                Err(message) => return outputs.reject(&message),
            };
        }
        let skipped = &session.skipped[skip..];
        let qa = quality::report(
            quality::Data {
                files: training,
                samples: &final_samples,
                images: &measured,
                evaluation: report,
            },
            quality::Data {
                files: validation,
                samples: &aggregated,
                images: &reserved,
                evaluation: &evaluated,
            },
            skipped,
            limits,
        )?;
        let file = validation_path;
        outputs.json(&file, &qa)?;
        qa_path = json!(file);
        validation_data = json!({"validation_captures_total":validation.len(),"validation_captures_used":used,
            "validation_captures_skipped":skipped,"validation_samples":samples_path,"validation_result":evaluated,
            "qa_report":qa,"qa_report_path":qa_path});
    }
    let status = limits.classify(&report["error_summary"], &validation_data, &qa_path)?;
    let changes = policy::changes(&original)?;
    let recommendations = policy::recommendations(
        session.chart,
        reference,
        &calibrated,
        paths.len(),
        &validation_data,
        &neutral,
    );
    let meta = &mut report["metadata"];
    meta["session_profile_status"] = status.clone();
    meta["profile_status"] = status["status"].clone();
    meta["workflow_recommendations"] = json!(recommendations);
    meta["recipe_profiling_normalizations"] = json!(changes);
    meta["requested_recipe"] = original.clone();
    meta["profile_recipe"] = calibrated;
    meta["profile_recipe_path"] = json!(work.join(scientific));
    meta["render_recipe"] = render.clone();
    meta["render_recipe_path"] = json!(master_path);
    outputs.json(&profile_path.with_extension("profile.json"), meta)?;
    outputs.json(report_path, report)?;
    built.cache();
    let plan = match outputs.prepare() {
        Ok(v) => v,
        Err(outputs::Problem::File(e)) => return Some(cli::error(&e)),
        Err(outputs::Problem::Legacy) => {
            // Rebuild before signing so every path in the reports uses the
            // new directory, including the recipe and held-out samples.
            let next = match record::next(work) {
                Ok(dir) => dir,
                Err(e) => return Some(cli::error(&e.to_string())),
            };
            options.insert("--workdir", next);
            return run(&options, args, paths, reference, profile, original);
        }
    };
    let state = status["status"].as_str()?;
    if matches!(state, "rejected" | "expired") {
        if let Err(e) = plan.install() {
            return Some(cli::error(&e.to_string()));
        }
        return Some(cli::error(&format!(
            "Perfil de sesion no aplicable al lote: estado {state}"
        )));
    }
    let batch = match crate::batch::session(opts, &batch_recipe, &physical)? {
        Ok(value) => value,
        Err(message) => {
            if let Err(e) = plan.install() {
                return Some(cli::error(&e.to_string()));
            }
            if let Err(e) = crate::batch::create_audit_dir(&opts["--out"]) {
                return Some(cli::error(&e.to_string()));
            }
            return Some(cli::error(&message));
        }
    };
    // No further delegation is allowed after publishing any session file.
    if let Err(e) = plan.install() {
        return Some(cli::error(&e.to_string()));
    }
    let manifest = match batch.publish() {
        Ok(value) => value,
        Err(e) => return Some(cli::error(&e.to_string())),
    };
    let result = json!({
        "chart_captures_total":paths.len(),"chart_captures_used":measured.len(),"chart_captures_skipped":session.skipped,
        "development_profile_path":development_path,"calibrated_recipe_path":master_path,
        "profile_recipe_path":work.join(scientific),"recipe_profiling_normalizations":changes,
        "render_recipe":render,"render_recipe_path":master_path,"development_profile":development,
        "aggregated_samples":work.join(aggregates),"profile":built.report,"profile_status":status,"profile_report_path":report_path,
        "validation_captures_total":validation.len(),"validation_captures_used":used,
        "validation":validation_data,"qa_report_path":qa_path,
        "batch_manifest":manifest,"batch_manifest_path":opts["--out"].join("batch_manifest.json")
    });
    Some(cli::json_report(&result, None, ExitCode::SUCCESS))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn holdout_keeps_at_least_one_training_capture_in_order() {
        let paths = ["a.dng", "b.dng", "c.dng"].map(PathBuf::from);
        for (n, count, split) in [
            (0, 1, 0),
            (1, 1, 1),
            (3, 0, 3),
            (3, 1, 2),
            (3, usize::MAX, 1),
        ] {
            let (training, reserved) = split_captures(&paths[..n], count);
            assert_eq!(training, &paths[..split]);
            assert_eq!(reserved, &paths[split..n]);
        }
    }

    #[test]
    fn saturation_thresholds_are_strict_and_relative() {
        let data = |neutral: f64, other: f64| json!({"samples":[{"patch_id":"P02","saturated_pixel_ratio":other},{"patch_id":"P21","saturated_pixel_ratio":neutral}]});
        assert_eq!(saturation(&data(0.02, 0.20)), Some(None));
        assert!(
            saturation(&data(0.03, 0.25)).unwrap().unwrap()["reason"] == "neutral_patch_saturation"
        );
        assert!(saturation(&data(0.03, 0.4)).unwrap().unwrap()["reason"] == "patch_saturation");
    }
}
