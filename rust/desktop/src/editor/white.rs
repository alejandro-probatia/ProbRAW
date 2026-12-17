//! Materialise full panel settings for each edit, including sparse older
//! sidecars. Keep the final illuminant separate from the sensor WB.
use super::{Editor, Result, is_raw, json, tone_histogram};
use crate::ffi::{NeutralReading, ProfileControls};
use crate::photo::queue::{current_controls, neutral_detail, neutral_render};

const WHITE_POINTS: [(&str, i32); 8] = [
    ("A / tungsteno (2856 K)", 2856),
    ("D50 (5003 K)", 5003),
    ("D55 (5503 K)", 5503),
    ("Flash / D55 (5500 K)", 5500),
    ("D60 (6000 K)", 6000),
    ("D65 (6504 K)", 6504),
    ("D75 (7504 K)", 7504),
    ("Personalizado", 0),
];
pub(crate) fn illuminants() -> Vec<String> {
    WHITE_POINTS
        .iter()
        .map(|(name, _)| (*name).to_owned())
        .collect()
}

enum Edit<'a> {
    Slider(&'a str, f64),
    Detail(&'a str, i32, bool),
    ResetDetail,
    Grading,
    Tone { all: bool },
    Preset(usize),
    Fine(i32, f64),
    Sample(i32, f64),
    Reset,
}

impl Editor {
    pub fn select_light(&mut self, index: i32, controls: &ProfileControls) -> Result<()> {
        self.edit_panels(Edit::Preset(index as usize), controls)
    }
    pub fn fine_white(
        &mut self,
        temperature: i32,
        tint: f64,
        controls: &ProfileControls,
    ) -> Result<()> {
        self.edit_panels(Edit::Fine(temperature, tint), controls)
    }
    pub fn reset_color(&mut self, controls: &ProfileControls) -> Result<()> {
        self.edit_panels(Edit::Reset, controls)
    }
    pub fn pick_white(
        &mut self,
        x: f64,
        y: f64,
        controls: &ProfileControls,
    ) -> Result<NeutralReading> {
        let image = self
            .image
            .as_ref()
            .ok_or("No hay imagen cargada para muestrear.")?;
        // The RAW cache stores scene samples. The reference picker reads
        // the decoded preview, after exposure and the recipe curve but
        // before any interactive white, brightness or contrast adjustment.
        let gain = 2f64.powf(self.settings.exposure) as f32;
        let curve = self.settings.curve();
        let patch = crate::adjustments::neutral::sample(image, x, y, |v| {
            let sample = if self.high_byte {
                tone_histogram::preview(v)
            } else {
                v
            };
            super::port::render_sample(sample, gain, curve)
        })?;
        let (temperature, tint) = patch.estimate();
        let [r, g, b] = patch
            .rgb
            .map(|n| (f64::from(n) * 255.).round_ties_even() as u8);
        self.edit_panels(Edit::Sample(temperature, tint), controls)?;
        Ok(NeutralReading {
            label: format!(
                "Punto neutro: RGB {r}, {g}, {b} ({} px) -> {temperature} K / matiz {tint:+.1}",
                patch.count
            ),
            status: format!("Balance neutro aplicado: {temperature} K, matiz {tint:+.1}"),
        })
    }

    pub fn edit_slider(&mut self, key: &str, value: f64, controls: &ProfileControls) -> Result<()> {
        self.edit_panels(Edit::Slider(key, value), controls)
    }
    pub fn reset_grade(&mut self, controls: &ProfileControls) -> Result<()> {
        self.edit_panels(Edit::Grading, controls)
    }
    pub fn reset_tone(&mut self, all: bool, controls: &ProfileControls) -> Result<()> {
        self.edit_panels(Edit::Tone { all }, controls)
    }
    pub fn edit_detail(
        &mut self,
        key: &str,
        value: i32,
        continuation: bool,
        controls: &ProfileControls,
    ) -> Result<()> {
        self.edit_panels(Edit::Detail(key, value, continuation), controls)
    }
    pub fn reset_detail(&mut self, controls: &ProfileControls) -> Result<()> {
        self.edit_panels(Edit::ResetDetail, controls)
    }
    fn edit_panels(&mut self, edit: Edit<'_>, controls: &ProfileControls) -> Result<()> {
        if (self.image.is_none() && !self.selecting()) || self.decoding() {
            return Err("Abra una imagen".into());
        }
        let (source, photo, base) = self.panel_source();
        let mut recipe = base.clone();
        let mut data = photo.data.clone();
        let (mut color, mut detail) = current_controls(&data, &recipe);
        let previous = &data["render_adjustments"];
        color["geometry"] = if previous["geometry"].is_object() {
            previous["geometry"].clone()
        } else {
            neutral_render()["geometry"].clone()
        };
        // An early native build stored gains instead of the two user controls.
        // On an explicit change replace those gains, avoiding a double correction.
        if let Some(fields) = previous.as_object() {
            for (key, value) in fields {
                let keep_gains = matches!(
                    edit,
                    Edit::Slider(..)
                        | Edit::Grading
                        | Edit::Tone { .. }
                        | Edit::Detail(..)
                        | Edit::ResetDetail
                );
                if (keep_gains || key != "neutral_gains") && color.get(key).is_none() {
                    color[key] = value.clone();
                }
            }
        }
        let tone = |k: &str| {
            matches!(
                k,
                "brightness_ev"
                    | "contrast"
                    | "shadows"
                    | "highlights"
                    | "whites"
                    | "blacks"
                    | "white_point"
                    | "black_point"
                    | "midtone"
            )
        };
        let mut preset = None;
        match edit {
            Edit::Detail(key, value, _) => {
                let range = match key {
                    "sharpen" => 0..=300,
                    "radius" => 1..=80,
                    "noise_luma" | "noise_color" => 0..=100,
                    "ca_red" | "ca_blue" => -100..=100,
                    _ => return Err("Ajuste de nitidez desconocido".into()),
                };
                if !range.contains(&value) {
                    return Err("Ajuste de nitidez fuera de rango".into());
                }
                detail[key] = json!(value);
            }
            Edit::ResetDetail => detail = neutral_detail(),
            Edit::Slider(key, value) => {
                if !value.is_finite()
                    || !(tone(key)
                        || matches!(key, "vibrance" | "saturation")
                        || (key.starts_with("grade_") && color[key].is_number()))
                {
                    return Err("Ajuste no disponible".into());
                }
                color[key] = json!(value);
            }
            Edit::Grading | Edit::Tone { .. } => {
                // Commit the entire group as a single undoable adjustment.
                for (key, value) in neutral_render().as_object().unwrap() {
                    let reset = match edit {
                        Edit::Grading => key.starts_with("grade_"),
                        Edit::Tone { all } => key.starts_with("tone_curve_") || (all && tone(key)),
                        _ => unreachable!(),
                    };
                    if reset {
                        color[key] = value.clone();
                    }
                }
            }
            Edit::Preset(idx) => preset = Some(idx),
            Edit::Reset => {
                color["vibrance"] = json!(0.0);
                color["saturation"] = json!(0.0);
                preset = Some(1);
            }
            Edit::Fine(temp, tint) | Edit::Sample(temp, tint) => {
                if !(2000..=12000).contains(&temp) || !(-100.0..=100.0).contains(&tint) {
                    return Err("Temperatura o matiz fuera de rango".into());
                }
                if matches!(edit, Edit::Sample(_, _)) {
                    color["illuminant"] = json!("Personalizado");
                }
                color["temperature_kelvin"] = json!(temp);
                color["tint"] = json!(tint);
            }
        }
        if let Some(idx) = preset {
            let &(name, temp) = WHITE_POINTS.get(idx).ok_or("Iluminante desconocido")?;
            if temp != 0 {
                if color["illuminant"] != name {
                    recipe["illuminant_metadata"] = json!(name.split('(').next().unwrap().trim());
                }
                color["temperature_kelvin"] = json!(temp);
                color["tint"] = json!(0.0);
            }
            color["illuminant"] = json!(name);
        }
        data["render_adjustments"] = color;
        data["detail_adjustments"] = detail;
        if photo.autosave && is_raw(source) {
            let reference = controls.reference.trim();
            recipe["chart_reference"] = json!((!reference.is_empty()).then_some(reference));
            recipe["argyll_colprof_args"] = crate::calibrate::flags(&controls.setup)?;
            if self
                .session
                .as_ref()
                .is_none_or(|s| !s.has_active_development())
            {
                data["development_profile"] = json!({"id":"","name":"Ajustes actuales","kind":"manual","profile_type":"basic"});
            }
        }
        if data != photo.data || recipe != *base {
            super::samples::invalidate(&mut data);
            // The first movement records the pre-drag state. Subsequent
            // values within the same pointer gesture share its undo step.
            if !self.selecting() && !matches!(edit, Edit::Detail(_, _, true)) {
                self.remember();
            }
            if let Some(session) = &mut self.session
                && matches!(edit, Edit::Detail(..) | Edit::ResetDetail)
            {
                session.set_adjustment("detail", "");
            }
            if let Some(s) = &mut self.choice {
                s.photo.data = data;
                s.recipe = recipe;
                s.photo.dirty = true;
            } else {
                self.photo.data = data;
                self.recipe = recipe;
                self.photo.dirty = true;
            }
        }
        Ok(())
    }
}
