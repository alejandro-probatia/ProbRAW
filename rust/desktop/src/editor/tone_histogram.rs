//! Histogram for the tone graph. A cached A/B view measures the small
//! interactive source, before detail processing, leaving the full TIFF intact.
use super::{PreviewArea, Request, port};
use crate::thumbnail::area_taps;
use std::sync::atomic::{AtomicU64, Ordering};

pub(super) fn preview(value: f32) -> f32 {
    f32::from(((value * 65535.).round() as u16 >> 8) as u8) / 255.
}

pub(super) fn count(bins: &mut [u32], rgb: &[f32]) {
    let y = rgb[0] * 0.2126 + rgb[1] * 0.7152 + rgb[2] * 0.0722;
    for (channel, v) in [y, rgb[0], rgb[1], rgb[2]].into_iter().enumerate() {
        bins[channel * 64 + ((v * 64.) as usize).min(63)] += 1;
    }
}

impl Request {
    /// Downsample before colour and tonal processing. A zoomed full-resolution
    /// region must never be resampled through this path.
    fn resample_rows(
        &self,
        side: usize,
        current: &AtomicU64,
        mut visit: impl FnMut(&mut [f32]),
    ) -> Option<(u32, u32)> {
        let (w, h) = (self.image.width as usize, self.image.height as usize);
        let scale = (side as f64 / w.max(h) as f64).min(1.);
        let size = |n: usize| ((n as f64 * scale).round_ties_even() as usize).max(1);
        let nx = size(w);
        let columns = area_taps(w, nx);
        let mut row = vec![0f32; nx * 3];
        let gain = 2f64.powf(self.settings.exposure) as f32;
        let curve = self.settings.curve();
        // INTER_AREA integrates the float source horizontally first. Only
        // one output row is needed, even for full-resolution cameras.
        for rows in area_taps(h, size(h)) {
            row.fill(0.);
            for (sy, wy) in rows {
                if current.load(Ordering::Relaxed) != self.generation {
                    return None;
                }
                let line = &self.image.rgb[sy * w * 3..];
                for (out, xs) in row.chunks_exact_mut(3).zip(&columns) {
                    let mut sum = [0.; 3];
                    for &(sx, wx) in xs {
                        for c in 0..3 {
                            let v = line[sx * 3 + c];
                            let decoded = if self.high_byte { preview(v) } else { v };
                            sum[c] += port::render_sample(decoded, gain, curve) * wx;
                        }
                    }
                    for c in 0..3 {
                        out[c] += sum[c] * wy;
                    }
                }
            }
            visit(&mut row);
        }
        Some((nx as u32, size(h) as u32))
    }

    pub(super) fn resize_preview(&mut self, current: &AtomicU64) -> Option<()> {
        let side = match self.area {
            PreviewArea::Full => return Some(()),
            PreviewArea::Fit(side) => side,
            PreviewArea::Overview(side) => {
                // Load and render are distinct area passes in the reference.
                // Resample exposure and transfer once, before detail controls.
                self.area = PreviewArea::Fit(2600);
                self.resize_preview(current)?;
                self.area = PreviewArea::Fit(side);
                side
            }
            PreviewArea::Region {
                x,
                y,
                width,
                height,
            } => {
                // The caller checked the rectangle against this immutable raster.
                // Crop *before* applying detail, just like preview_render.py.
                let stride = self.image.width as usize * 3;
                let start = x as usize * 3;
                let end = start + width as usize * 3;
                let mut rgb = Vec::with_capacity((end - start) * height as usize);
                for line in self
                    .image
                    .rgb
                    .chunks_exact(stride)
                    .skip(y as usize)
                    .take(height as usize)
                {
                    if current.load(Ordering::Relaxed) != self.generation {
                        return None;
                    }
                    rgb.extend_from_slice(&line[start..end]);
                }
                self.image = std::sync::Arc::new(super::Raster {
                    width,
                    height,
                    rgb,
                    icc: self.image.icc.clone(),
                    software: self.image.software.clone(),
                });
                return Some(());
            }
        };
        if self.image.width.max(self.image.height) <= side {
            return Some(());
        }
        let mut rgb = Vec::new();
        let (width, height) =
            self.resample_rows(side as usize, current, |row| rgb.extend_from_slice(row))?;
        self.image = std::sync::Arc::new(super::Raster {
            width,
            height,
            rgb,
            icc: self.image.icc.clone(),
            software: self.image.software.clone(),
        });
        // Interpolate the decoded preview, including its transfer function.
        // Never reapply the settings to interpolated or already decoded pixels.
        self.high_byte = false;
        self.settings.exposure = 0.;
        self.settings.curve = 0;
        Some(())
    }

    pub(super) fn interactive_histogram(&self, current: &AtomicU64) -> Option<Vec<u32>> {
        let mut bins = vec![0; 4 * 64];
        self.resample_rows(560, current, |row| {
            if let Some(adjust) = &self.adjustments {
                adjust.apply_tone(row);
            }
            for rgb in row.chunks_exact(3) {
                count(&mut bins, rgb);
            }
        })?;
        Some(bins)
    }
}
