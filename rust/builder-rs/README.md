# Perfiles de cámara con ArgyllCMS

[Esta unidad](src/port.rs) calcula la precedencia de las opciones de `colprof`, el modelo de perfil, el interruptor de caché y la clave SHA-256 que identifica cada ICC. Incluye el identificador del binario (ruta, fecha de modificación en nanosegundos y longitud), el descriptor, las opciones, los identificadores de parches y las dos matrices con sus formas y sus bytes `float64` en orden C.

[El comando de Rust](../app/src/builder.rs) calcula el ajuste de diagnóstico por mínimos cuadrados con la biblioteca OpenBLAS ILP64 de la instalación de referencia. La ruta absoluta se fija durante la compilación. Genera el TI3 en un directorio temporal, usa `colprof` o el ICC en caché y evalúa ese perfil real mediante `xicclu` o `icclu`. Publica el ICC, el archivo `.profile.json` y el informe JSON tras preparar los tres. Si aparece un destino durante la instalación, conserva el archivo preexistente e intenta retirar las salidas recién creadas.

La ruta nativa requiere al menos tres parches válidos, identificadores ASCII, la ABI compatible y tres destinos distintos y libres. Admite los modelos `-as`, `-ag`, `-am`, `-al` y `-ax`, calidades `-ql`, `-qm`, `-qh`, `-qu` y opciones `-u`, `-R`, `-v`. Para otros argumentos, formatos no admitidos o dependencia de evaluación ausente se conserva la delegación antes de publicar los resultados. Los errores conocidos de entrada y la ausencia de `colprof` se diagnostican en Rust.

## Comprobación

Con el entorno de referencia activo, `PYO3_PYTHON` apuntando a su intérprete, `PYTHONPATH=src`, ArgyllCMS en la ruta de búsqueda y Rust Anything 6.0.0 disponible, ejecutar desde la raíz.

```text
rust-anything build rust/builder-rs
rust-anything diff rust/builder-rs
rust-anything gate rust/builder-rs
cargo test --locked --manifest-path rust/app/Cargo.toml builder::tests
cargo build --locked --manifest-path rust/app/Cargo.toml
python rust/fixtures/builder_verify.py
python rust/fixtures/builder_variance.py
```

[El adaptador de referencia](../fixtures/builder_reference.py) comprueba contra el original el código de las tres funciones utilizadas y sus constantes. Recibe de forma explícita el entorno y la huella del binario. Rust Anything verificó 1285 casos grabados y 2487 generativos con semilla 20261214. Estas cifras miden solo la unidad de modelo y caché. El banco con PyO3 midió una mejora geométrica de 1,4 veces. La función de selección del modelo tardó 2,2 veces más.

[La comparación del comando](../fixtures/builder_verify.py) pasó 11 de 11 casos en Windows y en Ubuntu bajo WSL con `PROBRAW_NATIVE_ONLY=1`. Comprueba cinco diagnósticos y seis ejecuciones correctas con 24 parches. Para cada una de tres configuraciones se genera primero el perfil con Python y se reutiliza con Rust, y después se invierte el orden con una caché vacía. Se exige igualdad de código de salida, consola, clave, ICC, archivo asociado e informe, byte por byte.

## Marcas de tiempo de los ICC

[La comprobación sin caché](../fixtures/builder_variance.py) separa tres invocaciones de `colprof` por más de un segundo y muestra las posiciones que difieren. En la ejecución Windows con `-ql -as`, tanto Python frente a Python como Python frente a Rust produjeron **ocho bytes distintos** entre perfiles. Las diferencias correspondían a la fecha de creación de la cabecera ICC y al campo `CREATED` del CTI3 incrustado. Consola, informes y código de salida coincidieron. El número y posición de los bytes de fecha pueden variar en otras ejecuciones. Se conservan las fechas originales. La igualdad binaria comprobada con caché compartida no se extrapola a dos creaciones independientes.
