"""Material sintético para el ensayo de la consola. Las claves viven fuera de los casos."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RUST = Path(__file__).resolve().parents[1]
ROOT = RUST.parent
sys.path[:0] = [str(RUST), str(ROOT / "src")]


def environment(base, cli):
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(
            (
                "PROBRAW_",
                "NEXORAW_",
                "ICC_",
                "C2PA_",
                "RUST_ANYTHING_",
                "PYTHON",
                "QA_PROBRAW_",
            )
        )
    }
    env.update(
        PYTHONPATH=str(ROOT / "src"),
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONIOENCODING="utf-8",
        PYTHONUTF8="1",
        PROBRAW_HOME=str(base / "home"),
        PROBRAW_SETTINGS_DIR=str(base / "ini"),
        PROBRAW_ARGYLL_CACHE_DIR=str(base / "cache"),
        PROBRAW_NATIVE_ONLY="1",
        ICC_DETERMINISTIC="1",
        QT_QPA_PLATFORM="offscreen",
        C2PA_TIMESTAMP_URL="http://127.0.0.1:1/stamp",
        NO_PROXY="localhost,127.0.0.1",
        no_proxy="localhost,127.0.0.1",
    )
    # Use the same external tools for both runs without exposing a Python
    # interpreter on the search path for the native target.
    tools = base / "dependencies"
    if sys.platform == "linux":
        tools.mkdir(parents=True, exist_ok=True)
        for command in ("exiftool", "dpkg-query", "dpkg"):
            found = shutil.which(command)
            if found:
                link = tools / command
                if not link.is_symlink():
                    link.symlink_to(found)
                assert link.resolve() == Path(found).resolve()
    elif sys.platform == "win32":
        env["PATHEXT"] = env.get("PATHEXT", ".exe").lower()
    env["PATH"] = os.pathsep.join(
        map(
            str,
            [
                Path(sys.executable).parent,
                tools,
                cli.parent / "tools/argyll/bin",
                cli.parent / "tools/exiftool",
                env["PATH"],
            ],
        )
    )
    return env


def autonomous(env):
    native = env.copy()
    for key in list(native):
        if key.startswith("PYTHON"):
            del native[key]
    native["PATH"] = os.pathsep.join(
        part
        for part in env["PATH"].split(os.pathsep)
        if part
        and not any(shutil.which(x, path=part) for x in ("python", "python3", "py"))
    )
    assert not any(
        shutil.which(x, path=native["PATH"]) for x in ("python", "python3", "py")
    )
    return native


def call(command, cwd, env, timeout=140):
    return subprocess.run(
        command,
        check=False,
        cwd=cwd,
        env=env,
        capture_output=True,
        timeout=timeout,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def boards(folder):
    import numpy as np
    import tifffile

    original = tifffile.imread(folder / "carta.tiff")

    def save(name, pixels):
        tifffile.imwrite(
            folder / f"{name}.tiff", pixels.copy(), photometric="rgb", metadata=None
        )

    save("reverse", original[::-1, ::-1])
    # Gaps either side of the 9x9 morphological closing kernel test both a
    # merged mask and an automatically recognised grid of 24 swatches.
    for radius, upright, inverted in (
        (26, "grid", "inverse"),
        (24, "lattice", "rotated"),
    ):
        image = np.zeros_like(original)
        for row in range(4):
            for col in range(6):
                y, x = 150 + 60 * row, 210 + 60 * col
                image[y - radius : y + radius, x - radius : x + radius] = original[
                    60 + 120 * row, 60 + 120 * col
                ]
        save(upright, image)
        save(inverted, image[::-1, ::-1])


def prepare(folder, env):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec, ed25519
    from functional.closure.sensor import make_dng
    from signing.tsa import authority

    from probraw.provenance import probraw_proof

    folder.mkdir(parents=True)
    (folder / "sensor").mkdir()
    make_dng(folder / "sensor/chart.dng")
    for src, dst in [
        ("testdata/charts/synthetic_colorchecker.tiff", "carta.tiff"),
        ("testdata/references/colorchecker24_colorchecker2005_d50.json", "ref.json"),
        ("testdata/recipes/scientific_recipe.yml", "base.yml"),
        ("rust/camara/carta.icc", "carta.icc"),
        ("rust/fixtures/images/ramp.tiff", "rampa.tiff"),
    ]:
        shutil.copyfile(ROOT / src, folder / dst)
    boards(folder)
    (folder / "receta.json").write_bytes(b"{}")
    (folder / "srgb.json").write_bytes(
        b'{"output_space":"srgb","profiling_mode":false,"output_linear":false,"tone_curve":"srgb"}'
    )
    for name, pub in [
        ("other", ed25519.Ed25519PrivateKey.generate().public_key()),
        ("ec", ec.generate_private_key(ec.SECP256R1()).public_key()),
    ]:
        (folder / f"{name}.pub").write_bytes(
            pub.public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
        )

    def run(*args, settings=env):
        result = call([sys.executable, "-m", "probraw", *args], folder, settings)
        if result.returncode:
            raise RuntimeError((args[0], result.returncode, result.stderr[-320:]))
        return json.loads(result.stdout)

    run(
        "detect-chart",
        "carta.tiff",
        "--manual-corners",
        "0,0",
        "719,0",
        "719,479",
        "0,479",
        "--out",
        "det.json",
    )
    run(
        "sample-chart",
        "carta.tiff",
        "--reference",
        "ref.json",
        "--detection",
        "det.json",
        "--out",
        "samples.json",
    )
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        secret = Path(tmp) / "ephemeral.key"
        probraw_proof.generate_ed25519_identity(
            private_key_path=secret, public_key_path=folder / "test.pub"
        )
        with authority(tmp) as server:
            url = server.url + "/stamp"
            manifest = run(
                "batch-develop",
                "sensor",
                "--out",
                "renders",
                "--recipe",
                "srgb.json",
                "--workers",
                "1",
                "--proof-key",
                str(secret),
                "--proof-public-key",
                "test.pub",
                "--c2pa-timestamp-url",
                url,
                settings={**env, "C2PA_TIMESTAMP_URL": url},
            )
            assert server.stamps == 1 and not server.failed
    assert len(manifest["entries"]) == 1
    (tiff,) = list((folder / "renders").glob("*.tiff"))
    side = tiff.with_name(tiff.name + ".probraw.proof.json")
    assert (
        run(
            "verify-c2pa",
            str(tiff.name if tiff.parent == folder else tiff.relative_to(folder)),
            "--raw",
            "sensor/chart.dng",
            "--manifest",
            "renders/batch_manifest.json",
        )["status"]
        == "ok"
    )
    assert (
        run(
            "verify-proof",
            str(side.relative_to(folder)),
            "--tiff",
            str(tiff.relative_to(folder)),
            "--raw",
            "sensor/chart.dng",
            "--public-key",
            "test.pub",
        )["status"]
        == "ok"
    )
    assert tiff.name == "chart.tiff"
    for path in folder.rglob("*"):
        if path.is_file():
            assert (
                path.suffix not in (".key", ".pem")
                and b"PRIVATE KEY-----" not in path.read_bytes()
            )
    print(
        "Preparado DNG y TIFF con verificación Proof y C2PA y un sello local",
        flush=True,
    )


if __name__ == "__main__":
    cli = Path(sys.argv[1]).resolve(strict=True)
    base = Path(sys.argv[2]).resolve()
    prepare(base / "project/data", environment(base, cli))
