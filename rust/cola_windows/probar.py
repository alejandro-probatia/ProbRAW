"""Ejecutar dos procesos de escritorio sobre cada sesión privada de control."""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent / "src")]
from cola_interrumpida.ensayos import grupos
from cola_interrumpida import probar

qa = probar.test
qa.HERE = HERE
SCENES = ("normal", "despues", "antes", "segunda", "todas", "bloqueo",
          "espacio", "sesion", "directorio", "falta", "cambiada", "paralelo", "completa",
          "perfil", "firma", "raw")
EXIT = set(SCENES) - {"normal", "bloqueo", "espacio", "sesion", "directorio"}


def read(p):
    return json.loads(p.read_bytes())


def save(p, doc):
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n")


def catalog(work, root, protected):
    out = root / "02_DRV"
    rows = {}
    for p in sorted(out.iterdir()):
        if p in protected or p.name in (".qa-sin-espacio", "ocupado"):
            continue
        if p.name.endswith(".probraw.proof.json"):
            assert p.with_name(p.name.removesuffix(".probraw.proof.json")).is_file()
            continue
        assert p.is_file() and p.suffix == ".tiff", p.name
        source = root / "01_ORG" / re.sub(r"_v\d+(?=\.tiff$)", "", p.name)
        proof = p.with_name(p.name + ".probraw.proof.json")
        if source.name == "01-azul.tiff" and (root / "01_ORG/01-azul.dng").exists():
            source = root / "01_ORG/01-azul.dng"
        check = subprocess.run(
            [qa.CLI, "verify-proof", proof, "--tiff", p, "--raw", source],
            env=dict(os.environ, PROBRAW_HOME=str(work / "rust/.probraw"), PROBRAW_NATIVE_ONLY="1"),
            cwd=work, capture_output=True, timeout=40, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        doc = json.loads(check.stdout)
        assert doc["source_raw"]["ok"]
        if check.returncode:
            assert check.returncode == 2 and not (doc["output_tiff"]["ok"] and doc["signature_valid"])
        record = doc["proof"]
        exposure = record["process"]["render_settings"]["recipe_parameters"]["exposure_compensation"]
        rows[p.name] = {
            "source": source.name, "tiff": qa.sha(p), "proof": qa.sha(proof),
            "exit": check.returncode, "exposure": exposure,
            "signature": doc["signature_valid"], "image": doc["output_tiff"]["ok"],
        }
    return rows


def run(plan, out, *, beta=False, old=None):
    workers = 2 if plan == "paralelo" else 1
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir="tmp", prefix="qa-cola-win-") as tmp:
        work = Path(tmp).resolve()
        root = work / "Cola"
        session = root / "00_configuraciones/session.json"
        dest = root / "02_DRV"
        protected = probar.fixture(root)
        data = read(session)
        if plan == "paralelo":
            data["queue"][1], data["queue"][4] = data["queue"][4], data["queue"][1]
        if plan == "completa":
            data["queue"] = [data["queue"][i] for i in (0, 3, 4)]
        if plan == "raw":
            from aplicar.acciones import make_dng

            raw = root / "01_ORG/01-azul.dng"
            make_dng(raw)
            protected[raw] = qa.sha(raw)
            data["queue"][0]["source"] = str(raw)
        if plan in ("paralelo", "completa", "raw"):
            save(session, data)
        for file in session.parent.glob("perfiles de ajuste/*.json"):
            protected[file] = qa.sha(file)
        control = {
            "workers": workers,
            "originals": {p.relative_to(root).as_posix(): h for p, h in protected.items()},
            "initial": qa.clean(read(session)["queue"], work),
        }
        (root / ".qa-ventana").write_text(plan, encoding="utf8")
        marker = {"espacio": dest / ".qa-sin-espacio", "sesion": root / ".qa-sesion-llena"}.get(plan)
        if marker:
            marker.touch()
        new_probe = qa.PROBE
        for stage, resume in (("primera", False), ("segunda", True)):
            qa.PROBE = new_probe if resume or old is None else old
            folder = out / stage
            folder.mkdir()
            if resume:
                (root / ".qa-resume").touch()
                if marker:
                    marker.unlink()
                if plan == "perfil":
                    current = read(session)
                    assert current["queue"][0]["development_profile_id"] == "A"
                    current["queue"][0]["development_profile_id"] = "B"
                    save(session, current)
                if plan == "firma":
                    proof = dest / "01-azul_v002.tiff.probraw.proof.json"
                    changed = read(proof)
                    sig = changed["signature"]["value"]
                    changed["signature"]["value"] = ("A" if sig[0] != "A" else "B") + sig[1:]
                    save(proof, changed)
                    control["altered"] = qa.sha(proof)
                if plan in ("falta", "cambiada"):
                    tiff = dest / "01-azul_v002.tiff"
                    assert tiff.parent.resolve() == dest and not tiff.is_symlink()
                    if plan == "falta":
                        tiff.unlink()
                        tiff.with_name(tiff.name + ".probraw.proof.json").unlink()
                    else:
                        body = bytearray(tiff.read_bytes())
                        body[-1] ^= 1
                        tiff.write_bytes(body)
                        control["altered"] = qa.sha(tiff)
            rc = 0
            try:
                if beta and resume:
                    state = qa.launch(work, root, folder, "python", workers=1)
                else:
                    state = qa.launch(work, root, folder, "rust", resume=resume, workers=workers)
            except AssertionError as exc:
                if resume or plan not in EXIT or exc.args[0][:2] != ("rust", 77):
                    raise
                rc = 77
                state = read(folder / "rust.json")
            assert not (work / "rust/trace").exists()
            assert all(p.is_file() and qa.sha(p) == h for p, h in protected.items())
            files = catalog(work, root, protected)
            data = read(session)
            control[stage] = {
                "exit": rc, "session": qa.clean(data["queue"], work),
                "outputs": files, "ui": qa.clean(state, work),
                "has_run": "probraw_queue_checkpoint" in data,
                "journals": len(list(session.parent.glob(".probraw-lote-*"))),
                "raw_history": [Path(rec["tiff_path"]).name for rec in
                    read(root / "01_ORG/01-azul.dng.probraw.json")["outputs"]] if plan=="raw" else [],

                "extras": [p.relative_to(root).as_posix() for p in sorted(root.rglob("*"))
                           if p.is_file() and p not in protected and p != session
                           and dest not in p.parents and not p.name.startswith(".qa")],
            }
            save(out / "control.json", control)
            print(plan, stage, rc, [r["status"] for r in data["queue"]], list(files),
                  state.get("final", {}).get("global", [])[:1], flush=True)
            if plan == "normal":
                break
        return control


