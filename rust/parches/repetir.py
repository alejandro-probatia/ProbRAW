"""Exercise SampleSet decoding with fresh copies. Store only relative arguments and digests."""

import copy
import datetime
import hashlib
import json
import math
import os
import shlex
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

COMMANDS = {
    "cgats": ["export-cgats", "m.json", "--out", "tabla.ti3"],
    "calibration": [
        "build-develop-profile",
        "m.json",
        "--recipe",
        "base.yml",
        "--out",
        "perfil.json",
        "--calibrated-recipe",
        "ajustes.json",
    ],
    "validate": [
        "validate-profile",
        "m.json",
        "--profile",
        "carta.icc",
        "--out",
        "control.json",
    ],
    "icc": [
        "build-profile",
        "m.json",
        "--recipe",
        "real.json",
        "--out",
        "camara.icc",
        "--report",
        "control.json",
    ],
    "build": [
        "build-profile",
        "m.json",
        "--recipe",
        "motor.json",
        "--out",
        "camara.icc",
        "--report",
        "control.json",
    ],
}


def cases(data):
    out = {
        "ausente": None,
        "vacio": b"",
        "cortado": b"{",
        "sin-lista": b"{}",
        "lista": b"[]",
        "nulo": b"null",
        "sin-muestras": b'{"samples":null}',
        "parche-nulo": b'{"samples":[null]}',
        "parche-lista": b'{"samples":[[]]}',
        "parche-vacio": b'{"samples":[{}]}',
    }

    def case(name):
        out[name] = copy.deepcopy(data)
        return out[name]

    case("valido")
    case("cero")["samples"] = []
    for k in ("chart_name", "chart_version", "illuminant", "strategy"):
        case("menos-" + k).pop(k)
    for k in data["samples"][0]:
        case("sin-" + k)["samples"][0].pop(k)
    for k, v in {
        "extra": {"comentario": "uno"},
        "varios": {"patch_id": "C01"},
        "id-vacio": {"patch_id": ""},
        "id-duplicado": {"patch_id": "P02"},
        "id-espacio": {"patch_id": "fila 1"},
        "id-linea": {"patch_id": "P01\nP99"},
        "id-utf": {"patch_id": "Blánco"},
        "id-num": {"patch_id": 1},
        "rgb-nulo": {"measured_rgb": None},
        "rgb-corto": {"measured_rgb": [0.2, 0.3]},
        "rgb-largo": {"measured_rgb": [0.1, 0.1, 0.1, 0.1]},
        "rgb-error": {"measured_rgb": ["texto", 0.3, 0.4]},
        "rgb-cadenas": {"measured_rgb": ["0.1", "0.5", "0.75"]},
        "rgb-infinito": {"measured_rgb": ["inf", 0.5, 0.75]},
        "lab-corto": {"reference_lab": [45, 3]},
        "lab-cadenas": {"reference_lab": ["40", "-0.2", "0.4"]},
        "lab-error": {"reference_lab": [33, "X", 2]},
        "lab-ninguno": {"reference_lab": None},
        "ratio-texto": {"saturated_pixel_ratio": "0.0"},
        "ratio-exceso": {"saturated_pixel_ratio": 1.5},
    }.items():
        row = case(k)["samples"][0]
        if k == "varios":
            row.clear()
        row.update(v)
    case("titulo-linea")["chart_name"] = "Carta\npartida"
    case("version-num")["chart_version"] = 1
    case("titulo-utf")["chart_name"] = "Carta de color nº 1"
    for r in case("sin-lab")["samples"]:
        r["reference_lab"] = None
    case("id-hash")["samples"][0]["patch_id"] = "P#1"
    case("id-comillas")["samples"][0]["patch_id"] = 'P"1'
    return {
        k: (
            v
            if v is None or isinstance(v, bytes)
            else json.dumps(v, ensure_ascii=False).encode("utf-8")
        )
        for k, v in out.items()
    }


