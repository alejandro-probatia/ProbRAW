//! Differential test driver. Inputs are RGB float32 crops and boundary data,
//! never intermediate values from a second measurement implementation.
use probraw_mtf::{Context, analyze, csv, payload};
use serde_json::Value;
use std::{fs, path::Path};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let dir = std::env::args_os().nth(1).expect("directory");
    let root = Path::new(&dir);
    let cases: Value = serde_json::from_slice(&fs::read(root.join("cases.json"))?)?;
    for case in cases.as_array().unwrap() {
        let at = root.join(case["id"].as_str().unwrap());
        let data = fs::read(at.join("rgb.f32"))?;
        let pixels = data
            .chunks_exact(4)
            .map(|b| f32::from_le_bytes(b.try_into().unwrap()))
            .collect::<Vec<_>>();
        let [w, h] = [2, 3].map(|i| case["roi"][i].as_u64().unwrap() as usize);
        match analyze(&pixels, w, h) {
            Ok(mut result) => {
                result["roi"] = case["roi"].clone();
                let context = Context {
                    path: Path::new(case["file"].as_str().unwrap()),
                    size: serde_json::from_value(case["size"].clone())?,
                    display_size: serde_json::from_value(case["display_size"].clone())?,
                    display_roi: serde_json::from_value(case["display_roi"].clone())?,
                    pitch: case["pitch"].as_f64().unwrap_or_default(),
                    pitch_source: case["pitch_source"].as_str(),
                    measured_at: case["time"].as_str().unwrap(),
                };
                let report = payload(&result, context)?;
                let text = |v: &Value| json_rs::dump_unicode(v).replace("\r\n", "\n");
                let saved: Value = serde_json::from_str(&text(&report))?;
                let restored =
                    probraw_mtf::restore(&saved, context.display_size).ok_or("restore")?;
                fs::write(
                    at.join("restored.json"),
                    text(&payload(&restored, context)?),
                )?;
                fs::write(
                    at.join("native.tables"),
                    text(&probraw_mtf::tables(&report)),
                )?;
                fs::write(
                    at.join("native.json"),
                    json_rs::dump_unicode(&report).replace("\r\n", "\n"),
                )?;
                fs::write(at.join("native.csv"), csv(&report))?;
                fs::write(at.join("native.all"), serde_json::to_vec(&result)?)?;
            }
            Err(msg) => fs::write(at.join("native.err"), msg)?,
        }
    }
    Ok(())
}
