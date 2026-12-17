"""Repeat the unstable cases on an immutable synthetic input in an isolated directory."""

import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "recorridos"))
from casos import cases
from material import autonomous, call, environment

CASES = {
    "ext-meta-signed": "meta.json",
    "ext-check-c2pa": "report.json",
    "ext-tune": "policy.json",
    "ext-tune-write": "result.json",
    "ext-cgats": "chart.ti3",
}
TIFF = "data/renders/chart.tiff"
DNG = "data/sensor/chart.dng"
PROOF = TIFF + ".probraw.proof.json"
MANIFEST = "data/renders/batch_manifest.json"
SAMPLES = "data/samples.json"
ICC = "data/carta.icc"
RECIPE = "data/receta.json"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source(base, dest):
    for rel in (
        TIFF,
        PROOF,
        DNG,
        MANIFEST,
        SAMPLES,
        ICC,
        RECIPE,
        "data/test.pub",
        "data/carta.tiff",
        "data/det.json",
        "data/ref.json",
        "data/base.yml",
    ):
        original = base / "project" / rel
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original, target)
        assert not target.samefile(original) and sha(original.read_bytes()) == sha(
            target.read_bytes()
        )


def hashes(path):
    return {
        f.relative_to(path).as_posix(): sha(f.read_bytes())
        for f in sorted(path.rglob("*"))
        if f.is_file()
    }


def identify(side, cli, env):
    if side == "python":
        return [sys.executable, "-m", "probraw"], env
    return [cli], autonomous(env)


def parameters(data):
    store = data["c2pa"]["manifest_store"]
    active = store["manifests"][store["active_manifest"]]
    actions = next(
        a["data"]["actions"]
        for a in active["assertions"]
        if a.get("label") == "c2pa.actions.v2"
    )
    return next(a["parameters"] for a in actions if a["action"].endswith(".rendered"))


def summary(case, raw):
    if case == "ext-cgats":
        dates = [
            line.split('"')[1]
            for line in raw.decode().splitlines()
            if line.startswith("CREATED ")
        ]
        assert len(dates) == 1
        return {"utc": dates[0]}
    value = json.loads(raw)
    if case == "ext-meta-signed":
        assert value["c2pa"]["status"] == "ok"
        return {
            "order": list(parameters(value)),
            "values": sha(json.dumps(value, sort_keys=True).encode()),
        }
    if case == "ext-check-c2pa":
        assert (
            value["available"] and value["status"] == "ok" and not value["missing_api"]
        )
        paths = list(map(Path, value["native_libraries"]))
        assert paths and all(p.is_file() for p in paths)
        dll = [p for p in paths if p.suffix.lower() in (".dll", ".so", ".dylib")]
        assert len(dll) == 1
        module = Path(value["module_path"])
        assert module.is_file()
        return {
            "module": module.name,
            "libraries": [p.name for p in paths],
            "sdk": sha(dll[0].read_bytes()),
            "module_is_sdk": module.samefile(dll[0]),
            "version": value["c2pa_python_distribution"],
        }
    if case == "ext-tune":
        return {
            key: value[key]
            for key in ("recommended_policy", "active_policy", "hardware_signature")
        }
    return {"utc": value["generated_at"]}


def run(cli, base, out, side):
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as folder:
        root = Path(folder)
        work = root / "project"
        source(base, work)
        env = environment(root, cli)
        prefix, settings = identify(side, cli, env)
        os.utime(work / TIFF, (int(time.time()) + 3600, 1700000000))
        before = hashes(work / "data")
        commands = {
            s["name"]: s["args"]
            for s in cases(base / "project/data")
            if s["name"] in CASES
        }
        assert commands.keys() == CASES.keys()
        rows = {}
        for case, name in CASES.items():
            output = work / name
            entries = rows[case] = []
            for i in range(6 if case == "ext-meta-signed" else 2):
                record = out / case / str(i)
                record.mkdir(parents=True)
                start = datetime.now(UTC)
                p = call([*prefix, *commands[case]], work, settings)
                end = datetime.now(UTC)
                assert p.returncode == 0 and not p.stderr, (
                    case,
                    p.returncode,
                    p.stderr[:128],
                )
                (record / "stdout").write_bytes(p.stdout)
                raw = output.read_bytes()
                output.rename(record / name)
                info = summary(case, raw)
                if "utc" in info:
                    assert start <= datetime.fromisoformat(info["utc"]) <= end
                    info["interval"] = [start.isoformat(), end.isoformat()]
                if case == "ext-tune-write":
                    saved = work / "local/policy.json"
                    saved.rename(record / "saved.json")
                entries.append(
                    {
                        "code": p.returncode,
                        "stdout": sha(p.stdout),
                        "stderr": sha(p.stderr),
                        "report": sha(raw),
                        **info,
                    }
                )
            assert before == hashes(work / "data")
            print(
                side,
                case,
                len(entries),
                "informes distintos",
                len({x["report"] for x in entries}),
                flush=True,
            )
        data = {
            "side": side,
            "cli": sha(cli.read_bytes()) if side != "python" else None,
            "inputs": before,
            "cases": rows,
        }
        (out / "record.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf8",
            newline="\n",
        )


if __name__ == "__main__":
    if (
        not __debug__
        or len(sys.argv) != 5
        or sys.argv[4] not in ("python", "anterior", "actual")
    ):
        raise SystemExit("CLI BASE SALIDA python|anterior|actual · sin -O")
    run(
        Path(sys.argv[1]).resolve(strict=True),
        Path(sys.argv[2]).resolve(strict=True),
        Path(sys.argv[3]).resolve(),
        sys.argv[4],
    )
