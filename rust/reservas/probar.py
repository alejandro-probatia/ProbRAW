"""Exercise published executables on disposable TIFFs, audit pairs and signed batches."""

import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from recorridos.material import ROOT, autonomous, call, environment

IMAGE = "orig/luz.tiff"
OUT = "out/luz.tiff"
MAP = "out/mapa.tiff"
PROOF = ".probraw.proof.json"
LINEAR = "out/_linear_audit/luz.scene_linear.tiff"
V2 = "out/luz_v002.tiff"
V3 = "out/luz_v003.tiff"
V4 = "out/luz_v004.tiff"

# Expected logical paths are specified independently of the candidate's results.
PAIRS = {
    "libre": (OUT, MAP, OUT, MAP),
    "mismo": (OUT, OUT, OUT, V2),
    "version": (OUT, V2, V2, "out/luz_v002_v002.tiff"),
    "padre": (OUT, "out/sub/../luz.tiff", OUT, "out/sub/../luz_v002.tiff"),
    "ocupados": (OUT, OUT, V3, V4),
    "original": (IMAGE, IMAGE, "orig/luz_v002.tiff", "orig/luz_v003.tiff"),
    "vinculo": (OUT, MAP, V2, MAP),
    "tildes": (
        "out/Árbol 1.tiff",
        "out/Árbol 1.tiff",
        "out/Árbol 1.tiff",
        "out/Árbol 1_v002.tiff",
    ),
    "mayusculas": (
        OUT,
        "out/LUZ.tiff",
        OUT,
        "out/LUZ_v002.tiff" if os.name == "nt" else "out/LUZ.tiff",
    ),
    "fallo-final": ("bloq/luz.tiff", MAP, None, None),
    "fallo-auditoria": (OUT, "bloq/a.tiff", None, None),
    "folleto": (
        "out/sin.extension.tiff",
        "out/sin.extension.tiff",
        "out/sin.extension.tiff",
        "out/sin.extension_v002.tiff",
    ),
    "colgante": (OUT, MAP, V2, MAP),
}
BATCH = {
    "lote": [OUT],
    "tiff": [V2],
    "auditoria": [V2],
    "firma": [V2],
    "firma-vinculada": [V2],
    "siguientes": [V4],
    "simultaneos": [OUT, V2],
    "simultaneos-firma": [V2, V3],
    "simultaneos-caso": ["out/Luz.tiff", V2 if os.name == "nt" else OUT],
    "firma-colgante": [V2],
    "tiff-colgante": [V2],
    "auditoria-colgante": [V2],
}
LINKS = {
    "colgante": OUT,
    "firma-colgante": OUT + PROOF,
    "tiff-colgante": OUT,
    "auditoria-colgante": LINEAR,
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def sha(path):
    return digest(path.read_bytes())


def snapshot(d):
    return {
        p.relative_to(d).as_posix(): (
            "link:" + os.readlink(p) if p.is_symlink() else sha(p)
        )
        for p in sorted(d.rglob("*"))
        if p.is_symlink() or p.is_file()
    }


def save(f, value):
    f.write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n",
        encoding="utf8",
        newline="\n",
    )


def setup(d, k, cli):
    for name in ["orig", "out/_profiles", "out/sub", "out/_linear_audit"]:
        (d / name).mkdir(parents=True, exist_ok=True)
    (d / "recipe.json").write_bytes(
        b'{"profiling_mode":false,"output_linear":false,"output_space":"srgb","tone_curve":"srgb","use_cache":false}'
    )
    shutil.copyfile(ROOT / "rust/fixtures/images/ramp.tiff", d / IMAGE)
    shutil.copyfile(
        cli.parent / "tools/argyll/ref/sRGB.icm", d / "out/_profiles/sRGB.icm"
    )
    if k.startswith("simultaneos"):
        from PIL import Image

        other = "Luz.png" if k.endswith("caso") else "luz.png"
        Image.new("RGB", (7, 5), color=(49, 27, 154)).save(d / "orig" / other)
    for file in {
        "version": [OUT],
        "ocupados": [OUT, V2],
        "tiff": [OUT],
        "auditoria": [LINEAR],
        "firma": [OUT + PROOF],
        "simultaneos-firma": [OUT + PROOF],
        "siguientes": [OUT, V2 + PROOF, "out/_linear_audit/luz_v003.scene_linear.tiff"],
        "fallo-final": ["bloq"],
        "fallo-auditoria": ["bloq"],
    }.get(k, []):
        (d / file).write_bytes(("preservar " + file).encode())
    if k in LINKS:
        (d / LINKS[k]).symlink_to("inexistente")
    if k in ("vinculo", "firma-vinculada"):
        os.link(d / IMAGE, d / (OUT if k == "vinculo" else OUT + PROOF))


def args(k, key, pub):
    if k in PAIRS:
        return [
            "develop",
            IMAGE,
            "--recipe",
            "recipe.json",
            "--out",
            PAIRS[k][0],
            "--audit-linear",
            PAIRS[k][1],
        ]
    return [
        "batch-develop",
        "orig",
        "--out",
        "out",
        "--recipe",
        "recipe.json",
        "--no-c2pa",
        "--proof-key",
        key,
        "--proof-public-key",
        pub,
        "--workers",
        "2" if k.startswith("simultaneos") else "1",
        "--tiff-compression",
        "zip",
    ]


