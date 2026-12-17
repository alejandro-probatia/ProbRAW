//! Product checks in addition to rust-anything's byte-for-byte CLI replay.
//! Run against the installed Python oracle or any subsequently wired Rust unit.
use serde_json::Value;
use sha2::{Digest, Sha256};
use std::fs;
use std::io::{self, Read};
use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use tempfile::TempDir;

fn repo() -> PathBuf {
    // canonicalize() adds the Win32 verbatim prefix. ExifTool treats the
    // question mark in that prefix as a wildcard, even for an ordinary path.
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .ancestors()
        .nth(2)
        .unwrap()
        .to_path_buf()
}

fn hash(path: &Path) -> String {
    let mut file = fs::File::open(path).unwrap();
    let mut hasher = Sha256::new();
    let mut buf = [0; 65536];
    loop {
        let size = file.read(&mut buf).unwrap();
        if size == 0 {
            break;
        }
        hasher.update(&buf[..size]);
    }
    format!("{:x}", hasher.finalize())
}

struct Case {
    work: TempDir,
    result: Output,
}

impl Case {
    fn run(name: &str) -> Self {
        let data: Value = include_str!("../../fixtures/cli.jsonl")
            .lines()
            .map(|line| serde_json::from_str::<Value>(line).unwrap())
            .find(|row| row["name"] == name)
            .unwrap();
        let work = tempfile::tempdir().unwrap();
        let ramp = Path::new("rust/fixtures/images/ramp.tiff");
        fs::create_dir_all(work.path().join(ramp.parent().unwrap())).unwrap();
        fs::copy(repo().join(ramp), work.path().join(ramp)).unwrap();
        if let Some(inputs) = data["files"].as_object() {
            for (path, text) in inputs {
                fs::write(work.path().join(path), text.as_str().unwrap()).unwrap();
            }
        }
        let args = data["args"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| v.as_str().unwrap());
        let result = cli(work.path()).args(args).output().unwrap();
        Self { work, result }
    }

    fn success(&self) -> Value {
        assert!(
            self.result.status.success(),
            "{}",
            String::from_utf8_lossy(&self.result.stderr)
        );
        assert!(self.result.stderr.is_empty());
        serde_json::from_slice(&self.result.stdout).unwrap()
    }
}

fn cli(cwd: &Path) -> Command {
    let mut cmd = Command::new(env!("CARGO_BIN_EXE_probraw-local"));
    cmd.current_dir(cwd)
        .env("ICC_DETERMINISTIC", "1")
        .env("PYTHONPATH", repo().join("src"))
        .env("PYTHONUTF8", "1")
        .env("PROBRAW_HOME", cwd.join("home"))
        .env_remove("RUST_ANYTHING_FALLBACK_JOURNAL")
        .env_remove("RUST_ANYTHING_FALLBACK_LOG");
    cmd
}

#[cfg(feature = "standalone")]
#[test]
fn abbreviated_options_and_wrapping_preserve_cli_behavior() {
    let dir = tempfile::tempdir().unwrap();
    let run = |width: &str, args: &[&str]| {
        cli(dir.path())
            .env("COLUMNS", width)
            .args(args)
            .output()
            .unwrap()
    };
    let wide = run("120", &["develop", "--help"]);
    let narrow = run("54", &["develop", "--he"]);
    assert!(narrow.status.success() && wide.status.success());
    assert!(narrow.stderr.is_empty() && wide.stderr.is_empty());
    assert_ne!(narrow.stdout, wide.stdout);
    assert_eq!(narrow.stdout, run("54", &["develop", "--help"]).stdout);
    assert_eq!(wide.stdout, run("120", &["develop", "--h"]).stdout);
    assert_eq!(
        run("80", &["--ver"]).stdout,
        run("80", &["--version"]).stdout
    );
    let aligned = run("80", &["raw-info", "--", "--absent.nef"]);
    assert_eq!(aligned.status.code(), Some(2));
    assert!(String::from_utf8_lossy(&aligned.stderr).contains("RAW no encontrado: --absent.nef"));
}

#[cfg(feature = "standalone")]
#[test]
fn invalid_options_are_rejected_before_publication() {
    let dir = tempfile::tempdir().unwrap();
    for (args, message) in [
        (
            &["check-amaze", "--o", "out.json", "--unexpected"][..],
            "unrecognized arguments: --unexpected",
        ),
        (&["auto-profile-batch", "--p"], "ambiguous option: --p"),
        (
            &["batch-develop", "--workers", "2__3"],
            "invalid int value: '2__3'",
        ),
        (
            &["detect-chart", "--manual-corners=1"],
            "expected 4 arguments",
        ),
        (&["develop", "--o"], "argument --out: expected one argument"),
        (
            &["--unknown"],
            "the following arguments are required: command",
        ),
    ] {
        let result = cli(dir.path()).args(args).output().unwrap();
        assert_eq!(result.status.code(), Some(2));
        assert!(result.stdout.is_empty());
        assert!(String::from_utf8_lossy(&result.stderr).contains(message));
        assert!(!dir.path().join("out.json").exists());
    }
}

