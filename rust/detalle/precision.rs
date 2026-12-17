//! Offline differential check. The runner copies the unmodified desktop
//! adjustment modules alongside this console-only entry point.
#![allow(dead_code, unused_imports)]
mod adjustments;

use std::{
    env, fs,
    io::{self, Write},
};
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = env::args().skip(1);
    let params: Vec<serde_json::Value> = serde_json::from_slice(&fs::read(args.next().unwrap())?)?;
    let input = fs::read(args.next().unwrap())?;
    assert_eq!(input.len() % 12, 0);
    let source: Vec<f32> = input
        .chunks_exact(4)
        .map(|p| f32::from_le_bytes(p.try_into().unwrap()))
        .collect();
    let width: usize = args.next().unwrap().parse()?;
    assert_eq!(source.len() % (3 * width), 0);
    let mut out = io::BufWriter::new(io::stdout().lock());
    for block in params {
        let mut pixels = source.clone();
        let data = serde_json::json!({"detail_adjustments":block});
        if let Some(adjust) = adjustments::Adjust::read(&data) {
            adjust.apply(&mut pixels, width);
        }
        for v in pixels {
            out.write_all(&v.to_le_bytes())?;
        }
    }
    out.flush()?;
    Ok(())
}
