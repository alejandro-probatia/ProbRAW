"""Exercise the real Qt panel on synthetic slanted edges with selected EXIF tags."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from panel_mtf.probar import A, B, fixture, launch, step

C = "Cámara sin datos.tiff"
D = "Detalle.tiff"
E = "Medida.tiff"
N = "Acentuación ñ.tiff"


def prepare(root, exe):
    fixture(root, False)
    src = root / "01_ORG"
    for name in (C, D, E, N):
        shutil.copyfile(src / A, src / name)
    for name, args in [
        (
            A,
            [
                "-FocalPlaneXResolution#=5080",
                "-FocalPlaneYResolution#=5080",
                "-FocalPlaneResolutionUnit#=2",
            ],
        ),
        (B, ["-FocalLength#=4", "-FocalLengthIn35mmFormat#=60"]),
        (D, ["-FocalPlaneXResolution#=2500", "-FocalPlaneResolutionUnit#=3"]),
        (E, ["-FocalPlaneYResolution#=125", "-FocalPlaneResolutionUnit#=4"]),
        (
            N,
            [
                "-FocalPlaneXResolution#=5080",
                "-FocalPlaneYResolution#=6350",
                "-FocalPlaneResolutionUnit#=2",
            ],
        ),
    ]:
        cmd = [exe, "-overwrite_original", *args, src / name]
        subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    return {k.name: launch.sha(k) for k in src.glob("*.tiff")}


def steps(race=False):
    if race:
        return [
            step("ignorar", photo=D, interrupt=7.25),
            step("cambiar", photo=E, interrupt=C),
            step("ancho", mmX=2.4),
            step("alto", mmY=1.6),
            step("borrarX", mmX=0.0),
            step("borrarY", mmY=0.0),
            step("otra", photo=N),
            step("interrumpir", photo=A, interrupt=False),
            step("esperar", photo=D, interrupt=True),
            step("consulta", 4),
            step("vaciar", pitch=0.0),
            step("sinEscala", 4),
            step("reponer", pitch=4.0),
        ]
    return [
        step("inicio", photo=C),
        step("pulgadas", photo=A),
        step("real", actual=True),
        step("marcar", 0),
        step("medir", drag=True),
        step("copia", 4),
        step("csv", 5, path="02_DRV/estimada.csv"),
        step("manual", pitch=4.0),
        step("ajustar", 1),
        step("ajustada", 4),
        step("otro", photo=B),
        step("restaurar", photo=A),
        step("guardada", 4),
        step("vaciar", pitch=0.0),
        step("sinEscala", 4),
        step("cm", photo=D),
        step("mm", photo=E),
        step("unicode", photo=N),
        step("vacio", photo=C),
    ]


def run(out, old, new, only):
    launch.HERE = HERE
    os.environ["PATH"] = str(launch.CLI.parent) + os.pathsep + os.environ["PATH"]
    exe = Path(shutil.which("exiftool")).resolve(strict=True)
    out.mkdir(parents=True)
    report = {"cli": launch.sha(launch.CLI), "exiftool": launch.sha(exe), "series": {}}
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp).resolve()
        for kind, probe in (
            ("old", old),
            ("python", None),
            ("rust", new),
            ("race", new),
        ):
            if only and kind not in only:
                continue
            side = "python" if not probe else "rust"
            if probe:
                launch.PROBE = probe / (
                    "probraw-desktop.exe" if launch.WIN else "probraw-desktop"
                )
            if probe and not (probe / "native").exists():
                # The independent MTF engine verifies the adjacent OpenBLAS
                # binary against the local release inventory.
                shutil.copytree(launch.CLI.parent / "native", probe / "native")
            dest = out / kind
            dest.mkdir()
            base = work / "actual"
            root = base / "Ensayo"
            original = prepare(root, exe)
            plan = steps(kind == "race")
            (root / ".qa-mtf").write_text(
                json.dumps(plan, ensure_ascii=False), encoding="utf8"
            )
            readings = launch.launch(base, root, dest, side)
            summary = report["series"][kind] = {
                "source": original,
                "states": {},
                "probe": launch.sha(launch.PROBE) if probe else None,
            }
            for item in plan:
                label = item["label"]
                state = readings[label]
                info = summary["states"][label] = {
                    k: state[k]
                    for k in (
                        "value",
                        "origin",
                        "scale",
                        "source",
                        "metrics",
                        "hint",
                        "hits",
                        "messages",
                        "pitch",
                        "slider",
                        "graph",
                    )
                }
                if probe:
                    info["fullLabel"] = state["fullLabel"]
                info["capture"] = launch.sha(dest / (side + "-" + label + ".png"))
                print(
                    kind,
                    label,
                    info["value"],
                    info["origin"],
                    info["source"],
                    flush=True,
                )
            assert original == {
                p.name: launch.sha(p) for p in (root / "01_ORG").glob("*.tiff")
            }
            if kind != "race":
                path = root / "01_ORG" / (A + ".probraw.json")
                shutil.copyfile(path, dest / "sidecar.json")
                for k in ("copia", "ajustada", "guardada"):
                    data = (dest / (side + "-" + k + ".txt")).read_bytes()
                    print(kind, k, len(data), flush=True)
                assert (dest / (side + "-csv.bin")).read_bytes() == (
                    root / "02_DRV/estimada.csv"
                ).read_bytes()
            else:
                assert not (root / "01_ORG" / (A + ".probraw.json")).exists()
                shutil.copyfile(
                    root / "01_ORG" / (D + ".probraw.json"), dest / "sidecar.json"
                )
            base.rename(work / kind)
            (out / "run.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                encoding="utf8",
                newline="\n",
            )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) < 4:
        raise SystemExit("SALIDA CONTROL_ANTERIOR CONTROL_ACTUAL [SERIES...]")
    run(*(Path(p).resolve() for p in sys.argv[1:4]), sys.argv[4:])
