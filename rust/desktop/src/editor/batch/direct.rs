//! Direct development is a snapshot of the active controls. The session's
//! queue is deliberately not a source of inputs, settings or results here.
use super::{Editor, Path, PathBuf, Result, Row, Value, json};
use crate::photo::{SPACES, is_raw};

pub(super) struct Direct {
    paths: Vec<String>,
    results: Vec<Option<Result<Value>>>,
    profile: Value,
    limit: usize,
    strips: i32,
    whole: bool,
}

fn direct_output(entry: &Value, source: &str, folder: &Path, profile: &Value) -> Result<Value> {
    let file = Path::new(source);
    let stem = file
        .file_stem()
        .and_then(|v| v.to_str())
        .ok_or("Falta el nombre del original")?;
    let requested = folder.join(format!("{stem}.tiff"));
    let mut row = json!({"source":source,"output":entry["output_tiff"],"proof":entry["proof_path"],
        "development_profile_id":profile["id"],"development_profile_name":profile["name"]});
    if row["output"] != json!(requested) {
        row["requested_output"] = json!(requested);
    }
    if is_raw(file) {
        row["raw_sidecar"] = json!(format!("{source}.probraw.json"));
    }
    Ok(row)
}

impl Direct {
    pub(super) fn record(&mut self, index: i32, item: Result<Value>) {
        self.results[index as usize] = Some(item);
    }
    fn report(&self, folder: &Path, apply: bool) -> Result<Value> {
        let mut outputs = Vec::new();
        let mut errors = Vec::new();
        for (src, result) in self.paths.iter().zip(&self.results) {
            match result.as_ref().ok_or("Lote incompleto")? {
                Ok(item) => outputs.push(direct_output(item, src, folder, &self.profile)?),
                Err(message) => errors.push(json!({"source":src,"error":message})),
            }
        }
        let task = if self.whole {
            "Lote desde directorio"
        } else {
            "Lote desde selección"
        };
        Ok(
            json!({"input_files":self.paths.len(),"output_dir":folder,"outputs":outputs,
            "errors":errors,"development_profile":self.profile,"workers":self.limit,
            "tiff_maxworkers":(self.strips>0).then_some(self.strips),
            "geometry_policy":if apply{"single_file_only"}else{"not_applied"},"task":task}),
        )
    }
}

impl Editor {
    fn direct_settings(
        &self,
        single: bool,
        options: &crate::ffi::DirectOptions,
        setup: &crate::ffi::ProfileSetup,
    ) -> Result<(Value, Value)> {
        let apply = options.apply;
        let (_, photo, active_recipe) = self.panel_source();
        let selected = self
            .session
            .as_ref()
            .map(|session| session.active_development())
            .transpose()?
            .flatten();
        let (mut settings, status) = selected.unwrap_or_else(|| {
            let mut active = json!({"development_profile":{
                "id":"","name":"Ajustes actuales","kind":"manual","profile_type":"basic"
            }});
            if Path::new(&photo.space).is_absolute() {
                active["color_management"] = json!({
                    "icc_profile_role":"session_input_icc","icc_profile_path":photo.space
                });
            }
            (active, String::new())
        });
        if !settings["recipe"].is_object() {
            let mut recipe = active_recipe.clone();
            if !photo.space.is_empty() {
                recipe = photo.visible(&recipe);
            } else if !SPACES.iter().any(|entry| recipe["output_space"] == entry.1)
                && !settings["color_management"].is_object()
            {
                crate::photo::select_space(&mut recipe, "ProPhoto RGB");
            }
            let reference = options.reference.trim();
            recipe["chart_reference"] = json!((!reference.is_empty()).then_some(reference));
            recipe["argyll_colprof_args"] = crate::calibrate::flags(setup)?;
            settings["recipe"] = recipe;
        }
        if !settings["detail_adjustments"].is_object()
            || !settings["render_adjustments"].is_object()
        {
            let (render, detail) =
                crate::photo::queue::current_controls(&photo.data, active_recipe);
            if !settings["detail_adjustments"].is_object() {
                settings["detail_adjustments"] = detail;
            }
            if !settings["render_adjustments"].is_object() {
                settings["render_adjustments"] = render;
            }
        }
        if apply {
            let render = &mut settings["render_adjustments"];
            if single && photo.data["render_adjustments"]["geometry"].is_object() {
                render["geometry"] = photo.data["render_adjustments"]["geometry"].clone();
            } else if let Some(fields) = render.as_object_mut() {
                fields.remove("geometry");
            }
        }
        if let Some(file) = settings["color_management"]["icc_profile_path"].as_str()
            && let Some(camera) = self
                .session
                .as_ref()
                .and_then(|s| s.camera_summary(Path::new(file)))
        {
            settings["adjustment_profiles"] = json!({"icc":camera});
        }
        let mut report = settings["development_profile"].clone();
        report["status"] = json!(status);
        Ok((settings, report))
    }

