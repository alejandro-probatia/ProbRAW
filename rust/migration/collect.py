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


def main(run, out, package):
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
        ("flow", "allflow/check.json"),
        ("real", "allreal/check.json"),
        ("battery", "alltests/battery.json"),
        ("paths", "verified/paths.json"),
        ("editing", "edits/editing.json"),
        ("controls", "controls/controls.json"),
        ("boundaries", "boundaries/boundaries.json"),
    ]:
        info = json.loads((run / p).read_bytes())
        for field, expected in build.items():
            # paths.py only executes the CLI. Keep its original trace including
            # the desktop hash seen when starting that separate comparison.
            if key == "paths" and field == "desktop_sha256":
                continue
            assert info[field] == expected, (key, field, info[field], expected)
        if key == "battery":
            for case, data in info["tests"].items():
                assert sha(run / "alltests" / (case + ".log")) == data["log_sha256"]
        save(key + ".json", info)
    for exe in (cli, gui):
        assert sha(package / exe.name) == sha(exe)
    build.update(
        package_files=check_manifest(package),
        manifest_sha256=sha(package / "SHA256SUMS"),
    )
    package_result = json.loads((run / "package.json").read_bytes())
    for key in ("platform", "manifest_sha256", "package_files"):
        assert package_result[key] == build[key], key
    save("package.json", package_result)
    shutil.copyfile(package / "SHA256SUMS", dest / "binarios.sha256")
    build["rust_tests"] = {}
    for name in ["app", "desktop", "nef", "jpeg12"]:
        text = read_log(
            run / "jpeg12.log"
            if name == "jpeg12"
            else run / (("ready-" if name == "nef" else "all-") + name + "-tests.log")
        )
        suites = re.findall(
            r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored", text
        )
        assert suites and "test result: FAILED" not in text
        build["rust_tests"][name] = [
            {"passed": int(p), "failed": int(f), "ignored": int(i)}
            for p, f, i in suites
        ]
    build["clippy"] = {}
    for target in ("app", "desktop"):
        log = read_log(run / ("all-" + target + "-clippy.log"))
        assert "Finished" in log and "error[" not in log
        build["clippy"][target] = "ok"
    layout = read_log(run / "all-layout.log")
    marker = "Layout and display checks passed "
    assert marker in layout
    folder = Path(layout.split(marker)[-1].strip())
    dimensions = ["1366x768", "1440x900", "1800x1020"]
    save(
        "layout.json",
        {
            d: json.loads((folder / d / "comparison.json").read_bytes())
            for d in dimensions
        },
    )
    if platform == "Windows":
        coverage = {}
        for trial, file in [
            ("before", "lock.log"),
            ("concurrent", "all-stress.log"),
            ("normal", "all-stress-normal.log"),
        ]:
            if trial == "before" and not (run / file).is_file():
                # A fresh run of the corrected build has no pre-fix log.
                continue
            log = read_log(run / file)
            result = re.search(r"readers (True|False) cases (\d+) failures (\d+)", log)
            assert result
            enabled, count, failed = result.groups()
            coverage[trial] = {
                "reader": enabled == "True",
                "cases": int(count),
                "failed": int(failed),
                "log_sha256": sha(run / file),
            }
        save("reopen.json", coverage)
        shutil.copyfile(folder / "1800x1020/comparacion.png", dest / "comparacion.png")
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