#[test]
fn cli_registers_every_subcommand() {
    let config: Value = serde_json::from_str(include_str!("../rust-anything.json")).unwrap();
    let mut registered: Vec<_> = config["commands"]
        .as_array()
        .unwrap()
        .iter()
        .map(|v| v.as_str().unwrap())
        .collect();
    let mut declared: Vec<_> = include_str!("../../../src/probraw/cli.py")
        .lines()
        .filter_map(|line| line.split_once("sub.add_parser(\""))
        .map(|(_, rest)| rest.split('"').next().unwrap())
        .collect();
    registered.sort();
    declared.sort();
    assert_eq!(registered, declared);
    assert_eq!(registered.len(), 22);
}

#[test]
fn development_preserves_original_audit_and_previous_render() {
    let case = Case::run("tiff-exposure");
    let payload = case.success();
    let dir = case.work.path();
    assert_eq!(payload["develop"]["output_tiff"], "out_v002.tiff");
    assert_eq!(fs::read(dir.join("out.tiff")).unwrap(), b"preservar");
    assert_eq!(
        hash(&dir.join("audit.tiff")),
        hash(&repo().join("rust/fixtures/images/ramp.tiff"))
    );
    assert_eq!(
        hash(&dir.join("out_v002.tiff")),
        "52e3d50c1c681ac177957277f1c589b3d07333f462dcd31014c19910d5b6bb42"
    );
}

#[test]
fn transfer_curves_and_exposure_match_reference_bytes() {
    for (name, expected) in [
        (
            "tiff-linear",
            "fd597e918f8533a47d99a4bc0f4a086c701970eb8bd7b4736b413227819a70e4",
        ),
        (
            "tiff-srgb",
            "4387b17e0b803c40799931a52c609db89b5f999a51733976451ee9370d935fbd",
        ),
        (
            "tiff-gamma",
            "afc17f94729dad81eb001dc690ea49700a05c38857354667ff3bf869d6e7b2e6",
        ),
        (
            "tiff-negative-ev",
            "8a17848cfbd3ebd134afccfa9e3e0a128a213444be6ca4f07a04d39867724ad2",
        ),
    ] {
        let case = Case::run(name);
        let payload = case.success();
        assert_eq!(hash(&case.work.path().join("out.tiff")), expected, "{name}");
        if name == "tiff-gamma" {
            let guard = &payload["develop"]["scientific_guard"];
            assert_eq!(guard["is_scientific_safe"], false);
            assert_eq!(guard["warnings"].as_array().unwrap().len(), 3);
        }
    }
}

#[test]
fn reject_saturated_neutral_row_without_writing_a_recipe() {
    let case = Case::run("neutrals-4");
    assert_eq!(case.result.status.code(), Some(2));
    assert!(case.result.stdout.is_empty());
    assert!(String::from_utf8_lossy(&case.result.stderr).contains("estan saturados"));
    assert!(!case.work.path().join("cal.json").exists());
    assert!(!case.work.path().join("profile.json").exists());
}

#[test]
fn compare_non_ascii_reports() {
    let case = Case::run("nonascii");
    let result = case.success();
    let saved: Value =
        serde_json::from_slice(&fs::read(case.work.path().join("datos/comparación.json")).unwrap())
            .unwrap();
    assert_eq!(result, saved);
    assert_eq!(
        result["best_validation_mean_delta_e2000"]["label"],
        "iluminación"
    );
}

#[test]
fn manual_colorchecker_geometry() {
    let case = Case::run("tiff-manual-chart");
    let result = case.success();
    assert_eq!(result["detection_mode"], "manual");
    let patches = result["patches"].as_array().unwrap();
    assert_eq!(patches.len(), 24);
    assert_eq!(patches[23]["patch_id"], "P24");
    assert_eq!(patches[0]["sample_region"].as_array().unwrap().len(), 4);
}