    pub fn start_direct(
        &mut self,
        mut files: Vec<String>,
        whole: bool,
        options: &crate::ffi::DirectOptions,
        setup: &crate::ffi::ProfileSetup,
    ) -> Result<Vec<String>> {
        if self.decoding() || self.job.is_some() || self.export.is_some() || self.batch.busy() {
            return Err("Espere a que termine la tarea actual".into());
        }
        if files.is_empty() {
            return Err("No hay archivos para el lote".into());
        }
        self.flush_photo()?;
        // Python sorts Path objects on the host filesystem, independently
        // of the order in which the user selected the thumbnails.
        #[cfg(windows)]
        files.sort_by_cached_key(|s| s.to_lowercase());
        #[cfg(not(windows))]
        files.sort();
        let (settings, profile) = self.direct_settings(files.len() == 1, options, setup)?;
        let rows = files
            .iter()
            .enumerate()
            .map(|(i, source)| Row {
                index: i as i32,
                source: PathBuf::from(source),
                profile: Some(settings.clone()),
            })
            .collect();
        self.groups = vec![rows];
        self.row_chart = None;
        let strips = self.start_batch(
            &options.folder,
            &options.codec,
            options.workers,
            options.apply,
            false,
        )?;
        let limit = self.batch.groups.front().ok_or("Lote vacío")?.limit;
        self.batch.direct = Some(Direct {
            paths: files.clone(),
            results: vec![None; files.len()],
            limit,
            strips,
            profile,
            whole,
        });
        Ok(files)
    }
    pub fn direct_report(&self) -> Result<crate::ffi::BatchResult> {
        let batch = &self.batch;
        let report = batch
            .direct
            .as_ref()
            .ok_or("Falta el lote")?
            .report(&batch.directory, batch.apply)?;
        let written = report["outputs"]
            .as_array()
            .ok_or("Faltan las salidas del lote")?
            .len();
        let failed = report["errors"]
            .as_array()
            .ok_or("Faltan los errores del lote")?
            .len();
        Ok(crate::ffi::BatchResult::from_counts(
            qa_rs::port::dump_unicode(&report),
            written,
            failed,
            0,
            false,
        ))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::ffi::{DirectOptions, ProfileSetup};

    #[test]
    fn manual_snapshot_without_a_session_keeps_chart_and_limits_crop_to_single_file() {
        let mut editor = Editor::new();
        let geometry = json!({"rotation_degrees":15.0});
        editor.photo.data = json!({"render_adjustments":{"geometry":geometry,"tint":2.5}});
        let options = DirectOptions {
            folder: String::new(),
            codec: "none".into(),
            workers: 1,
            apply: true,
            reference: "  chart.json  ".into(),
        };
        let setup = ProfileSetup {
            it8: false,
            minimum: 0.35,
            fallback: false,
            model: "-al".into(),
            quality: "m".into(),
            extra: "-u -R".into(),
        };
        let (one, descriptor) = editor.direct_settings(true, &options, &setup).unwrap();
        let (many, _) = editor.direct_settings(false, &options, &setup).unwrap();
        assert_eq!(descriptor["id"], "");
        assert_eq!(one["recipe"]["chart_reference"], "chart.json");
        assert_eq!(
            one["recipe"]["argyll_colprof_args"],
            json!(["-qm", "-al", "-u", "-R"])
        );
        assert_eq!(one["render_adjustments"]["geometry"], geometry);
        assert!(many["render_adjustments"].get("geometry").is_none());
        assert_eq!(many["render_adjustments"]["tint"], 2.5);
        assert_eq!(
            editor.photo.data["render_adjustments"]["geometry"],
            geometry
        );
    }

    #[test]
    fn reports_follow_input_order_even_if_workers_finish_in_reverse() {
        let mut job = Direct {
            paths: vec!["B.dng".into(), "B.jpg".into(), "C.tif".into()],
            results: vec![None; 3],
            profile: json!({"id":"A","name":"Ajuste A"}),
            limit: 2,
            strips: 1,
            whole: true,
        };
        let directory = Path::new("out");
        job.record(2, Err("bad".to_string()));
        job.record(1, Ok(json!({"output_tiff":directory.join("B_v002.tiff")})));
        assert!(job.report(directory, true).is_err());
        job.record(0, Ok(json!({"output_tiff":directory.join("B.tiff")})));
        let v = job.report(directory, false).unwrap();
        assert_eq!(v["outputs"][0]["raw_sidecar"], "B.dng.probraw.json");
        assert!(v["outputs"][0].get("requested_output").is_none());
        assert!(v["outputs"][1].get("raw_sidecar").is_none());
        assert_eq!(
            v["outputs"][1]["requested_output"],
            json!(directory.join("B.tiff"))
        );
        assert_eq!(v["geometry_policy"], "not_applied");
        assert_eq!(v["errors"], json!([{"source":"C.tif","error":"bad"}]));
    }

    #[test]
    fn direct_batch_uses_highlighted_controls_before_strip_timer_fires() {
        let mut editor = Editor::new();
        let file = concat!(env!("CARGO_MANIFEST_DIR"), "/../fixtures/images/ramp.tiff");
        editor.photo.data = json!({"detail_adjustments":{"sharpen":191,"noise_color":28}});
        editor.select_controls(file).unwrap();
        let options = crate::ffi::DirectOptions {
            folder: String::new(),
            codec: "none".into(),
            workers: 1,
            apply: true,
            reference: String::new(),
        };
        let setup = crate::ffi::ProfileSetup {
            it8: false,
            minimum: 0.35,
            fallback: false,
            model: "-al".into(),
            quality: "m".into(),
            extra: "-u -R".into(),
        };
        for single in [false, true] {
            let (settings, _) = editor.direct_settings(single, &options, &setup).unwrap();
            assert_eq!(settings["detail_adjustments"]["sharpen"], 0);
            assert_eq!(settings["detail_adjustments"]["noise_color"], 0);
        }
        assert_eq!(editor.photo.data["detail_adjustments"]["sharpen"], 191);
    }
}
