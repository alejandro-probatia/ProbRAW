"""Temporary PyO3 return adapters. All recipe processing happens in Rust."""
from probraw.core.models import Recipe, ScientificGuard

from . import _native


def load_recipe(path):
    return Recipe(**_native.load_recipe(path))


def scientific_guard(recipe):
    return ScientificGuard(**_native.scientific_guard(recipe))
