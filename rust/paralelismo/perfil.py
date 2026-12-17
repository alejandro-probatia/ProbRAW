"""Repeat a fresh-profile export with simultaneous writers on independent copies."""

import sys
import tempfile
from pathlib import Path

from probar import autonomous, environment, observe, prepare, save, sha, snapshot


def run(cli, dest):
    from probraw.provenance.probraw_proof import generate_ed25519_identity

    dest.mkdir(parents=True)
    env = environment(dest, cli)
    env.update(
        PROBRAW_BATCH_NATIVE_THREADS="1",
        PROBRAW_BATCH_WORKER_RAM_MB="1",
        PROBRAW_BATCH_MEMORY_RESERVE_MB="1",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
    )
    rows = []
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        base = Path(tmp)
        secret = base / "test.key"
        pub = dest / "test.pub"
        generate_ed25519_identity(private_key_path=secret, public_key_path=pub)
        folder = base / "source"
        prepare(folder, "policy", env)
        inputs = snapshot(folder)
        native = autonomous(env)
        args = [
            "batch-develop",
            "original",
            "--out",
            "output",
            "--recipe",
            "recipe.json",
            "--no-c2pa",
            "--proof-key",
            str(secret),
            "--proof-public-key",
            str(pub),
            "--tiff-compression",
            "zip",
        ]
        for n in range(4):
            path = dest / str(n)
            path.mkdir()
            row = {}
            for name, bin, settings in (
                ("rust", [cli], native),
                ("python", [sys.executable, "-m", "probraw"], env),
            ):
                data, _ = observe(path, name, [*bin, *args], settings, folder, inputs)
                diag = (path / (name + ".stderr")).read_bytes()
                if data["exit"] != 0:
                    assert name == "python" and data["exit"] == 2
                    assert b"Permission denied" in diag and b"sRGB.icm" in diag
                row[name] = data
            rows.append(row)
            print(n, row["python"]["exit"], row["rust"]["exit"], flush=True)
    save(dest / "perfil.json", {"cli": sha(cli), "inputs": inputs, "runs": rows})
    return int(any(row["python"] != row["rust"] for row in rows))


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Ejecutar Python sin -O")
    sys.exit(run(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve()))
