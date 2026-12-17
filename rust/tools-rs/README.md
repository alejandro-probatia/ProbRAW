# Herramientas externas y perfiles ICC

La unidad de datos reproduce el orden de búsqueda, los perfiles preferidos y compatibles, la interpretación de la versión y el informe de `check-tools`. La biblioteca recibe observaciones de ficheros, herramientas y dependencias. [El adaptador nativo](../app/src/tools.rs) consulta esas instalaciones y detecta el perfil de monitor. Los controles de `check-display-profile` incluyen GDI en Windows, colord y X11 en Linux y ColorSync mediante CoreGraphics en macOS. La lectura de descripciones ICC usa Little CMS.

## Repetición

Ejecutar desde la raíz con el entorno de [ProbRAW](../README.md) activo y `src` en `PYTHONPATH`. El archivo [tools_reference.py](../fixtures/tools_reference.py) contiene las declaraciones y funciones originales de [reporting.py](../../src/probraw/reporting.py) y [generic.py](../../src/probraw/profile/generic.py) que Rust Anything necesita examinar en la propia unidad de Python. [tools_source.py](../fixtures/tools_source.py) comprueba que coinciden mediante el árbol sintáctico. Si cambia la referencia, revisar la diferencia y regenerar con `--write` antes de volver a grabar.

```sh
python -B rust/fixtures/tools_source.py
python -B rust/fixtures/tools_inputs.py
rust-anything record rust/tools-rs --messages --inputs rust/fixtures/tools.jsonl
rust-anything build rust/tools-rs
rust-anything diff rust/tools-rs
rust-anything fuzz rust/tools-rs --cases 1100 --seed 14102
rust-anything gate rust/tools-rs
rust-anything bench rust/tools-rs
python -B rust/fixtures/tools_verify.py rust/app/target/debug/probraw-local
```

En Windows, añadir `.exe` al último argumento. Las pruebas directas ejecutan el programa en modo `PROBRAW_NATIVE_ONLY=1`, comprueban ambos canales byte por byte, el código de salida y los archivos. Usan las versiones instaladas y herramientas efímeras de prueba compiladas con `rustc`. Incluyen carpetas con espacios y tildes, versiones vacías, códigos distintos de cero, `icclu` alternativo y perfiles de varios tamaños. El caché de monitor queda en un directorio temporal.

## Límites

Las versiones de rawpy y LibRaw y las capacidades se toman del entorno de referencia durante la compilación. Hay que volver a generar el inventario si cambian. Los subprocesos de versión tienen un tiempo límite de diez segundos. En Windows, la salida que no se puede interpretar con la codificación del sistema provoca una traza del hilo lector de CPython. La orden nativa rechaza ese caso antes de escribir el informe. El modo de compatibilidad puede repetir los sondeos de versión de solo lectura. Se ha comprobado la detección de monitor en Windows y Linux, queda pendiente probarla en un equipo macOS.

El rendimiento medido en el contrato de datos excluye los procesos externos. Las dos funciones que construyen especificaciones por sí solas fueron más lentas que la referencia, que ya dispone de las tablas en memoria. La gestión de E/S y las llamadas de sistema se comprueban por separado.
