//! Screen-only RGB transforms. Never replace the scientific samples or recipe.
use crate::{
    editor::native_cli,
    ffi::{Frame, Settings},
};
use core_rs::port::{Curve, render_sample};
use lcms2::{Intent, PixelFormat, Profile, Transform};
use std::{
    fs,
    io::BufReader,
    path::{Path, PathBuf},
};

pub fn is_16bit_rgb(path: &Path) -> bool {
    fs::File::open(path)
        .ok()
        .and_then(|f| tiff::decoder::Decoder::new(BufReader::new(f)).ok())
        .and_then(|mut d| d.colortype().ok())
        .is_some_and(|t| matches!(t, tiff::ColorType::RGB(16) | tiff::ColorType::RGBA(16)))
}

use crate::profile::profile_file;

pub fn monitor_file() -> Option<PathBuf> {
    let output = native_cli()
        .ok()?
        .arg("check-display-profile")
        .output()
        .ok()?;
    if !output.status.success() {
        return None;
    }
    let result: serde_json::Value = serde_json::from_slice(&output.stdout).ok()?;
    Some(PathBuf::from(result["monitor_profile"].as_str()?))
}

struct Pipeline {
    space: String,
    to_monitor: Transform<u8, u8>,
    to_srgb: Transform<u8, u8>,
    label: String,
}

fn transform(source: &Profile, dest: &Profile) -> Result<Transform<u8, u8>, String> {
    Transform::new(
        source,
        PixelFormat::RGB_8,
        dest,
        PixelFormat::RGB_8,
        Intent::RelativeColorimetric,
    )
    .map_err(|e| e.to_string())
}

impl Pipeline {
    fn open(space: &str, monitor: Option<&Path>) -> Result<Self, String> {
        let src = if space == "original" {
            Profile::new_srgb()
        } else {
            let file =
                profile_file(space).ok_or_else(|| format!("No se encontró el perfil {space}"))?;
            Profile::new_file(&file).map_err(|e| format!("No se pudo leer {space} · {e}"))?
        };
        let dest = match monitor {
            Some(path) => Profile::new_file(path).map_err(|e| e.to_string())?,
            None => Profile::new_srgb(),
        };
        let label = monitor
            .and_then(|p| p.file_name()?.to_str())
            .unwrap_or("sRGB");
        Ok(Self {
            space: space.into(),
            to_monitor: transform(&src, &dest)?,
            to_srgb: transform(&src, &Profile::new_srgb())?,
            label: format!("Vista previa · {space} → {label}"),
        })
    }
}

#[derive(Default)]
struct ThumbnailDisplay {
    revision: Option<u64>,
    transform: Option<Transform<u8, u8>>,
}

/// A profile applies to screen pixels only, before sampling to the icon size.
/// Keep LittleCMS state on each thumbnail worker, never in the shared cache.
pub(crate) fn display_thumbnail(frame: &mut Frame) {
    thread_local! {
        static DISPLAY: std::cell::RefCell<ThumbnailDisplay> = std::cell::RefCell::default();
    }
    let (revision, manual) = crate::preferences::monitor();
    DISPLAY.with_borrow_mut(|display| {
        if display.revision != Some(revision) {
            display.transform = manual
                .or_else(monitor_file)
                .and_then(|path| Profile::new_file(path).ok())
                .and_then(|dest| transform(&Profile::new_srgb(), &dest).ok());
            display.revision = Some(revision);
        }
        if let Some(to_monitor) = &display.transform {
            let mut pixels = vec![0; frame.rgb.len()];
            to_monitor.transform_pixels(&frame.rgb, &mut pixels);
            frame.rgb = pixels;
        }
    });
}

/// A camera JPEG is display-referred. Never run it through a recipe or
/// publish its values to the sample tools, histogram or export buffers.
pub(crate) fn display_embedded(frame: &mut Frame) {
    let monitor = crate::preferences::monitor().1.or_else(monitor_file);
    let Some(dest) = monitor.and_then(|path| Profile::new_file(path).ok()) else {
        return;
    };
    if let Ok(to_monitor) = transform(&Profile::new_srgb(), &dest) {
        frame.display.resize(frame.rgb.len(), 0);
        to_monitor.transform_pixels(&frame.rgb, &mut frame.display);
    }
}

