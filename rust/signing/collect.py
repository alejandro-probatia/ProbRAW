"""Collect only results, without images of originals, credentials or machine logs."""

import json
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "functional/closure"))
from prepare import check_manifest, identity, sha

HERE = Path(__file__).resolve().parent


def read_log(file):
    # Windows PowerShell redirects native output as UTF-16 LE with a BOM.
    raw = file.read_bytes()
    return raw.decode(
        "utf-16" if raw.startswith(b"\xff\xfe") else "utf-8", errors="replace"
    )


def check_signing(run, report):
    import paths

    for key, case in report["cases"].items():
        folder = run / "cases-b" / key
        assert (folder / "trace.log").read_bytes() == b""
        for emitter in ("python", "rust"):
            tree = paths.snapshot(folder / emitter)
            for name, digest in case[emitter]["outputs"].items():
                assert tree[name] == digest, (key, name)
    assert (run / "cases-b.log").is_file() and "failed []" in read_log(
        run / "cases-b.log"
    )


def check_gui(run, report, folder_name="gui-b"):
    for key, test in report["tests"].items():
        folder = run / folder_name / key
        assert not (folder / "native.log").read_bytes()
        dest = folder / "results"
        assert json.loads((dest / "probe.json").read_bytes()) == test["observed"]
        for stem, result in test["metadata"].items():
            assert sha(dest / (stem + ".view.json")) == result["sha256"]
        for name, result in test["outputs"].items():
            assert sha(dest / name) == result["sha256"]


def visual(run, dest, shared=False):
    from PIL import Image, ImageChops

    def pixels(ref, actual):
        with Image.open(ref) as p, Image.open(actual) as r:
            assert p.size == r.size
            channels = ImageChops.difference(p.convert("RGB"), r.convert("RGB")).split()
            any_change = ImageChops.lighter(
                ImageChops.lighter(*channels[:2]), channels[2]
            )
            total = p.width * p.height
            return dict(
                size=list(p.size),
                pixels=total,
                different_pixels=total - any_change.histogram()[0],
            )

    folder = Path(
        read_log(run / ("same-layout.log" if shared else "layout-b.log"))
        .split("Layout and display checks passed ")[-1]
        .strip()
    )
    report = {}
    for size in ["1800x1020", "1440x900", "1366x768"]:
        case = folder / size
        data = json.loads((case / "comparison.json").read_bytes())
        assert not data["differences"] and data["python"] == data["native"]
        for i, counts in data["windows"].items():
            pair = [case / (key + i + ".png") for key in ["python", "native"]]
            assert pixels(*pair) == counts
            counts.update(python_sha256=sha(pair[0]), rust_sha256=sha(pair[1]))
        report[size] = data
    panel = run / "panel/python.png"
    other = run / ("sharedqt" if shared else "gui-b") / "local/results/settings.png"
    counts = pixels(panel, other)
    for label, source in (("original", panel), ("rust", other)):
        shutil.copyfile(source, dest / (label + ".png"))
        counts[label + "_sha256"] = sha(source)
    return dict(preferences=counts, layouts=report)


def sdk_check(package, run):
    """Confirm that a damaged sibling SDK stops an isolated reader."""
    import os
    import tempfile
    import subprocess
    from battery import settings

    cli = package / ("probraw-local.exe" if os.name == "nt" else "probraw-local")
    sdk = next(
        p for p in (package / "c2pa").iterdir() if p.suffix in {".dll", ".dylib", ".so"}
    )
    with tempfile.TemporaryDirectory(dir=run) as tmp:
        isolated = Path(tmp)
        local = isolated / cli.name
        shutil.copyfile(cli, local)
        local.chmod(0o700)
        (isolated / "c2pa").mkdir()
        lib = isolated / "c2pa" / sdk.name
        shutil.copyfile(sdk, lib)
        image = run / "gui-b/local/results/single.tiff"
        env = settings(isolated)
        env.update(
            PROBRAW_NATIVE_ONLY="1",
            RUST_ANYTHING_FALLBACK_LOG=str(isolated / "trace.log"),
        )
        env["PATH"] = os.pathsep.join(
            p
            for p in env["PATH"].split(os.pathsep)
            if p and not shutil.which("python", path=p)
        )

        def read():
            return subprocess.run(
                [local, "metadata", image],
                cwd=isolated,
                env=env,
                capture_output=True,
                timeout=60,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )

        ok = read()
        assert ok.returncode == 0 and json.loads(ok.stdout)["c2pa"]["status"] == "ok"
        assert (isolated / "trace.log").read_bytes() == b""
        lib.write_bytes(b"corrupt")
        rejected = read()
        assert rejected.returncode == 125 and not rejected.stdout
        return dict(
            file=sdk.name,
            sha256=sha(sdk),
            signed_read=ok.returncode,
            corrupt_copy=rejected.returncode,
        )


def check_auto(run, cases):
    import paths

    for name, case in cases.items():
        folder = run / "auto-b" / name
        assert (folder / "fallback.log").read_bytes() == b""
        for sub, key in [
            ("native", "native"),
            ("control", "controlled"),
            ("direct", "direct"),
        ]:
            data = case[key]
            for stream in ("stdout", "stderr"):
                assert sha(folder / (sub + "." + stream)) == data[stream]
            snapshot = paths.snapshot(folder / sub)
            for file, digest in data["outputs"].items():
                assert snapshot[file] == digest, (file, name)
        native = folder / "native"
        assert len(list(native.rglob("*.proof.json"))) == case["proof_count"]
        if case["proof_count"]:
            manifest = json.loads((native / "renders/batch_manifest.json").read_bytes())
            assert len(manifest["entries"]) == case["proof_count"]
            for row in manifest["entries"]:
                for item, field in [
                    ("output_tiff", "output_sha256"),
                    ("proof_path", "proof_sha256"),
                    ("source_raw", "source_sha256"),
                ]:
                    assert sha(native / row[item]) == row[field]


