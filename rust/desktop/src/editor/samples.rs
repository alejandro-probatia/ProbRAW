//! Lab annotations live with the image, never with the current monitor.
//! The only 8-bit values used for measurements are the displayed marker colours.
use super::{Editor, Raster, Result, Settings};
use crate::{adjustments::Adjust, gamut};
use color_rs::port::{delta_e76, delta_e2000};
use core_rs::port::render_sample;
use serde_json::{Value as J, json};
use std::{
    path::Path,
    sync::{Arc, atomic::Ordering},
    thread::{self, JoinHandle},
};

type V = [f64; 3];
const GROUP: &str = "Conjunto 1";
const NOTE: &str = "Aviso de precision: Lab, Delta E y gamut solo son fiables si esta imagen usa un ICC generado por ProbRAW; con perfiles genericos o cargados manualmente los valores son orientativos.";

fn name(v: &J) -> &str {
    v.as_str()
        .map(str::trim)
        .filter(|s| !s.is_empty())
        .unwrap_or(GROUP)
}
fn triplet(v: &J) -> Option<V> {
    let a = [v[0].as_f64()?, v[1].as_f64()?, v[2].as_f64()?];
    a.iter().all(|n| n.is_finite()).then_some(a)
}
fn chroma([_, a, b]: V) -> f64 {
    (a * a + b * b).sqrt()
}
fn group(groups: &mut Vec<String>, g: &str) {
    if !groups.iter().any(|k| k == g) {
        groups.push(g.into());
    }
}
// Invalidate at edit time, before a timer can persist the new settings.
// Keep the last numeric values for remeasurement and undo, but exclude
// them from the table, cards, graph and group comparisons until then.
pub(super) fn invalidate(data: &mut J) {
    if let Some(rows) = data
        .get_mut("color_samples")
        .and_then(|v| v.get_mut("samples"))
        .and_then(J::as_array_mut)
    {
        for row in rows.iter_mut().filter(|v| v.is_object()) {
            row["reading_status"] = json!("pending");
        }
    }
}

