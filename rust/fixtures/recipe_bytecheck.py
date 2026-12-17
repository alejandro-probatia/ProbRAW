"""Compare native I/O with the original on a clean directory per run."""
from __future__ import annotations

from dataclasses import asdict
from difflib import unified_diff
import json
from pathlib import Path
import subprocess
import tempfile

from probraw.core.recipe import load_recipe, save_recipe, scientific_guard


ROOT = Path(__file__).resolve().parents[2]
CRATE = ROOT / "rust/recipe-rs"


def inputs(tmp: Path):
    for src in [
        "examples/demo_session/recipe.yml",
        "examples/recipe_scientific.yml",
        "testdata/recipes/scientific_recipe.yml",
        "testdata/regression/recipes/canonical_linear.yml",
        "rust/fixtures/recipe_nested.yaml",
        "rust/fixtures/recipe_controls.json",
    ]:
        path = tmp / f"{Path(src).parent.name}-{Path(src).name}"
        path.write_bytes((ROOT / src).read_bytes())
        yield path
    for i, (suffix, text) in enumerate([
        ("YML", ""),
        ("yaml", "output_linear: No\nprofiling_mode: ON\ndenoise: off\nsharpen: yes"),
        ("data", "tone_curve: {mode: gamma, gamma: 2.4}"),
        ("yaml", "illuminant_metadata: 'Luz cálida'\noutput_linear: Off"),
        ("yaml", "sampling_strategy: {mode: median, reject_saturated: false, trim_percent: 0.49}\n"
                 "sampling_reject_saturated: true\nsampling_trim_percent: 0.2"),
        ("yaml", "defaults: &defaults {denoise: off, sharpen: mild}\n<<: *defaults\ndenoise: yes"),
        ("yaml", "black_level_mode: {mode: false}\nlibraw_highlight_mode: null\nwb_multipliers: [1.0,2,3]"),
        ("yml", "false_color_suppression_steps: 'bad'\ndemosaic_edge_quality: -1"),
        ("yaml", "tone_curve: {mode: gamma}\nexposure_compensation: 2.2e-07"),
        ("yaml", "demosaic_edge_quality: 010\nwb_multipliers: [1e-2,1e-3]"),
        ("yaml", "illuminant_metadata: !!str off\nprofile_engine: !!str yes"),
        ("yaml", "libraw_bright: 2.4\nlibraw_bright: 1.2\n"),
        ("json", '{"demosaic_edge_quality":"1_024","libraw_bright":"1_2.0"}'),
        ("json", '{"libraw_bright":{"$float":"2.3"}}'),
        ("json", '{"sampling_strategy":null,"four_color_rgb":" SÍ ","libraw_bright":1.0000001}'),
        ("json", '{"illuminant_metadata":"Luz 🔬 café","unknown_parameter":true}'),
        ("json", '{"white_balance_mode":" AuTo ","denoise":true,"tone_curve":"srgb","output_linear":false}'),
        ("json", '{"raw_developer":false,"sharpen":null,"tone_curve":{"mode":"gamma","gamma":1}}'),
        ("json", '{"libraw_gamma_power":false,"libraw_auto_bright":" YES ","libraw_exp_shift":"1e-6"}'),
        ("json", '{"profiling_mode":false,"libraw_highlight_mode":" blend ","denoise":"mild"}'),
        ("JSON", '[["tone_curve","srgb"],["output_linear",false]]'),
        ("json", "null"),
        ("json", "98"),
        ("json", "false"),
        ("json", ""),
        ("json", "{"),
        ("json", "{field:2}"),
        ("json", '{"años":}'),
        ("json", '{"años": 0} extra'),
        ("json", "[1]"),
        ("json", "[[1,2,3]]"),
    ]):
        path = tmp / f"prueba-{i:02d}.{suffix}"
        path.write_text(text, encoding="utf-8")
        yield path
    yield tmp / "inexistente.json"


def expected(path: Path) -> dict:
    try:
        recipe = load_recipe(path)
    except Exception as exc:
        return {"error": str(exc)}
    for name in ("recipe.json", "recipe.yml"):
        save_recipe(recipe, path.with_suffix(".python") / name)
    return {"recipe": asdict(recipe), "guard": asdict(scientific_guard(recipe))}


def main():
    with tempfile.TemporaryDirectory(prefix="probraw-") as base:
        paths = list(inputs(Path(base)))
        original = [expected(p) for p in paths]
        runner = subprocess.run(
            ["cargo", "run", "--locked", "--quiet", "--example", "recipe_io"],
            input="".join(f"{p}\n" for p in paths), cwd=CRATE, check=True,
            stdout=subprocess.PIPE, encoding="utf-8",
        )
        differences = outputs = errors = 0
        for p, result, line in zip(paths, original, runner.stdout.splitlines(), strict=True):
            if json.dumps(result) != json.dumps(json.loads(line)):
                print(p.name, "record or guard differs", line[:180])
                differences += 1
            if "error" in result:
                errors += 1
                if p.with_suffix(".rust").exists():
                    print(p.name, "unexpected output")
                    differences += 1
                continue
            for name in ("recipe.json", "recipe.yml"):
                outputs += 1
                ref = (p.with_suffix(".python") / name).read_bytes()
                actual = p.with_suffix(".rust") / name
                got = actual.read_bytes() if actual.exists() else b""
                if ref != got:
                    differences += 1
                    print(p.name, name, "".join(unified_diff(
                        ref.decode().splitlines(True), got.decode().splitlines(True), n=0
                    ))[:320])
        print(f"{len(paths)} inputs, {errors} errors, {outputs} file comparisons, {differences} differences")
        if differences:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
