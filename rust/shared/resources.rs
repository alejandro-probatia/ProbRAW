//! Windows executable metadata for the packaged CLI and desktop.
use std::{env, fs, path::PathBuf, process::Command};

pub fn embed(binary: &str, public_name: &str, description: &str) {
    if env::var("CARGO_CFG_TARGET_OS").as_deref() != Ok("windows") {
        return;
    }
    let source = "../../src/probraw/resources/icons/probraw-icon.ico";
    println!("cargo:rerun-if-changed={source}");
    println!("cargo:rerun-if-changed=../shared/resources.rs");
    println!("cargo:rerun-if-env-changed=WINDRES");
    let icon = std::path::absolute(source).expect("Ruta del icono");
    let icon = icon.to_string_lossy().replace('\\', "/");
    let dir = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let rc = dir.join("probraw.rc");
    let version = env!("CARGO_PKG_VERSION");
    let numbers = format!(
        "{},{},{},0",
        env!("CARGO_PKG_VERSION_MAJOR"),
        env!("CARGO_PKG_VERSION_MINOR"),
        env!("CARGO_PKG_VERSION_PATCH")
    );
    fs::write(
        &rc,
        format!(
            r#"
1 ICON "{icon}"
1 VERSIONINFO
FILEVERSION {numbers}
PRODUCTVERSION {numbers}
FILEOS 0x40004
FILETYPE 1
BEGIN
 BLOCK "StringFileInfo"
 BEGIN
  BLOCK "040904B0"
  BEGIN
   VALUE "CompanyName", "Probatia Forensics SL\0"
   VALUE "FileDescription", "{description}\0"
   VALUE "FileVersion", "{version}\0"
   VALUE "InternalName", "{public_name}\0"
   VALUE "OriginalFilename", "{public_name}.exe\0"
   VALUE "ProductName", "ProbRAW\0"
   VALUE "ProductVersion", "{version}\0"
  END
 END
 BLOCK "VarFileInfo"
 BEGIN
  VALUE "Translation", 0x0409, 1200
 END
END
"#
        ),
    )
    .expect("Escritura de recursos");
    let (mut cmd, object) = if env::var("CARGO_CFG_TARGET_ENV").as_deref() == Ok("msvc") {
        let output = dir.join("probraw.res");
        let mut cmd = Command::new("rc.exe");
        cmd.args(["/nologo", "/c65001", "/fo"])
            .arg(&output)
            .arg(&rc);
        (cmd, output)
    } else {
        let output = dir.join("probraw-res.o");
        let mut cmd = Command::new(env::var_os("WINDRES").unwrap_or_else(|| "windres".into()));
        cmd.args(["--codepage=65001", "-O", "coff", "-i"])
            .arg(&rc)
            .arg("-o")
            .arg(&output);
        (cmd, output)
    };
    assert!(
        cmd.status()
            .expect("Compilador de recursos de Windows")
            .success(),
        "No se pudo incrustar el icono"
    );
    println!("cargo:rustc-link-arg-bin={binary}={}", object.display());
}
