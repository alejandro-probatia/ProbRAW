"""Launch independent processes against private inputs. No production documents or keys."""

import json
import os
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "src")]
from functional.closure.sensor import make_dng
from reservas import probar as qa

from probraw.provenance.probraw_proof import generate_ed25519_identity

PYTHON = [sys.executable, "-m", "probraw"]
SCENARIOS = [
    "repetir",
    "compartir",
    "nombres",
    "historial",
    "sensor",
    "identidad",
    "versiones",
]
N = 3


def create(d, case, cli, key, pub):
    qa.setup(d, "lote", cli)
    jobs = []
    if case in ("historial", "sensor"):
        raw = d / "orig/luz.dng"
        make_dng(raw)
        qa.save(
            raw.with_suffix(".dng.probraw.json"),
            {
                "schema": "org.probatia.probraw.raw-sidecar.v1",
                "created_at": "2025-01-01T10:00:00Z",
                "color_samples": {"samples": [{"label": "control"}]},
                "mtf_analysis": {"score": 1.5},
                "outputs": [{"tiff_path": "archivo.tiff"}],
            },
        )
    if case in ("compartir", "nombres", "sensor"):
        (d / "out/_profiles/sRGB.icm").unlink()
    if case == "versiones":
        (d / "out/batch_manifest_v002.json").write_bytes(b"conservar")
        (d / "out/batch_manifest_v003.json").mkdir()
        (d / "out/batch_manifest_v004.json").symlink_to("inexistente")
    from PIL import Image

    for i in range(N):
        args = qa.args("lote", key, pub)
        if case not in ("historial", "sensor"):
            args[1] = f"fotos{i}"
            src = d / args[1]
            src.mkdir()
            name = f"luz{i}" if case in ("compartir", "identidad") else "luz"
            Image.new("RGB", (180 + i, 120), color=(46 + i, 14, 200)).save(
                src / (name + ".png")
            )
        if case in ("historial", "identidad"):
            args[3] = f"salida{i}"
        if case == "identidad":
            start = args.index("--proof-key")
            del args[start : start + 4]
        jobs.append(args)
    return jobs


def verify(d, entry, cli, pub, env, native):
    tiff, src, proof, audit = [
        Path(entry[field])
        for field in ("output_tiff", "source_raw", "proof_path", "linear_audit_tiff")
    ]
    assert str(proof) == str(
        tiff
    ) + qa.PROOF and audit == tiff.parent / "_linear_audit" / (
        tiff.stem + ".scene_linear.tiff"
    )
    checks = []
    for cmd, settings in (([cli], native), (PYTHON, env)):
        p = qa.call(
            [
                *cmd,
                "verify-proof",
                proof,
                "--tiff",
                tiff,
                "--raw",
                src,
                "--public-key",
                pub,
            ],
            d,
            settings,
        )
        assert p.returncode == 0 and json.loads(p.stdout)["status"] == "ok", (
            tiff,
            p.stderr[-180:],
        )
        checks.append(
            {
                "exit": p.returncode,
                "stdout": qa.digest(p.stdout),
                "stderr": qa.digest(p.stderr),
            }
        )
    return {
        "checks": checks,
        "source": src.as_posix(),
        "tiff": qa.sha(d / tiff),
        "audit": qa.sha(d / audit),
        "input": qa.sha(d / src),
        "proof": qa.sha(d / proof),
    }


def controls(temp, cli, key, pub):
    """Each isolated reference creates an unversioned output in an empty destination."""
    references = {}
    for i in range(N + 1):
        base = temp / f"control{i}"
        d = base / "data"
        args = create(d, "sensor" if i == N else "repetir", cli, key, pub)[i % N]
        p = qa.call([*PYTHON, *args], d, qa.environment(base, cli))
        assert p.returncode == 0, p.stderr[-180:]
        (entry,) = json.loads(p.stdout)["entries"]
        sha = qa.sha(d / entry["source_raw"])
        references[sha] = {
            field: qa.sha(d / entry[value])
            for field, value in (
                ("tiff", "output_tiff"),
                ("audit", "linear_audit_tiff"),
            )
        }
    assert len(references) == N + 1
    return references


def validate(case, record, references):
    rows = record["processes"]
    assert len(rows) == len(record["reports"]) == N
    assert all(
        r["exit"] == 0 and r["hashes"] and len(r["saved"]) == 1 and r["exact"]
        for r in rows
    )
    assert len({r["saved"][0] for r in rows}) == len({r["output"] for r in rows}) == N
    assert record["modified"] == (
        ["orig/luz.dng.probraw.json"] if case in ("historial", "sensor") else []
    )
    if case in ("historial", "sensor"):
        assert record["analysis"] and record["history"][0] == "archivo.tiff"
        assert sorted(record["history"][1:]) == sorted(r["output"] for r in rows)
    if case in ("repetir", "versiones"):
        assert rows[-1]["saved"] == ["out/batch_manifest.json"]
        start = 5 if case == "versiones" else 2
        for i, r in enumerate(rows[:-1]):
            assert r["saved"] == [f"out/batch_manifest_v{start + i:03}.json"]
    for r in rows:
        v = r["verification"]
        assert references[v["input"]] == {f: v[f] for f in ("tiff", "audit")}, (case, v)
    expected = set(record["reports"])
    for r in rows:
        target = Path(r["output"])
        expected.update(
            (
                r["output"],
                r["output"] + qa.PROOF,
                (
                    target.parent
                    / "_linear_audit"
                    / (target.stem + ".scene_linear.tiff")
                ).as_posix(),
                (target.parent / "_profiles/sRGB.icm").as_posix(),
            )
        )
    assert not set(record["created"]).difference(expected)


