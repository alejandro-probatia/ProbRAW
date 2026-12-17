"""Launch simultaneous develop processes against the same two public names."""

import json
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from probar import autonomous, call, environment, save, sha, snapshot


def render(root, name, command, env, gate=None):
    args = [
        "develop",
        name + ".png",
        "--recipe",
        "recipe.json",
        "--out",
        "Papel.tiff",
        "--audit-linear",
        "Papel.tiff" if gate else "Mapa.tiff",
    ]
    if gate:
        gate.wait(timeout=30)
    result = call([*command, *args], root, env)
    if result.returncode:
        message = result.stderr.decode("utf-8", "replace").strip()
        assert (
            result.returncode == 2
            and not result.stdout
            and message.startswith("ERROR: ")
        ), message
        return {"status": 2, "error": message}
    data = json.loads(result.stdout)["develop"]
    assert data["raw_metadata"]["input_sha256"] == sha(root / (name + ".png"))
    tiff, audit = data["output_tiff"], data["audit_tiff"]
    assert tiff != audit
    return {"status": 0, "files": {tiff: sha(root / tiff), audit: sha(root / audit)}}


def main(cli, output):
    from PIL import Image

    output.mkdir(parents=True)
    env = environment(output, cli)
    native = autonomous(env)
    report = {"cli": sha(cli), "expected": {}, "rounds": []}
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        folder = Path(tmp)
        master = folder / "reference"
        master.mkdir()
        recipe = b'{"profiling_mode":false,"output_linear":false,"output_space":"srgb","tone_curve":"srgb","use_cache":false}'
        sources = {}
        for i in range(4):
            name = f"caso{i}"
            image = Image.new("RGB", (193 + i, 121 + i), (31 + i, 53 + i * 7, 97 - i))
            sources[name] = image
            ref = master / name
            ref.mkdir()
            image.save(ref / (name + ".png"))
            (ref / "recipe.json").write_bytes(recipe)
            r = render(ref, name, [sys.executable, "-m", "probraw"], env)
            assert r["status"] == 0
            report["expected"][name] = list(r["files"].values())
        assert len({v for values in report["expected"].values() for v in values}) == 8
        with ThreadPoolExecutor(max_workers=len(sources)) as pool:
            for i in range(12):
                work = folder / str(i)
                work.mkdir()
                for name, im in sources.items():
                    im.save(work / (name + ".png"))
                (work / "recipe.json").write_bytes(recipe)
                (work / "Papel.tiff").write_bytes(b"prior TIFF")
                (work / "Papel_v003.tiff").write_bytes(b"prior version")
                inputs = snapshot(work)
                gate = threading.Barrier(len(sources))
                futures = {
                    name: pool.submit(render, work, name, [cli], native, gate)
                    for name in sources
                }
                results = {name: q.result() for name, q in futures.items()}
                expected = inputs.copy()
                for name, out in results.items():
                    if out["status"] == 0:
                        assert list(out["files"].values()) == report["expected"][name]
                        assert not (out["files"].keys() & expected.keys())
                        expected.update(out["files"])
                stored = snapshot(work)
                assert expected == stored and len(stored) > len(inputs)
                report["rounds"].append(
                    {"before": inputs, "after": stored, "results": results}
                )
        save(output / "concurrencia.json", report)
        print(
            "48 procesos",
            sum(
                r["status"] == 0
                for v in report["rounds"]
                for r in v["results"].values()
            ),
            "pares completos",
        )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("Sin -O. CLI DESTINO")
    main(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve())
