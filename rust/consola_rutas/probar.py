"""Exercise isolated reference and packaged CLIs with direct stream and file comparisons."""

import hashlib
import json
import os
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from escenarios import cases

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from recorridos.material import autonomous, call, environment


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def files(d):
    return {
        f.relative_to(d).as_posix(): sha(f.read_bytes())
        for f in sorted(d.rglob("*"))
        if f.is_file()
    }


def prepare(d, spec, data):
    d.mkdir()
    (d / "carpeta").mkdir()
    (d / "entrada").mkdir()
    for name in ["foto.tiff", "-foto.tiff", "entrada/foto.tiff"]:
        shutil.copyfile(data / "rampa.tiff", d / name)
    query = spec.get("query")
    if isinstance(query, dict) and query.get("path") in ("sin-extension", "foto.dat"):
        shutil.copyfile(data / "rampa.tiff", d / query["path"])
    shutil.copyfile(data / "samples.json", d / "muestras.json")
    for name in ["r.json", "-r.json", "- receta ñ.json"]:
        (d / name).write_bytes(b"{}")
    (d / "rota.json").write_bytes(b'{"q":]')
    (d / "nan.json").write_bytes(b'{"libraw_bright":"NaN"}')
    if spec.get("prior"):
        for name in ["perfil.json", "calibrada.json"]:
            (d / name).write_bytes(b"previous result")
    if "query" in spec:
        (d / "roi.json").write_text(json.dumps(spec["query"]), encoding="utf8")
        (d / "antes.npz").write_bytes(b"previous")
    if spec.get("guard_tmp"):
        (d / "antes.npz.tmp").write_bytes(b"previous neighbour")
    if spec.get("policy"):
        (d / "politica.json").write_bytes(b'{"version":"test"}')
    if spec.get("link"):
        os.link(
            d / spec["link"], d / spec["args"][-1 if not spec.get("policy") else -2]
        )
    if spec.get("symbolic"):
        (d / "alias.npz").symlink_to(spec["symbolic"])


def roi(raw, source, encoded):
    import io

    import numpy as np
    import tifffile

    with np.load(io.BytesIO(raw), allow_pickle=False) as npz:
        assert set(npz.files) == {"meta", "image"}
        image = npz["image"]
        meta = json.loads(npz["meta"].item())
    raster = tifffile.imread(source)
    if encoded:
        assert raster.dtype == np.uint16
        raster = (raster >> 8).astype(np.uint8)
    expect = raster.astype(np.float32) / np.iinfo(raster.dtype).max
    x, y, w, h = meta["padded_roi"]
    dx, dy, dw, dh = meta["relative_roi"]
    assert [x + dx, y + dy, dw, dh] == meta["analysis_roi"]
    assert meta["analysis_dimensions"] == [raster.shape[1], raster.shape[0]]
    assert image.dtype == np.float32 and image.shape == (h, w, 3)
    assert 0 <= dx < dx + dw <= w and 0 <= dy < dy + dh <= h
    assert np.array_equal(image, expect[y : y + h, x : x + w, :3])
    return {"meta": meta, "pixels": sha(image.tobytes())}


def one(name, spec, old, cli, data, out):
    root = out / name
    root.mkdir()
    record = {}
    args = spec["args"]
    with tempfile.TemporaryDirectory(dir=root) as folder:
        folder = Path(folder)
        work = folder / "work"
        for key, binary in (("python", None), ("before", old), ("rust", cli)):
            if not work.exists():
                prepare(work, spec, data)
            if args[0] == "metadata" and (os.name == "nt" or not record):
                os.utime(work / "foto.tiff", (2100000000, 1700000000))
            env = environment(folder, binary or cli)
            env.update(
                PROBRAW_PERFORMANCE_CONFIG=str(work / "politica.json"),
                OPENBLAS_NUM_THREADS="1",
            )
            before = files(work)
            if record:
                assert record["python"]["inputs"] == before
            log = folder / (key + ".log")
            env["RUST_ANYTHING_FALLBACK_LOG"] = str(log)
            cmd = [sys.executable, "-m", "probraw"] if not binary else [binary]
            p = call([*cmd, *args], work, env if not binary else autonomous(env))
            assert p.returncode in (0, 2, 125), (
                name,
                key,
                p.returncode,
                p.stderr[:150],
            )
            if binary:
                assert log.is_file() and not log.stat().st_size
            after = files(work)
            result = record[key] = {
                "status": p.returncode,
                "inputs": before,
                "changes": {
                    k: after.get(k) for k in before if before[k] != after.get(k)
                },
                "outputs": {k: v for k, v in after.items() if k not in before},
                "directories": sorted(
                    p.relative_to(work).as_posix()
                    for p in work.rglob("*")
                    if p.is_dir()
                ),
            }
            for stream in ("stdout", "stderr"):
                raw = getattr(p, stream)
                result[stream] = sha(raw)
                (root / (key + "." + stream)).write_bytes(raw)
            if p.stderr:
                # Compare the original bytes above. Keep checkout paths out of the readable copy.
                message = p.stderr.decode("utf8").strip()
                result["error"] = message.replace(
                    str(work.resolve()).replace("\\", "\\\\"), "$ROOT"
                )
            if args[0] == "mtf-roi-worker" and p.returncode == 0:
                raw = (work / args[2]).read_bytes()
                result["region"] = roi(
                    raw,
                    data / "rampa.tiff",
                    spec["query"]["path"] in ("sin-extension", "foto.dat"),
                )
            if key == "rust" and spec.get("protect"):
                assert p.returncode == 2 and before == after
                assert "nueva" not in result["directories"]
            if name == "no-finito" and result["changes"]:
                result["nan_files"] = [
                    f for f in result["changes"] if b"NaN" in (work / f).read_bytes()
                ]
            if args[0] != "metadata":
                work.rename(folder / key)
            else:
                assert not result["changes"]
                for filename in result["outputs"]:
                    f = work / filename
                    assert f.parent == work and filename not in before
                    f.rename(root / (key + "-metadata.json"))
    print(
        name,
        *[p["status"] for p in record.values()],
        record["python"] == record["rust"],
        flush=True,
    )
    return name, record


def main(old, cli, base, out):
    out.mkdir(parents=True)
    plan = cases()
    data = base / "project/data"
    for name in ["samples.json", "rampa.tiff"]:
        assert (data / name).is_file()
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = dict(
            pool.map(lambda pair: one(*pair, old, cli, data, out), plan.items())
        )
    report = {
        "before": sha(old.read_bytes()),
        "cli": sha(cli.read_bytes()),
        "plan": plan,
        "cases": results,
    }
    (out / "pruebas.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )


if __name__ == "__main__":
    if len(sys.argv) != 5 or not __debug__:
        raise SystemExit("ANTERIOR ACTUAL MATERIAL SALIDA")
    main(*(Path(x).resolve() for x in sys.argv[1:]))