def run_case(base, case, cmd, cli, key, pub, check=False):
    d = base / "data"
    env = qa.environment(base, cli)
    env.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    native = qa.autonomous(env)
    args = create(d, case, cli, key, pub)
    before = qa.snapshot(d)
    serial = case in ("repetir", "versiones")
    gate = threading.Barrier(N, timeout=30)

    def run(argv):
        if not serial:
            gate.wait()
        return qa.call([*cmd, *argv], d, env if cmd == PYTHON else native)

    if serial:
        processes = list(map(run, args))
    else:
        with ThreadPoolExecutor(N) as pool:
            processes = list(pool.map(run, args))
    after = qa.snapshot(d)
    record = {
        "serial": serial,
        "processes": [],
        "reports": {},
        "files": after,
        "modified": sorted(k for k in before if before[k] != after.get(k)),
    }
    record["created"] = sorted(set(after).difference(before))
    for f in sorted(d.glob("*/batch_manifest*.json")):
        if (
            f.is_file()
            and not f.is_symlink()
            and f.relative_to(d).as_posix() not in before
        ):
            record["reports"][f.relative_to(d).as_posix()] = qa.digest(
                f.read_bytes().strip().replace(b"\r\n", b"\n")
            )
    side = d / "orig/luz.dng.probraw.json"
    if side.is_file():
        doc = json.loads(side.read_bytes())
        record["history"] = [
            Path(item["tiff_path"]).as_posix() for item in doc["outputs"]
        ]
        record["analysis"] = (
            doc.get("created_at") == "2025-01-01T10:00:00Z"
            and doc.get("mtf_analysis") == {"score": 1.5}
            and doc.get("color_samples") == {"samples": [{"label": "control"}]}
        )
    if case == "identidad":
        pub = Path(env["PROBRAW_HOME"]) / "proof/probraw-proof-public.pem"
        record["new_public_key"] = qa.sha(pub) if pub.is_file() else None
    for i, p in enumerate(processes):
        row = {
            "exit": p.returncode,
            "stdout": qa.digest(p.stdout),
            "stderr": qa.digest(p.stderr),
        }
        record["processes"].append(row)
        if p.returncode:
            print(case, p.returncode, p.stderr[-180:], flush=True)
            continue
        (entry,) = json.loads(p.stdout)["entries"]
        sha = qa.digest(p.stdout.strip().replace(b"\r\n", b"\n"))
        row["saved"] = [k for k, v in record["reports"].items() if v == sha]
        row["output"] = Path(entry["output_tiff"]).as_posix()
        row["hashes"] = all(
            qa.sha(d / entry[field]) == entry[code]
            for field, code in [
                ("source_raw", "source_sha256"),
                ("output_tiff", "output_sha256"),
                ("proof_path", "proof_sha256"),
            ]
            if (d / entry[field]).is_file()
        ) and all(
            (d / entry[field]).is_file()
            for field in (
                "source_raw",
                "output_tiff",
                "proof_path",
                "linear_audit_tiff",
            )
        )
        if check:
            (saved,) = row["saved"]
            row["exact"] = (d / saved).read_bytes() == p.stdout.removesuffix(
                os.linesep.encode()
            )
            assert Path(entry["source_raw"]).parent == Path(args[i][1])
            assert Path(entry["output_tiff"]).parent == Path(args[i][3])
            row["verification"] = verify(d, entry, cli, pub, env, native)
    print(
        case,
        [p.returncode for p in processes],
        len(record["reports"]),
        sum(bool(r.get("saved")) for r in record["processes"]),
        record.get("history", []),
        flush=True,
    )
    return record


def main(cli, out, mode):
    out.mkdir(parents=True)
    data = {"cli": qa.sha(cli), "mode": mode, "cases": {}}
    with tempfile.TemporaryDirectory(dir=out) as temporary:
        temp = Path(temporary)
        key, pub = temp / "test.key", temp / "test.pub"
        generate_ed25519_identity(private_key_path=key, public_key_path=pub)
        data["test_public"] = qa.sha(pub)
        if mode == "rust":
            data["controls"] = controls(temp, cli, key, pub)
        for case in SCENARIOS:
            result = run_case(
                temp / case,
                case,
                PYTHON if mode == "python" else [cli],
                cli,
                key,
                pub,
                mode == "rust",
            )
            data["cases"][case] = result
            qa.save(out / "lotes.json", data)
            if mode == "rust":
                validate(case, result, data["controls"])


if __name__ == "__main__":
    if (
        not __debug__
        or len(sys.argv) != 4
        or sys.argv[3] not in ("python", "anterior", "rust")
    ):
        raise SystemExit("Sin -O. CLI DESTINO python|anterior|rust")
    main(
        Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve(), sys.argv[3]
    )
