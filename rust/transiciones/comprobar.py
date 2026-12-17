"""Verify the 1:1 control, image transitions and standalone release."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from distribucion import comprobar as history
from recuperacion import comprobar as baseline
from transiciones.pixeles import validate
from transiciones.visor import HTML, RELEASE, read, records, viewer


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    previous = RUST / "recuperacion/sources.json"
    assert (
        digest(previous)
        == "516029eba61ff9bbe34183bdbf7bc5914850a7a53401cf7347495363a92e6907"
    )
    before, after = read(previous), read(HERE / "sources.json")
    assert set(after) == set(before) | {
        "rust/recuperacion/SHA256SUMS",
    }
    assert {k for k in before if before[k] != after[k]} == {
        "rust/" + k
        for k in [
            "desktop/src/editor.rs",
            "desktop/src/widgets.cpp",
            "RULES.md",
            "desktop/src/tests.rs",
            "README.md",
            "HANDOFF.md",
            "desktop/README.md",
        ]
    }
    history.prior.receipts(RUST.parent, after)


def distribution(folder, hashes, packages, win):
    original = baseline.RELEASE
    try:
        baseline.RELEASE = RELEASE
        return baseline.distribution(folder, hashes, packages, win)
    finally:
        baseline.RELEASE = original


def inspect_direct(folder, win, run):
    old = RUST / "recuperacion/results" / folder.name
    previous = read(old / "actual.json")
    now = read(folder / "actual.json")
    report = read(folder / "diferencias.json")
    baseline = read(old / "diferencias.json")
    assert len(previous) == len(now) == 91 and previous.keys() == now.keys()
    assert report["previous_cli"] == baseline["cli"] and report["cli"] == run["cli"]
    assert (
        report["inputs"] == baseline["inputs"]
        and report["charts"] == baseline["charts"]
    )
    assert report["differences"].keys() == baseline["differences"].keys()
    assert {k for k, v in now.items() if v["python"] != v["rust"]} == report[
        "differences"
    ].keys()
    for name, pair in now.items():
        ref, rust = pair["python"], pair["rust"]
        assert rust["status"] == ref["status"] == previous[name]["rust"]["status"]
        assert (
            ref["stderr"] == rust["stderr"]
            and not ref["changed"]
            and not rust["changed"]
        )
        for file, value in rust["outputs"].items():
            if file.endswith((".tiff", ".png", ".icm")):
                assert (
                    value
                    == ref["outputs"][file]
                    == previous[name]["rust"]["outputs"][file]
                )
    print(
        f"{folder.name} · 87/91 comparaciones de consola exactas. Se conservan las cuatro discrepancias."
    )
    return len(report["differences"])


def inspect_steps(entry, binaries):
    run = entry["run"]
    assert all(run[k] == binaries[k] for k in ("desktop", "cli"))
    ref, native = run["python"], run["rust"]
    assert ref["sources"] == native["sources"]
    assert len([p for p in ref["sources"] if p.endswith(".dng")]) == 3
    labels = [key for phase in run["plan"] for key, _, _ in phase]
    assert list(entry["steps"]) == labels
    assert set(labels) == ref["states"].keys() == native["states"].keys()
    assert (
        ref["outputs"].keys()
        == native["outputs"].keys()
        == {k for phase in run["plan"] for k, cmd, _ in phase if cmd == "export"}
    )
    for label, check in entry["steps"].items():
        a, b = [side["states"][label] for side in (ref, native)]
        assert a["source"] == b["source"] and a["count"] == b["count"]
        assert (
            a["controls"] == b["controls"]
            and len(a["controls"]) == 26
            and not check["controls"]
        )
        assert check["window"]["sizes"] == [[1440, 960]] * 2
        assert (
            check["session"]["python"] == a["session"]
            and check["session"]["rust"] == b["session"]
        )
        assert set(check["session"]["fields"]) <= {
            ".metadata.created_at",
            ".metadata.updated_at",
        }
        if label in ref["outputs"]:
            assert a["report"] == b["report"] and len(a["report"]) == 64
            left, right = ref["outputs"][label], native["outputs"][label]
            assert (
                left["verify"] == right["verify"] == 0
                and left["bits"] == right["bits"] == 16
            )
            assert all(left[k] == right[k] for k in ("sha", "shape", "pixels"))
        if "rgb" in check:
            l, r = check["python"], check["rust"]
            assert l["input"] == r["input"]
            for key, raw in (("rgb", "rgb"), ("viewport", "view")):
                assert check[key]["sizes"] == [l[raw][:2], r[raw][:2]]
                assert (check[key].get("different") == 0) == (l[raw] == r[raw])
    for change in entry["edits"].values():
        assert set(change["fields"]) <= {
            ".metadata.created_at",
            ".metadata.updated_at",
            ".created_at",
            ".updated_at",
            *(f".outputs[{i}].rendered_at" for i in range(len(native["outputs"]))),
        }


def check_real(state, size, scale=1):
    frame = state["rust"]
    assert frame["input"] == frame["rgb"][:2] == size
    assert frame["histogram"] == size[0] * size[1] and frame["backup"] == [0, 0]
    assert frame["zoom"] == f"{int(scale * 100)}%"
    assert frame["scale"] == scale and frame["draw"] == [v * scale for v in size]


def inspect_sessions(folder, run):
    old = read(RUST / "recuperacion/results" / folder.name / "packages.json")
    prior = next(iter(old.values()))["run"]
    series = {
        k: read(folder / (k + ".json"))
        for k in ("limpias", "sesion", "ajustes", "zoom", "grande", "detalle", "raster")
    }
    for entry in series.values():
        inspect_steps(entry, run)
    assert len({e["run"]["probe"] for e in series.values()}) == 1
    all_steps = [s for e in series.values() for s in e["steps"].values()]
    frames = [s for s in all_steps if "rgb" in s]
    assert len(all_steps) == 85 and len(frames) == 83
    assert sum(len(e["run"]["rust"]["outputs"]) for e in series.values()) == 9
    matched = 67 if folder.name == "windows" else 66
    for field in ("viewport", "rgb"):
        assert sum(s[field].get("different") == 0 for s in frames) == matched
    # Require the declared state transitions, not only an aggregate score.
    overview = {
        "limpias": {"volver"},
        "sesion": {"nueva"} if folder.name == "windows" else {"dos", "nueva"},
        "ajustes": {"otra", "reposo", "estable"},
        "zoom": {"otra"},
        "grande": {"otra"},
    }
    for name, labels in overview.items():
        steps = series[name]["steps"]
        assert {
            k for k, item in steps.items() if item.get("viewport", {}).get("different")
        } == labels
        for key in labels:
            assert steps[key]["python"]["rgb"][0] == 560
            assert steps[key]["rust"]["rgb"][:2] == steps[key]["rust"]["input"]
    fit = series["detalle"]["steps"]["nuevo"]
    assert fit["rust"]["rgb"][:2] == [720, 480] and not fit["viewport"]["different"]
    assert fit["rust"]["histogram"] == 720 * 480
    states = series["sesion"]["run"]["rust"]["states"]
    assert (
        states["reinicio"]["controls"]
        == states["volverB"]["controls"]
        == states["guardarB"]["controls"]
    )
    assert states["volverA"]["controls"] == states["guardarA"]["controls"]
    assert [
        states[k]["controls"]["sharpen"] for k in ("volverA", "volverB", "nueva")
    ] == [143, 67, 0]
    fresh = series["limpias"]["steps"]
    reference = fresh["primera"]["python"]["rgb"]
    assert reference[:2] == [720, 480]
    assert all(
        fresh[k]["rust"]["rgb"] == reference
        for k in ("primera", "otra", "volver", "reposo")
    )
    for name, keys in (
        ("sesion", ["dos", "nueva", "salidaC"]),
        ("ajustes", ["base", "otra", "reposo", "estable"]),
    ):
        assert all(series[name]["steps"][k]["rust"]["rgb"] == reference for k in keys)
    outputs = series["ajustes"]["run"]["rust"]["outputs"]
    assert outputs["salida"]["sha"] == outputs["guardar"]["sha"]
    checked = 0
    for name, size in [
        ("zoom", [720, 480]),
        ("grande", [1440, 960]),
        ("detalle", [720, 480]),
        ("raster", [1147, 773]),
    ]:
        previous = read(folder / f"antes-{name}.json")
        inspect_steps(previous, prior)
        case = series[name]
        assert case["run"]["plan"] == previous["run"]["plan"]
        assert (
            case["run"]["rust"]["outputs"]["guardar"]["sha"]
            == previous["run"]["rust"]["outputs"]["guardar"]["sha"]
        )
        old_first = previous["steps"]["real"]
        assert (
            old_first["rust"]["zoom"] == "100%" and old_first["rust"]["draw"][0] == 560
        )
        current = case["steps"]
        assert current["color"]["rust"]["rgb"][0] == 560
        assert current["real"]["rust"]["view"] == current["segunda"]["rust"]["view"]
        assert current["real"]["rust"]["rgb"] == current["segunda"]["rust"]["rgb"]
        for key, action, control in case["run"]["plan"][0]:
            if action == "open" and control == "Zoom 1:1":
                state = current[key]
                check_real(state, size)
                checked += 1
                if name == "raster":
                    assert (
                        state["python"]["rgb"][:2] == [560, 377]
                        and state["viewport"]["different"] > 0
                    )
                else:
                    assert state["viewport"]["different"] == 0
        if name in ("detalle", "raster"):
            for key in ("editar", "revisar", "guardar"):
                check_real(current[key], size)
            check_real(current["acercar"], size, 1.25)
            assert current["real"]["rust"]["rgb"] != current["editar"]["rust"]["rgb"]
    assert checked == 16
    inspected = validate(folder / "raster", series["raster"]["steps"])
    assert inspected == 4 * 762 * (522 if folder.name == "windows" else 530)
    print(folder.name, inspected, "píxeles verificados en cuatro vistas 1:1 del TIFF")
    assert read(folder / "checks.json")["before_histogram"] == {
        "left": 208880,
        "right": 345600,
    }
    print(
        folder.name,
        f"· 16/16 acciones 1:1, 85 pasos, 9 TIFF e informes, {matched}/83 vistas iguales.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    for folder in (HERE, RUST / "recuperacion", RUST / "estado"):
        history.prior.receipts(folder, history.manifest(folder / "SHA256SUMS"))
    origin()
    hashes = history.manifest(HERE / "paquetes.sha256")
    assert set(hashes) == {history.WIN, history.SETUP, history.LINUX, history.DEB, HTML}
    if args.packages:
        history.prior.receipts(RELEASE, hashes)
    for system in ("windows", "linux"):
        folder = HERE / "results" / system
        win = system == "windows"
        run = distribution(folder, hashes, args.packages, win)
        views = read(folder / "visual.json")
        assert set(views) == set(viewer.SIZES)
        for data in views.values():
            assert len(data["windows"]) == 12 and not data["differences"]
            assert not any(s["different_pixels"] for s in data["windows"].values())
            assert len(data["python"]) == 25 and data["python"] == data["native"]
            assert all(
                not c["different"] and c["python_sha256"] == c["native_sha256"]
                for c in data["rgb"].values()
            )
        inspect_sessions(folder, run)
        assert inspect_direct(folder, win, run) == 4
    rows = list(records())
    assert len(rows) == 268 and sum(not row[-1] for row in rows) == 117
    if args.packages:
        viewer.check(RELEASE / HTML, rows)
    print(
        "Coinciden 72 vistas estables, 26 cartas y 19 de las 170 ventanas de los recorridos."
    )
    if args.strict:
        print(
            "Pendientes las diferencias funcionales y visuales, los casos sin verificar y macOS."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O.")
    raise SystemExit(main())
