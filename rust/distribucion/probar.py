"""Verify the ZIP, tarball and extracted DEB without installing anything."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path

from aislar import EXT, ROOT, WIN, execute, settings, sha
from ensamblar import require, verify


def digest(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def gamut(gui, app, env, work):
    from probraw.profile.gamut import build_gamut_pair_diagnostics

    src = app / "tools/argyll/ref"
    paths = [src / n for n in ("sRGB.icm", "ProPhoto.icm")]
    dest = work / "gamut.json"
    p = execute([gui, "--check-gamut-offscreen", *paths, dest], env, work)
    require(p.returncode == 0, ("gamut", p.returncode, p.stderr[-240:]))
    data = json.loads(dest.read_bytes())
    a, b = [{"kind": "icc", "path": str(f), "label": f.name} for f in paths]
    # Python runs only after the standalone application has written the mesh.
    ref = build_gamut_pair_diagnostics(profile_a=a, profile_b=b, grid_size=11)
    require(not ref["skipped"], ref["skipped"])
    pair = ref["series"]
    require(len(pair) == 2 and len(ref["comparisons"]) == 2, "Faltan series")
    reference = {item["role"]: item["points_lab"].tolist() for item in pair}
    reference["inside"] = [c["inside_samples"] for c in ref["comparisons"]]
    reference["extreme"] = any(x["health"]["status"] == "extreme" for x in pair)
    reference["quads"] = pair[0]["quads"]
    require(reference["quads"] == pair[1]["quads"], "Topología distinta")
    result = {
        k: {"python": digest(v), "rust": digest(data[k]), "equal": v == data[k]}
        for k, v in reference.items()
    }
    result.update(
        points=[len(data[mode]) for mode in ("wire", "solid")],
        faces=len(data["quads"]),
        counts=data["inside"],
        expected=reference["inside"],
    )
    print(
        "ICC",
        result["counts"],
        "different",
        [k for k in reference if not result[k]["equal"]],
        flush=True,
    )
    return result


def run(app, programs, home):
    env = settings(home)
    folder = home / "path"
    folder.mkdir()
    env["PATH"] = str(folder)
    if WIN:
        env["PATH"] += os.pathsep + str(Path(env["SYSTEMROOT"]) / "System32")
    else:
        # Only the required system executable. No system Python or Argyll.
        (folder / "exiftool").symlink_to("/usr/bin/exiftool")
    for name in ("python", "python3", "colprof", "xicclu"):
        require(not shutil.which(name, path=env["PATH"]), name + " en PATH")
    cli, gui = (programs / (n + EXT) for n in ("probraw", "probraw-ui"))
    rows = verify(app)
    record = {
        "cli": sha(cli),
        "desktop": sha(gui),
        "files": len(rows),
        "manifest": sha(app / "SHA256SUMS"),
    }

    def check(name, args, allowed=(0,)):
        p = execute([cli, *args], env, home)
        print(name, p.returncode, flush=True)
        require(
            p.returncode in allowed, (p.returncode, p.stdout[-400:], p.stderr[-260:])
        )
        record[name] = {"exit": p.returncode}
        return p.stdout

    record["version"]["output"] = check("version", ["--version"]).decode().strip()
    help_text = check("help", ["--help"])
    require(b"batch-develop" in help_text, "Ayuda incompleta")
    tools = json.loads(check("tools", ["check-tools", "--strict"]))
    require(
        tools["status"] == "ok" and tools["standard_profiles"]["status"] == "ok",
        "Diagnóstico incompleto",
    )
    for tool in tools["tools"]:
        p = Path(tool["path"]).resolve(strict=True)
        require(
            tool["ok"]
            and (
                p.is_relative_to(app / "tools")
                or (not WIN and p == Path("/usr/bin/exiftool").resolve())
            ),
            tool["name"],
        )
        record["tools"][tool["name"]] = tool["version"]
    from unittest.mock import patch

    from probraw.profile.generic import find_standard_output_profile

    refs = app / "tools/argyll/ref"
    with patch.dict(
        os.environ, {**env, "PROBRAW_STANDARD_ICC_DIR": str(refs)}, clear=True
    ):
        expected = {
            k: find_standard_output_profile(k)
            for k in ("srgb", "adobe_rgb", "prophoto_rgb")
        }
    for profile in tools["standard_profiles"]["profiles"]:
        p = Path(profile["path"]).resolve(strict=True)
        require(
            profile["ok"]
            and p == expected[profile["key"]]
            and profile["sha256"] == sha(p),
            profile["key"],
        )
        record["tools"][profile["key"]] = {
            "location": "bundle" if p.is_relative_to(refs) else "system",
            "file": p.name,
            "sha256": sha(p),
            "reference": sha(expected[profile["key"]]),
        }
    if WIN:
        # Without a Windows Adobe profile the compatible Argyll file must still work.
        fallback = execute(
            [cli, "check-tools", "--strict"],
            {**env, "WINDIR": str(home / "no-icc")},
            home,
        )
        require(fallback.returncode == 0, "Perfiles del paquete insuficientes")
        record["fallback"] = {
            r["key"]: Path(r["path"]).name
            for r in json.loads(fallback.stdout)["standard_profiles"]["profiles"]
            if Path(r["path"]).is_relative_to(refs)
        }
        require(set(record["fallback"]) == set(expected), "Falta un perfil de reserva")
    out = home / "status.json"
    status = json.loads(check("c2pa", ["check-c2pa", "--out", out]))
    require(
        status == json.loads(out.read_bytes()) and status["available"],
        "Informe C2PA incoherente",
    )
    require(
        Path(status["module_path"]).parent == app / "c2pa"
        and status["native_libraries"] == [status["module_path"]],
        "Ubicación inesperada",
    )
    amaze = json.loads(check("amaze", ["check-amaze"], (0, 2)))
    require(
        (record["amaze"]["exit"], amaze["status"]) in ((0, "ok"), (2, "missing_gpl3")),
        "Estado de AMaZE inesperado",
    )
    record["amaze"]["status"] = amaze["status"]
    record["gamut"] = gamut(gui, app, env, home)
    sample = ROOT / "testdata/charts/synthetic_colorchecker.tiff"
    before = sha(sample)
    dest = home / "editor"
    dest.mkdir()
    p = execute(
        [
            gui,
            "--check-offscreen",
            sample,
            ROOT / "testdata/recipes/scientific_recipe.yml",
            dest,
        ],
        env,
        home,
    )
    require(
        p.returncode == 0 and sha(sample) == before, (p.returncode, p.stderr[-200:])
    )
    record["editor"] = {f.name: sha(f) for f in dest.iterdir() if f.is_file()}
    require(
        set(record["editor"])
        == {"ajustada.rgb", "ajustes.json", "original.rgb", "resultado.tiff"},
        "Salida incompleta",
    )
    require(rows == verify(app), "Se ha modificado la aplicación")
    return record


def extract(archive, home):
    if archive.suffix == ".deb":
        folder = home / "root"
        subprocess.run(["dpkg-deb", "-x", archive, folder], check=True)
        for prog in ("probraw", "probraw-ui"):
            require(
                (folder / "usr/bin" / prog).resolve(strict=True)
                == folder / "opt/probraw" / prog,
                "Lanzador incorrecto",
            )
        desktop = folder / "usr/share/applications/probraw.desktop"
        require(
            "\nExec=probraw-ui\n" in desktop.read_text()
            and (folder / "usr/share/pixmaps/probraw.png").is_file(),
            "Acceso de escritorio",
        )
        return folder / "opt/probraw", folder / "usr/bin"
    app = home / "Aplicación"
    if WIN:
        with zipfile.ZipFile(archive) as z:
            require(len(z.namelist()) == len(set(z.namelist())), "Miembros duplicados")
            z.extractall(app)
    else:
        with tarfile.open(archive) as z:
            require(all(m.isfile() for m in z.getmembers()), "Miembro no regular")
            z.extractall(app, filter="data")
    return app, app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True)
    records = {}
    for suffix in ["zip"] if WIN else ["tar.gz", "deb"]:
        (archive,) = args.dist.resolve().glob("*." + suffix)
        folder = out / ("Prueba ñ " + suffix)
        folder.mkdir()
        app, programs = extract(archive, folder)
        records[suffix] = {"sha256": sha(archive), "run": run(app, programs, folder)}
        (out / "proof.json").write_text(
            json.dumps(records, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
    for row in records.values():
        report = row["run"]
        require(
            report == next(iter(records.values()))["run"],
            "Distintos resultados según el tipo de archivo",
        )
        for key in ("quads", "wire", "solid", "inside", "extreme"):
            require(report["gamut"][key]["equal"], "Diferencia en " + key)


if __name__ == "__main__":
    main()
