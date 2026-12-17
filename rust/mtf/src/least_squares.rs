//! Solve the same scaled 2-column least-squares system as the reference.
//! The application only loads a verified ILP64 library next to its executable.
use libloading::Library;
use sha2::{Digest, Sha256};
use std::sync::OnceLock;
use std::{
    fs,
    path::{Component, PathBuf},
};

fn verified() -> Option<PathBuf> {
    let root = std::env::current_exe().ok()?.parent()?.join("native");
    #[cfg(not(feature = "standalone"))]
    if !root.try_exists().ok()? {
        return Some(PathBuf::from(env!("PROBRAW_DEV_BLAS")));
    }
    if root.is_symlink() || !root.is_dir() {
        return None;
    }
    let list: serde_json::Value =
        serde_json::from_str(include_str!(concat!(env!("OUT_DIR"), "/libraries.json"))).ok()?;
    let mut blas = None;
    for file in list.as_array()? {
        let rel = std::path::Path::new(file["path"].as_str()?);
        if !rel.components().all(|c| matches!(c, Component::Normal(_))) {
            return None;
        }
        let path = root.join(rel);
        if path
            .ancestors()
            .take_while(|p| *p != root)
            .any(|p| p.is_symlink())
            || !path.is_file()
        {
            return None;
        }
        let mut digest = Sha256::new();
        std::io::copy(&mut fs::File::open(&path).ok()?, &mut digest).ok()?;
        if format!("{:x}", digest.finalize()) != file["sha256"].as_str()? {
            return None;
        }
        if file["kind"] == "blas"
            && path
                .file_name()?
                .to_str()?
                .starts_with("libscipy_openblas64_")
        {
            blas = Some(path)
        }
    }
    blas
}

fn load() -> Option<Library> {
    let path = verified()?;
    // SAFETY: absolute package path and all dependencies were verified against
    // compile-time SHA-256 values, independent of the image and sidecar.
    #[cfg(windows)]
    unsafe {
        libloading::os::windows::Library::load_with_flags(path, 8)
            .ok()
            .map(Into::into)
    }
    #[cfg(not(windows))]
    unsafe {
        Library::new(path).ok()
    }
}

type Gelsd = unsafe extern "C" fn(
    i32,
    i64,
    i64,
    i64,
    *mut f64,
    i64,
    *mut f64,
    i64,
    *mut f64,
    f64,
    *mut i64,
) -> i64;

fn library() -> Option<&'static Library> {
    static LIB: OnceLock<Option<Library>> = OnceLock::new();
    LIB.get_or_init(load).as_ref()
}

pub fn available() -> bool {
    // SAFETY: verify presence only. The ABI is checked by the selected library manifest.
    library().is_some_and(|lib| unsafe { lib.get::<Gelsd>(b"scipy_LAPACKE_dgelsd64_\0").is_ok() })
}

pub fn solve(points: &[[f64; 3]]) -> Option<(f64, f64)> {
    let library = library()?;
    let n = points.len();
    let mut a = vec![0.; n * 2];
    let mut b = vec![0.; n];
    let mut norm = [0.; 2];
    for (i, &[x, y, w]) in points.iter().enumerate() {
        a[i] = x * w;
        a[i + n] = w;
        norm[0] += a[i] * a[i];
        norm[1] += w * w;
        b[i] = y * w;
    }
    let norm = norm.map(f64::sqrt);
    for (col, norm) in a.chunks_exact_mut(n).zip(norm) {
        for x in col {
            *x /= norm
        }
    }
    let mut singular = [0.; 2];
    let mut rank = 0;
    let m = n as i64;
    let mut run = || {
        // SAFETY: column major n by 2 matrix, n by 1 right side, n >= 8,
        // two singular values, verified LAPACKE ILP64 ABI. No aliasing.
        let info = unsafe {
            let solve = library.get::<Gelsd>(b"scipy_LAPACKE_dgelsd64_\0").ok()?;
            solve(
                102,
                m,
                2,
                1,
                a.as_mut_ptr(),
                m,
                b.as_mut_ptr(),
                m,
                singular.as_mut_ptr(),
                n as f64 * f64::EPSILON,
                &mut rank,
            )
        };
        (info == 0 && rank == 2).then(|| (b[0] / norm[0], b[1] / norm[1]))
    };
    #[cfg(all(windows, target_env = "gnu"))]
    {
        std::thread::scope(|s| {
            std::thread::Builder::new()
                .spawn_scoped(s, &mut run)
                .ok()?
                .join()
                .ok()?
        })
    }
    #[cfg(not(all(windows, target_env = "gnu")))]
    run()
}
