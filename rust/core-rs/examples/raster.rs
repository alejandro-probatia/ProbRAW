use core_rs::port::*;
use std::{env, fs, path::PathBuf};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let dir = PathBuf::from(env::args_os().nth(1).ok_or("Specify test directory")?);
    let image = read_tiff(&dir.join("input.tif"))?;
    let software = image
        .software
        .as_deref()
        .ok_or("Missing TIFF software tag")?;
    for mode in ["none", "zip", "lzw", "zstd"] {
        fs::write(
            dir.join(format!("rs-{mode}.tif")),
            tiff16_bytes(
                &image,
                image.icc.as_deref(),
                Some(mode.to_string()),
                software,
            )?,
        )?;
    }
    for (name, curve, ev) in [
        ("srgb", Curve::Srgb, 0.5),
        ("gamma", Curve::Gamma((1.0_f64 / 2.2) as f32), 0.0),
        ("ev", Curve::Linear, -1.25),
    ] {
        let values: Vec<u8> = image
            .rgb
            .iter()
            .flat_map(|&v| quantize(render_sample(v, 2.0_f64.powf(ev) as f32, curve)).to_le_bytes())
            .collect();
        fs::write(dir.join(format!("{name}.bin")), values)?;
    }
    Ok(())
}
