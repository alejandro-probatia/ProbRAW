"""Reproduce the load/reset undo sequence on temporary TIFF and DNG documents."""

import json
import os
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from functional.closure.sensor import make_dng
from monitor import ejecutar as launch
from panel_mtf.probar import fixture

from probraw.core.recipe import load_recipe


def run(out, kind, probe):
    assert kind in ("tiff", "dng")
    launch.HERE = HERE
    out = out.resolve()
    out.mkdir(parents=True)
    info = {}
    if probe:
        probe = probe.resolve(strict=True)
        launch.PROBE = probe / launch.PROBE.name
        if not (probe / "native").exists():
            shutil.copytree(launch.CLI.parent / "native", probe / "native")
        os.environ["PATH"] = str(launch.CLI.parent) + os.pathsep + os.environ["PATH"]
        info.update(
            cli=launch.sha(launch.CLI),
            desktop=launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
            probe=launch.sha(launch.PROBE),
        )
    with TemporaryDirectory(dir=out.parent) as temp:
        root = Path(temp).resolve() / "Ensayo"
        fixture(root, True)
        (root / ".prueba-receta").touch()
        folder = root / "01_ORG"
        config = root / "00_configuraciones"
        photo = folder / ("Carta.dng" if kind == "dng" else "Borde.tiff")
        if kind == "dng":
            make_dng(photo, clipped=False)
        source = config / "Acción 1.json"
        source.write_text(
            json.dumps(
                {
                    "demosaic_algorithm": "linear",
                    "demosaic_edge_quality": 6,
                    "exposure_compensation": 1.25,
                    "white_balance_mode": "camera_metadata",
                    "output_space": "prophoto_rgb",
                    "tone_curve": "linear",
                    "profiling_mode": False,
                }
            ),
            encoding="utf8",
        )
        existing = config / "Receta de salida.yml"
        existing.write_text("# Conservar\n", encoding="utf8")
        files = [photo, source, existing]
        if probe and "--dialog" in sys.argv:
            scientific = config / "cientifica.yml"
            shutil.copyfile(
                HERE.parents[1] / "testdata/recipes/scientific_recipe.yml", scientific
            )
            files.append(scientific)

        def inputs():
            return {p.name: launch.sha(p) for p in files}

        work = Path(temp).resolve() / "run"
        work.mkdir()
        if probe and "--dialog" in sys.argv:
            reference = work / "Carta propia.json"
            shutil.copyfile(
                HERE.parents[1]
                / "src/probraw/resources/references/colorchecker24_colorchecker2005_d50.json",
                reference,
            )
            files.append(reference)
        info["inputs"] = inputs()
        states = launch.launch(work, root, out, "rust" if probe else "python")
        assert inputs() == info["inputs"]
        info["states"] = states
        if probe and "--dialog" in sys.argv:
            assert "dialog" in states and "reopen" in states
        saved = config / "Receta de salida_v002.yml"
        shutil.copyfile(saved, out / "restablecida.yml")
        recipe = load_recipe(saved)
        info["saved"] = {
            "edge": recipe.demosaic_edge_quality,
            "method": recipe.demosaic_algorithm,
            "exposure": recipe.exposure_compensation,
            "sha256": launch.sha(saved),
        }
        if "dialog" in states:
            output = config / "por dialogo.yml"
            shutil.copyfile(output, out / "dialogo.yml")
            check = load_recipe(output)
            info["dialog"] = {
                "edge": check.demosaic_edge_quality,
                "method": check.demosaic_algorithm,
                "exposure": check.exposure_compensation,
                "sha256": launch.sha(output),
            }
        side = photo.with_name(photo.name + ".probraw.json")
        if side.is_file():
            data = json.loads(side.read_bytes())
            record = data.get("recipe", {})
            info["sidecar"] = {
                "samples": len(data.get("color_samples", {}).get("samples", [])),
                "source": data.get("source", {}).get("sha256"),
                "edge": record.get("demosaic_edge_quality"),
                "method": record.get("demosaic_algorithm"),
            }
        (out / "resultado.json").write_text(
            json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
        print(
            kind,
            {k: (v["edge"], v["samples"]) for k, v in states.items()},
            info.get("sidecar"),
        )


if __name__ == "__main__":
    if not __debug__ or (
        len(sys.argv) not in (3, 4)
        and not (len(sys.argv) == 5 and sys.argv[-1] == "--dialog")
    ):
        raise SystemExit("SALIDA tiff|dng [SONDA [--dialog]]")
    run(
        Path(sys.argv[1]),
        sys.argv[2],
        Path(sys.argv[3]) if len(sys.argv) >= 4 else None,
    )
