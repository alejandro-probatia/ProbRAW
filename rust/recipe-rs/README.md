# recipe-rs

Implementación de [recipe.py](../../src/probraw/core/recipe.py) y de los valores predeterminados de [Recipe](../../src/probraw/core/models.py). La API nativa está en `recipe_rs::port::native`. La aplicación usa esta API sin Python.

## Comportamiento

- `load_recipe(path)` selecciona el lector por extensión, aplica los alias y normaliza en el orden del modelo. Un error permite al llamador delegar antes de escribir. Esto incluye valores no finitos que no representa el tipo JSON de Rust.
- `scientific_guard(&recipe)` trabaja con un resultado de la carga. Para campos arbitrarios, `guard` devuelve un resultado con error explícito.
- `save_recipe(&recipe, path)` conserva el orden del modelo, el formato de los números y los saltos del sistema. Rust Anything 6 omite las funciones sin retorno en su puente. Las pruebas de escritura comparan directamente los bytes producidos por los dos programas.

El adaptador de PyO3 de `python/recipe_rs/_models.py` reconstruye exclusivamente las clases de salida. Tras regenerar los enlaces con `refresh`, restaurar su importación en `__init__.py` y ejecutar `python rust/separate_bindings.py` desde la raíz.

## Reproducción

Desde la raíz y con el entorno del [proyecto de migración](../README.md), crear la grabación una vez por ubicación del repositorio. Los casos de lectura de archivos usan rutas absolutas porque el grabador cambia el directorio de ejecución.

```sh
python rust/fixtures/recipe_inputs.py
rust-anything record rust/recipe-rs --inputs rust/recipe-rs/.rust-anything/inputs.jsonl --messages
rust-anything build rust/recipe-rs
rust-anything diff rust/recipe-rs
rust-anything gate rust/recipe-rs
rust-anything fuzz rust/recipe-rs --cases 500 --seed 8197
rust-anything bench rust/recipe-rs
python -X utf8 rust/fixtures/recipe_bytecheck.py
```
