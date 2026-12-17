"""Run each CLI invocation on fresh copies. Never direct a writer at the source dataset."""

import json
import os
import sys
import tempfile
from pathlib import Path

from medir import (
    DNG,
    ICC,
    PROOF,
    RECIPE,
    SAMPLES,
    TIFF,
    call,
    environment,
    hashes,
    identify,
    sha,
    source,
)

CHART = "data/carta.tiff"
BASE = "data/base.yml"
DET = "data/det.json"
REF = "data/ref.json"
QA1 = "data/primera.json"
QA2 = "data/segunda.json"
LEGACY = TIFF + ".iccraw.proof.json"
ALIAS = "informe ñ.json"
CORNERS = ["--manual-corners", "0,0", "719,0", "719,479", "0,479"]
CONFLICT = "La salida coincide con un archivo de entrada o con otra salida. Elija una ruta distinta."


def plans(matrix=False, *, windows=os.name == "nt"):
    meta = ["metadata", TIFF]
    detect = ["detect-chart", CHART, *CORNERS]
    sample = [
        "sample-chart",
        CHART,
        "--detection",
        DET,
        "--reference",
        REF,
        "--recipe",
        BASE,
    ]
    compare = ["compare-qa-reports", QA1, QA2]
    validate = ["validate-profile", SAMPLES, "--profile", ICC]
    calib = ["build-develop-profile", SAMPLES, "--recipe", RECIPE]
    cgats = ["export-cgats", SAMPLES]
    plan = {}

    def case(name, args, out=None, link=None, expected=()):
        plan[name] = (args + ([] if out is None else ["--out", out]), link, expected)

    case("meta-tiff", meta, TIFF)
    case("meta-no-c2pa", [*meta, "--no-c2pa", "--out=./" + TIFF])
    case("meta-dng", ["metadata", DNG], DNG)
    case("meta-proof", meta, PROOF)
    case("meta-proof-itself", ["metadata", PROOF], PROOF)
    case("meta-legacy", meta, LEGACY)
    case("meta-hardlink", meta, ALIAS, ("hard", TIFF))
    case("meta-side-link", meta, ALIAS, ("hard", PROOF))
    case("meta-relative", meta, "data/renders/../renders/chart.tiff")
    case("meta-missing-parent", meta, "nuevo/../" + TIFF)
    if windows:
        case("meta-case", meta, TIFF.upper())
    else:
        case("meta-symlink", meta, ALIAS, ("soft", TIFF))
        case("meta-directory", meta, "alias/chart.tiff", ("dir", "data/renders"))
    case("cgats-input", cgats, SAMPLES)
    case("cgats-abbr", [*cgats, "--o=" + SAMPLES])
    case("cgats-hardlink", cgats, ALIAS, ("hard", SAMPLES))
    case("qa-first", compare, QA1)
    case("qa-last", compare, QA2)
    case("qa-link", compare, ALIAS, ("hard", QA2))
    case("validate-samples", validate, SAMPLES)
    case("validate-icc", validate, ICC)
    case("chart-input", detect, CHART)
    case("chart-preview", [*detect, "--preview", CHART], "salida.json")
    case("chart-shared", [*detect, "--preview", "nueva/./vista.png"], "nueva/vista.png")
    case("chart-link", [*detect, "--preview", ALIAS], "salida.json", ("hard", CHART))
    for name, path in [
        ("image", CHART),
        ("detection", DET),
        ("reference", REF),
        ("recipe", BASE),
    ]:
        case("sample-" + name, sample, path)
    case("calib-input", [*calib, "--calibrated-recipe", "nueva/receta.json"], SAMPLES)
    case("calib-recipe", [*calib, "--calibrated-recipe", RECIPE], "perfil.json")
    case(
        "calib-shared",
        [*calib, "--calibrated-recipe", "nueva/perfil.json"],
        "nueva/perfil.json",
    )
    case(
        "calib-link",
        [*calib, "--calibrated-recipe", ALIAS],
        "perfil.json",
        ("hard", SAMPLES),
    )
    case("meta-reserved", ["metadata", CHART], CHART + ".probraw.proof.json")
    case("meta-attached", ["metadata", "--out=" + TIFF, "--", TIFF])
    case(
        "chart-png-link",
        [*detect, "--preview", "copia.png"],
        "salida.json",
        ("preview", CHART),
    )
    case(
        "profile-report",
        ["build-profile", SAMPLES, "--recipe", RECIPE, "--report", SAMPLES],
        "destino.icc",
    )
    case(
        "profile-collision",
        [
            "build-profile",
            SAMPLES,
            "--recipe",
            RECIPE,
            "--report",
            "perfil.profile.json",
        ],
        "perfil.icc",
    )
    case(
        "keys-shared",
        [
            "proof-keygen",
            "--private-key",
            "nuevo/test.pem",
            "--public-key",
            "nuevo/test.pem",
            "--overwrite",
        ],
    )
    case(
        "keys-link",
        ["proof-keygen", "--private-key", QA1, "--public-key", ALIAS, "--overwrite"],
        link=("hard", QA1),
    )
    case("ok-proof", ["metadata", PROOF], "info.json", expected=["info.json"])
    case("ok-json", ["metadata", SAMPLES], "lectura.json", expected=["lectura.json"])
    case(
        "ok-repeated-input",
        ["compare-qa-reports", QA1, QA1],
        "otro.json",
        expected=["otro.json"],
    )
    case("ok-meta", meta, "nuevo/meta.json", expected=["nuevo/meta.json"])
    case("ok-cgats", cgats, "datos.ti3", expected=["datos.ti3"])
    case("ok-qa", compare, "resumen.json", expected=["resumen.json"])
    case("ok-validate", validate, "revisión.json", expected=["revisión.json"])
    case(
        "ok-chart",
        [*detect, "--preview", "vista.png"],
        "carta.json",
        expected=["carta.json", "vista.png"],
    )
    case("ok-sample", sample, "muestras.json", expected=["muestras.json"])
    case(
        "ok-calib",
        [*calib, "--calibrated-recipe", "color.yml"],
        "perfil.json",
        expected=["perfil.json", "color.yml"],
    )
    case(
        "ok-override-option",
        [*cgats, "--out", SAMPLES],
        "datos.ti3",
        expected=["datos.ti3"],
    )
    if matrix:
        case(
            "ok-profile",
            [
                "build-profile",
                SAMPLES,
                "--recipe",
                RECIPE,
                "--report",
                "resultado.json",
            ],
            "destino.icc",
            expected=["destino.icc", "destino.profile.json", "resultado.json"],
        )
        case(
            "ok-keys",
            ["proof-keygen", "--private-key", "test.pem", "--public-key", "test.pub"],
            expected=["test.pem", "test.pub"],
        )
    return plan