if __name__ == "__main__":
    if not __debug__ or os.name != "nt" or len(sys.argv) < 3:
        raise SystemExit("SALIDA SONDA [PRUEBAS]")
    out, probe = [Path(p).resolve() for p in sys.argv[1:3]]
    qa.PROBE = probe / qa.PROBE.name
    os.environ["PATH"] = str(qa.CLI.parent) + os.pathsep + os.environ["PATH"]
    probar.create_session = grupos.prepare
    out.mkdir(parents=True)
    report = {
        "probe": qa.sha(qa.PROBE), "desktop": qa.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
        "cli": qa.sha(qa.CLI), "cases": {},
    }
    old = None
    if "--legacy" in sys.argv[3:]:
        pos = sys.argv.index("--legacy")
        old = Path(sys.argv[pos + 1]).resolve(strict=True) / qa.PROBE.name
        del sys.argv[pos:pos + 2]
        report["old_probe"] = qa.sha(old)
    beta = "--beta" in sys.argv[3:]
    report["resume"] = "python" if beta else "rust"
    for plan in [s for s in sys.argv[3:] if s != "--beta"] or SCENES:
        assert plan in SCENES
        report["cases"][plan] = run(plan, out / plan, beta=beta, old=old)
        save(out / "resultado.json", report)
