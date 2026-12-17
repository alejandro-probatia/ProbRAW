"""Observe GUI actions in an instrumented, disposable copy of the desktop crate."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tifffile
from battery import identity, NEF, ROOT, RUST, sha, settings


HERE = Path(__file__).resolve().parent
CARGO_OUT = RUST / "target/functional-desktop"
PROBE = CARGO_OUT / "release" / ("probraw-desktop.exe" if os.name == "nt" else "probraw-desktop")


def compile_probe():
    with tempfile.TemporaryDirectory(dir=RUST, prefix=".observacion-") as root:
        crate = Path(root)
        for file in ("Cargo.toml", "Cargo.lock", "build.rs"):
            shutil.copyfile(RUST / "desktop" / file, crate / file)
        shutil.copytree(RUST / "desktop/src", crate / "src")
        adapter = crate / "src/widgets.cpp"
        code = adapter.read_text(encoding="utf8")
        guard = "        setAttribute(Qt::WA_DontShowOnScreen);"
        app = "    QApplication app(argc,argv);"
        assert code.count(guard) == code.count(app) == 1
        code = code.replace(app, "    QCoreApplication::setAttribute(Qt::AA_DontUseNativeDialogs);\n" + app)
        code = code.replace(guard, guard + "\n" + (HERE / "actions.inc").read_text(encoding="utf8"))
        adapter.write_text(code, encoding="utf8")
        subprocess.run(["cargo", "build", "--release", "--locked", "--manifest-path",
                        crate / "Cargo.toml", "--target-dir", CARGO_OUT], check=True, cwd=ROOT)


def observe(private, with_raw, seeded=False, export_raw=False):
    cli, gui, build = identity()
    private.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="session-qa-", dir=private) as tmp:
        temp = Path(tmp)
        demo, dest = temp / "test", temp / "results"
        raw = demo / "session/01_ORG"
        raw.mkdir(parents=True)
        dest.mkdir()
        shutil.copy2(ROOT / "testdata/charts/synthetic_colorchecker.tiff", raw / "01.tiff")
        shutil.copy2(RUST / "fixtures/images/ramp.tiff", raw / "02.tiff")
        if with_raw:
            for name in ("03.NEF", "04.NEF"):
                shutil.copyfile(NEF, raw / name)
        inputs = {path: sha(path) for path in raw.iterdir()}
        if seeded:
            from reference import seed
            seed(raw / "03.NEF")
        env = settings(temp)
        env.pop("QA_EXPORT_NEF", None)
        if export_raw:
            env["QA_EXPORT_NEF"] = "1"
        env.update(PROBRAW_NATIVE_ONLY="1", HOME=tmp, USERPROFILE=tmp, CARGO_TARGET_DIR=str(CARGO_OUT))
        env["PATH"] = os.pathsep.join(d for d in env["PATH"].split(os.pathsep)
                                      if d and not shutil.which("python", path=d))
        if sdk_profiles := os.getenv("PROBRAW_STANDARD_ICC_DIR"):
            env["PROBRAW_STANDARD_ICC_DIR"] = sdk_profiles
        res = subprocess.run([PROBE, "--check-layout-offscreen", demo, "1800x1020", dest],
                             env=env, cwd=temp, timeout=330, capture_output=True,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if res.returncode:
            raise RuntimeError((res.returncode, res.stderr[-650:]))
        outcome = json.loads((dest / "probe.json").read_bytes())
        outcome["originals_unchanged"] = all(sha(path) == digest for path, digest in inputs.items())
        outcome["artifact_names"] = sorted(p.name for p in dest.iterdir() if p.name != "probe.json")
        outcome["export"] = {}
        names = ["default.tiff", "srgb.tiff", "exposure.tiff"]
        if export_raw:
            names.extend(["nef-srgb.tiff", "nef-prophoto.tiff"])
        for name in names:
            with tifffile.TiffFile(dest / name) as tiff:
                page = tiff.pages[0]
                outcome["export"][name] = {
                    "sha256": sha(dest / name), "bits": page.bitspersample,
                    "icc_present": 34675 in page.tags, "channels": page.samplesperpixel,
                    "width": page.imagewidth, "height": page.imagelength,
                }
        data = {"instrumented": True, "probe_sha256": sha(PROBE),
                "source_sha256": sha(RUST / "desktop/src/widgets.cpp"),
                "actions_sha256": sha(HERE / "actions.inc"), **build, "observed": outcome}
        filename = "desktop-seeded.json" if seeded else "desktop-probe.json"
        if seeded:
            data["seeded_exposure"] = 0.85
        (private / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n",
                                                    encoding="utf8")
        print({k:v for k,v in outcome.items() if k not in ("menus","buttons","export")})
        print(outcome["export"])
        assert outcome["originals_unchanged"] and not outcome["window_shown"]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("private", type=Path)
    ap.add_argument("--reuse", action="store_true", help="Reuse the last local probe build")
    ap.add_argument("--nef", action="store_true")
    ap.add_argument("--seeded", action="store_true", help="Start the first NEF with a Python sidecar")
    ap.add_argument("--export-nef", action="store_true", help="Save both ICC selections on NEF as well")
    opt = ap.parse_args()
    if not opt.reuse:
        compile_probe()
    observe(opt.private.resolve(), opt.nef or opt.seeded or opt.export_nef, opt.seeded, opt.export_nef)
