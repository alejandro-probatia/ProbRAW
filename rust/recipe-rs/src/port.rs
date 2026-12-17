//! Dataclass boundary for src/probraw/core/recipe.py. The native API is independent of PyO3.

#![forbid(unsafe_code)]

pub mod native;

pub fn load_recipe(path: std::path::PathBuf) -> Result<serde_json::Value, String> {
    native::read(&path)
}

pub fn scientific_guard(recipe: serde_json::Value) -> Result<serde_json::Value, String> {
    if recipe["$object"] != "Recipe" {
        return Err(native::attr_error(&recipe, "profiling_mode"));
    }
    native::guard(&recipe["attrs"])
}
