//! Optional camera controls. ICC transforms happen after this stage.
use super::{Raster, V};

#[derive(Clone, Copy)]
pub(crate) struct Options {
    pub ints: [i32; 8],
    pub floats: [f64; 9],
    border: usize,
    steps: usize,
}
pub(crate) fn supports_median() -> bool {
    crate::tools::inventory()["libraw_version"].as_str() == Some("(0, 22, 2)")
}
pub(super) fn highlight_code(name: &str) -> Option<i32> {
    Some(match name.trim().to_ascii_lowercase().as_str() {
        "" | "clip" => 0,
        "ignore" => 1,
        "blend" => 2,
        "reconstruct" | "reconstruct_default" => 5,
        _ => return None,
    })
}

impl Options {
    pub fn from_recipe(r: &V) -> Option<Self> {
        let number = |k: &str| r[k].as_f64();
        let positive = |k: &str| number(k).filter(|v| *v > 0.).unwrap_or(1.);
        let unit = |k: &str| number(k).map(|v| v.clamp(0., 1.));
        let steps = r["false_color_suppression_steps"].as_u64()? as usize;
        let border = r["demosaic_edge_quality"].as_u64()? as usize;
        if steps > 10 || border > 32 {
            return None;
        }
        let (mut black, mut sat) = (-1, -1);
        let mode = r["black_level_mode"].as_str()?.trim().to_ascii_lowercase();
        if mode != "metadata" {
            let (kind, n) = mode.split_once(':')?;
            let n = crate::usage::nonnegative_integer(n)?.parse::<i32>().ok()?;
            match kind {
                "fixed" => black = n,
                "white" => sat = n,
                _ => return None,
            }
        }
        let highlight = highlight_code(r["libraw_highlight_mode"].as_str()?)?;
        use crate::white_balance::Mode;
        let balance = match crate::white_balance::mode(r)? {
            Mode::Fixed => 0,
            Mode::Camera => 1,
            Mode::Auto => 2,
        };
        Some(Self {
            ints: [
                r["four_color_rgb"].as_bool()? as i32,
                black,
                sat,
                if supports_median() { steps as i32 } else { 0 },
                (!r["libraw_auto_bright"].as_bool()?) as i32,
                r["libraw_no_auto_scale"].as_bool()? as i32,
                highlight,
                balance,
            ],
            floats: [
                unit("libraw_auto_bright_thr")?,
                unit("libraw_adjust_maximum_thr")?,
                positive("libraw_bright"),
                number("libraw_exp_shift")?.clamp(0.25, 8.),
                unit("libraw_exp_preserve_highlights")?,
                positive("libraw_gamma_power"),
                positive("libraw_gamma_slope"),
                positive("libraw_chromatic_aberration_red"),
                positive("libraw_chromatic_aberration_blue"),
            ],
            border,
            steps,
        })
    }
    pub fn needs_adapter(&self) -> bool {
        self.ints[..7] != [0, -1, -1, 0, 1, 0, 0]
            || self.ints[7] == 2
            || self.floats != [0.01, 0.75, 1., 1., 0., 1., 1., 1., 1.]
    }
    pub fn finish(self, mut frame: Raster) -> Option<Raster> {
        let (w, h) = (frame.width as usize, frame.height as usize);
        let k = self.border;
        if k > 0 && w > k * 2 && h > k * 2 {
            let stride = (w - 2 * k) * 3;
            for y in 0..h - 2 * k {
                let start = ((y + k) * w + k) * 3;
                frame.rgb.copy_within(start..start + stride, y * stride);
            }
            frame.rgb.truncate(stride * (h - 2 * k));
            frame.width -= 2 * k as u32;
            frame.height -= 2 * k as u32;
        }
        if self.steps > 0 && self.ints[3] == 0 {
            #[cfg(probraw_vision)]
            chroma_filter(&mut frame, self.steps)?;
            #[cfg(not(probraw_vision))]
            return None;
        }
        Some(frame)
    }
    pub fn describe(&self, report: &mut V) {
        let [
            four,
            black,
            sat,
            median,
            no_bright,
            no_scale,
            highlight,
            balance,
        ] = self.ints;
        let [
            auto,
            adjust,
            bright,
            shift,
            preserve,
            power,
            slope,
            red,
            blue,
        ] = self.floats;
        let kwargs = &mut report["postprocess_kwargs"];
        kwargs["four_color_rgb"] = V::Bool(four != 0);
        kwargs["no_auto_bright"] = V::Bool(no_bright != 0);
        kwargs["no_auto_scale"] = V::Bool(no_scale != 0);
        kwargs["use_auto_wb"] = V::Bool(balance == 2);
        kwargs["highlight_mode"] = V::from(match highlight {
            1 => "Ignore",
            2 => "Blend",
            5 => "ReconstructDefault",
            _ => "Clip",
        });
        for (k, v) in [
            ("auto_bright_thr", auto),
            ("adjust_maximum_thr", adjust),
            ("bright", bright),
            ("exp_shift", shift),
            ("exp_preserve_highlights", preserve),
        ] {
            kwargs[k] = V::from(v);
        }
        kwargs["gamma"] = serde_json::json!([power, slope]);
        kwargs["chromatic_aberration"] = serde_json::json!([red, blue]);
        if black >= 0 {
            kwargs["user_black"] = V::from(black);
        }
        if sat >= 0 {
            kwargs["user_sat"] = V::from(sat);
        }
        if median > 0 {
            kwargs["median_filter_passes"] = V::from(median);
        }
        let local = &mut report["local_postprocess"];
        local["demosaic_edge_crop_pixels"] = V::from(self.border);
        local["false_color_suppression_steps"] = V::from(self.steps);
        local["false_color_suppression_implementation"] = V::from(if median > 0 {
            "libraw_median_filter_passes"
        } else if self.steps > 0 {
            "probraw_chroma_median"
        } else {
            "none"
        });
    }
}

