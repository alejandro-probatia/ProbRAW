//! Adapt the scientific measurement to the selected document. Keep the
//! original JSON text across the Qt bridge to preserve the order and types.
use super::*;
use crate::adjustments::Adjust;
#[cfg(test)]
use probraw_mtf::analyze;
use probraw_mtf::{
    Context, payload,
    sharp::{Choice, Patch, best, candidates},
};

impl Editor {
    fn measurement_data(&self, measurement: &str, pitch: f64, origin: &str) -> Result<Value> {
        self.require_source()?;
        let image = self.image.as_ref().ok_or("Seleccione una imagen")?;
        if self.decoding() || self.export.is_some() {
            return Err("Espere a que termine el proceso".into());
        }
        let data: Value = serde_json::from_str(measurement)
            .map_err(|e| format!("Medición MTF no válida: {e}"))?;
        let size = [image.width, image.height];
        let source: PathBuf = self.path.components().collect();
        payload(
            &data,
            Context {
                path: &source,
                size: serde_json::from_value(data["analysis_size"].clone()).unwrap_or(size),
                display_size: size,
                display_roi: serde_json::from_value(data["display_roi"].clone()).ok(),
                pitch,
                pitch_source: if pitch > 0. {
                    Some(if origin.is_empty() {
                        "manual_pixel_pitch"
                    } else {
                        origin
                    })
                } else {
                    None
                },
                // A legacy measurement may have no recorded time.
                measured_at: data["measured_at"].as_str().unwrap_or_default(),
            },
        )
    }

    pub fn format_measurement(
        &self,
        measurement: &str,
        pitch: f64,
        origin: &str,
        csv: bool,
    ) -> Result<String> {
        let report = self.measurement_data(measurement, pitch, origin)?;
        Ok(if csv {
            probraw_mtf::csv(&report)
        } else {
            qa_rs::port::dump_unicode(&report).replace("\r\n", "\n")
        })
    }

    pub fn measurement_tables(
        &self,
        measurement: &str,
        pitch: f64,
        origin: &str,
    ) -> Result<String> {
        let report = self.measurement_data(measurement, pitch, origin)?;
        Ok(probraw_mtf::tables(&report).to_string())
    }

    pub fn restore_measurement(&self) -> String {
        if self.overview {
            return String::new();
        }
        let Some(image) = &self.image else {
            return String::new();
        };
        let saved = &self.photo.data["mtf_analysis"];
        probraw_mtf::restore(saved, [image.width, image.height])
            .map(|mut data| {
                data["measured_at"] = saved["summary"]["measured_at"].clone();
                data.to_string()
            })
            .unwrap_or_default()
    }

    pub fn save_measurement(
        &mut self,
        measurement: &str,
        pitch: f64,
        origin: &str,
        session_name: &str,
    ) -> Result<bool> {
        let result = self.measurement_data(measurement, pitch, origin)?;
        let saved = self
            .photo
            .save_mtf(&self.path, result, session_name.trim())?;
        if let Some((cached, _)) = self.raster_settings.get_mut(&self.path) {
            *cached = self.photo.clone();
        }
        Ok(saved)
    }

    pub fn saved_measurement(&self, file: &str) -> Result<String> {
        let path = Path::new(file);
        let (root, name) = self
            .session
            .as_ref()
            .map(|s| s.location())
            .unwrap_or_default();
        let (photo, _) = Photo::open(path, root, name, "", None)?;
        Ok(qa_rs::port::dump_unicode(&photo.data["mtf_analysis"]))
    }

