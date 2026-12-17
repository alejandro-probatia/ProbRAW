"""Documenta los ficheros originales sin publicar las rutas privadas de las sesiones."""

import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def comparable(raw):
    # Solo diagnóstico. Las huellas directas se conservan por separado.
    dates = re.sub(rb"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00", b"T", raw)
    return re.sub(rb'("mtime_ns": )\d+', rb"\g<1>0", dates).replace(b"\r\r\n", b"\r\n")


def measurement(data):
    summary = data["summary"]
    keys = [
        "pixel_pitch_um",
        "pixel_pitch_source",
        "roi",
        "nyquist_cycles_per_pixel",
        "mtf50",
        "mtf50p",
        "mtf30",
        "mtf10",
    ]
    keys += [k + "_lp_per_mm" for k in ["nyquist", "mtf50", "mtf50p", "mtf30", "mtf10"]]
    return {
        "summary": {k: summary[k] for k in keys},
        "curves": sha(json.dumps(data["curves"], sort_keys=True).encode()),
    }


def process(source, output):
    results = json.loads((source / "run.json").read_bytes())
    for name, series in results["series"].items():
        side = "python" if name == "python" else "rust"
        folder = source / name
        for key, state in series["states"].items():
            assert sha((folder / f"{side}-{key}.png").read_bytes()) == state["capture"]
        files = series["files"] = {}

        def register(key, raw, files=files):
            files[key] = {"direct": sha(raw), "diagnostic": sha(comparable(raw))}
            return files[key]

        last = None
        for action in (
            ["consulta"] if name == "race" else ["copia", "ajustada", "guardada"]
        ):
            raw = (folder / f"{side}-{action}.txt").read_bytes()
            last = json.loads(raw)
            register(action, raw).update(measurement(last))
            if action == "copia" and name == "rust":
                results["curves"] = last["curves"]
                results["post_nyquist"] = last["summary"]["post_nyquist"]
        raw = (folder / "sidecar.json").read_bytes()
        saved = json.loads(raw)
        info = register("sidecar", raw)
        source_key = saved["source"]["basename"]
        assert source_key in series["source"]
        info["source_sha256"] = saved["source"]["sha256"]
        assert info["source_sha256"] in (None, series["source"][source_key])
        info["source"] = source_key
        mtf = saved["mtf_analysis"]
        assert mtf["curves"] == last["curves"]
        assert {
            **mtf["summary"],
            "measured_at": last["summary"]["measured_at"],
        } == last["summary"]
        info.update(measurement(mtf))
        raw = (folder / f"{side}-sinEscala.txt").read_bytes()
        empty = register("sinEscala", raw)
        empty.update(measurement(json.loads(raw)))
        assert empty["summary"]["mtf50_lp_per_mm"] is None
        if name == "race":
            continue
        raw = (folder / f"{side}-csv.bin").read_bytes()
        table = register("csv", raw)
        rows = list(csv.reader(io.StringIO(raw.decode("utf8"), newline="")))
        assert rows[0] == ["section", "index", "x", "y", "key", "value"]
        values = {r[4]: r[5] for r in rows if r and r[0] == "summary"}
        table["blanks"] = rows.count([])
        table["records"] = len(rows) - table["blanks"]
        for key, num in files["copia"]["summary"].items():
            if num is not None:
                assert json.loads(values[key]) == num, (key, values[key], num)
    for key, py in results["series"]["python"]["files"].items():
        rs = results["series"]["rust"]["files"][key]
        assert py["diagnostic"] == rs["diagnostic"], key
        print(key, "directo", py["direct"] == rs["direct"], "diagnóstico", True)
    output.write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("DIRECTORIO_DE_PRUEBA REGISTRO_JSON")
    process(Path(sys.argv[1]), Path(sys.argv[2]))
