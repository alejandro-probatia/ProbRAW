"""Transport the CLI's capture order and the editable recipe parameters."""
from pathlib import Path

from probraw.core.models import Recipe
from probraw.workflow import _split_training_validation_files, sanitize_recipe_for_profiling


def partition(captures: list[int], holdout: int, preferred: list[int]) -> list[list[int]]:
    files = [Path(str(capture)) for capture in captures]
    priority = [Path(str(capture)) for capture in preferred]
    training, validation = _split_training_validation_files(
        files, holdout, preferred_training_files=priority
    )
    return [[int(f.name) for f in group] for group in (training, validation)]


def measurement_recipe(
    balance: str, multipliers: list[float], exposure: float,
    denoise: str, sharpen: str, curve: str, linear: bool, space: str, profiling: bool,
) -> dict:
    """Return the fields the scientific mode may modify and their order."""
    recipe = Recipe(
        white_balance_mode=balance, wb_multipliers=multipliers, exposure_compensation=exposure,
        denoise=denoise, sharpen=sharpen, tone_curve=curve, output_linear=linear,
        output_space=space, profiling_mode=profiling,
    )
    out, changes = sanitize_recipe_for_profiling(recipe)
    return {
        "white_balance_mode": out.white_balance_mode,
        "wb_multipliers": out.wb_multipliers,
        "exposure_compensation": out.exposure_compensation,
        "denoise": out.denoise,
        "sharpen": out.sharpen,
        "tone_curve": out.tone_curve,
        "output_linear": out.output_linear,
        "output_space": out.output_space,
        "profiling_mode": out.profiling_mode,
        "changed_fields": [row["field"] for row in changes],
    }