    fn prepare_edge(&self, roi: [u32; 4]) -> Result<EdgeSearch> {
        self.require_source()?;
        let image = self.image.as_ref().ok_or("Seleccione una imagen")?;
        if self.decoding() || self.export.is_some() {
            return Err("Espere a que termine el proceso".into());
        }
        let mut patch = Patch::new(
            &image.rgb,
            [image.width as usize, image.height as usize],
            roi.map(|v| v as usize),
        )?;
        // Resolve the native solver before any adjustment or candidate loop.
        // An unavailable library is a preparation error, not a bad edge.
        probraw_mtf::prepare_solver()?;
        let state = &self.photo.data;
        let detail = &state["detail_adjustments"];
        let slider = |key: &str, fallback: i32| {
            detail[key]
                .as_f64()
                .map_or(fallback, |x| x.round_ties_even() as i32)
        };
        let amount = slider("sharpen", 0);
        let radius = slider("radius", 10);
        if let Some(adjust) = Adjust::read(&json!({"detail_adjustments":detail})) {
            adjust.prepare_detail(&mut patch.pixels, patch.width, patch.origin, patch.size);
            for v in &mut patch.pixels {
                *v = v.clamp(0., 1.);
            }
        }
        let tone = Adjust::read(&json!({"render_adjustments":state["render_adjustments"]}));
        Ok(EdgeSearch {
            patch,
            tone,
            amount,
            radius,
            remaining: candidates(amount, radius).into_iter(),
            scores: vec![],
        })
    }
    #[cfg(test)]
    pub fn edge_measurement(&self, x: u32, y: u32, w: u32, h: u32) -> Result<String> {
        self.prepare_edge([x, y, w, h])?.current_measurement()
    }
    pub fn auto_edge(&self, x: u32, y: u32, w: u32, h: u32) -> Result<Box<EdgeSearch>> {
        Ok(Box::new(self.prepare_edge([x, y, w, h])?))
    }
}

/// The Qt controller can pump paint events between combinations without
/// borrowing the document. Never change live settings while scoring.
pub struct EdgeSearch {
    patch: Patch,
    tone: Option<Adjust>,
    amount: i32,
    radius: i32,
    remaining: std::vec::IntoIter<(i32, i32)>,
    scores: Vec<Choice>,
}

