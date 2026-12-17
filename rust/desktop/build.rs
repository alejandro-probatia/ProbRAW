use std::{env, path::PathBuf, process::Command};

fn query(key: &str) -> String {
    let qmake = env::var_os("QMAKE").unwrap_or_else(|| "qmake".into());
    let output = Command::new(qmake)
        .args(["-query", key])
        .output()
        .expect("Seleccione qmake de Qt 6 mediante QMAKE");
    assert!(output.status.success(), "qmake -query {key}");
    String::from_utf8(output.stdout).unwrap().trim().to_owned()
}

fn capture_tools() {
    // Resolve the same, hash-checked C2PA ABI used by the CLI at build time.
    // Only the native SDK is loaded during export.
    let file = "../app/reference_env.py";
    println!("cargo:rerun-if-env-changed=PYO3_PYTHON");
    println!("cargo:rerun-if-changed={file}");
    println!("cargo:rerun-if-changed=../native_libraries.py");
    println!("cargo:rerun-if-changed=../plataformas/mac_deps.py");
    println!("cargo:rerun-if-env-changed=PROBRAW_NATIVE_DEPS");
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap()).join("tools-environment.json");
    std::fs::write(&out, b"{}").unwrap();
    std::fs::write(out.with_file_name("tiff-software.txt"), b"").unwrap();
    if let Some(python) = env::var_os("PYO3_PYTHON") {
        let mut cmd = Command::new(python);
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            cmd.creation_flags(0x08000000);
        }
        let result = cmd
            .arg(file)
            .output()
            .expect("No se pudo inspeccionar el SDK nativo");
        assert!(
            result.status.success(),
            "No se pudo comprobar el entorno de referencia: {}",
            String::from_utf8_lossy(&result.stderr)
        );
    }
}
#[path = "../shared/resources.rs"]
mod resources;

fn main() {
    resources::embed("probraw-desktop", "probraw-ui", "ProbRAW");
    capture_tools();
    for path in [
        "src/main.rs",
        "src/widgets.cpp",
        "src/png_codec.cpp",
        "src/queue_run.inc",
        "src/direct.inc",
        "src/markers.inc",
        "src/viewer_icons.h",
        "src/tone.h",
        "src/edit_tools.inc",
        "src/filmstrip.inc",
        "src/samples.inc",
        "src/catalogue.inc",
        "src/profile_controls.inc",
        "src/camera.inc",
        "src/samples.h",
        "src/mtf_tools.inc",
        "src/mtf_plot.h",
        "src/preferences.inc",
        "src/project.inc",
        "src/startup.inc",
        "src/viewport.inc",
        "src/metadata.inc",
        "src/gamut.h",
        "src/gamut.inc",
        "src/preferences.h",
        "src/update.h",
        "src/widgets.h",
        "src/layout.h",
        "src/panels.h",
        "src/theme.qss",
    ] {
        println!("cargo:rerun-if-changed={path}");
    }
    println!("cargo:rerun-if-env-changed=QMAKE");
    assert!(query("QT_VERSION").starts_with("6."), "Qt 6 requerido");
    let headers = PathBuf::from(query("QT_INSTALL_HEADERS"));
    let libs = PathBuf::from(query("QT_INSTALL_LIBS"));
    let mut build = cxx_build::bridge("src/main.rs");
    build
        .file("src/widgets.cpp")
        .include("src")
        .include(&headers)
        .std("c++17");
    build.flag_if_supported("/utf-8");
    if env::var_os("CARGO_CFG_UNIX").is_some() {
        build.pic(true);
    }
    let mac = env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("macos");
    let frameworks = mac && libs.join("QtCore.framework").is_dir();
    let modules = ["Widgets", "Gui", "Network", "Core"];
    if frameworks {
        build.flag(format!("-F{}", libs.display()));
    }
    for name in modules {
        build.include(headers.join(format!("Qt{name}")));
        if frameworks {
            let path = libs.join(format!("Qt{name}.framework/Headers"));
            assert!(path.is_dir(), "No se encontró {}", path.display());
            build.include(path);
        }
    }
    // Use the same pinned, static PNG and zlib builds as the CLI's image codec.
    let deps = env::var_os("PROBRAW_NATIVE_DEPS")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("../target/native-deps"));
    let deps = std::path::absolute(deps).unwrap();
    let source = deps.join("opencv-4.13.0/3rdparty");
    let libs_png = deps.join("cv/3rdparty/lib");
    build
        .file("src/png_codec.cpp")
        .include(source.join("libpng"))
        .include(source.join("zlib"));
    build.compile("probraw_widgets");
    println!("cargo:rustc-link-search=native={}", libs_png.display());
    for name in ["libpng", "zlib"] {
        println!(
            "cargo:rerun-if-changed={}",
            libs_png.join(format!("lib{name}.a")).display()
        );
        println!("cargo:rustc-link-lib=static={name}");
    }
    if frameworks {
        println!("cargo:rustc-link-search=framework={}", libs.display());
        for name in modules {
            println!("cargo:rustc-link-lib=framework=Qt{name}");
        }
    } else {
        println!("cargo:rustc-link-search=native={}", libs.display());
        for name in modules {
            println!("cargo:rustc-link-lib=Qt6{name}");
        }
    }
    if env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("linux") {
        println!("cargo:rustc-link-arg=-Wl,-rpath,$ORIGIN/qt/lib");
    }
    if mac {
        // Prefer the bundle when it exists. Local build tests use qmake's SDK.
        println!("cargo:rustc-link-arg=-Wl,-rpath,@executable_path/../Frameworks");
        println!("cargo:rustc-link-arg=-Wl,-rpath,{}", libs.display());
    }
}
