"""Collect only results, without images of originals, credentials or machine logs."""

import json
import re
import shutil
import sys
import subprocess
import tempfile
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


def check_pending_batch(cli, run):
    from battery import settings
    import paths

    with tempfile.TemporaryDirectory(dir=run) as folder:
        root = Path(folder)
        work = root / "fixtures"
        work.mkdir()
        paths.prepare(work)
        args = next(cmd for key, cmd, _ in paths.plan(False) if key == "generic").copy()
        args.remove("--no-c2pa")
        before = paths.snapshot(work)
        env = settings(root)
        env.update(
            PROBRAW_NATIVE_ONLY="1", RUST_ANYTHING_FALLBACK_LOG=str(root / "trace.log")
        )
        p = subprocess.run(
            [cli, *args],
            cwd=work,
            env=env,
            capture_output=True,
            check=False,
            timeout=150,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        after = paths.snapshot(work)
        return dict(
            args=args,
            exit=p.returncode,
            originals_unchanged=all(after.get(k) == v for k, v in before.items()),
            new_files=sorted(set(after) - set(before)),
        )


def check_auto(run, cases):
    import paths

    for name, case in cases.items():
        folder = run / "auto03" / name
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
    if package is None:
        log = read_log(run / "package-a.log")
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
        ("auto", "auto03/auto.json"),
        ("battery", "groups-a/battery.json"),
        ("controls", "controls-a/controls.json"),
        ("paths", "paths-a/paths.json"),
    ]:
        info = json.loads((run / p).read_bytes())
        for field, expected in build.items():
            if key == "auto" and field == "desktop_sha256":
                continue
            assert info[field] == expected, (key, field, info[field], expected)
        if key == "auto":
            check_auto(run, info["cases"])
        if key == "battery":
            for case, data in info["tests"].items():
                assert sha(run / "groups-a" / (case + ".log")) == data["log_sha256"]
        save(key + ".json", info)
    for exe in (cli, gui):
        assert sha(package / exe.name) == sha(exe)
    build.update(
        package_files=check_manifest(package),
        manifest_sha256=sha(package / "SHA256SUMS"),
    )
    package_result = json.loads((run / "package-a.json").read_bytes())
    for key in ("platform", "manifest_sha256", "package_files"):
        assert package_result[key] == build[key], key
    save("package.json", package_result)
    shutil.copyfile(package / "SHA256SUMS", dest / "binarios.sha256")
    build["rust_tests"] = {}
    for name in ["app", "nef"]:
        text = read_log(run / (name + "-tests-a.log"))
        suites = re.findall(
            r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored", text
        )
        assert suites and "test result: FAILED" not in text
        build["rust_tests"][name] = [
            {"passed": int(p), "failed": int(f), "ignored": int(i)}
            for p, f, i in suites
        ]
    log = read_log(run / "app-clippy-a.log")
    assert "Finished" in log and "error[" not in log
    build["clippy"] = {"app": "ok"}
    build["batch_c2pa"] = check_pending_batch(cli, run)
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