#[cfg(probraw_vision)]
fn chroma_filter(frame: &mut Raster, passes: usize) -> Option<()> {
    type Gemv = unsafe extern "C" fn(
        i32,
        i32,
        i64,
        i64,
        f32,
        *const f32,
        i64,
        *const f32,
        i64,
        f32,
        *mut f32,
        i64,
    );
    unsafe extern "C" {
        fn pr_median(pixels: *mut f32, w: i32, h: i32) -> i32;
    }
    let n = frame.rgb.len() / 3;
    let (mut y, mut r, mut b) = (vec![0f32; n], vec![0f32; n], vec![0f32; n]);
    let weights = [0.2126f32, 0.7152, 0.0722];
    let blas = crate::geometry::openblas()?;
    // SAFETY: pinned SciPy ILP64 C interface, 3 contiguous f32 per pixel.
    let gemv = unsafe { blas.get::<Gemv>(b"scipy_cblas_sgemv64_\0").ok()? };
    for _ in 0..passes {
        // SAFETY: N x 3 times 3, separate N-element output. Strides in elements.
        unsafe {
            gemv(
                101,
                111,
                n as i64,
                3,
                1.,
                frame.rgb.as_ptr(),
                3,
                weights.as_ptr(),
                1,
                0.,
                y.as_mut_ptr(),
                1,
            );
        }
        for (i, p) in frame.rgb.chunks_exact(3).enumerate() {
            r[i] = p[0] - y[i];
            b[i] = p[2] - y[i];
        }
        for c in [&mut r, &mut b] {
            // SAFETY: in-place median, single-channel float plane owned by this scope.
            if unsafe { pr_median(c.as_mut_ptr(), frame.width as i32, frame.height as i32) } != 1 {
                return None;
            }
        }
        for (i, p) in frame.rgb.chunks_exact_mut(3).enumerate() {
            let red = y[i] + r[i];
            let blue = y[i] + b[i];
            let green = (y[i] - weights[0] * red - weights[2] * blue) / weights[1];
            p.copy_from_slice(&[red, green, blue].map(|v| v.clamp(0., 1.)));
        }
    }
    Some(())
}
