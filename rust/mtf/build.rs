//! Build just the non-Python real FFT primitive and identify the same OpenBLAS
//! ABI as the CLI. Keep packaged libraries relative to the application.
use sha2::{Digest, Sha256};
use std::{env, fs, path::PathBuf, process::Command};

fn main() {
    println!("cargo:rerun-if-env-changed=PROBRAW_NATIVE_DEPS");
    println!("cargo:rerun-if-env-changed=PYO3_PYTHON");
    println!("cargo:rerun-if-changed=../native_libraries.py");
    println!("cargo:rerun-if-changed=src/dsp.cpp");
    let base = env::var_os("PROBRAW_NATIVE_DEPS")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("../target/native-deps"));
    let base = std::path::absolute(base).unwrap();
    let header = base.join("pocketfft/pocketfft_hdronly.h");
    println!("cargo:rerun-if-changed={}", header.display());
    assert!(
        header.is_file(),
        "Prepare pocketfft con python rust/build_native_deps.py"
    );
    assert_eq!(
        format!("{:x}", Sha256::digest(fs::read(&header).unwrap())),
        "50f4ddbe60432325f560c706b6f1c49f9e0949fc7f20ae6499f2299e37d9790c"
    );
    let mut build = cc::Build::new();
    if env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("windows")
        && env::var("CARGO_CFG_TARGET_ENV").as_deref() == Ok("gnu")
    {
        // Use the reference UCRT for the twiddle factors too. Keep this alias
        // local to one translation unit, without interposing on Qt's math.
        let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());
        let source = fs::read_to_string(&header)
            .unwrap()
            // MSVC builds the reference with 64-bit long double. MinGW
            // otherwise divides this angle at 80-bit precision.
            .replace("Thigh(0.25L*pi/n)", "Thigh(0.25*double(pi)/n)")
            .replace("std::cos(", "probraw_fft_cos(")
            .replace("std::sin(", "probraw_fft_sin(");
        fs::create_dir_all(out.join("pocketfft")).unwrap();
        fs::write(out.join("pocketfft/pocketfft_hdronly.h"), source).unwrap();
        build.include(out);
    }
    build
        .cpp(true)
        .std("c++17")
        .flag_if_supported("-ffp-contract=off")
        .include(&base)
        .file("src/dsp.cpp")
        .compile("probraw_edge");
    let python = env::var_os("PYO3_PYTHON").unwrap_or_else(|| "python".into());
    let mut cmd = Command::new(python);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x08000000);
    }
    let script = r#"import sys, json
sys.path.insert(0,'..')
from native_libraries import manifest, libraries
print(json.dumps(manifest()))
if len(sys.argv)>1:
    print(next(str(file.resolve()) for kind,file,name in libraries() if kind=='blas'))
"#;
    cmd.args(["-X", "utf8", "-c", script]);
    let dev = env::var_os("CARGO_FEATURE_STANDALONE").is_none();
    if dev {
        cmd.arg("development");
    }
    let result = cmd
        .output()
        .expect("No se pudo identificar la biblioteca de cálculo nativa");
    assert!(
        result.status.success(),
        "{}",
        String::from_utf8_lossy(&result.stderr)
    );
    let out = String::from_utf8(result.stdout).unwrap();
    let mut lines = out.lines();
    fs::write(
        PathBuf::from(env::var_os("OUT_DIR").unwrap()).join("libraries.json"),
        lines.next().unwrap(),
    )
    .unwrap();
    if dev {
        println!("cargo:rustc-env=PROBRAW_DEV_BLAS={}", lines.next().unwrap());
    }
}