def prepare(work, base, name, link):
    source(base, work)
    for qa in (QA1, QA2):
        (work / qa).write_text('{"checks": []}', encoding="utf8")
    if name == "meta-legacy":
        (work / PROOF).rename(work / LEGACY)
    if link:
        kind, ref = link
        src = work / ref
        assert src.resolve().is_relative_to(work.resolve())
        if kind == "hard":
            os.link(src, work / ALIAS)
        elif kind == "preview":
            os.link(src, work / "copia.png")
        elif kind == "dir":
            (work / "alias").symlink_to(src, target_is_directory=True)
        else:
            (work / ALIAS).symlink_to(src)


def tree(work):
    return sorted(p.relative_to(work).as_posix() for p in work.rglob("*"))


def exercise(cli, base, target, side, matrix=False):
    target.mkdir(parents=True)
    data = base / "project/data"
    initial = hashes(data)
    rows = {}
    with tempfile.TemporaryDirectory(dir=target.parent) as root:
        prefix, env = identify(side, cli, environment(Path(root), cli))
        if matrix:
            env["ICC_ARGYLL_COLPROF_ARGS"] = "-ql -as"
        for name, (args, link, expected) in plans(matrix).items():
            with tempfile.TemporaryDirectory(dir=root) as folder:
                work = Path(folder)
                prepare(work, base, name, link)
                before = hashes(work)
                names = tree(work)
                result = call(
                    [*prefix, *args],
                    work,
                    env,
                    timeout=1200 if args[0] == "build-profile" else 140,
                )
                after = hashes(work)
                if name in ("ok-proof", "ok-json") and result.returncode == 0:
                    value = json.loads(result.stdout)
                    assert value == json.loads((work / expected[0]).read_bytes())
                    print(
                        name,
                        value["c2pa"]["status"],
                        value["c2pa"].get("reason", "")[-102:],
                        flush=True,
                    )
                changed = sorted(
                    path for path, v in before.items() if after.get(path) != v
                )
                new = {k: v for k, v in after.items() if k not in before}
                delta = sorted(set(names) ^ set(tree(work)))
                message = ("ERROR: " + CONFLICT + os.linesep).encode()
                rows[name] = {
                    "args": args,
                    "code": result.returncode,
                    "changed": changed,
                    "new": new,
                    "delta": delta,
                    "stdout": sha(result.stdout),
                    "stderr": sha(result.stderr),
                    "conflict": (result.stderr == message),
                    "originals": {
                        k: [before[k], after.get(k)] for k in before if k in changed
                    },
                }
                print(
                    name,
                    result.returncode,
                    changed,
                    list(new),
                    result.stderr[:90],
                    flush=True,
                )
        assert hashes(data) == initial
    record = {
        "side": side,
        "cli": sha(cli.read_bytes()) if side != "python" else None,
        "inputs": initial,
        "colprof": env.get("ICC_ARGYLL_COLPROF_ARGS"),
        "rows": rows,
    }
    (target / "casos.json").write_text(
        json.dumps(record, indent=2, ensure_ascii=False) + "\n",
        encoding="utf8",
        newline="\n",
    )


if __name__ == "__main__":
    if (
        not __debug__
        or len(sys.argv) not in (5, 6)
        or sys.argv[5:] not in ([], ["--matrix"])
        or sys.argv[4] not in ("python", "anterior", "actual")
    ):
        raise SystemExit("CLI BASE SALIDA python|anterior|actual [--matrix] · sin -O")
    exercise(
        Path(sys.argv[1]).resolve(strict=True),
        Path(sys.argv[2]).resolve(strict=True),
        Path(sys.argv[3]).resolve(),
        sys.argv[4],
        bool(sys.argv[5:]),
    )
