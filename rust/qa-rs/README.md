# Comparación de informes QA

Referencia en [qa_compare.py](../../src/probraw/qa_compare.py). El enlace se generó desde `src/probraw`, donde Rust Anything identifica el archivo como unidad independiente. El adaptador de [la CLI](../app/src/qa.rs) recibe los argumentos posteriores al nombre de la orden. El lector delega las formas no representables antes de escribir, incluidos enteros fuera del rango de JSON de Rust y deltas no finitos. El ejecutable de prueba devuelve 125 en esos casos.

## Repetición desde la raíz del repositorio

Usar la configuración de [ProbRAW](../README.md) y añadir `src` a `PYTHONPATH`. Las rutas absolutas de los informes sintéticos solo se guardan en la copia local. Crear una grabación propia por entorno.

```sh
python rust/fixtures/qa_inputs.py
rust-anything record rust/qa-rs --messages --inputs rust/qa-rs/.rust-anything/inputs/qa.jsonl
rust-anything build rust/qa-rs
rust-anything diff rust/qa-rs
rust-anything bench rust/qa-rs
rust-anything fuzz rust/qa-rs --cases 1200 --seed 62543
rust-anything gate rust/qa-rs
cargo build --locked --manifest-path rust/qa-rs/Cargo.toml --example qa
python rust/fixtures/qa_verify.py
```

La comparación incluye 252 combinaciones válidas y rutas de error. La prueba directa coteja stdout, stderr, estado y archivos de 15 invocaciones sin delegación y otros tres casos de derivación previa a la escritura. En Windows, la medición que incluye el enlace PyO3 funcionó. La medición aislada que genera Rust Anything 6.0.0 espera un texto en lugar del marcador de ruta de Python y falló.
