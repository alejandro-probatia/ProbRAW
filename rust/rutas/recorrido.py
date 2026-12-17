"""Real selection, viewer, keyboard, export and Proof in isolated synthetic sessions."""

import sys
from pathlib import Path

import tifffile
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "grupos"))
import lote

run = lote.ejecutar
sha = run.sha
run.HERE = HERE
ALIASES = {
    "raw": "01_ORG",
    "charts": "01_ORG",
    "exports": "02_DRV",
    "config": "00_configuraciones",
    "profiles": "00_configuraciones/profiles",
    "work": "00_configuraciones/work",
}


def plans(variant="unicode"):
    def step(label, key="raw", action="select", move=True):
        suffix = ("/Serie n " if variant == "ascii" else "/Serie ñ ") + label
        if variant == "control" and move:
            current = ALIASES[key] + suffix
            return {
                "name": label,
                "old": current,
                "dest": current,
                "action": action,
                "move": False,
            }
        return {
            "name": label,
            "old": key + suffix,
            "dest": ALIASES[key] + suffix,
            "action": action,
            "move": move,
        }

    if variant == "cancel":
        return [
            step("cambio", action="switch", move=False),
            step("fallo", action="failure", move=False),
            step("recuperada", move=False),
        ]
    return [
        step("vacio", action="none", move=False),
        *[step(k, k) for k in ALIASES],
        step("preferir", move=False),
        step("recargar", action="reload"),
        step("rapida", action="quick"),
        step("lista", action="again"),
        step("doble", action="multi"),
        step("leyendo", action="reading", move=False),
    ]


def fixture(work, variant):
    root = work / "Sesion"
    (root / "01_ORG").mkdir(parents=True)
    (root / "02_DRV").mkdir()
    (root / ".qa-monitor").touch()
    lote.create_session(
        root,
        name="Rutas",
        queue=[],
        state={
            "batch_input_dir": str(root / "01_ORG"),
            "batch_output_dir": str(root / "02_DRV"),
            "tiff_compression": "none",
            "tiff_maxworkers": 1,
        },
    )
    plan = plans(variant)
    lote.write_json(root / ".qa-rutas", plan)
    originals = {}
    for i, s in enumerate(plan):
        old = root / s["old"]
        dest = root / s["dest"]
        old.mkdir(parents=True)
        dest.parent.mkdir(parents=True, exist_ok=True)
        for j in range(2 if s["action"] in ("multi", "switch") else 1):
            raw = s["action"] in ("quick", "multi", "again", "reading")
            name = f"{s['name']}-{j + 1}" + (".dng" if raw else ".png")
            p = old / name
            if raw:
                lote.make_dng(p)
                # Distinguish the exported originals by their actual Bayer plane.
                mosaic = tifffile.memmap(p, mode="r+")
                mosaic[12:112, 12:112] = 3000 + 1500 * i + 700 * j
                mosaic.flush()
                del mosaic
                r = lote.recipe("prophoto_rgb", 0.0)
                r.libraw_bright = 0.45 if j == 0 else 1.0
                lote.write_raw_sidecar(
                    p, recipe=r, session_name="Rutas", session_root=root
                )
            else:
                if s["action"] == "failure":
                    p.write_bytes(b"not-an-image")
                else:
                    Image.new("RGB", (500, 360), (20 * i, 60 + 40 * j, 130)).save(p)
            final = dest / name if s["move"] else p
            originals[final] = sha(p)
            if s["name"] == "preferir":
                dest.mkdir()
                Image.new("RGB", (500, 360), (1, 2, 3)).save(dest / name)
                originals[dest / name] = sha(dest / name)
    assert len(set(originals.values())) == len(originals)
    lote.ensure_local_proof_identity(base_dir=work / "identity")
    return root, originals


def replay(work, probe, side, variant="unicode"):
    work.mkdir(parents=True)
    if side == "rust":
        run.PROBE = probe.resolve() / "release" / run.PROBE.name
    root, originals = fixture(work, variant)
    out = work / "medidas"
    out.mkdir()
    states = run.launch(work, root, out, side)
    for p, d in originals.items():
        assert sha(p) == d, p
    for s in plans(variant):
        name = s["name"]
        state = states[name]
        print(
            name,
            state["active"],
            state["selected"],
            state["key"],
            state["triggered"],
            len(state["paths"]),
            str(state["prompts"])[:95],
            flush=True,
        )
    print(
        "TIFF", [p.name for p in sorted((root / "02_DRV").glob("*.tiff"))], flush=True
    )
    lote.write_json(
        out / "originales.json",
        {k.relative_to(root).as_posix(): v for k, v in originals.items()},
    )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (4, 5):
        raise SystemExit(
            "SALIDA CONTROLADOR python|rust [unicode|ascii|control|cancel]"
        )
    replay(Path(sys.argv[1]).resolve(), Path(sys.argv[2]), *sys.argv[3:])