def verify(d, e, cli, pub, env, native):
    tiff, src, proof, audit = [
        Path(e[p]).as_posix()
        for p in ("output_tiff", "source_raw", "proof_path", "linear_audit_tiff")
    ]
    assert (
        proof == tiff + PROOF
        and audit == "out/_linear_audit/" + Path(tiff).stem + ".scene_linear.tiff"
    )
    assert (
        sha(d / src) == e["source_sha256"]
        and sha(d / tiff) == e["output_sha256"]
        and sha(d / proof) == e["proof_sha256"]
    )
    checked = []
    for cmd, settings in (([cli], native), ([sys.executable, "-m", "probraw"], env)):
        proc = call(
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
        assert proc.returncode == 0 and json.loads(proc.stdout)["status"] == "ok", (
            tiff,
            proc.stderr[-145:],
        )
        checked.append(
            {
                "status": proc.returncode,
                "stdout": digest(proc.stdout),
                "stderr": digest(proc.stderr),
            }
        )
    return {
        "source": src,
        "checks": checked,
        "assets": {p: sha(d / p) for p in (src, tiff, proof, audit)},
        "tiff": tiff,
        "proof": proof,
        "audit": audit,
        "verified": ["rust", "python"],
    }


def trial(d, k, cmd, settings):
    before = snapshot(d)
    p = call(cmd, d, settings)
    after = snapshot(d)
    report = {
        "status": p.returncode,
        "stdout": digest(p.stdout),
        "stderr": digest(p.stderr),
        "changed": [i for i, h in before.items() if after.get(i) != h],
        "files": {i: h for i, h in after.items() if before.get(i) != h},
    }
    if p.returncode:
        report["message"] = p.stderr.decode("utf-8", "replace").strip().splitlines()[-1]
    elif k in PAIRS:
        result = json.loads(p.stdout)["develop"]
        report["paths"] = [
            Path(result[key]).as_posix() for key in ("output_tiff", "audit_tiff")
        ]
    else:
        manifest = json.loads((d / "out/batch_manifest.json").read_bytes())
        assert json.loads(p.stdout) == manifest
        report["paths"] = [
            Path(entry["output_tiff"]).as_posix() for entry in manifest["entries"]
        ]
    return before, report


def main(old, cli, out):
    from probraw.provenance.probraw_proof import generate_ed25519_identity

    out.mkdir(parents=True)
    env = environment(out, cli)
    native = autonomous(env)
    report = {"before": sha(old), "current": sha(cli), "cases": {}}
    with tempfile.TemporaryDirectory(dir=out) as temporary:
        temp = Path(temporary)
        key, pub = temp / "test.key", temp / "test.pub"
        generate_ed25519_identity(private_key_path=key, public_key_path=pub)
        report["public_key"] = sha(pub)
        try:
            (temp / "link").symlink_to("unused")
            report["symlinks"] = True
        except OSError as error:
            if os.name != "nt" or getattr(error, "winerror", 0) != 1314:
                raise
            report["symlinks"] = False
        for k in [*PAIRS, *BATCH]:
            if k in LINKS and not report["symlinks"]:
                continue
            case = report["cases"][k] = {}
            for side, tool in (
                ("python", [sys.executable, "-m", "probraw"]),
                ("anterior", [old]),
                ("rust", [cli]),
            ):
                d = temp / k / side
                setup(d, k, cli)
                before, r = trial(
                    d,
                    k,
                    [*tool, *args(k, key, pub)],
                    env if side == "python" else native,
                )
                assert case.setdefault("inputs", before) == before
                case[side] = r
            print(
                k,
                [
                    (
                        s,
                        case[s]["status"],
                        case[s]["changed"],
                        case[s].get("paths", case[s].get("message")),
                    )
                    for s in ("python", "anterior", "rust")
                ],
                flush=True,
            )
            if k in BATCH and r["status"] == 0:
                entries = json.loads((d / "out/batch_manifest.json").read_bytes())[
                    "entries"
                ]
                case["verified"] = [
                    verify(d, e, cli, pub, env, native) for e in entries
                ]
            assert not r["changed"]
            if k in BATCH:
                assert r["status"] == 0 and r["paths"] == BATCH[k], (k, r)
                assert len(case["verified"]) == len(BATCH[k])
            elif PAIRS[k][2] is None:
                assert (
                    r["status"] == 2
                    and not r["files"]
                    and r["stderr"] == case["python"]["stderr"]
                )
            else:
                assert r["status"] == 0 and r["paths"] == list(PAIRS[k][2:]), (k, r)
                assert len(r["files"]) == 2
            save(out / "prueba.json", report)
        # Each input alias, including the synthetic hard link, lives only under temp.
    print("Casos", len(report["cases"]), flush=True)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("Sin -O. CLI_ANTERIOR CLI_ACTUAL DESTINO")
    main(
        Path(sys.argv[1]).resolve(strict=True),
        Path(sys.argv[2]).resolve(strict=True),
        Path(sys.argv[3]).resolve(),
    )
