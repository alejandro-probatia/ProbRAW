//! Native runner for rust/fixtures/recipe_bytecheck.py, intentionally independent of PyO3.
use recipe_rs::port::native::{guard, load_recipe, save_recipe};
use serde_json::json;
use std::{io::BufRead, path::Path};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    for line in std::io::stdin().lock().lines() {
        let dir = line?;
        let file = Path::new(&dir);
        match load_recipe(file) {
            Ok(recipe) => {
                let dest = file.with_extension("rust");
                save_recipe(&recipe, &dest.join("recipe.json"))?;
                save_recipe(&recipe, &dest.join("recipe.yml"))?;
                println!("{}", json!({"recipe":recipe, "guard":guard(&recipe)?}));
            }
            Err(error) => println!("{}", json!({"error":error})),
        }
    }
    Ok(())
}