def main(run, out, package=None):
    suffix = "c" if sys.platform == "win32" else "b"
    if package is None:
        log = read_log(run / f"package-{suffix}.log")
        assert "Verified local build in " in log
        package = Path(log.split("Verified local build in ")[-1].strip())
    cli, gui, build = identity()
    platform = build["platform"]
    dest = out / platform
    dest.mkdir(parents=True, exist_ok=True)

    def save(name, data):
        (dest / name).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf8",
            newline="\n",
        )

    for key, p in [
        ("balance", "balance-c/balance.json"),
        ("signed", "cases-b/cases.json"),
        ("gui", "gui-b/gui.json"),
        ("inspect", "inspect-b/inspect.json"),
        ("auto", "auto-b/auto.json"),
        ("battery", "groups-b/battery.json"),
        ("controls", "controls-b/controls.json"),
        ("paths", "paths-b/paths.json"),
    ]:
        info = json.loads((run / p).read_bytes())
        for field, expected in build.items():
            if key == "auto" and field == "desktop_sha256":
                continue
            assert info[field] == expected, (key, field, info[field], expected)
        if key == "signed":
            check_signing(run, info)
        if key == "gui":
            check_gui(run, info)
        if key == "auto":
            check_auto(run, info["cases"])
        if key == "battery":
            for case, data in info["tests"].items():
                assert sha(run / "groups-b" / (case + ".log")) == data["log_sha256"]
            if info["tests"]["desktop"]["exit"]:
                # Preserve the failed comparison. An isolated rerun never replaces it.
                first = read_log(run / "groups-b/desktop.log")
                assert "nef-wb" in first and "resultado.tiff differs" in first
                retry = run / "repeat-desktop"
                trial = json.loads((retry / "battery.json").read_bytes())
                assert all(trial[k] == v for k, v in build.items())
                assert (
                    sha(retry / "desktop.log")
                    == trial["tests"]["desktop"]["log_sha256"]
                )
                save("repeat.json", trial)
                for filename, path in [
                    ("first", run / "groups-b/desktop.log"),
                    ("repeat", retry / "desktop.log"),
                ]:
                    log = read_log(path)
                    differences = [
                        line for line in log.splitlines() if "differs in" in line
                    ]
                    assert all(
                        re.fullmatch(
                            r"[a-z0-9_\-]+ \(\d+, \d+, 3\) \['resultado.tiff differs in \d+/\d+ bytes'\]",
                            line,
                        )
                        for line in differences
                    )
                    save(filename + "-failures.json", differences)
        save(key + ".json", info)
    for exe in (cli, gui):
        assert sha(package / exe.name) == sha(exe)
    build.update(
        package_files=check_manifest(package),
        manifest_sha256=sha(package / "SHA256SUMS"),
    )
    package_result = json.loads((run / f"package-{suffix}.json").read_bytes())
    for key in ("platform", "manifest_sha256", "package_files"):
        assert package_result[key] == build[key], key
    save("package.json", package_result)
    shutil.copyfile(package / "SHA256SUMS", dest / "binarios.sha256")
    build["rust_tests"] = {}
    for name in ["app", "nef", "core", "io", "desktop"]:
        text = read_log(run / (name + "-tests-a.log"))
        suites = re.findall(
            r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored", text
        )
        assert suites and "test result: FAILED" not in text
        build["rust_tests"][name] = [
            {"passed": int(p), "failed": int(f), "ignored": int(i)}
            for p, f, i in suites
        ]
    build["clippy"] = {}
    for crate in ("app", "io", "desktop"):
        log = read_log(run / (crate + "-clippy-a.log"))
        assert "Finished" in log and "error[" not in log
        build["clippy"][crate] = "ok"
    build["sdk"] = sdk_check(package, run)
    save("visual.json", visual(run, dest))
    if platform == "Linux" and (run / "same-layout.log").exists():
        shared = dest / "sharedqt"
        shared.mkdir(exist_ok=True)
        save("sharedqt/visual.json", visual(run, shared, True))
        trial = json.loads((run / "sharedqt/gui.json").read_bytes())
        assert (
            trial["probe_sha256"]
            == json.loads((run / "gui-b/gui.json").read_bytes())["probe_sha256"]
        )
        check_gui(run, trial, "sharedqt")
        save("sharedqt/gui.json", trial)
    obligations = json.loads((run / "obligations.json").read_bytes())
    blocking = obligations["blocking"]
    save(
        "obligations.json",
        {
            "schema": obligations["schema"],
            "language": obligations["language"],
            "uncovered": dict(
                Counter(item["id"].split(":", 1)[0] for item in blocking["uncovered"])
            ),
            "families": len(blocking["families"]),
            "waived": len(obligations["waived"]),
            "attested": len(obligations["attested"]),
            "inventory_sha256": sha(run / "obligations.json"),
        },
    )
    save("build.json", build)
    print(build)


if __name__ == "__main__":
    if sys.flags.optimize:
        raise SystemExit("Ejecutar sin -O")
    main(*(Path(p).resolve() for p in sys.argv[1:]))