#[test]
#[ignore = "full resolution NEF, requires the reference LibRaw build and over 550 MB of scratch space"]
fn real_nef_matches_reference_output_and_audit() -> io::Result<()> {
    let work = tempfile::tempdir()?;
    let raw = repo().join("testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF");
    let recipe = repo().join("testdata/recipes/scientific_recipe.yml");
    assert_eq!(
        hash(&raw),
        "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"
    );
    assert_eq!(
        hash(&recipe),
        "2c7d7cfb7bc83d5a0a3b10045fbd4dc3607fd095b00a46397afc06174de7799e"
    );
    let result = cli(work.path())
        .arg("develop")
        .arg(raw)
        .arg("--recipe")
        .arg(recipe)
        .args(["--out", "out.tiff", "--audit-linear", "audit.tiff"])
        .output()?;
    assert!(
        result.status.success(),
        "{}",
        String::from_utf8_lossy(&result.stderr)
    );
    for path in ["out.tiff", "audit.tiff"] {
        assert_eq!(
            hash(&work.path().join(path)),
            "8fda6121e46938ee5b71f464db286d7260f9ab06f7c8254ddc8acffebcb2df5d"
        );
    }
    Ok(())
}

#[cfg(feature = "standalone")]
#[test]
fn attached_options_are_resolved_before_space_containing_paths() {
    let dir = tempfile::tempdir().unwrap();
    let run = |args: &[&str]| cli(dir.path()).args(args).output().unwrap();
    let base = [
        "build-profile",
        "missing.json",
        "--recipe",
        "r.json",
        "--out",
        "camera.icc",
        "--report",
        "report.json",
    ];
    let missing = run(&base);
    assert_eq!(missing.status.code(), Some(2));
    assert!(String::from_utf8_lossy(&missing.stderr).contains("missing.json"));
    for field in [
        "--lens=50 mm f/2.8",
        "--le=50 mm f/2.8",
        "--camera=Test = 2",
        "--camera=-A B",
    ] {
        let mut args = base.to_vec();
        args.push(field);
        assert_eq!(run(&args), missing, "{field}");
    }
    let mut args = base.to_vec();
    args.extend(["--lens", "--camera=A B"]);
    let err = run(&args);
    assert_eq!(err.status.code(), Some(2));
    assert!(String::from_utf8_lossy(&err.stderr).contains("--lens: expected one argument"));
    assert_eq!(fs::read_dir(dir.path()).unwrap().count(), 0);
}

#[cfg(feature = "standalone")]
#[test]
fn decimal_arguments_and_manual_coordinates_match_ascii_equivalents() {
    let dir = tempfile::tempdir().unwrap();
    let run = |value: &str| {
        cli(dir.path())
            .args(["batch-develop", "--workers", value, "--help"])
            .output()
            .unwrap()
    };
    let ascii = run("12");
    assert!(ascii.status.success());
    for decimal in ["１２", "١٢", "۱_۲", "१२", "𝟙𝟚", "-١٢"] {
        assert_eq!(run(decimal), ascii, "{decimal}");
    }
    for invalid in ["¹²", "Ⅻ", "١__٢", "١e２"] {
        let result = run(invalid);
        assert_eq!(result.status.code(), Some(2));
        assert!(String::from_utf8_lossy(&result.stderr).contains("invalid int value"));
    }
    let corners = |v: &str| {
        cli(dir.path())
            .args([
                "detect-chart",
                "--manual-corners",
                v,
                "31,0",
                "31,31",
                "0,31",
                "--help",
            ])
            .output()
            .unwrap()
    };
    assert!(corners("0,0").status.success());
    assert_eq!(corners("０.０,٠_٠"), corners("0,0"));
    assert_eq!(corners("½,०").status.code(), Some(2));
    assert_eq!(fs::read_dir(dir.path()).unwrap().count(), 0);
}

#[cfg(feature = "standalone")]
#[test]
fn missing_raw_in_mtf_is_an_io_error_and_creates_no_output() {
    let dir = tempfile::tempdir().unwrap();
    let input = dir.path().join("test.roi");
    for name in ["falta.NEF", "carpeta ausente/óptica.nef"] {
        let roi = serde_json::json!({"path":name,"display_roi":[0,3,111,12],"recipe":{}});
        fs::write(&input, serde_json::to_vec(&roi).unwrap()).unwrap();
        let result = cli(dir.path())
            .args(["mtf-roi-worker", "test.roi", "result.npz"])
            .output()
            .unwrap();
        assert_eq!(result.status.code(), Some(2));
        assert!(result.stdout.is_empty());
        let newline = if cfg!(windows) { "\r\n" } else { "\n" };
        assert_eq!(result.stderr, format!("ERROR: Fallo de decodificacion RAW con LibRaw/rawpy: b'Input/output error'{newline}").as_bytes());
        assert!(!dir.path().join("result.npz").exists());
    }
}
