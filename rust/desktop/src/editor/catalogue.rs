//! Table editing shares catalogue validation with the native RAW chart sampler.
use super::{Editor, Result};
use core_rs::port::sha256_file;
use serde_json::{Value, json};
use std::{collections::HashSet, fs, io::Write, path::Path};

const BUILTIN: &[u8] = include_bytes!(
    "../../../../src/probraw/resources/references/colorchecker24_colorchecker2005_d50.json"
);

fn checked(doc: &Value) -> Result<()> {
    let rows = doc["patches"]
        .as_array()
        .filter(|v| !v.is_empty())
        .ok_or("La referencia no contiene parches")?;
    let mut ids = HashSet::new();
    for (i, p) in rows.iter().enumerate() {
        let id = p["patch_id"].as_str().unwrap_or("").trim();
        if id.is_empty() {
            return Err(format!("Fila {}: falta patch_id", i + 1));
        }
        if !ids.insert(id) {
            return Err(format!("patch_id duplicado: {id}"));
        }
        if !p["reference_lab"]
            .as_array()
            .is_some_and(|lab| lab.len() == 3 && lab.iter().all(Value::is_number))
        {
            return Err("Cada parche requiere tres coordenadas Lab numéricas".into());
        }
    }
    if !chart_rs::port::accepts_catalogue(doc) {
        return Err("Referencia no válida. Compruebe D50, observador de 2 grados, fuente e identificadores de parche.".into());
    }
    Ok(())
}
pub(crate) fn catalogue(path: &str) -> Result<String> {
    let bytes = if path.is_empty() {
        BUILTIN.to_vec()
    } else {
        fs::read(path).map_err(|e| e.to_string())?
    };
    let doc: Value = serde_json::from_slice(&bytes).map_err(|e| e.to_string())?;
    if !doc.is_object() {
        return Err("El JSON de referencia debe ser un objeto.".into());
    }
    use sha2::{Digest, Sha256};
    let digest = format!("{:x}", Sha256::digest(&bytes));
    Ok(json!({"document":doc,"revision":digest}).to_string())
}
pub(crate) fn chart_reference(path: &str) -> Result<String> {
    let raw: Value = serde_json::from_str(&catalogue(path)?).map_err(|e| e.to_string())?;
    let doc = &raw["document"];
    checked(doc)?;
    Ok(format!(
        "{} / {} / {} | {} parches | {}",
        doc["chart_name"].as_str().unwrap_or("Carta"),
        doc["chart_version"].as_str().unwrap_or(""),
        doc["illuminant"].as_str().unwrap_or(""),
        doc["patches"].as_array().unwrap().len(),
        doc["reference_source"]
            .as_str()
            .or_else(|| doc["source"].as_str())
            .unwrap_or("")
    ))
}
pub(crate) fn swatch(l: f64, a: f64, b: f64) -> u32 {
    if ![l, a, b].iter().all(|v| v.is_finite()) {
        return 0;
    }
    let y = (l + 16.) / 116.;
    let inv = |v: f64| {
        let d = 6. / 29.;
        if v > d {
            v.powi(3)
        } else {
            3. * d * d * (v - 4. / 29.)
        }
    };
    let xyz = [
        0.96422 * inv(y + a / 500.),
        inv(y),
        0.82521 * inv(y - b / 200.),
    ];
    let dot = |[x, y, z]: [f64; 3], [r, g, b]: [f64; 3]| r * x + g * y + b * z;
    let d65 = [
        [0.9554734, -0.0230985, 0.0632593],
        [-0.0283697, 1.0099956, 0.0210414],
        [0.0123140, -0.0205077, 1.3303659],
    ]
    .map(|m| dot(m, xyz));
    [
        [3.2404542, -1.5371385, -0.4985314],
        [-0.9692660, 1.8760108, 0.0415560],
        [0.0556434, -0.2040259, 1.0572252],
    ]
    .into_iter()
    .fold(0, |packed, m| {
        let v = dot(m, d65).clamp(0., 1.);
        let nonlinear = if v <= 0.0031308 {
            12.92 * v
        } else {
            1.055 * v.powf(1. / 2.4) - 0.055
        };
        (packed << 8) | (255. * nonlinear).round_ties_even() as u32
    })
}

impl Editor {
    pub fn save_catalogue(&mut self, request: &str) -> Result<String> {
        let req: Value = serde_json::from_str(request).map_err(|e| e.to_string())?;
        let doc = &req["document"];
        checked(doc)?;
        let folder = if let Some(session) = &self.session {
            session.references()?
        } else {
            let root = Path::new(req["root"].as_str().unwrap_or(""));
            if !root.is_absolute() {
                return Err("Indique una carpeta de sesión".into());
            }
            let folder = root.join("00_configuraciones/references");
            if root.is_symlink()
                || root.join("00_configuraciones").is_symlink()
                || folder.is_symlink()
            {
                return Err("Carpeta de referencias enlazada".into());
            }
            folder
        };
        fs::create_dir_all(&folder).map_err(|e| e.to_string())?;
        let target = Path::new(req["target"].as_str().unwrap_or(""));
        let editing = target.is_file()
            && !target.is_symlink()
            && target
                .extension()
                .is_some_and(|e| e.eq_ignore_ascii_case("json"))
            && target.parent().and_then(|p| p.canonicalize().ok())
                == Some(folder.canonicalize().map_err(|e| e.to_string())?);
        let mut file = tempfile::NamedTempFile::new_in(&folder).map_err(|e| e.to_string())?;
        file.write_all(qa_rs::port::dump_unicode(doc).as_bytes())
            .and_then(|_| file.as_file().sync_all())
            .map_err(|e| e.to_string())?;
        let saved = if editing {
            let conflict = "Otra aplicación modificó la referencia. Vuelva a abrir la tabla.";
            let old = fs::read(target).map_err(|e| e.to_string())?;
            if sha256_file(target).map_err(|e| e.to_string())?
                != req["revision"].as_str().unwrap_or("")
            {
                return Err(conflict.into());
            }
            crate::session::replace_snapshot(file, target, &old, conflict)?;
            target.to_path_buf()
        } else {
            let label = ["chart_name", "chart_version", "illuminant"]
                .map(|k| doc[k].as_str().unwrap_or(""))
                .join(" / ");
            let name = crate::session::profiles::slug(
                req["name"]
                    .as_str()
                    .filter(|n| !n.is_empty())
                    .unwrap_or(&label),
            );
            let mut n = 1;
            loop {
                let path = folder.join(if n == 1 {
                    format!("{name}.json")
                } else {
                    format!("{name}_v{n:03}.json")
                });
                match file.persist_noclobber(&path) {
                    Ok(_) => break path,
                    Err(e) if e.error.kind() == std::io::ErrorKind::AlreadyExists => {
                        file = e.file;
                        n += 1;
                    }
                    Err(e) => return Err(e.to_string()),
                }
            }
        };
        let saved = saved.to_string_lossy().to_string();
        if let Some(session) = &mut self.session {
            session.reference_path(&saved).map_err(|e| {
                format!("Referencia guardada en {saved}. Error al actualizar la sesión: {e}")
            })?;
        }
        Ok(saved)
    }
}
