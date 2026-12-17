use std::{env, path::PathBuf, process::Command};

fn main() {
    println!("cargo:rustc-check-cfg=cfg(probraw_jpeg12)");
    println!("cargo:rustc-check-cfg=cfg(pillow13)");
    for key in [
        "PROBRAW_NATIVE_DEPS",
        "PROBRAW_JPEG_BUILD",
        "PYO3_PYTHON",
        "PROBRAW_PILLOW_MAJOR",
    ] {
        println!("cargo:rerun-if-env-changed={key}");
    }
    println!("cargo:rerun-if-changed=build.rs");
    println!("cargo:rerun-if-changed=src/source.c");
    let base = env::var_os("PROBRAW_NATIVE_DEPS")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("../target/native-deps"));
    let dir = env::var_os("PROBRAW_JPEG_BUILD")
        .map(PathBuf::from)
        .unwrap_or_else(|| base.join("jpeg"));
    if let Ok(lib) = std::path::absolute(dir.join("libturbojpeg.a"))
        && lib.is_file()
    {
        let headers = base.join("libjpeg-turbo-3.1.4/src");
        for file in [
            headers.join("jpeglib.h"),
            headers.join("jmorecfg.h"),
            dir.join("jconfig.h"),
        ] {
            assert!(
                file.is_file(),
                "Missing {}. Run rust/build_native_deps.py with the matching libjpeg-turbo sources.",
                file.display()
            );
            println!("cargo:rerun-if-changed={}", file.display());
        }
        cc::Build::new()
            .file("src/source.c")
            .include(&dir)
            .include(headers)
            .compile("probraw_jpeg_stream");
        println!("cargo:rerun-if-changed={}", lib.display());
        println!(
            "cargo:rustc-link-search=native={}",
            lib.parent().unwrap().display()
        );
        println!("cargo:rustc-link-lib=static=turbojpeg");
        println!("cargo:rustc-cfg=probraw_jpeg12");

        // Match the reference's failure for an image with a complete frame
        // header but no scan. Production binaries do not run the interpreter.
        let major=env::var("PROBRAW_PILLOW_MAJOR").ok().and_then(|v|v.parse::<u32>().ok()).or_else(|| {
            let python=env::var_os("PYO3_PYTHON").unwrap_or_else(||"python".into());
            let output=Command::new(python).args(["-I","-B","-c","from importlib.metadata import version;print(version('Pillow').split('.')[0])"]).output().ok()?;
            std::str::from_utf8(&output.stdout).ok()?.trim().parse().ok()
        });
        if major.is_some_and(|v| v >= 13) {
            println!("cargo:rustc-cfg=pillow13");
        }
    }
}
