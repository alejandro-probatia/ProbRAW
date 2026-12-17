# performance-rs

La [unidad de cálculo](src/port.rs) reproduce la firma SHA-256 del hardware y la política de hilos de [ProbRAW](../../src/probraw/performance.py). La [CLI](../app/src/performance.rs) detecta CPU, afinidad y memoria, lee la política configurada y aplica la precedencia del entorno y de los argumentos. El diagnóstico se calcula en memoria. Solo las opciones de escritura generan archivos.

## Verificación

El [adaptador](../fixtures/performance_reference.py) suministra hardware y entorno sintéticos a las funciones Python originales. El valor `-1` de memoria representa la falta de datos. Los casos ejercitan umbrales de memoria, redondeo, modos, afinidad, Unicode, variables de entorno y límites de trabajadores. La cobertura y los tiempos del puente se refieren al adaptador. La prueba de la CLI cubre las consultas del equipo y los archivos.

Desde la raíz con el [entorno de migración](../README.md) se puede repetir el proceso.

```sh
python rust/fixtures/performance_inputs.py
rust-anything record rust/performance-rs --inputs rust/performance-rs/.rust-anything/inputs.jsonl --messages
rust-anything build rust/performance-rs
rust-anything diff rust/performance-rs
rust-anything gate rust/performance-rs
rust-anything fuzz rust/performance-rs --cases 1000
rust-anything bench rust/performance-rs
cargo test --manifest-path rust/app/Cargo.toml --locked performance::tests
python -X utf8 rust/fixtures/performance_bytecheck.py
```

La [prueba diferencial](../fixtures/performance_bytecheck.py) admite `--binary` para elegir un ejecutable previamente compilado. Usa una configuración privada y escribe en directorios temporales. Con `--write-system` suministra siempre un destino alternativo. La ruta por defecto se prueba inyectando un directorio temporal en la prueba de Rust. No se modifica la configuración instalada.

Se comprueban de forma independiente los campos estables del hardware, el intervalo del reloj UTC y los límites de la memoria libre. Estos dos datos variables se fijan al mismo valor en la referencia Python para la comparación exacta de informes, mensajes, archivos y códigos de salida. El registro de delegaciones debe permanecer vacío. Las comprobaciones de hardware cubren Windows 11 de 64 bits y Ubuntu 22.04 con glibc en WSL2. Otras plataformas o argumentos sin equivalencia comprobable pueden volver a Python antes de escribir.
