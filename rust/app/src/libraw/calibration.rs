//! Recover missing camera coefficients in the legacy Windows decoder.
//! Use the complete newer pipeline for a missing matrix. Methods only
//! available in the GPL packs retain their original demosaic engine.

use super::{Handle, Library, Process, Resource, open_path};
use std::{path::Path, sync::OnceLock};

unsafe extern "C" {
    fn pr_missing_matrix(raw: Handle, size: *mut i32) -> i32;
    fn pr_restore_matrix(raw: Handle, matrix: *const f32);
}

fn calibrated(matrix: &[f32; 12]) -> bool {
    let [a, b, c, x, d, e, f, y, g, h, i, z] = *matrix;
    let det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g);
    matrix.iter().all(|v| v.is_finite())
        && [x, y, z] == [0.; 3]
        && det.is_finite()
        && det.abs() > f32::EPSILON
        && *matrix != [1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1., 0.]
}

fn reader() -> Option<&'static Library> {
    static CALIBRATION: OnceLock<Option<Library>> = OnceLock::new();
    CALIBRATION
        .get_or_init(|| {
            let path = crate::libraries::library("calibration")?;
            let omp = path.parent()?.join("vcomp140.dll");
            if !path.is_absolute()
                || core_rs::port::sha256_file(&path).ok()?
                    != "a3fd9dbe6a86d4e069e897026242b8e1abb5636d7ba651612a9631c92022053d"
                || core_rs::port::sha256_file(&omp).ok()?
                    != "55aba23cdcd6484fbb06f4155b8ca75adfce7a881f10afd0c49457165e677164"
            {
                return None;
            }
            // SAFETY: absolute, digest-checked DLL. Search only its own
            // directory and System32 for dependencies, never the input folder.
            let library =
                unsafe { libloading::os::windows::Library::load_with_flags(path, 0x100 | 0x800) }
                    .ok()?;
            Some(library.into())
        })
        .as_ref()
}

type Opened = (&'static Library, Resource, i32);
fn open_calibrated(path: &Path, expected: [i32; 2]) -> Option<(Opened, [f32; 12])> {
    let lib = reader()?;
    let mut m = [0.; 12];
    let (ctx, version) = super::init_context(lib)?;
    // SAFETY: context belongs to this exact library. Only the public
    // accessors are used and no pointer is shared between the two ABIs.
    unsafe {
        let ptr = ctx.0.as_ptr();
        if version != 0x1602 || open_path(lib, ptr, path)? != 0 {
            return None;
        }
        let width = lib.get::<Process>(b"libraw_get_raw_width\0").ok()?(ptr);
        let height = lib.get::<Process>(b"libraw_get_raw_height\0").ok()?(ptr);
        if [width, height] != expected {
            return None;
        }
        let get = lib
            .get::<unsafe extern "C" fn(Handle, i32, i32) -> f32>(b"libraw_get_rgb_cam\0")
            .ok()?;
        for (index, value) in m.iter_mut().enumerate() {
            *value = get(ptr, (index / 4) as i32, (index % 4) as i32);
        }
    }
    calibrated(&m).then_some(((lib, ctx, version), m))
}

pub(super) fn select(
    original: Opened,
    path: &Path,
    method: i32,
    color: i32,
    verified: bool,
) -> Option<(Opened, Option<[f32; 12]>)> {
    if color == 0 || !verified || original.2 != 0x1207 {
        return Some((original, None));
    }
    let mut size = [0; 2];
    // SAFETY: the open 0.18.7 context owns the saved image parameters.
    if unsafe { pr_missing_matrix(original.1.0.as_ptr(), size.as_mut_ptr()) } == 0 {
        return Some((original, None));
    }
    let (current, matrix) = open_calibrated(path, size)?;
    if (5..=10).contains(&method) {
        Some((original, Some(matrix)))
    } else {
        Some((current, None))
    }
}

pub(super) fn supply(legacy: &Resource, matrix: &[f32; 12]) {
    // SAFETY: only select()'s pinned legacy decoder can request coefficients.
    unsafe { pr_restore_matrix(legacy.0.as_ptr(), matrix.as_ptr()) };
}

#[cfg(test)]
mod tests {
    use super::calibrated;

    #[test]
    fn reject_undefined_or_unusable_camera_transforms() {
        let mut m = [1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1., 0.];
        assert!(!calibrated(&m));
        m[0] = 1.1;
        m[1] = -0.1;
        assert!(calibrated(&m));
        for v in [f32::NAN, f32::INFINITY, 0.] {
            m[10] = v;
            assert!(!calibrated(&m));
        }
    }
}
