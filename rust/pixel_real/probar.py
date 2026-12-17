"""Comprueba 1:1 en la cuadrícula de píxeles del dispositivo Qt con archivos sintéticos."""

import json
import os
import subprocess
import sys
import tempfile
from argparse import ArgumentParser
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from escala import probar as base


def steps(beta):
    for item in base.plan():
        label = item["label"]
        yield {
            **item,
            "capture": label in ("real", "comparar_real", "girar", "raw_real"),
        }
        if not beta and label == "desgirar":
            yield {"label": "rueda_mas", "wheel": 120}
            yield {"label": "rueda_menos", "wheel": -120}
    if not beta:
        yield {"label": "panel", "size": [1440, 900], "rawPanel": True, "capture": True}
        yield {
            "label": "compacta",
            "size": [1280, 700],
            "rawPanel": True,
            "capture": True,
        }
        yield {"label": "compacta_real", "button": 4, "rawPanel": True, "capture": True}


def run(out, percent, probe=None):
    launcher = base.launch
    beta = probe is None
    side = "python" if beta else "rust"
    launcher.HERE = HERE
    if probe:
        launcher.PROBE = probe / launcher.PROBE.name
        os.environ["PATH"] = str(launcher.CLI.parent) + os.pathsep + os.environ["PATH"]

    def scaled(cmd, **kwargs):
        env = kwargs["env"]
        assert env["QT_QPA_PLATFORM"] == "offscreen"
        env["QT_SCALE_FACTOR"] = str(percent / 100)
        return subprocess.run(cmd, check=kwargs.pop("check"), **kwargs)

    launcher.subprocess = SimpleNamespace(
        run=scaled, CREATE_NO_WINDOW=getattr(subprocess, "CREATE_NO_WINDOW", 0)
    )
    plan = list(steps(beta))
    out.mkdir(parents=True)
    temp = Path("tmp") if os.name == "nt" else Path("/dev/shm")
    temp.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=temp, prefix="qa-pixel-") as path:
        work = Path(path).resolve()
        root = work / "Ensayo"
        originals = base.fixture(root)
        (root / ".escala").write_text(
            json.dumps(plan, ensure_ascii=False), encoding="utf8"
        )
        data = launcher.launch(work, root, out, side)
        assert all(launcher.sha(p) == h for p, h in originals.items())
        states = launcher.clean(data, work)
        assert set(states) == {x["label"] for x in plan}
        meta = {
            "side": side,
            "percent": percent,
            "originals": {p.name: h for p, h in originals.items()},
            "states": states,
        }
        if probe:
            meta.update(
                desktop=launcher.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
                probe=launcher.sha(launcher.PROBE),
                cli=launcher.sha(launcher.CLI),
            )
        (out / "resultado.json").write_text(
            json.dumps(meta, indent=2, ensure_ascii=False) + "\n",
            encoding="utf8",
            newline="\n",
        )
        errors = [
            (k, name, p["different"])
            for k, z in states.items()
            for name, p in z.items()
            if isinstance(p, dict) and p.get("different")
        ]
        print(
            side,
            percent,
            states["real"]["result"]["physical"],
            "distintos",
            errors[:5],
            flush=True,
        )
        print("controles", states.get("compacta", {}).get("rawPanel"), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    p = ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("percent", type=int, choices=[100, 125, 150, 175, 200])
    p.add_argument("probe", type=Path, nargs="?")
    args = p.parse_args()
    run(
        args.out.resolve(),
        args.percent,
        args.probe.resolve(strict=True) if args.probe else None,
    )
