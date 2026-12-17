//! During the transition, record the actual versions supplied by the reference
//! environment and generate the TIFF container header used for linear RAW.
use std::{env, fs, path::PathBuf, process::Command};
#[path = "../shared/resources.rs"]
mod resources;

fn main() -> std::io::Result<()> {
    resources::embed("probraw-local", "probraw", "ProbRAW CLI");
    raw_params();
    native_vision();
    println!("cargo:rerun-if-changed=../native_libraries.py");
    println!("cargo:rerun-if-changed=../plataformas/mac_deps.py");
    println!("cargo:rerun-if-changed=build.rs");
    println!("cargo:rerun-if-changed=reference_env.py");
    println!("cargo:rerun-if-changed=../../src/probraw/cli.py");
    println!("cargo:rerun-if-env-changed=PYO3_PYTHON");
    println!("cargo:rerun-if-env-changed=PROBRAW_REFERENCE_REVISION");
    let mut dependencies = String::new();
    let out = PathBuf::from(env::var_os("OUT_DIR").ok_or(std::io::ErrorKind::NotFound)?);
    fs::write(out.join("rgb16.header"), [])?;
    fs::write(out.join("tiff-software.txt"), [])?;
    fs::write(out.join("tools-environment.json"), [])?;
    fs::write(out.join("cli.json"), [])?;
    fs::write(out.join("cli-help.txt"), [])?;
    fs::write(out.join("raw-abi.sha256"), [])?;
    let inventory = out.join("libraries.json");
    fs::write(&inventory, b"[]")?;
    let mut quotes = "1";
    if let Some(python) = env::var_os("PYO3_PYTHON") {
        let mut command = Command::new(python);
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            command.creation_flags(0x08000000);
        }
        let output = command.arg("reference_env.py").output()?;
        if !output.status.success() && env::var_os("CARGO_FEATURE_STANDALONE").is_some() {
            return Err(std::io::Error::other(String::from_utf8_lossy(
                &output.stderr,
            )));
        }
        if output.status.success() {
            let data = String::from_utf8(output.stdout).map_err(std::io::Error::other)?;
            let mut lines = data.lines();
            if lines.next() == Some("0") {
                quotes = "0";
            }
            if let Some(versions) = lines.next() {
                dependencies = versions.to_owned();
            }
            if let Some(lib) = lines.next().filter(|s| !s.is_empty()) {
                println!("cargo:rustc-env=PROBRAW_LIBRAW_PATH={lib}");
                println!("cargo:rerun-if-changed={lib}");
            }
            if let Some(lib) = lines.next().filter(|s| !s.is_empty()) {
                println!("cargo:rustc-env=PROBRAW_OPENBLAS_PATH={lib}");
                println!("cargo:rerun-if-changed={lib}");
            }
            if let Some(lib) = lines.next().filter(|s| !s.is_empty()) {
                println!("cargo:rustc-env=PROBRAW_CALIBRATION_PATH={lib}");
                println!("cargo:rerun-if-changed={lib}");
            }
        } else {
            println!(
                "cargo:warning=Reference environment unavailable. Commands requiring its inventory use the original."
            );
        }
    }
    if env::var_os("CARGO_FEATURE_STANDALONE").is_some() && fs::metadata(inventory)?.len() <= 2 {
        return Err(std::io::Error::other(
            "Se necesita PYO3_PYTHON al compilar el inventario de las bibliotecas nativas",
        ));
    }
    println!("cargo:rustc-env=ARGPARSE_QUOTES={quotes}");
    fs::write(out.join("dependencies.json"), dependencies)
}

