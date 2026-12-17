# calibration-rs

Implementación de [development.py](../../src/probraw/profile/development.py). La función `calibration_rs::port::profile` recibe un conjunto de muestras y una receta ya cargada. [El comando](../app/src/calibration.rs) valida los argumentos y datos, escribe el perfil y guarda la receta calibrada. El cálculo se prueba por separado del acceso a archivos.

En Windows con GNU se enlazan `pow`, `log2` y `log10` de UCRT para conservar el redondeo del entorno de referencia. Es importante comparar en cada sistema operativo con su instalación original. El adaptador de PyO3 en `python/calibration_rs/_models.py` reconstruye las clases devueltas al grabador. Tras usar `refresh`, restaurar su importación en `__init__.py` y ejecutar `python rust/separate_bindings.py`.

## Reproducción

Desde la raíz, con el [entorno de migración](../README.md), grabar una vez y comprobar la versión actual. Rust Anything 6 clasificó el módulo como código dinámico. Se revisó el original antes de generar la estructura con `--force`. El módulo contiene funciones numéricas e importaciones explícitas.

```sh
python rust/fixtures/calibration_inputs.py
rust-anything record rust/calibration-rs --inputs rust/calibration-rs/.rust-anything/inputs.jsonl --messages
rust-anything build rust/calibration-rs
rust-anything diff rust/calibration-rs
rust-anything gate rust/calibration-rs
rust-anything fuzz rust/calibration-rs --cases 500 --seed 8197
rust-anything bench rust/calibration-rs
python -X utf8 rust/fixtures/calibration_bytecheck.py
```

La prueba diferencial incluye las cinco sesiones de la CLI, variantes de saturación, exposición y balance, y cien entradas de semilla fija. Compara códigos de salida, ambos flujos de texto y archivos completos. Exige que la aplicación ejecute el camino nativo.
