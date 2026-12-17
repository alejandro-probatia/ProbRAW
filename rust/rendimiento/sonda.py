"""Measure the thread limits through the libraries in a temporary instrumented build."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from recorridos.material import autonomous, call, environment


def probe(folder, queue=False):
    src = RUST / "app"
    target = RUST / "target" / "qa-runtime"
    name = "probraw-thread-probe"
    with tempfile.TemporaryDirectory(prefix=".presupuesto-", dir=RUST) as temp:
        tmp = Path(temp)
        for file in ["Cargo.lock", "Cargo.toml", "reference_env.py", "build.rs"]:
            shutil.copyfile(src / file, tmp / file)
        shutil.copytree(src / "src", tmp / "src")

        def insert(name, needle, replacement):
            file = tmp / name
            text = file.read_text(encoding="utf-8")
            assert text.count(needle) == 1
            file.write_text(
                text.replace(needle, replacement), encoding="utf-8", newline="\n"
            )

        insert(
            "Cargo.toml", '[[bin]]\nname = "probraw-local"', f'[[bin]]\nname = "{name}"'
        )
        insert(
            "build.rs",
            'resources::embed("probraw-local",',
            f'resources::embed("{name}",',
        )
        insert(
            "Cargo.toml",
            '[package]\nname = "probraw-local"',
            f'[package]\nname = "{name}"',
        )
        insert("Cargo.lock", 'name = "probraw-local"', f'name = "{name}"')
        marker = "        if let Some(code) = units::dispatch(command, sub) {"
        hook = (HERE / "medir.inc").read_text(encoding="utf-8")
        if queue:
            hook = hook.replace(
                'if std::env::var_os("QA_PROBRAW_HILOS").is_some()',
                'if command=="develop" && let Some(dir)=std::env::var_os("QA_PROBRAW_QUEUE_DIR")',
            )
            hook = hook.replace(
                'println!("{value}");',
                """let mut v=value;
                v["queued"]=serde_json::json!(std::env::var("PROBRAW_DESKTOP_BATCH").as_deref()==Ok("1"));
                let file=std::path::PathBuf::from(dir).join(format!("{}.json",std::process::id()));
                std::fs::write(file,v.to_string()).unwrap();""",
            ).replace("return ExitCode::SUCCESS;", "")
        insert("src/main.rs", marker, hook + marker)
        insert(
            "src/vision.cpp",
            "using namespace cv;",
            'using namespace cv;\nextern "C" int pr_qa_opencv_threads() { return cv::getNumThreads(); }',
        )
        result = subprocess.run(
            [
                "cargo",
                "build",
                "--features",
                "standalone",
                "--bin",
                name,
                "--release",
                "--offline",
                "--locked",
                "--target-dir",
                target,
                "--manifest-path",
                tmp / "Cargo.toml",
            ],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            cwd=RUST.parent,
            env={**os.environ, "PYO3_PYTHON": sys.executable},
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        print(result.stdout.decode("utf8", "replace"), flush=True)
        result.check_returncode()
    exe = name + (".exe" if os.name == "nt" else "")
    shutil.copyfile(target / "release" / exe, folder / exe)
    (folder / exe).chmod(0o700)
    return folder / exe


def check_cli(cli):
    # The archive test writes a receipt after each format. An early receipt
    # is not evidence that the next package has finished extracting.
    manifest = (cli.parent / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    expected = {
        name: value for value, name in (line.split("  ", 1) for line in manifest)
    }
    actual = hashlib.sha256(cli.read_bytes()).hexdigest()
    assert actual == expected[cli.name], (
        "La consola no coincide con el inventario del paquete"
    )
    return actual


def main(cli, out):
    report = {"cli": check_cli(cli), "measurements": {}}
    with tempfile.TemporaryDirectory(prefix="pr-hilos-") as root:
        folder = Path(root)
        exe = probe(folder)
        report["probe"] = hashlib.sha256(exe.read_bytes()).hexdigest()
        shutil.copytree(cli.parent / "native", folder / "native")
        env = autonomous(environment(folder, cli))
        for k in [
            "OMP_NUM_THREADS",
            "OPENBLAS_NUM_THREADS",
            "MKL_NUM_THREADS",
            "NUMEXPR_NUM_THREADS",
        ]:
            env.pop(k, None)
        env.update(PROBRAW_PERFORMANCE_CONFIG="settings.json", QA_PROBRAW_HILOS="1")

        def run(binary, cmd, inputs):
            res = call([binary, *cmd], folder, inputs)
            assert not res.returncode and not res.stderr, (
                res.returncode,
                res.stderr[:280],
            )
            return json.loads(res.stdout)

        def measure(case, cmd, **options):
            inputs = env | options
            status = run(cli, ["tune-performance"], inputs)
            active = status["active_policy"]
            data = run(exe, [cmd], inputs)
            report["measurements"][case] = {
                "observed": data,
                "command": cmd,
                "active": active,
                "loaded": status["configured_policy_loaded"],
            }
            print(case, data, flush=True)

        measure("default", "detect-chart")
        explicit = {
            "PROBRAW_OPENCV_THREADS": "2",
            "PROBRAW_NATIVE_THREADS": "5",
            "PROBRAW_BATCH_NATIVE_THREADS": "3",
            "PROBRAW_BLAS_THREADS": "2",
        }
        measure("chart", "detect-chart", **explicit)
        measure("raw", "develop", **explicit)
        measure("batch", "batch-develop", **explicit)
        measure("queue", "develop", **explicit, PROBRAW_DESKTOP_BATCH="1")
        run(
            cli,
            ["tune-performance", "--path", "settings.json", "--mode", "conservative"],
            env,
        )
        measure("saved", "detect-chart")
        measure(
            "override",
            "detect-chart",
            **explicit,
            OMP_NUM_THREADS="4",
            OPENBLAS_NUM_THREADS="3",
        )
        measure("automatic", "batch-develop", PROBRAW_BATCH_NATIVE_THREADS="16")
        measure(
            "forced",
            "detect-chart",
            **explicit,
            OMP_NUM_THREADS="4",
            OPENBLAS_NUM_THREADS="3",
            PROBRAW_PERFORMANCE_FORCE="1",
        )
        measure(
            "disabled",
            "detect-chart",
            PROBRAW_DISABLE_PERFORMANCE_CONFIG="1",
            OMP_NUM_THREADS="2",
            OPENBLAS_NUM_THREADS="3",
        )
    assert report["cli"] == check_cli(cli)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Se necesitan aserciones")
    main(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]))