ICC = {
    "valido",
    "id-espacio",
    "id-hash",
    "id-comillas",
    "id-num",
    "rgb-cadenas",
    "lab-cadenas",
    "version-num",
    "id-utf",
    "id-linea",
    "id-duplicado",
    "ratio-exceso",
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def payload(folder):
    return {
        x.name: sha(x.read_bytes())
        for x in sorted(folder.iterdir())
        if x.is_file() and x.name != "trace"
    }


def cti3(path):
    raw = path.read_bytes()
    if not raw:
        return {}
    lines = raw.decode("ascii").splitlines(keepends=True)
    stamp = next(x for x in lines if x.startswith("CREATED "))
    date = datetime.datetime.fromisoformat(stamp.split('"')[1])
    assert date.utcoffset() == datetime.timedelta(0)
    size = int(next(x for x in lines if x.startswith("NUMBER_OF_SETS ")).split()[1])
    rows = lines[
        lines.index(next(x for x in lines if x.strip() == "BEGIN_DATA")) + 1 : -1
    ]
    assert lines[-1].strip() == "END_DATA"
    ok = True
    for row in rows:
        try:
            items = shlex.split(row, comments=True)
            if len(items) != 7 or not all(math.isfinite(float(n)) for n in items[1:]):
                ok = False
        except ValueError:
            ok = False
    return {
        "declared": size,
        "rows": len(rows),
        "columns": ok,
        "stamp": stamp,
        "remaining": sha(raw.replace(stamp.encode("ascii"), b"", 1)),
    }


def trial(folder, command, name, data, program, base, side):
    folder.mkdir(parents=True)
    for key in ("base.yml", "carta.icc"):
        shutil.copyfile(base / key, folder / key)
    (folder / "motor.json").write_bytes(b'{"profile_engine":"inexistente"}')
    (folder / "real.json").write_bytes(
        b'{"profile_engine":"argyll","argyll_colprof_args":["-ql","-as"]}'
    )
    if data is not None:
        (folder / "m.json").write_bytes(data)
    initial = payload(folder)
    env = dict(
        os.environ,
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        PROBRAW_NATIVE_ONLY="1",
        PROBRAW_HOME=str(folder / "home"),
        PROBRAW_SETTINGS_DIR=str(folder / "user"),
        PROBRAW_ARGYLL_CACHE_DIR=str(folder / "argyll"),
        PROBRAW_ARGYLL_COLPROF_CACHE="0",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        RUST_ANYTHING_FALLBACK_LOG=str(folder / "trace"),
    )

    def call(args, timeout=90):
        return subprocess.run(
            args,
            check=False,
            cwd=folder,
            env=env,
            capture_output=True,
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    try:
        p = call(
            [*program, *COMMANDS[command]],
            12 if name == "rgb-infinito" and command == "build" else 90,
        )
        code, std, err = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        if not (name == "rgb-infinito" and command == "build" and side == "python"):
            raise
        code, std, err = "timeout-12", e.stdout or b"", e.stderr or b""
    after = payload(folder)
    assert initial.items() <= after.items()
    files = {k: v for k, v in after.items() if k not in initial}
    assert all(str(folder).encode() not in x for x in [std, err]) or side != "current"
    result = {"code": code, "stdout": sha(std), "stderr": sha(err), "files": files}
    if side != "python":
        assert (folder / "trace").read_bytes() == b""
        assert code != 125 or side == "before"
    obs = {}
    if err and side == "current":
        obs["message"] = err.decode("utf8")
    if "tabla.ti3" in files:
        obs["table"] = cti3(folder / "tabla.ti3")
        if side == "current":
            assert (
                obs["table"]["columns"]
                and obs["table"]["rows"] == obs["table"]["declared"]
            )
            if name in ICC:
                cp = call(["colprof", "-ql", "-as", "tabla"])
                extension = "icm" if os.name == "nt" else "icc"
                assert cp.returncode == 0, cp.stderr[:240]
                created = (folder / f"tabla.{extension}").read_bytes()
                assert created[36:40] == b"acsp"
                obs["colprof"] = sha(created)
    if code == 0 and command == "icc":
        raw = (folder / "camara.icc").read_bytes()
        assert raw[36:40] == b"acsp" and len(raw) == int.from_bytes(raw[:4], "big")
        control = json.loads((folder / "control.json").read_bytes())
        assert json.loads(std) == control
        assert (
            json.loads((folder / "camara.profile.json").read_bytes())
            == control["metadata"]
        )
        reread = call(
            [
                *program,
                "validate-profile",
                "m.json",
                "--profile",
                "camara.icc",
                "--out",
                "segunda.json",
            ]
        )
        assert reread.returncode == 0, reread.stderr[:200]
        repeat = json.loads((folder / "segunda.json").read_bytes())
        assert repeat["patch_errors"] == control["patch_errors"]
        assert repeat["error_summary"] == control["error_summary"]
        assert len(repeat["patch_errors"]) == 24
        assert (
            repeat["patch_errors"][0]["patch_id"]
            == json.loads(data)["samples"][0]["patch_id"]
        )
        obs["validation"] = payload(folder)["segunda.json"]
        # Keep raw byte hashes above. Independently locate the ICC dateTimeNumber
        # and the embedded CTI3 creation time to explain clock-only differences.
        header = raw[24:36]
        fields = [int.from_bytes(header[i : i + 2], "big") for i in range(0, 12, 2)]
        obs["icc_time"] = datetime.datetime(*fields).isoformat()
        start = raw.index(b'CREATED "') + 9
        end = raw.index(b'"', start)
        embedded = raw[start:end].decode("ascii")
        assert datetime.datetime.fromisoformat(
            embedded
        ).utcoffset() == datetime.timedelta(0)
        obs["created"] = embedded
        obs["remaining"] = sha(raw[:24] + raw[36:start] + raw[end:])
        if side != "python":
            assert (folder / "trace").read_bytes() == b""
    (folder / "stdout").write_bytes(std)
    (folder / "stderr").write_bytes(err)
    return result, obs


def preservation(root, data, src, before, cli):
    result = {}
    for cmd, case, target in (
        ("cgats", "id-utf", "tabla.ti3"),
        ("calibration", "valido", "perfil.json"),
    ):
        result[cmd] = {}
        for side, program in (
            ("python", [sys.executable, "-m", "probraw"]),
            ("before", [str(before)]),
            ("current", [str(cli)]),
        ):
            folder = root / cmd / side
            folder.mkdir(parents=True)
            (folder / "m.json").write_bytes(data[case])
            if cmd == "calibration":
                shutil.copyfile(src / "base.yml", folder / "base.yml")
                (folder / "ajustes.json").mkdir()
            (folder / target).write_bytes(b"anterior")
            old = payload(folder)
            p = subprocess.run(
                [*program, *COMMANDS[cmd]],
                cwd=folder,
                env=dict(
                    os.environ,
                    PYTHONUTF8="1",
                    PYTHONDONTWRITEBYTECODE="1",
                    PROBRAW_NATIVE_ONLY="1",
                    RUST_ANYTHING_FALLBACK_LOG=str(folder / "trace"),
                    PROBRAW_HOME=str(folder / "home"),
                    PROBRAW_SETTINGS_DIR=str(folder / "user"),
                ),
                capture_output=True,
                timeout=90,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if side != "python":
                assert (folder / "trace").read_bytes() == b""
            current = payload(folder)
            assert all(current[k] == old[k] for k in old if k != target)
            result[cmd][side] = {
                "code": p.returncode,
                "stdout": sha(p.stdout),
                "stderr": sha(p.stderr),
                "original": old[target],
                "output": current[target],
            }
            if side == "current":
                assert p.returncode == 2 and old == current and not p.stdout
    return result


def run(before, cli, src, out):
    data = cases(json.loads((src / "samples.json").read_bytes()))
    out.mkdir(parents=True)
    report = {
        "cli": {"before": sha(before.read_bytes()), "current": sha(cli.read_bytes())},
        "input": {
            k: sha((src / k).read_bytes())
            for k in ("samples.json", "carta.icc", "base.yml")
        },
        "args": COMMANDS,
        "preservation": preservation(out / "control", data, src, before, cli),
    }

    def one(pair):
        name, cmd = pair
        tests = {}
        checks = {}
        for side, program in (
            ("python", [sys.executable, "-m", "probraw"]),
            ("before", [str(before)]),
            ("current", [str(cli)]),
        ):
            tests[side], checks[side] = trial(
                out / cmd / name / side, cmd, name, data[name], program, src, side
            )
        print(cmd, name, *[t["code"] for t in tests.values()], flush=True)
        return (
            cmd + "/" + name,
            {
                "samples": None if data[name] is None else sha(data[name]),
                "results": tests,
                "checks": checks,
            },
        )

    with ThreadPoolExecutor(max_workers=3) as pool:
        report["cases"] = dict(
            pool.map(
                one,
                [
                    (n, c)
                    for c in reversed(COMMANDS)
                    for n in data
                    if c != "icc" or n in ICC
                ],
            )
        )
    (out / "parches.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit("CLI_ANTERIOR CLI_ACTUAL DATOS SALIDA_NUEVA")
    run(*(Path(x).resolve() for x in sys.argv[1:]))