fn normalized(data: &J, path: &Path) -> J {
    let mut groups = Vec::new();
    for g in data["groups"].as_array().into_iter().flatten() {
        group(&mut groups, name(g));
    }
    let mut rows = Vec::new();
    for s in data["samples"].as_array().into_iter().flatten() {
        let (Some(rgb), Some(lab)) = (triplet(&s["rgb"]), triplet(&s["lab"])) else {
            continue;
        };
        let g = name(&s["group"]);
        group(&mut groups, g);
        let mut row = s.clone();
        row["group"] = json!(g);
        row["rgb"] = json!(rgb.map(|v| v.clamp(0., 1.)));
        row["chroma"] = json!(chroma(lab));
        for (k, v) in [
            ("matrix", "1x1"),
            ("reading_status", "ok"),
            ("name", ""),
            ("note", ""),
            ("marker_color", "#22d3ee"),
            ("marker_text_color", "#ffffff"),
        ] {
            if row[k].as_str().is_none_or(str::is_empty) {
                row[k] = json!(v);
            }
        }
        rows.push(row);
    }
    if groups.is_empty() {
        groups.push(GROUP.to_owned());
    }
    let selected = |key: &str| {
        groups
            .iter()
            .find(|x| *x == name(&data[key]))
            .unwrap_or(&groups[0])
    };
    // QDir uses forward slashes even on Windows. The sidecar follows
    // pathlib, including the native separator in its lookup key.
    let path = path.to_string_lossy();
    #[cfg(windows)]
    let path = path.replace('/', "\\");
    json!({"schema":"org.probatia.probraw.color-samples.v1","schema_version":1,
        "source_path":path,"source_key":path.to_lowercase(),
        "groups":groups,"active_group":selected("active_group"),
        "group_reference":selected("group_reference"),"samples":rows})
}
fn rgba(rgb: [u8; 3]) -> (String, &'static str) {
    let [r, g, b] = rgb.map(f64::from);
    (
        format!("#{:02x}{:02x}{:02x}", rgb[0], rgb[1], rgb[2]),
        if (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255. >= 0.62 {
            "#202020"
        } else {
            "#ffffff"
        },
    )
}
fn change(mut data: J, cmd: &J) -> Result<J> {
    let value = cmd["value"].as_str().unwrap_or("");
    let n = cmd["row"].as_u64().unwrap_or(u64::MAX) as usize;
    let op = cmd["op"].as_str().unwrap_or("");
    let rows = data["samples"].as_array_mut().unwrap();
    match op {
        "clear" => {
            rows.clear();
            data["groups"] = json!([GROUP]);
            data["active_group"] = json!(GROUP);
            data["group_reference"] = json!(GROUP);
        }
        "delete" => {
            // Indices refer to the sheet before the edit. Validate the whole
            // selection before saving anything. One gesture creates one undo.
            let mut remove = vec![false; rows.len()];
            let mut mark = |index: &J| -> Result<()> {
                let slot = index
                    .as_u64()
                    .and_then(|i| usize::try_from(i).ok())
                    .and_then(|i| remove.get_mut(i))
                    .ok_or("Seleccione una muestra")?;
                if *slot {
                    return Err("Selección de muestras duplicada".into());
                }
                *slot = true;
                Ok(())
            };
            match cmd.get("rows") {
                None => mark(&cmd["row"])?,
                Some(J::Array(indices)) if !indices.is_empty() => {
                    for index in indices {
                        mark(index)?;
                    }
                }
                _ => return Err("Seleccione una muestra".into()),
            }
            let mut flags = remove.into_iter();
            rows.retain(|_| !flags.next().unwrap());
        }
        "new" | "active_group" | "group_reference" | "group" => {
            let g = name(&cmd["value"]);
            if op == "group" {
                rows.get_mut(n).ok_or("Seleccione una muestra")?["group"] = json!(g);
            } else {
                data[if op == "new" { "active_group" } else { op }] = json!(g);
            }
            let groups = data["groups"].as_array_mut().unwrap();
            if !groups.iter().any(|v| v == g) {
                groups.push(json!(g));
            }
        }
        _ => {
            let s = rows.get_mut(n).ok_or("Seleccione una muestra")?;
            match op {
                "marker" => {
                    if value.len() != 7 || !value.starts_with('#') || !value.is_ascii() {
                        return Err("Color no válido".into());
                    }
                    let rgb =
                        u32::from_str_radix(&value[1..], 16).map_err(|_| "Color no válido")?;
                    let (fill, ink) = rgba([(rgb >> 16) as u8, (rgb >> 8) as u8, rgb as u8]);
                    s["marker_color"] = json!(fill);
                    s["marker_text_color"] = json!(ink);
                    // Only a confirmed user choice pins the display colour.
                    // Existing v1 sheets do not record how a colour was chosen.
                    s["marker_manual"] = json!(true);
                }
                "name" | "note" => s[op] = json!(value),
                _ => return Err("Operación de muestras desconocida".into()),
            }
        }
    }
    Ok(data)
}
fn de([l, a, b]: V, [ll, aa, bb]: V) -> Result<f64> {
    delta_e2000(l, a, b, ll, aa, bb)
}
fn deltas(p: V, reference: Option<V>) -> Result<[String; 3]> {
    let Some(q) = reference else {
        return Ok(["--", "--", "--"].map(String::from));
    };
    let d = delta_e76(p[0], p[1], p[2], q[0], q[1], q[2])?;
    Ok([
        format!("{d:.2}"),
        format!("{:.2}", de(p, q)?),
        format!("{:+.2}", chroma(p) - chroma(q)),
    ])
}
fn rgb_text(p: V) -> String {
    let [r, g, b] = p.map(|n| (n * 255.).round_ties_even() as u8);
    format!("{r}, {g}, {b}")
}
fn lab_text([l, a, b]: V) -> String {
    format!("{l:.2}, {a:+.2}, {b:+.2}")
}
fn mean(values: &[V]) -> Option<V> {
    (!values.is_empty()).then(|| {
        std::array::from_fn(|i| values.iter().map(|p| p[i]).sum::<f64>() / values.len() as f64)
    })
}
// Bidirectional nearest neighbours. No quadratic allocation, including when
// the sample sheet is loaded from a large pre-existing session.
fn comparison(left: &[V], right: &[V]) -> Result<[String; 4]> {
    if left.is_empty() || right.is_empty() {
        return Ok(["--", "--", "--", "--"].map(String::from));
    }
    let mut nearest = vec![f64::INFINITY; left.len() + right.len()];
    for (i, &p) in left.iter().enumerate() {
        for (j, &q) in right.iter().enumerate() {
            let d = de(p, q)?;
            nearest[i] = nearest[i].min(d);
            let k = j + left.len();
            nearest[k] = nearest[k].min(d);
        }
    }
    let count = nearest.len() as f64;
    let fraction = nearest.iter().filter(|&&d| d <= 3.).count() as f64 / count;
    Ok([
        format!("{:.1}", fraction * 100.),
        format!(
            "{:.2}",
            nearest.iter().copied().fold(f64::INFINITY, f64::min)
        ),
        format!("{:.2}", nearest.iter().sum::<f64>() / count),
        format!("{:.2}", nearest.into_iter().fold(0., f64::max)),
    ])
}
fn present(data: J) -> Result<String> {
    let rows = data["samples"].as_array().unwrap();
    let groups = data["groups"].as_array().unwrap();
    let current = |s: &J| {
        s["reading_status"]
            .as_str()
            .unwrap_or("")
            .trim()
            .eq_ignore_ascii_case("ok")
    };
    let values = |g: &J, k: &str| {
        rows.iter()
            .filter(|s| &s["group"] == g && current(s))
            .filter_map(|s| triplet(&s[k]))
            .collect::<Vec<_>>()
    };
    let reference = &data["group_reference"];
    let points = values(reference, "lab");
    let center = mean(&points);
    let mut summaries = vec![];
    for g in groups {
        let labs = values(g, "lab");
        let primary = g == reference;
        let mut row = vec![g.as_str().unwrap().to_string(), labs.len().to_string()];
        if let Some(lab) = mean(&labs) {
            let distances = labs
                .iter()
                .map(|&p| de(p, lab))
                .collect::<Result<Vec<_>>>()?;
            let avg = distances.iter().sum::<f64>() / labs.len() as f64;
            let max = distances.into_iter().fold(0., f64::max);
            let [d76, d00, dc] = if primary {
                ["ref", "ref", "ref"].map(String::from)
            } else {
                deltas(lab, center)?
            };
            let [percent, low, mid, high] = if primary {
                ["100.0", "0.00", "0.00", "0.00"].map(String::from)
            } else {
                comparison(&labs, &points)?
            };
            row.extend([
                rgb_text(mean(&values(g, "rgb")).unwrap()),
                lab_text(lab),
                format!("{:.2}", chroma(lab)),
                format!("{avg:.2}"),
                format!("{max:.2}"),
                String::new(),
                percent,
                d76,
                d00,
                low,
                mid,
                high,
                dc,
            ]);
        } else {
            row.resize(15, "--".into());
        }
        row[7] = if primary {
            "ref"
        } else {
            reference.as_str().unwrap()
        }
        .to_owned();
        summaries.push(row);
    }
    let mut readings = vec![];
    let mut message = "Color Lab: sin muestra".to_owned();
    for (i, s) in rows.iter().enumerate() {
        let text = |key: &str| s[key].as_str().unwrap_or("").to_string();
        let x = s["x"].as_i64().unwrap_or(0);
        let y = s["y"].as_i64().unwrap_or(0);
        let n = i + 1;
        let matrix = text("matrix");
        let count = s["count"].as_u64().unwrap_or(0);
        let mut row = vec![
            n.to_string(),
            text("group"),
            text("name"),
            text("note"),
            format!("{x},{y}"),
            matrix.clone(),
        ];
        if row[2].is_empty() {
            row[2] = format!("Muestra {n}");
        }
        if current(s) {
            let lab = triplet(&s["lab"]).unwrap();
            let rgb = rgb_text(triplet(&s["rgb"]).unwrap());
            let c = format!("{:.2}", chroma(lab));
            let [d76, d00, dc] = deltas(lab, center)?;
            let inside = |k: &str| if s[k] == true { "dentro" } else { "fuera" };
            let a = inside("inside_a");
            let b = inside("inside_b");
            let common = if s["inside_common"] == true {
                "si"
            } else {
                "no"
            };
            let label_a = text("label_a");
            let label_b = text("label_b");
            let lab = lab_text(lab);
            let delta = if center.is_some() {
                format!(" | DE76 ref {d76}; DE00 ref {d00}; DC* ref {dc}")
            } else {
                String::new()
            };
            message = format!(
                "Muestra {n}: Color Lab x={x}, y={y} {matrix} ({count} px) | RGB {rgb} | Lab {lab}; C* {c}{delta} | {label_a}: {a}; {label_b}: {b}; gama comun: {common}"
            );
            row.extend([rgb, lab, c, a.into(), b.into(), common.into(), d76, d00, dc]);
        } else {
            row.resize(8, "pendiente".into());
            row.resize(15, "--".into());
            message = "Color Lab: muestras pendientes de recalculo exacto".into();
        }
        readings.push(row);
    }
    Ok(
        json!({"data":data,"table":readings,"summary":summaries,"message":message,"warning":NOTE})
            .to_string(),
    )
}

struct Source {
    image: Arc<Raster>,
    settings: Settings,
    adjustments: Option<Adjust>,
    profile: String,
}
fn median(mut v: Vec<f32>) -> f64 {
    v.sort_unstable_by(f32::total_cmp);
    f64::from((v[v.len() / 2] + v[(v.len() - 1) / 2]) * 0.5)
}
impl Source {
    fn batch(self, mut data: J, cmd: J) -> Result<J> {
        let (w, h) = (self.image.width as usize, self.image.height as usize);
        let gain = 2f64.powf(self.settings.exposure) as f32;
        let curve = self.settings.curve();
        // A 16-bit TIFF's quick preview may use only the high byte.
        // The real-pixel eyedropper always consumes the decoded float image.
        let render = |v: f32| render_sample(v, gain, curve);
        let processed = self.adjustments.map(|adjust| {
            let mut result = self
                .image
                .rgb
                .iter()
                .map(|&v| render(v))
                .collect::<Vec<_>>();
            adjust.apply(&mut result, w);
            result
        });
        let mut values = vec![];
        let source = data["source_path"].clone();
        let rows = data["samples"].as_array_mut().unwrap();
        for (i, s) in rows.iter_mut().enumerate() {
            let coord = |k: &str, limit: usize| {
                s[k].as_f64()
                    .unwrap_or_default()
                    .round_ties_even()
                    .clamp(0., (limit - 1) as f64) as usize
            };
            let (x, y) = (coord("x", w), coord("y", h));
            let r = match s["matrix"].as_str() {
                Some("17x17") => 8,
                Some("9x9") => 4,
                Some("5x5") => 2,
                Some("3x3") => 1,
                _ => 0,
            };
            let mut channels: [Vec<f32>; 3] = Default::default();
            for a in y.saturating_sub(r)..=(y + r).min(h - 1) {
                for b in x.saturating_sub(r)..=(x + r).min(w - 1) {
                    let offset = 3 * (a * w + b);
                    let rgb: [f32; 3] = std::array::from_fn(|c| match &processed {
                        Some(v) => v[offset + c],
                        None => render(self.image.rgb[offset + c]),
                    });
                    if rgb.iter().all(|v| v.is_finite()) {
                        for c in 0..3 {
                            channels[c].push(rgb[c].clamp(0., 1.));
                        }
                    }
                }
            }
            if channels[0].is_empty() {
                return Err("La zona muestreada no contiene pixeles validos.".into());
            }
            s["count"] = json!(channels[0].len());
            let rgb = channels.map(median);
            values.push(rgb);
            s["x"] = json!(x);
            s["y"] = json!(y);
            s["image_size"] = json!([w, h]);
            s["rgb"] = json!(rgb);
            // RGB, Lab and gamut are always recomputed from the source.
            // A manual fill and its contrasting text belong to the annotation.
            if s["marker_manual"] != true
                && let Some(marker) = triplet(&cmd["markers"][i])
            {
                let (fill, ink) = rgba(marker.map(|v| v.round_ties_even() as u8));
                s["marker_color"] = json!(fill);
                s["marker_text_color"] = json!(ink);
            }
        }
        let lab = gamut::sample(&self.profile, &values)?;
        let (_, manual) = crate::preferences::monitor();
        let monitor = manual
            .or_else(crate::screen::monitor_file)
            .unwrap_or_default();
        let target = |k: &str| match cmd[k].as_str().unwrap_or_default() {
            "source" => self.profile.as_str(),
            other => other,
        };
        let a = gamut::membership(&lab, target("a"))?;
        let b = gamut::membership(&lab, target("b"))?;
        let precise = cmd["generated"].as_str() == Some(&self.profile);
        let note = if precise {
            format!(
                "Medicion colorimetrica: ICC generado por ProbRAW ({}).",
                Path::new(&self.profile)
                    .file_name()
                    .unwrap_or_default()
                    .to_string_lossy()
            )
        } else {
            NOTE.into()
        };
        for (i, s) in rows.iter_mut().enumerate() {
            s["lab"] = json!(lab[i]);
            s["chroma"] = json!(chroma(lab[i]));
            s["source_profile"] = json!(self.profile);
            s["source_path"] = source.clone();
            s["monitor_profile"] = json!(monitor);
            s["profile_generated_by_app"] = json!(precise);
            s["profile_precision_note"] = json!(note);
            s["inside_a"] = json!(a[i]);
            s["inside_b"] = json!(b[i]);
            s["inside_common"] = json!(a[i] && b[i]);
            s["label_a"] = cmd["label_a"].clone();
            s["label_b"] = cmd["label_b"].clone();
            s["reading_status"] = json!("ok");
        }
        Ok(data)
    }
}
pub(super) struct Reading {
    pub worker: JoinHandle<Result<J>>,
    generation: u64,
    adding: bool,
    session_name: Option<String>,
    previous: J,
}
impl Editor {
    pub fn sample_state(&self) -> Result<String> {
        present(self.sheet())
    }
    pub(super) fn sheet(&self) -> J {
        normalized(&self.photo.data["color_samples"], &self.path)
    }
    fn commit_samples(
        &mut self,
        data: J,
        history: bool,
        session_name: Option<String>,
    ) -> Result<String> {
        let mut photo = self.photo.clone();
        if let Some(name) = session_name {
            photo.session = name;
        }
        let state = present(data.clone())?;
        photo.save_samples(&self.path, data)?;
        if history {
            self.remember_edit(true);
        }
        self.photo = photo;
        self.save_sample_history = false;
        self.raster_settings.remove(&self.path);
        if !super::is_raw(&self.path) {
            self.raster_settings
                .insert(self.path.clone(), (self.photo.clone(), self.recipe.clone()));
        }
        Ok(state)
    }
    pub fn sample_action(&mut self, cmd: &str) -> Result<String> {
        if self.decoding() || self.image.is_none() {
            return Err("Seleccione una imagen.".into());
        }
        if self.reading.is_some() {
            return Err("Color Lab: calculando...".into());
        }
        let cmd: J = serde_json::from_str(cmd).map_err(|e| e.to_string())?;
        let mut data = self.sheet();
        let session_name = cmd["session_name"].as_str().map(str::to_owned);
        let adding = cmd["op"] == "add";
        if !adding && cmd["op"] != "refresh" {
            return self.commit_samples(
                change(data, &cmd)?,
                cmd["op"] != "active_group",
                session_name,
            );
        }
        if !adding && data["samples"].as_array().unwrap().is_empty() {
            return present(data);
        }
        self.require_source()?;
        if adding {
            let n = data["samples"].as_array().unwrap().len() + 1;
            // The sidecar preserves the insertion order of the original
            // measurement. The worker fills every computed field before save.
            let row = json!({
                "x":cmd["x"], "y":cmd["y"], "matrix":cmd["matrix"], "count":null,
                "reading_status":"pending", "rgb":null, "lab":null, "chroma":null,
                "inside_a":null, "inside_b":null, "inside_common":null,
                "label_a":null, "label_b":null, "source_profile":null, "monitor_profile":null,
                "profile_generated_by_app":null, "profile_precision_note":null,
                "marker_color":"#22d3ee", "marker_text_color":"#ffffff",
                "source_path":null, "image_size":null, "group":data["active_group"],
                "name":format!("Muestra {n}"), "note":""
            });
            data["samples"].as_array_mut().unwrap().push(row);
        }
        let profile = self
            .photo
            .sample_profile(cmd["profile_root"].as_str().unwrap_or_default())?
            .to_string_lossy()
            .to_string();
        let source = Source {
            image: Arc::clone(self.image.as_ref().unwrap()),
            settings: self.settings,
            adjustments: Adjust::read(&self.photo.data),
            profile,
        };
        self.reading = Some(Reading {
            worker: thread::spawn(move || source.batch(data, cmd)),
            generation: self.renderer.current.load(Ordering::Relaxed),
            adding,
            session_name,
            previous: self.photo.data["color_samples"].clone(),
        });
        Ok(String::new())
    }
    pub fn take_samples(&mut self, wait: bool) -> Result<String> {
        if !wait
            && self
                .reading
                .as_ref()
                .is_none_or(|j| !j.worker.is_finished())
        {
            return Ok(String::new());
        }
        let job = self.reading.take().ok_or("Sin lecturas pendientes")?;
        let result = job.worker.join().map_err(|_| "Error de lectura de color")?;
        if self.decoding()
            || job.generation != self.renderer.current.load(Ordering::Relaxed)
            || job.previous != self.photo.data["color_samples"]
        {
            // An empty string means the worker is still running. A discarded
            // result is terminal but must not be reported as a completed read.
            return Ok(json!({"discarded":true}).to_string());
        }
        if job.adding {
            return self.commit_samples(result?, true, job.session_name);
        }
        match result {
            Ok(data) => {
                // On a RAW, autosave may have fired while the exact read was
                // running. Finish that write even when no slider is dirty now.
                // TIFF adjustments are transient and must not be baked into
                // the sidecar just because the preview was refreshed.
                if self.photo.autosave
                    && !self.photo.dirty
                    && super::is_raw(&self.path)
                    && job.previous["samples"].as_array().is_some_and(|rows| {
                        rows.iter().any(|row| row["reading_status"] == "pending")
                    })
                {
                    self.save_sample_history = true;
                }
                self.photo.data["color_samples"] = data;
            }
            Err(e) => {
                let mut data = self.sheet();
                for s in data["samples"].as_array_mut().unwrap() {
                    s["reading_status"] = json!("pending");
                }
                self.photo.data["color_samples"] = data;
                return Err(format!(
                    "Color Lab: no se actualizaron las muestras; falta recalculo ICC exacto: {e}"
                ));
            }
        }
        self.sample_state()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn normalize_and_edit_sheet() {
        let src = json!({"groups":["A","A"],"active_group":"unknown",
            "samples":[{"rgb":[2.,0.3,-1.],"lab":[45.,3.,4.],"group":"B"},
                       {"rgb":[],"lab":null}]});
        let data = normalized(&src, Path::new("IMG.tiff"));
        assert_eq!(data["active_group"], "A");
        assert_eq!(data["groups"], json!(["A", "B"]));
        assert_eq!(data["samples"].as_array().unwrap().len(), 1);
        assert_eq!(data["samples"][0]["rgb"], json!([1., 0.3, 0.]));
        assert_eq!(data["samples"][0]["chroma"], 5.);
        assert!(change(data.clone(), &json!({"op":"delete","row":4})).is_err());
        assert!(
            change(
                data.clone(),
                &json!({"op":"marker","row":0,"value":"#xyzxyz"})
            )
            .is_err()
        );
        let next = change(data, &json!({"op":"marker","row":0,"value":"#FFFFCE"})).unwrap();
        assert_eq!(next["samples"][0]["marker_color"], "#ffffce");
        assert_eq!(next["samples"][0]["marker_text_color"], "#202020");
        let empty = change(next, &json!({"op":"clear"})).unwrap();
        assert_eq!(empty["samples"], json!([]));
        assert_eq!(empty["group_reference"], GROUP);
    }
    #[test]
    fn delete_uses_the_original_rows_and_keeps_the_order_and_groups() {
        let sheet =
            json!({"samples":["a","b","c","d","e"],"groups":["g","h"],"group_reference":"g"});
        for indices in [json!([3, 0, 2]), json!([0, 2, 3])] {
            let result = change(sheet.clone(), &json!({"op":"delete","rows":indices})).unwrap();
            assert_eq!(result["samples"], json!(["b", "e"]));
            assert_eq!(result["groups"], sheet["groups"]);
            assert_eq!(result["group_reference"], "g");
        }
        let result = change(sheet, &json!({"op":"delete","row":2})).unwrap();
        assert_eq!(result["samples"], json!(["a", "b", "d", "e"]));
    }

    #[test]
    fn malformed_sample_selections_never_fall_back_to_a_single_row() {
        let sheet = json!({"samples":["a","b","c"]});
        for indices in [
            json!([]),
            json!(null),
            json!([0, 0]),
            json!([1, 3]),
            json!([1, -1]),
            json!([1, 1.2]),
            json!(2),
        ] {
            assert!(
                change(
                    sheet.clone(),
                    &json!({"op":"delete","row":0,"rows":indices})
                )
                .is_err()
            );
        }
    }

    #[test]
    fn recalculation_keeps_manual_markers_and_remeasures_every_pixel() {
        let path = Path::new("a.tiff");
        let row = json!({"x":0,"y":0,"matrix":"1x1","rgb":[0.,0.,0.],"lab":[0.,0.,0.]});
        let legacy = normalized(&json!({"samples":[row,row]}), path);
        let sheet = change(
            legacy.clone(),
            &json!({"op":"marker","row":0,"value":"#FFFF80"}),
        )
        .unwrap();
        // Exercise the same normalization as on reopening a v1 sidecar.
        let stored = serde_json::to_vec(&sheet).unwrap();
        let reopened = normalized(&serde_json::from_slice(&stored).unwrap(), path);
        let recalculate = |sheet, op, colors| {
            Source {
                image: Arc::new(Raster {
                    width: 1,
                    height: 1,
                    rgb: vec![0.4, 0.35, 0.2],
                    icc: None,
                    software: None,
                }),
                settings: Editor::new().settings(),
                adjustments: None,
                profile: "sRGB".into(),
            }
            .batch(
                sheet,
                json!({"op":op,"markers":colors,"a":"source","b":"sRGB"}),
            )
            .unwrap()
        };
        let colors = json!([[22, 44, 66], [22, 44, 66]]);
        let control = recalculate(legacy, "refresh", colors.clone());
        let result = recalculate(reopened, "refresh", colors);
        let rows = &result["samples"];
        assert_eq!(rows[0]["marker_color"], "#ffff80");
        assert_eq!(rows[0]["marker_text_color"], "#202020");
        assert_eq!(rows[1]["marker_color"], "#162c42");
        assert_eq!(rows[1]["marker_text_color"], "#ffffff");
        assert!(rows[1].get("marker_manual").is_none());
        assert_eq!(rows[1], control["samples"][1]);
        assert_ne!(rows[0]["lab"], row["lab"]);
        for key in [
            "rgb",
            "lab",
            "chroma",
            "count",
            "inside_a",
            "inside_b",
            "inside_common",
        ] {
            assert_eq!(rows[0][key], control["samples"][0][key]);
        }
        let changed = change(result, &json!({"op":"marker","row":0,"value":"#080910"})).unwrap();
        let second = recalculate(changed, "add", json!([[33, 55, 77], [200, 200, 200]]));
        assert_eq!(second["samples"][0]["marker_color"], "#080910");
        assert_eq!(second["samples"][0]["marker_text_color"], "#ffffff");
        assert_eq!(second["samples"][1]["marker_color"], "#c8c8c8");
    }

    #[test]
    fn colour_distances_and_clipped_medians() {
        assert_eq!(median(vec![0.4, 0.1, 0.8, 0.6]), 0.5);
        let reference = [50., 0., 0.];
        assert_eq!(deltas([50., 3., 4.], Some(reference)).unwrap()[0], "5.00");
        assert_eq!(deltas(reference, None).unwrap(), ["--", "--", "--"]);
        let a = [reference, [25., 0., 0.]];
        let b = [reference];
        assert_eq!(comparison(&a, &b).unwrap()[0], "66.7");
        assert_eq!(comparison(&a, &b).unwrap(), comparison(&b, &a).unwrap());
    }
}