// Reuse the same monitor transform between successive interactive edits.
// All LittleCMS objects are created and consumed on the render thread.
#[derive(Default)]
pub struct Display {
    revision: u64,
    monitor: Option<Option<PathBuf>>,
    pipeline: Option<Pipeline>,
}

impl Display {
    pub fn convert(
        &mut self,
        frame: &mut Frame,
        image: &[f32],
        space: &str,
        settings: Settings,
        original: bool,
        high_byte: bool,
    ) {
        let space = if original { "original" } else { space };
        let (revision, path) = crate::preferences::monitor();
        if self.revision != revision {
            self.pipeline = None;
            self.monitor = None;
            self.revision = revision;
        }
        if self.pipeline.as_ref().is_none_or(|p| p.space != space) {
            let monitor = self
                .monitor
                .get_or_insert_with(|| path.or_else(monitor_file));
            match Pipeline::open(space, monitor.as_deref()) {
                Ok(value) => self.pipeline = Some(value),
                Err(e) => {
                    frame.display_status = format!("{e}. Vista RGB sin conversión ICC.");
                    return;
                }
            }
        }
        let Some(p) = &self.pipeline else { return };
        // raw.preview._read_non_raw_image_scaled_with_pillow opens 16-bit
        // RGB TIFF with Pillow. convert("RGB") keeps the high byte.
        let mut input = Vec::new();
        let rgb = if high_byte || original {
            // The camera source here is the decoded linear raster. The reference
            // keeps exposure and the recipe transfer in its original preview.
            // Apply them exactly once, before the sRGB viewing transfer.
            let gain = 2f64.powf(settings.exposure) as f32;
            let curve = settings.curve();
            input.extend(image.iter().map(|&v| {
                let value = if high_byte {
                    f32::from(((v * 65535.).round() as u16 >> 8) as u8) / 255.
                } else {
                    v
                };
                viewer_sample(value, gain, curve, original)
            }));
            &input
        } else {
            &frame.rgb
        };
        frame.display.resize(rgb.len(), 0);
        frame.colorimetric.resize(rgb.len(), 0);
        p.to_monitor.transform_pixels(rgb, &mut frame.display);
        p.to_srgb.transform_pixels(rgb, &mut frame.colorimetric);
        frame.histogram.fill(0);
        for pixel in frame.colorimetric.chunks_exact(3) {
            for (c, &v) in pixel.iter().enumerate() {
                frame.histogram[256 * c + usize::from(v)] += 1;
            }
        }
        frame.display_status = p.label.clone();
    }
}

fn viewer_sample(value: f32, gain: f32, curve: Curve, original: bool) -> u8 {
    let sample = render_sample(value, gain, curve);
    let display = if original {
        render_sample(sample, 1., Curve::Srgb)
    } else {
        sample
    };
    (display * 255.).round_ties_even() as u8
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn original_raw_applies_the_recipe_before_the_display_transfer() {
        // NumPy float32, -0.25 EV, gamma 1.8, then linear_to_srgb_display.
        let values = [0u16, 256, 3704, 4096, 16384, 32768, 49300, 65535];
        let before = values.map(|v| {
            viewer_sample(
                f32::from(v) / 65535.,
                2f64.powf(-0.25) as f32,
                Curve::Gamma((1_f64 / 1.8) as f32),
                true,
            )
        });
        assert_eq!(before, [0, 58, 119, 122, 173, 206, 228, 244]);
        // A decoded 8-bit TIFF with no camera recipe retains its own transfer.
        assert_eq!(viewer_sample(0.25, 1., Curve::Linear, false), 64);
        assert_eq!(viewer_sample(0.25, 1., Curve::Linear, true), 137);
    }
}
