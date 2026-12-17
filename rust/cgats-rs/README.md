# cgats-rs

Exportación CTI3 para [ProbRAW](../../src/probraw/profile/builder.py). [La CLI](../app/src/cgats.rs) lee el mismo conjunto de muestras que la calibración y suministra la fecha UTC. El formateador conserva el orden y las repeticiones de las muestras con referencia Lab, convierte cada parche una vez a XYZ D50, aplica la escala porcentual a XYZ y RGB y escribe seis decimales. La transformación se comparte con [color-rs](../color-rs/src/port.rs) a través de [d50-rs](../d50-rs/src/lib.rs).

## Verificación

Rust Anything omite por defecto las funciones sin valor de retorno. [El adaptador](../fixtures/cgats_session.py) llama a `sampleset_from_json` y `write_samples_cgats` originales con una entrada JSON real, lee el archivo temporal como bytes ASCII y suministra el instante de creación en microsegundos UTC. En Rust la operación usa las coordenadas Lab originales y el mismo reloj. La grabación mide la cobertura del adaptador. Se mantiene el [diagnóstico del primer ensayo](../fixtures/cgats_v1/README.md).

Desde la raíz del proyecto, con el [entorno de migración](../README.md), se puede volver a grabar el original y comprobar la implementación.

```sh
python rust/fixtures/cgats_session_inputs.py
rust-anything record rust/cgats-rs --inputs rust/cgats-rs/.rust-anything/inputs.jsonl --messages
rust-anything build rust/cgats-rs
rust-anything diff rust/cgats-rs
rust-anything gate rust/cgats-rs
rust-anything gate rust/cgats-rs --held-out-seed 1007197
rust-anything fuzz rust/cgats-rs --cases 500 --seed 8197
rust-anything bench rust/cgats-rs
python -X utf8 rust/fixtures/cgats_bytecheck.py
```

La prueba de la CLI detecta si se ha delegado en Python. Valida la hora exacta y su formato UTC dentro del intervalo de ejecución. Después llama al original con esa misma hora y coteja el archivo completo, el código de salida y ambos flujos de texto. Los tiempos de `bench` incluyen la creación del archivo temporal en el adaptador Python y miden únicamente el formateo y el cálculo en Rust. Por ello no permiten estimar la mejora de rendimiento de la aplicación.
