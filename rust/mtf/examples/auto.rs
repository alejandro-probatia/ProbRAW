//! Exercise the public preparation and scoring path with a float32 RGB image.
use probraw_mtf::sharp::{Choice, Patch, best, candidates};
use serde_json::{Value, json};
use std::{fs, path::Path};
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let dir = std::env::args_os().nth(1).expect("directory");
    let path = Path::new(&dir);
    let params: Value = serde_json::from_slice(&fs::read(path.join("input.json"))?)?;
    let pixels = fs::read(path.join("linear.f32"))?
        .chunks_exact(4)
        .map(|p| f32::from_le_bytes(p.try_into().unwrap()))
        .collect::<Vec<_>>();
    let patch = Patch::new(
        &pixels,
        serde_json::from_value(params["size"].clone())?,
        serde_json::from_value(params["roi"].clone())?,
    )?;
    let mut scores = vec![];
    let mut records = vec![];
    for (a, r) in candidates(
        params["amount"].as_i64().unwrap() as i32,
        params["radius"].as_i64().unwrap() as i32,
    ) {
        let data = patch.measure(a, r, |_| {})?;
        let choice = Choice::from_measurement(&data, a, r);
        let mut row = choice.summary();
        for key in [
            "mtf50",
            "mtf50p",
            "mtf30",
            "mtf10",
            "acutance",
            "angle",
            "overshoot",
            "undershoot",
            "post_nyquist",
        ] {
            row[key] = data["metrics"][key].clone();
        }
        records.push(row);
        scores.push(choice);
    }
    let chosen = best(&scores).ok_or("candidates")?.summary();
    let result = json!({"candidates":records,"best":chosen});
    fs::write(
        path.join("native.json"),
        json_rs::dump_unicode(&result).replace("\r\n", "\n"),
    )?;
    Ok(())
}
