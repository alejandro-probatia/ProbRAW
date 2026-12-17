"""Thin dataclass return adapter for the temporary PyO3 test bridge."""
from probraw.core.models import DevelopmentProfile, NeutralPatchCalibration, Recipe

from . import _native


def build_development_profile(samples, base_recipe, **kwargs):
    result = _native.build_development_profile(samples, base_recipe, **kwargs)
    result["calibrated_recipe"] = Recipe(**result["calibrated_recipe"])
    result["neutral_patches"] = [
        NeutralPatchCalibration(**row) for row in result["neutral_patches"]
    ]
    return DevelopmentProfile(**result)
