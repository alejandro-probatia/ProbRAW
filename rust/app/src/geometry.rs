//! Linear algebra used by manual chart projection and ICC profile diagnostics.
//! Match the reference LAPACKE layout and each separate NumPy product.
use chart_rs::port::Polygon;
use libloading::Library;

// SciPy OpenBLAS ILP64. The CBLAS enums are C int, dimensions are signed 64-bit.
pub(super) type Gemm = unsafe extern "C" fn(
    i32,
    i32,
    i32,
    i64,
    i64,
    i64,
    f64,
    *const f64,
    i64,
    *const f64,
    i64,
    f64,
    *mut f64,
    i64,
);
type SingleGemm = unsafe extern "C" fn(
    i32,
    i32,
    i32,
    i64,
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
type Gesv = unsafe extern "C" fn(i32, i64, i64, *mut f64, i64, *mut i64, *mut f64, i64) -> i64;

pub(super) fn openblas() -> Option<Library> {
    let path = crate::libraries::library("blas")?;
    if !path.is_absolute()
        || !path.is_file()
        || !path
            .file_name()?
            .to_str()?
            .starts_with("libscipy_openblas64_")
    {
        return None;
    }
    // SAFETY: This is an absolute path fixed by the NumPy reference environment
    // during compilation. Neither CLI input nor asset metadata selects a DLL.
    #[cfg(windows)]
    let library: Library = unsafe {
        // LOAD_WITH_ALTERED_SEARCH_PATH resolves private DLLs beside OpenBLAS.
        libloading::os::windows::Library::load_with_flags(path, 8)
            .ok()?
            .into()
    };
    #[cfg(not(windows))]
    let library = unsafe { Library::new(path).ok()? };
    Some(library)
}

/// On Windows GNU the CRT startup thread and Windows-created worker threads
/// can produce different LAPACK results on the same ILP64 DLL and f64 inputs.
/// Use the Windows thread defaults for the fit, as in the reference process.
/// Do not change the floating point state of the caller or round its output.
pub(crate) fn least_squares<T: Send>(run: impl FnOnce() -> Option<T> + Send) -> Option<T> {
    #[cfg(all(windows, target_env = "gnu"))]
    {
        std::thread::scope(|scope| {
            std::thread::Builder::new()
                .name("probraw-lapack".into())
                .spawn_scoped(scope, run)
                .ok()?
                .join()
                .ok()?
        })
    }
    #[cfg(not(all(windows, target_env = "gnu")))]
    run()
}

fn transpose(a: [f64; 9]) -> [f64; 9] {
    std::array::from_fn(|i| a[i % 3 * 3 + i / 3])
}

pub(crate) fn project(h: [f64; 9], polygons: &mut [Polygon]) -> Option<()> {
    project_matrix(h, polygons, false, 0)
}
pub(crate) fn vision() -> Option<chart_rs::port::Vision> {
    #[cfg(probraw_vision)]
    return Some(chart_rs::port::Vision {
        detect: crate::vision::detect,
        orient: crate::vision::orient,
        grid: project_grid,
        overlay: crate::vision::overlay,
    });
    #[cfg(not(probraw_vision))]
    None
}
#[cfg(probraw_vision)]
fn project_grid(h: [f64; 9], polygons: &mut [Polygon]) -> Option<()> {
    project_matrix(h, polygons, true, 0)
}
pub(super) fn project_matrix(
    h: [f64; 9],
    polygons: &mut [Polygon],
    single: bool,
    turns: u8,
) -> Option<()> {
    if h.iter().any(|v| !v.is_finite()) {
        return None;
    }
    let library = openblas()?;
    let mut a = transpose(h);
    let mut inv = [1., 0., 0., 0., 1., 0., 0., 0., 1.];
    let mut pivots = [0i64; 3];

    // SAFETY: These exact ILP64 symbols and signatures belong to the selected
    // library, which remains loaded throughout this call. DGESV writes 3x3
    // column-major A/B and three pivots in disjoint, initialized arrays.
    let (info, multiply) = unsafe {
        let solve = library.get::<Gesv>(b"scipy_LAPACKE_dgesv64_\0").ok()?;
        let multiply = library.get::<Gemm>(b"scipy_cblas_dgemm64_\0").ok()?;
        let info = solve(
            102,
            3,
            3,
            a.as_mut_ptr(),
            3,
            pivots.as_mut_ptr(),
            inv.as_mut_ptr(),
            3,
        );
        (info, multiply)
    };
    if info != 0 || inv.iter().any(|x: &f64| !x.is_finite()) {
        return None;
    }
    let mut inv = transpose(inv);
    let mut single_matrix = inv.map(|x| x as f32);
    let project_single = if single {
        // SAFETY: selected ILP64 ABI, library outlives the symbol.
        Some(unsafe { library.get::<SingleGemm>(b"scipy_cblas_sgemm64_\0").ok()? })
    } else {
        None
    };
    if turns != 0 {
        // H maps the input to the original 600 by 400 board. Compose the
        // inverse once, before projecting the patch centres and corners.
        let rotation: [f64; 9] = match turns {
            1 => [0., -1., 600., 1., 0., 0., 0., 0., 1.],
            2 => [-1., 0., 600., 0., -1., 400., 0., 0., 1.],
            3 => [0., 1., 0., -1., 0., 400., 0., 0., 1.],
            _ => return None,
        };
        // SAFETY: Three distinct row-major buffers hold nine elements of
        // the selected precision. The symbol lives as long as the library.
        unsafe {
            if let Some(gemm) = &project_single {
                let mut out = [0f32; 9];
                gemm(
                    101,
                    111,
                    111,
                    3,
                    3,
                    3,
                    1.,
                    single_matrix.as_ptr(),
                    3,
                    rotation.map(|v| v as f32).as_ptr(),
                    3,
                    0.,
                    out.as_mut_ptr(),
                    3,
                );
                single_matrix = out;
            } else {
                let mut out = [0f64; 9];
                multiply(
                    101,
                    111,
                    111,
                    3,
                    3,
                    3,
                    1.,
                    inv.as_ptr(),
                    3,
                    rotation.as_ptr(),
                    3,
                    0.,
                    out.as_mut_ptr(),
                    3,
                );
                inv = out;
            }
        }
    }
    for poly in polygons {
        let pts = poly.map(|[x, y]| [x, y, 1.]);
        if let Some(gemm) = &project_single {
            // NumPy performs a binary32 GEMM here. Scalar multiply/add
            // changes subpixel coordinates near dark chart boundaries.
            let data = pts.map(|row| row.map(|v| v as f32));
            let mut out = [[0_f32; 4]; 3];
            // SAFETY: 3x3 times transposed 4x3 in separate contiguous arrays.
            unsafe {
                gemm(
                    101,
                    111,
                    112,
                    3,
                    4,
                    3,
                    1.,
                    single_matrix.as_ptr(),
                    3,
                    data.as_ptr().cast(),
                    3,
                    0.,
                    out.as_mut_ptr().cast(),
                    4,
                );
            }
            for (i, point) in poly.iter_mut().enumerate() {
                let z = out[2][i];
                if z == 0. || !z.is_finite() {
                    return None;
                }
                *point = [(out[0][i] / z) as f64, (out[1][i] / z) as f64];
            }
            continue;
        }
        let mut out = [[0f64; 4]; 3];
        // SAFETY: Row-major 3x3 times transposed row-major 4x3 writes a
        // separate 3x4 buffer. Rust arrays are contiguous, with no aliasing.
        unsafe {
            multiply(
                101,
                111,
                112,
                3,
                4,
                3,
                1.,
                inv.as_ptr(),
                3,
                pts.as_ptr().cast(),
                3,
                0.,
                out.as_mut_ptr().cast(),
                4,
            );
        }
        for (i, point) in poly.iter_mut().enumerate() {
            let z = out[2][i];
            if z == 0. || !z.is_finite() {
                return None;
            }
            *point = [out[0][i] / z, out[1][i] / z];
        }
    }
    Some(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn singular_and_non_finite_matrices_are_not_projections() {
        let mut p = [[[0.; 2]; 4]];
        assert_eq!(project([f64::NAN; 9], &mut p), None);
        assert_eq!(project([0.; 9], &mut p), None);
    }

    #[test]
    fn inverse_translation() {
        if openblas().is_none() {
            return;
        }
        let mut p = [[[0., 0.], [1., 0.], [1., 1.], [0., 1.]]];
        project([1., 0., -3., 0., 1., -7., 0., 0., 1.], &mut p).unwrap();
        assert_eq!(p[0], [[3., 7.], [4., 7.], [4., 8.], [3., 8.]]);
    }
}