impl EdgeSearch {
    pub fn current_measurement(&self) -> Result<String> {
        let mut data = self.evaluate(self.amount, self.radius)?;
        // Timestamp the actual measurement once, before calibration or export.
        data["measured_at"] =
            Value::String(chrono::Utc::now().to_rfc3339_opts(chrono::SecondsFormat::Secs, false));
        Ok(data.to_string())
    }
    fn evaluate(&self, amount: i32, radius: i32) -> Result<Value> {
        self.patch.measure(amount, radius, |v| {
            if let Some(tone) = &self.tone {
                tone.apply_tone(v)
            }
        })
    }
    pub fn evaluated(&self) -> usize {
        self.scores.len()
    }
    pub fn next_amount(&self) -> i32 {
        self.remaining.as_slice().first().map_or(0, |p| p.0)
    }
    pub fn next_radius(&self) -> i32 {
        self.remaining.as_slice().first().map_or(0, |p| p.1)
    }
    pub fn count(&self) -> usize {
        self.remaining.len()
    }
    pub fn step(&mut self) {
        if let Some((a, r)) = self.remaining.next()
            && let Ok(data) = self.evaluate(a, r)
        {
            self.scores.push(Choice::from_measurement(&data, a, r));
        }
    }
    pub fn optimal(&self) -> Result<String> {
        let choice = best(&self.scores)
            .ok_or("Nitidez automática: no se encontró una combinación válida.")?;
        Ok(choice.summary().to_string())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn rejects_featureless_and_small_crops() {
        assert!(analyze(&[0.; 24 * 24 * 3], 24, 24).is_err());
        assert!(analyze(&[], 23, 64).is_err());
    }
    #[test]
    fn measurement_round_trip_does_not_replace_samples_or_live_edits() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("borde.tiff");
        fs::copy(
            concat!(env!("CARGO_MANIFEST_DIR"), "/../fixtures/images/ramp.tiff"),
            &path,
        )
        .unwrap();
        let mut editor = Editor::new();
        editor.start_image(path.to_str().unwrap(), "").unwrap();
        editor.finish_image(true).unwrap();
        editor
            .photo
            .save_samples(&path, json!({"items":[{"x":3}]}))
            .unwrap();
        editor.adjust(false, "contrast", 0.15).unwrap();
        let pixels = (0..128 * 128)
            .flat_map(|i| {
                let x = (i % 128) as f64 - 64. + ((i / 128) as f64 - 64.) * 0.085;
                [(1. / (1. + (-x).exp())) as f32; 3]
            })
            .collect::<Vec<_>>();
        let mut data = analyze(&pixels, 128, 128).unwrap();
        data["roi"] = json!([0, 0, 128, 128]);
        data["analysis_size"] = json!([128, 128]);
        let preview = editor.image.as_ref().unwrap();
        data["display_roi"] = json!([0, 0, preview.width, preview.height]);
        let unknown = editor.measurement_data(&data.to_string(), 0., "").unwrap();
        // A legacy result without a recorded time cannot be dated at export.
        assert_eq!(unknown["summary"]["measured_at"], "");
        let measured = "2025-09-13T07:45:19+02:00";
        data["measured_at"] = json!(measured);
        editor
            .save_measurement(
                &data.to_string(),
                5.,
                "manual_pixel_pitch",
                "  Sesión de prueba  ",
            )
            .unwrap();
        let saved: Value =
            serde_json::from_str(&editor.saved_measurement(path.to_str().unwrap()).unwrap())
                .unwrap();
        assert_eq!(saved["summary"]["measured_at"], measured);
        assert_eq!(saved["summary"]["nyquist_lp_per_mm"], 100.);
        let restored = editor.restore_measurement();
        let calibrated = editor
            .measurement_data(&restored, 4.1, "manual_pixel_pitch")
            .unwrap();
        assert_eq!(calibrated["summary"]["measured_at"], measured);
        assert_eq!(calibrated["summary"]["pixel_pitch_um"], 4.1);
        assert_eq!(calibrated["summary"]["mtf50"], saved["summary"]["mtf50"]);
        let exported = editor
            .format_measurement(&restored, 4.1, "manual_pixel_pitch", true)
            .unwrap();
        assert!(exported.contains(measured));
        assert_eq!(saved["summary"]["pixel_pitch_source"], "manual_pixel_pitch");
        assert!(
            saved["summary"]["post_nyquist"]["samples"]
                .as_u64()
                .unwrap()
                > 0
        );
        assert!(
            saved["curves"]["chromatic_aberration_pixels"]
                .as_array()
                .unwrap()
                .len()
                > 24
        );
        assert!(
            saved["curves"]["mtf_extended"]
                .as_array()
                .unwrap()
                .last()
                .unwrap()["post_nyquist"]
                .as_bool()
                .unwrap()
        );
        let sensor: Value = serde_json::from_str(
            &editor
                .format_measurement(&data.to_string(), 5., "manual_sensor_size", false)
                .unwrap(),
        )
        .unwrap();
        assert_eq!(
            sensor["summary"]["pixel_pitch_source"],
            "manual_sensor_size"
        );
        assert_eq!(sensor["curves"], saved["curves"]);
        assert_eq!(saved["curves"]["mtf"][0]["modulation"], 1.);
        assert_eq!(saved["curves"]["esf"][0]["signal"], data["esf"][0]);
        assert_eq!(editor.photo.data["render_adjustments"]["contrast"], 0.15);
        let (disk, _) = Photo::open(&path, PathBuf::new(), String::new(), "", None).unwrap();
        assert_eq!(disk.data["color_samples"]["items"][0]["x"], 3);
        assert_eq!(disk.data["session"]["name"], "Sesión de prueba");
        assert_eq!(disk.data["outputs"], json!([]));
        let identical = disk.data["mtf_analysis"].clone();
        assert!(
            !editor
                .photo
                .save_mtf(&path, identical.clone(), "Sesión de prueba")
                .unwrap()
        );
        assert!(
            editor
                .photo
                .save_mtf(&path, identical, "Sesión modificada")
                .unwrap()
        );
        assert!(disk.data.get("recipe").is_none());
        assert!(disk.data.get("render_adjustments").is_none());
    }
    #[test]
    fn tiff_editor_measures_optimises_and_reopens_a_saved_edge() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("borde con color.tiff");
        let (w, h) = (144usize, 132usize);
        let mut pixels = Vec::with_capacity(w * h * 3);
        for y in 0..h {
            for x in 0..w {
                let d = (x as f64 - 72.) + (y as f64 - 66.) * 0.12;
                for shift in [-0.4, 0., 0.25] {
                    let v = 0.18 + 0.64 / (1. + (-(d - shift) / 1.4).exp());
                    pixels.push((65535. * v).round_ties_even() as u16);
                }
            }
        }
        let mut file = fs::File::create(&path).unwrap();
        tiff::encoder::TiffEncoder::new(&mut file)
            .unwrap()
            .write_image::<tiff::encoder::colortype::RGB16>(w as u32, h as u32, &pixels)
            .unwrap();
        drop(file);
        let before = fs::read(&path).unwrap();
        let open = || {
            let mut editor = Editor::new();
            editor.start_image(path.to_str().unwrap(), "").unwrap();
            editor.finish_image(true).unwrap();
            editor
        };
        let mut editor = open();
        assert!(editor.restore_measurement().is_empty());
        let json = |text: &str| serde_json::from_str::<Value>(text).unwrap();
        let baseline = json(&editor.edge_measurement(22, 16, 100, 100).unwrap());
        let mut search = editor.auto_edge(22, 16, 100, 100).unwrap();
        assert_eq!(search.count(), 111);
        while search.count() != 0 {
            search.step()
        }
        let best = json(&search.optimal().unwrap());
        assert!(best["amount_slider"].as_i64().unwrap() > 0);
        assert!(best["halo"].as_f64().unwrap() <= 0.025);
        editor
            .adjust(true, "sharpen", best["amount_slider"].as_f64().unwrap())
            .unwrap();
        editor
            .adjust(true, "radius", best["radius_slider"].as_f64().unwrap())
            .unwrap();
        let text = editor.edge_measurement(22, 16, 100, 100).unwrap();
        let chosen = json(&text);
        let time = chosen["measured_at"].as_str().unwrap();
        assert!(chrono::DateTime::parse_from_rfc3339(time).is_ok());
        assert!(
            chosen["metrics"]["mtf50"].as_f64().unwrap()
                > baseline["metrics"]["mtf50"].as_f64().unwrap()
        );
        assert_eq!(chosen["metrics"]["mtf50p"], best["effective_mtf50"]);
        editor
            .save_measurement(&text, 4.0, "manual_pixel_pitch", "probraw_session")
            .unwrap();
        let rows = json(
            &editor
                .measurement_tables(&text, 4.0, "manual_pixel_pitch")
                .unwrap(),
        );
        assert_eq!(rows["metrics"].as_array().unwrap().len(), 20);
        assert_eq!(rows["context"].as_array().unwrap().len(), 15);
        let saved = editor
            .format_measurement(&text, 4.0, "manual_pixel_pitch", false)
            .unwrap();
        let csv = editor
            .format_measurement(&text, 4.0, "manual_pixel_pitch", true)
            .unwrap();
        assert!(csv.contains("mtf_extended,") && csv.contains("chromatic_aberration_pixels,"));
        assert!(editor.mtf_target(path.to_str().unwrap()).is_err());
        let file = dir.path().join("medición ñ.csv");
        let target = editor.mtf_target(file.to_str().unwrap()).unwrap();
        editor
            .save_mtf_csv(&target, &text, 4.0, "manual_pixel_pitch")
            .unwrap();
        let exported = fs::read_to_string(&file).unwrap();
        assert_eq!(exported.lines().count(), csv.lines().count());
        assert!(!exported.contains("\r\r\n"));
        assert!(
            exported.contains("mtf_extended,") && exported.contains("chromatic_aberration_pixels,")
        );
        let existing = editor.mtf_target(file.to_str().unwrap()).unwrap();
        assert!(existing.replaces_file());
        fs::write(&file, b"another version").unwrap();
        assert!(
            editor
                .save_mtf_csv(&existing, &text, 4.0, "manual_pixel_pitch")
                .is_err()
        );
        assert_eq!(fs::read(&file).unwrap(), b"another version");
        let reopened = open();
        let raw = reopened.restore_measurement();
        let restored = json(&raw);
        assert_eq!(restored["pitch"], 4.0);
        assert_eq!(restored["display_roi"], json!([22, 16, 100, 100]));
        let report = json(
            &reopened
                .format_measurement(&raw, 4.0, "manual_pixel_pitch", false)
                .unwrap(),
        );
        assert_eq!(report["summary"]["measured_at"], time);
        assert_eq!(json(&saved)["summary"]["measured_at"], time);
        assert!(csv.contains(time));
        assert_eq!(exported, csv);
        assert_eq!(report["curves"], json(&saved)["curves"]);
        assert_eq!(
            report["summary"]["post_nyquist"],
            chosen["metrics"]["post_nyquist"]
        );
        assert_eq!(fs::read(path).unwrap(), before);
    }
    #[test]
    fn blur_reduces_frequency() {
        let measure = |width: f64| {
            let pixels = (0..128 * 128)
                .flat_map(|i| {
                    let d = (i % 128) as f64 - 64. + ((i / 128) as f64 - 64.) * 0.085;
                    [(1. / (1. + (-d / width).exp())) as f32; 3]
                })
                .collect::<Vec<_>>();
            let v = analyze(&pixels, 128, 128).unwrap();
            assert_eq!(v["mtf"][0], 1.);
            assert_eq!(v["metrics"]["ca_red_green"], 0.);
            v["metrics"]["mtf50"].as_f64().unwrap()
        };
        assert!(measure(0.8) > measure(2.));
    }
}
