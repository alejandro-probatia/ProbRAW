"""Replay old sidecars and explicit recipes in a private Qt session."""

import shutil
import sys
from dataclasses import asdict
from pathlib import Path

import tifffile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "grupos"))
import lote

run = lote.ejecutar
run.HERE = HERE
sha = run.sha
FILES = {
    "01": ("camera_metadata", [1.0, 1.0, 1.0], 1.0, "probraw"),
    "02": ("camera_metadata", [1.0, 1.0, 1.0], 0.35, "probraw"),
    "03": ("fixed", [1.0, 1.0, 1.0], 1.0, "probraw"),
    "04": (" FiXeD ", [" 1.0 ", "1e0", "1", "1.000"], 1.0, "iccraw"),
    "05": ("auto_wb", [1.0, 1.0, 1.0], 1.0, "nexoraw"),
    "06": (" LIBRAW_AUTO ", [1.0, 1.0, 1.0], 1.0, "probraw"),
    "07": ("fixed", [1.125, 1.0, 0.875], 1.0, "probraw"),
    "08": ("fixed", ["1.125", "1", "0.875"], 1.0, "probraw"),
    "09": ("fixed", [1.0, 1.0, 1.0, 1.0, 0.75], 1.0, "probraw"),
}


def select(key, label=None):
    return [label or key, "select", key + ".dng"]


PLANS = {
    "adyacente": [
        select("01"),
        select("02"),
        select("01", "volver"),
        select("02", "repetir"),
    ],
    "directa": [select("02"), select("01")],
    "original": [select(n) for n in ("03", "04", "05", "06", "07", "08", "09")],
    "exportar": [
        row
        for key in ("01", "02", "03", "04", "05", "06", "07", "08")
        for row in (select(key), ["tiff" + key, "export"])
    ],
    "editar": [
        select("07"),
        ["fijo", "fixed", "1.3, 1, 1.1"],
        ["atras", "undo"],
        ["adelante", "redo"],
        select("03"),
        select("07", "volver"),
    ],
    "recuperar": [
        select("07"),
        ["auto", "recipe", "auto.json"],
        ["otro", "recipe", "otro.json"],
        select("01"),
        select("07", "volver"),
    ],
}


def fixture(root):
    src, dest = root / "01_ORG", root / "02_DRV"
    src.mkdir(parents=True)
    dest.mkdir()
    (root / ".qa-monitor").touch()
    lote.create_session(
        root,
        name="Recuperar",
        queue=[],
        state={
            "batch_input_dir": str(src),
            "batch_output_dir": str(dest),
            "tiff_compression": "none",
            "tiff_maxworkers": 1,
        },
    )
    first = src / "01.dng"
    lote.make_dng(first)
    # Make a camera balance visibly different from a fixed identity.
    with tifffile.TiffFile(first, mode="r+") as t:
        t.pages[0].tags[50728].overwrite((2, 3, 1, 1, 4, 5))
    for key, (mode, wb, bright, suffix) in FILES.items():
        p = src / (key + ".dng")
        if p != first:
            shutil.copyfile(first, p)
        r = lote.recipe("prophoto_rgb", 0.0)
        r.white_balance_mode, r.wb_multipliers, r.libraw_bright = mode, wb, bright
        prior = lote.write_raw_sidecar(
            p, recipe=r, session_name="Recuperar", session_root=root
        )
        if suffix != "probraw":
            prior.rename(Path(str(p) + "." + suffix + ".json"))
    for name, mode in [("auto", "auto_wb"), ("otro", " LiBrAw_Auto ")]:
        r = lote.Recipe()
        r.white_balance_mode = mode
        lote.write_json(root / (name + ".json"), asdict(r))


def replay(work, controller, side="rust", variant="normal"):
    plans = list(PLANS)
    if side == "python":
        plans = ["adyacente", "directa", "original", "exportar"]
    if side == "rust":
        run.PROBE = Path(controller).resolve() / "release" / run.PROBE.name
    if variant == "unicode":
        plans = ["ruta"]
        PLANS["ruta"] = [select("01"), ["tiff01", "export"]]
    work.mkdir(parents=True)
    if variant == "canonical":
        FILES["05"] = ("auto", [1.0, 1.0, 1.0], 1.0, "probraw")
        plans = ["control"]
        PLANS["control"] = [select("05"), ["tiff05", "export"]]
    root = work / ("Sesión" if variant == "unicode" else "Sesion")
    fixture(root)
    if variant == "invalid":
        plans = ["invalid"]
        PLANS["invalid"] = [select("08"), select("09"), select("01")]
        (root / ".qa-error").touch()
    lote.ensure_local_proof_identity(base_dir=work / "identity")
    store = root / "01_ORG"
    original = {p: sha(p) for p in store.glob("*.dng")}
    assert len(set(original.values())) == 1 and len(original) == len(FILES)
    for name in plans:
        plan = PLANS[name]
        lote.write_json(root / ".qa-restauracion", plan)
        out = work / name
        out.mkdir()
        before = {p.name: sha(p) for p in store.glob("*.json")}
        states = run.launch(work, root, out, side, resume=name != plans[0])
        for label, *_ in plan:
            st = states[label]
            recipe = st["recipe"]
            print(
                name,
                label,
                st["current"],
                recipe["white_balance_mode"],
                st.get("hint", ""),
                st.get("cached"),
                sha(out / (label + ".png"))[:9]
                if (out / (label + ".png")).is_file()
                else "-",
                str(st.get("prompts", ""))[:100],
                flush=True,
            )
        assert all(sha(p) == v for p, v in original.items())
        after = {p.name: sha(p) for p in store.glob("*.json")}
        lote.write_json(
            out / "cambios.json",
            sorted(
                k for k in set(before) | set(after) if before.get(k) != after.get(k)
            ),
        )
        if after != before:
            print("Ajustes", (out / "cambios.json").read_text(encoding="utf-8"))
    for p in (root / "02_DRV").glob("*.tiff"):
        print(p.name, sha(p)[:10])


if __name__ == "__main__":
    replay(Path(sys.argv[1]).resolve(), sys.argv[2], *sys.argv[3:])
