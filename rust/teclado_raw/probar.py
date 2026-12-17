"""Prueba controlada del menú RAW y las anotaciones sobre un TIFF de 16 bits."""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
import tifffile

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from monitor import ejecutar as launch


def edge(path, changed=False):
    y, x = np.mgrid[:132, :144]
    d = x - 72.0 + (y - 66.0) * 0.12
    rgb = np.stack(
        [0.18 + 0.64 / (1.0 + np.exp(-(d + t) / 1.4)) for t in [-0.4, 0, 0.25]], axis=2
    )
    if changed:
        rgb = rgb[:, ::-1].copy()
    tifffile.imwrite(
        path, np.rint(rgb * 65535).astype("<u2"), metadata=None, photometric="rgb"
    )


def beta_writers(work, out, original):
    # Use measured payloads as inputs for an independent exercise of the beta's
    # persistence functions. No beta-side image analysis is inferred from this.
    from probraw import sidecar

    folder = work / "Control"
    folder.mkdir()
    log = {}
    for name in ("MTF", "Color", "Conjunto"):
        img = folder / (name + ".tiff")
        edge(img)
        assert launch.sha(img) == original
        doc = json.loads((out / (name + ".json")).read_bytes())
        if name != "Color":
            sidecar.write_raw_mtf_analysis(img, doc["mtf_analysis"], session_name="QA")
        if name != "MTF":
            sidecar.write_raw_color_samples(
                img, doc["color_samples"], session_name="QA"
            )
        first = sidecar.load_raw_sidecar(img)
        assert all(
            first.get(k) == doc.get(k) for k in ["color_samples", "mtf_analysis"]
        )
        st = img.stat()
        edge(img, True)
        os.utime(img, ns=(st.st_atime_ns, st.st_mtime_ns))
        assert (
            img.stat().st_mtime_ns == st.st_mtime_ns
            and img.stat().st_size == st.st_size
        )
        after = sidecar.load_raw_sidecar(img)
        log[name] = {
            "source": first["source"]["sha256"],
            "replacement": launch.sha(img),
            "same_data": first == after,
        }
    return log


def run(out, probe=None):
    launch.HERE = HERE
    side = "rust" if probe else "python"
    if probe:
        launch.PROBE = probe / launch.PROBE.name
        if not (probe / "native").exists():
            shutil.copytree(launch.CLI.parent / "native", probe / "native")
        os.environ["PATH"] = str(launch.CLI.parent) + os.pathsep + os.environ["PATH"]
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp)
        root = work / "Ensayo"
        folder = root / "Originales"
        folder.mkdir(parents=True)
        (root / ".qa-teclado").touch()
        (root / ".qa-monitor").touch()
        for name in ("Carta", "MTF", "Color", "Conjunto"):
            edge(folder / (name + ".tiff"))
        original = launch.sha(folder / "Carta.tiff")
        result = launch.launch(work, root, out, side)
        assert {launch.sha(f) for f in folder.glob("*.tiff")} == {original}
        result.update(original=original)
        if probe:
            result.update(
                cli=launch.sha(launch.CLI),
                desktop=launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
                probe=launch.sha(launch.PROBE),
            )
            records = result["annotations"] = {}
            for name in ("MTF", "Color", "Conjunto"):
                f = out / (name + ".json")
                doc = json.loads(f.read_bytes())
                assert (
                    f.read_bytes()
                    == (folder / (name + ".tiff.probraw.json")).read_bytes()
                )
                samples = doc.get("color_samples", {}).get("samples", [])
                mtf = doc.get("mtf_analysis", {}).get("summary", {})
                records[name] = {
                    "hash": launch.sha(f),
                    "source": doc["source"]["sha256"],
                    "pitch": mtf.get("pixel_pitch_um"),
                    "samples": [
                        [s["reading_status"], s["x"], s["y"], s["count"]]
                        for s in samples
                    ],
                }
            (root / ".qa-reabrir").touch()
            for kind in ("originals", "copies"):
                dst = out / kind
                dst.mkdir()
                if kind == "copies":
                    for name, record in records.items():
                        path = folder / (name + ".tiff")
                        st = path.stat()
                        edge(path, True)
                        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
                        assert (
                            path.stat().st_size == st.st_size
                            and path.stat().st_mtime_ns == st.st_mtime_ns
                        )
                        assert launch.sha(path) != original
                        record["replacement"] = launch.sha(path)
                opened = launch.launch(work, root, dst, side, resume=True)
                for name, record in records.items():
                    record[kind] = opened[name]
                    assert (
                        launch.sha(folder / (name + ".tiff.probraw.json"))
                        == record["hash"]
                    )
                    assert launch.sha(folder / (name + ".tiff")) == record.get(
                        "replacement", original
                    )
            print(records, flush=True)
            result["beta_writers"] = beta_writers(work, out, original)

        print(result["actions"], flush=True)
        (out / "resultado.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n",
            encoding="utf8",
            newline="\n",
        )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit("SALIDA [SONDA]")
    run(*(Path(p).resolve() for p in sys.argv[1:]))