fn raw_params() {
    println!("cargo:rustc-check-cfg=cfg(probraw_raw_params)");
    println!("cargo:rerun-if-changed=src/params.cpp");
    let version = match (
        env::var("CARGO_CFG_TARGET_OS").as_deref(),
        env::var("CARGO_CFG_TARGET_ARCH").as_deref(),
    ) {
        (Ok("windows"), Ok("x86_64")) => "0.18.7",
        (Ok("linux"), Ok("x86_64")) | (Ok("macos"), Ok("aarch64" | "x86_64")) => "0.22.2",
        _ => return,
    };
    let base = env::var_os("PROBRAW_NATIVE_DEPS")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("../target/native-deps"));
    let include = base.join(format!("LibRaw-{version}/libraw"));
    println!("cargo:rerun-if-changed={}", include.display());
    if !include.join("libraw_types.h").is_file() {
        assert!(
            env::var_os("CARGO_FEATURE_STANDALONE").is_none()
                || env::var("CARGO_CFG_TARGET_OS").as_deref() != Ok("macos"),
            "Faltan las cabeceras de LibRaw 0.22.2 para los ajustes de cámara"
        );
        return;
    }
    cc::Build::new()
        .cpp(true)
        .cpp_link_stdlib(None)
        .std("c++17")
        .include(&include)
        .file("src/params.cpp")
        .compile("probraw_raw_params");
    if version == "0.18.7" {
        let modern = base.join("LibRaw-0.22.2/libraw");
        println!("cargo:rerun-if-changed={}", modern.display());
        // A second translation unit protects the two incompatible layouts.
        cc::Build::new()
            .cpp(true)
            .cpp_link_stdlib(None)
            .std("c++17")
            .include(&modern)
            .define("pr_raw_params", "pr_raw_params_22")
            .define("pr_raw_overview", "pr_raw_overview_22")
            .define("pr_raw_flip", "pr_raw_flip_22")
            .file("src/params.cpp")
            .compile("probraw_color_params");
    }
    println!("cargo:rustc-cfg=probraw_raw_params");
}

fn native_vision() {
    println!("cargo:rustc-check-cfg=cfg(probraw_vision)");
    println!("cargo:rerun-if-env-changed=PROBRAW_NATIVE_DEPS");
    println!("cargo:rerun-if-changed=src/vision.cpp");
    let base = env::var_os("PROBRAW_NATIVE_DEPS")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("../target/native-deps"));
    let Ok(cv) = std::path::absolute(base.join("cv")) else {
        return;
    };
    if !cv.is_dir() {
        return;
    }
    let src = base.join("opencv-4.13.0");
    let windows = env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("windows");
    let mut build = cc::Build::new();
    build
        .cpp(true)
        .cpp_link_stdlib(None)
        .std("c++17")
        .flag_if_supported("-ffp-contract=off")
        .include(&cv);
    for name in [
        "core",
        "imgproc",
        "imgcodecs",
        "calib3d",
        "features2d",
        "flann",
    ] {
        build.include(src.join("modules").join(name).join("include"));
    }
    build.file("src/vision.cpp").compile("probraw_vision");
    for dir in ["lib", "3rdparty/lib"] {
        println!("cargo:rustc-link-search=native={}", cv.join(dir).display());
    }
    for name in [
        "calib3d",
        "features2d",
        "flann",
        "imgcodecs",
        "imgproc",
        "core",
    ] {
        let suffix = if windows { "4130" } else { "" };
        let lib = format!("opencv_{name}{suffix}");
        println!(
            "cargo:rerun-if-changed={}",
            cv.join(format!("lib/lib{lib}.a")).display()
        );
        println!("cargo:rustc-link-lib=static={lib}");
    }
    for lib in ["libpng", "zlib"] {
        println!("cargo:rustc-link-lib=static={lib}");
    }
    if windows {
        for lib in [
            "gdi32", "ole32", "oleaut32", "comdlg32", "uuid", "advapi32", "user32", "shell32",
        ] {
            println!("cargo:rustc-link-lib={lib}");
        }
    } else if env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("macos") {
        println!("cargo:rustc-link-lib=framework=Accelerate");
    }
    if windows {
        let out = build
            .get_compiler()
            .to_command()
            .arg("-print-file-name=libstdc++.a")
            .output()
            .unwrap();
        let runtime = PathBuf::from(String::from_utf8(out.stdout).unwrap().trim());
        assert!(runtime.is_file());
        println!(
            "cargo:rustc-link-search=native={}",
            runtime.parent().unwrap().display()
        );
        println!("cargo:rustc-link-lib=static=stdc++");
    } else if env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("macos") {
        println!("cargo:rustc-link-lib=c++");
    } else {
        println!("cargo:rustc-link-lib=stdc++");
    }
    println!("cargo:rustc-cfg=probraw_vision");
}
