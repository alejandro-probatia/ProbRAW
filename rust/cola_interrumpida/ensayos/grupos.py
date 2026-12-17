import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "rust")]
from cola_interrumpida import probar

from probraw.core.models import Recipe, write_json

CREATE = probar.create_session
LAUNCH = probar.test.launch
profiles = {"A": -0.5, "B": 0.75}
seen = {}


def prepare(root, *, name, queue, state):
    d = root / "00_configuraciones/perfiles de ajuste"
    d.mkdir(parents=True)
    state["development_profiles"] = []
    for key, ev in profiles.items():
        path = d / (key + ".json")
        recipe = Recipe(
            output_space="srgb",
            output_linear=False,
            tone_curve="srgb",
            profiling_mode=False,
            exposure_compensation=ev,
        )
        write_json(path, {"recipe": asdict(recipe)})
        state["development_profiles"].append(
            {
                "id": key,
                "name": "Ajuste " + key,
                "kind": "manual",
                "manifest_path": path.relative_to(root).as_posix(),
            }
        )
    for item, key in zip(queue, "AABBA", strict=True):
        item["development_profile_id"] = key
    return CREATE(root, name=name, queue=queue, state=state)


def observe(work, root, stage, side, **kw):
    result = LAUNCH(work, root, stage, side, **kw)
    current = {}
    for p in (root / "02_DRV").glob("*.proof.json"):
        doc = json.loads(p.read_bytes())

        def fields(d):
            if isinstance(d, dict):
                for k, v in d.items():
                    if k in (
                        "exposure_compensation",
                        "output_space",
                        "development_profile_id",
                        "recipe_sha256",
                    ):
                        yield k, v
                    yield from fields(v)
            if isinstance(d, list):
                for item in d:
                    yield from fields(item)

        current[p.name] = dict(fields(doc))
    seen[stage.name] = current
    return result


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("SALIDA SONDA")
    probar.create_session = prepare
    probar.test.launch = observe
    out, probe = (Path(s).resolve() for s in sys.argv[1:])
    probar.run(out, probe, True, 2)
    (out / "recetas.json").write_text(
        json.dumps(seen, ensure_ascii=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )
    print(seen)
