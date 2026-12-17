"""Exercise an original, two readings and a photo change during processing."""

import json
import os
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import tifffile

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from functional.closure.sensor import make_dng
from marcadores_lab.probar import chips, sheet
from monitor import ejecutar as launch
from panel_mtf.probar import fixture


def run(out, kind, probe):
    assert kind in ("tiff", "dng")
    launch.HERE = HERE
    out = out.resolve()
    out.mkdir(parents=True)
    if probe:
        probe = probe.resolve(strict=True)
        launch.PROBE = probe / launch.PROBE.name
        if not (probe / "native").exists():
            shutil.copytree(launch.CLI.parent / "native", probe / "native")
        os.environ["PATH"] = str(launch.CLI.parent) + os.pathsep + os.environ["PATH"]
    side = "rust" if probe else "python"
    with TemporaryDirectory(dir=out.parent) as temp:
        base = Path(temp).resolve()
        root = base / "Mediciones"
        fixture(root, True)
        (root / ".prueba-mediciones").touch()
        org = root / "01_ORG"
        photo = org / ("Carta.dng" if kind == "dng" else "Borde.tiff")
        if kind == "dng":
            make_dng(photo, clipped=False)
        else:
            tifffile.imwrite(photo, chips(), photometric="rgb", metadata=None)
        sources = {f: launch.sha(f) for f in org.iterdir() if f.is_file()}
        meta = {
            "input": sources[photo],
            "other": sources[org / "Otra.tiff"],
            "states": {},
            "saved": {},
        }
        if probe:
            meta.update(
                probe=launch.sha(launch.PROBE),
                desktop=launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
                cli=launch.sha(launch.CLI),
            )
        for stage in ("edit", "cold"):
            stage_out = out / stage
            stage_out.mkdir()
            work = base / stage
            work.mkdir()
            if stage == "cold":
                (stage_out / ".reabrir").touch()
            states = launch.launch(work, root, stage_out, side)
            for key, value in states.items():
                assert key not in meta["states"]
                for field in ("samples", "disk"):
                    if field in value:
                        value[field] = sheet(value[field])
                meta["states"][key] = value
            assert all(launch.sha(f) == h for f, h in sources.items())
            path = photo.with_name(photo.name + ".probraw.json")
            doc = json.loads(path.read_bytes())
            data = doc["color_samples"]
            meta["saved"][stage] = {
                "schema": data["schema"],
                "sha256": launch.sha(path),
                "source": doc.get("source", {}).get("sha256"),
                "reference": data["group_reference"],
                "rows": sheet(data["samples"]),
                "ev": doc.get("render_adjustments", {}).get("brightness_ev"),
            }
            other = org / "Otra.tiff.probraw.json"
            if other.exists():
                assert (
                    not json.loads(other.read_bytes())
                    .get("color_samples", {})
                    .get("samples")
                )
            print(
                stage,
                {
                    k: (v["table"][0][6] if v["table"] else "-")
                    for k, v in states.items()
                },
                flush=True,
            )
        (out / "resultado.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit("SALIDA tiff|dng [SONDA]")
    run(
        Path(sys.argv[1]),
        sys.argv[2],
        Path(sys.argv[3]) if len(sys.argv) == 4 else None,
    )
