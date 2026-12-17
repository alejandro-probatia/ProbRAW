# Cartas y muestreo

El adaptador de [píxeles](pixels/src/port.rs) se contrasta con `probraw.chart.sampling._sample_patch` mediante PyO3 y Rust Anything. La función de comparación recibe píxeles RGB ya seleccionados, en orden de filas. Conserva la precisión de las reducciones de NumPy en binario de 32 bits y las proporciones en 64 bits. La grabación, el banco de tiempos y las pruebas generativas de esta unidad cubren únicamente el cálculo por parche.

La [entrada del CLI](src/port.rs) devuelve `Some(0)` para éxito, `Some(2)` para errores conocidos y `None` para delegar antes de modificar archivos. Admite cartas ColorChecker 24 e IT8 manuales sobre TIFF RGB16 compatible con `core-rs`. El muestreo acepta rectángulos recortados al borde y cuadriláteros convexos interiores, además de las referencias D50 de archivo o incorporadas. La detección automática, vista previa de la carta, rotación, cuadriláteros degenerados y máscaras que necesitan el recortador general se dejan al original.

El [cálculo de la homografía](src/port/detection.rs) conserva los productos de coordenadas en precisión simple y la resolución por pivoteo parcial en doble precisión. Las diagonales se proyectan sin bibliotecas externas. Para otras homografías regulares, [el CLI completo](../app/src/geometry.rs) resuelve la inversa con `dgesv` y proyecta cada grupo de cuatro vértices con `dgemm`, usando la misma biblioteca OpenBLAS ILP64 de NumPy que el cálculo de perfiles ICC. La ruta de la biblioteca se obtiene durante la compilación. Se delegan los casos sin esta biblioteca y los cuadriláteros no convexos o mal condicionados donde OpenCV podría utilizar otro método de resolución. El control del residuo decide si se intenta el cálculo. Las comparaciones de resultados exigen igualdad exacta.

## Reproducción

En la raíz con `src` en `PYTHONPATH`, el entorno Python de referencia activo y la herramienta Rust Anything disponible.

```text
rust-anything build rust/chart-rs/pixels
rust-anything diff rust/chart-rs/pixels
rust-anything gate rust/chart-rs/pixels
cargo test --locked --manifest-path rust/chart-rs/Cargo.toml
cargo build --locked --manifest-path rust/chart-rs/Cargo.toml --example chart
python rust/fixtures/chart_verify.py
cargo build --locked --manifest-path rust/app/Cargo.toml
python rust/fixtures/chart_geometry.py
```

[chart_verify.py](../fixtures/chart_verify.py) invoca el ejemplo sin la capa de delegación ni la biblioteca externa de proyección. El código 125 identifica una entrada sin soporte. Las comparaciones exigen igualdad de código de retorno, salida estándar, error estándar y contenido JSON completo. Se ejercitan 23 casos que incluyen los cinco de la batería del CLI, el flujo con 24 muestras, recetas y validaciones, así como 512 máscaras convexas. Tres llamadas sin soporte comprueban que el directorio queda intacto. La rejilla de encuadre completo del escritorio usa el mismo cálculo geométrico diagonal.

[chart_geometry.py](../fixtures/chart_geometry.py) invoca el CLI completo con `PROBRAW_NATIVE_ONLY=1`. En Windows y Ubuntu bajo WSL coincidieron los 520 casos de detección manual, 260 por carta, incluidas traslaciones, perspectiva, esquinas desordenadas y coordenadas fraccionarias. Compara todos los bytes del JSON, con los nueve coeficientes, el contorno, las regiones y los vértices de cada parche. Dos geometrías degeneradas comprueban aparte la conservación del destino.

