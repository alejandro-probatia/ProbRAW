# ProbRAW 0.4.4 en Rust · Perfilado y revelado por lotes

15 de diciembre de 2026 · Windows x86-64 y Ubuntu 22.04 x86-64 bajo WSL2

**La consola nativa ya completa el recorrido desde la carta DNG hasta los TIFF y sus firmas Proof en los casos ensayados. La aceptación global sigue abierta.** Se mantuvieron el escritorio Qt y la referencia Python. La huella de cada escritorio coincide con la del [ensayo visual anterior](../migration/RESULTADO.md). Esta revisión comprueba los paquetes con un NEF real y amplía el análisis funcional de la consola.

[Cómo reproducirlo](REPRODUCIR.md) · [Huellas de los paquetes](paquetes.sha256) · [Matriz anterior de las 34 funciones](../migration/matriz.html) · [Pendientes](../HANDOFF.md)

## Medidas por sistema

| Prueba | Windows | Ubuntu en WSL2 |
| --- | ---: | ---: |
| Recorridos principales, códigos coincidentes | 28/28 | 28/28 |
| Recorridos principales, coincidencia íntegra directa | 23/28 | 24/28 |
| Perfilado, códigos coincidentes | 16/16 | 16/16 |
| Perfilado, coincidencia íntegra directa | 2/16 | 9/16 |
| Perfilado, ficheros idénticos en ejecuciones directas | 254/301 | 281/301 |
| Perfilado, coincidencia íntegra con tiempos compartidos | 16/16 | 16/16 |
| TIFF, incluidos intermedios y auditoría lineal | 55/55 | 55/55 |
| Perfiles ICC | 14/14 | 14/14 |
| Superposiciones PNG y recetas YAML | 63/63 | 63/63 |
| Firmas Proof verificadas con el original y el TIFF | 9/9 | 9/9 |
| Pruebas Rust de consola, incluido el NEF aparte | 28/28 | 28/28 |
| Baterías de regresión | 14/14 | 14/14 |
| Paquete con NEF, dos vistas RGB, ajustes y TIFF | 4/4 | 4/4 |

En los 16 casos de perfilado se comparan los ficheros completos, las carpetas, las dos salidas de la consola y el código. Se usaron entradas sintéticas, claves efímeras y una caché de ArgyllCMS compartida dentro de cada plataforma. Los 301 ficheros incluyen 169 JSON. Las cifras comparan Rust con Python en el mismo sistema. Los perfiles y estadísticas de una plataforma pueden diferir de los de otra. Hubo nueve operaciones completadas y siete errores previstos por sistema. Los originales se conservaron y la consola estricta realizó cero delegaciones en estos 16 casos.

## Recorridos comprobados

Con [Craft Anything](https://github.com/storytold/craft-anything/tree/44e20e77260cdfd717e6b3e070876cf05fb4c7dd) se siguió la secuencia del [manual](../../docs/MANUAL_USUARIO.es.md) completa, incluidas las acciones después de un rechazo. Con [Rust Anything](https://github.com/erkamyaman/rust-anything) se conservaron los contratos y la comparación de salidas.

| Caso del [ensayo](auto.py) | Resultado exigido | Código |
| --- | --- | ---: |
| `initial_rejection` | Confianza insuficiente, sin ICC | 2 |
| `broken` | DNG ilegible, vacío y truncado, con diagnósticos de LibRaw | 2 |
| `damaged_capture` | El proceso aprovecha la captura válida y registra la dañada | 0 |
| `damaged_holdout` | Se registra la reserva dañada y queda sin validar | 0 |
| `training_rejection` | El máximo ΔE00 supera 10, se rechaza el perfil | 2 |
| `accepted` | Calibración, ICC, TIFF, auditoría y firma | 0 |
| `held_out` | La captura reservada pasa la validación independiente | 0 |
| `validation_failure` | El entrenamiento pasa y la reserva hace que se rechace el perfil | 2 |
| `inconclusive` | La reserva de baja confianza queda sin validar | 0 |
| `custom_paths` | Rutas explícitas, Unicode, normalización, cámara y óptica | 0 |
| `without_calibration` | Perfil y lote sin recalibrar el revelado | 0 |
| `expired` | Vigencia de cero días, el lote se detiene | 2 |
| `mixed` | Capturas válidas e inválidas, se conserva un archivo ajeno en la carpeta | 0 |
| `raw_target` | Destino DNG y registro lateral de la exportación | 0 |
| `empty_targets` | Perfil válido y error por falta de destinos | 2 |
| `default_model` | Modelo habitual y confianza mínima 0, perfil rechazado por calidad | 2 |

El último caso devolvía 125. Ahora produce los informes y el rechazo científico de Python. En `accepted` la media y el máximo de ΔE00 fueron 2,55749 y 4,98226 en Windows, y 2,55605 y 4,98209 en Ubuntu. En `inconclusive` y `damaged_holdout` el comportamiento de referencia permite el lote y registra `validation_status=not_validated`. Ningún resultado acredita una carta física ni valida un uso pericial.

## Diferencias que siguen computando

- **Perfilado.** En las ejecuciones independientes varían instantes de creación, datos firmados, firmas, huellas del manifiesto y campos asociados en consola y en el registro lateral. En Windows el proceso auxiliar de Python también emite en `mixed` un aviso de Matplotlib. El control ejecuta de nuevo la referencia con los instantes de la operación nativa, después de comprobar que caen dentro del intervalo de ejecución. Usa la función de consola de Python con sus flujos capturados. Puede no recoger avisos de inicio de procesos auxiliares. Ninguna salida guardada se reescribe ni se excluye del contraste directo. [Windows](results/Windows/auto.json) · [Linux](results/Linux/auto.json)
- **Consola general.** En [Windows](results/Windows/paths.json) difieren `metadata`, `cgats`, `generic`, `parallel` y `batch-nef`. En [Ubuntu](results/Linux/paths.json) difieren `tune-performance`, `metadata`, `cgats` y `batch-nef`. Intervienen atributos de archivo, memoria disponible, tiempos, firmas y avisos. Los recuentos pueden cambiar si dos ejecuciones coinciden en el mismo segundo. Se volvieron a comparar los métodos de LibRaw disponibles y los controles de metadatos, CGATS y Proof en [Windows](results/Windows/controls.json) y [Ubuntu](results/Linux/controls.json).
- **C2PA.** La petición de lote con C2PA predeterminado sigue devolviendo 125 sin crear salidas. Se comprobó aparte de los 28 recorridos principales. La firma Proof se verifica por separado. Las 14 baterías incluyen dos comprobaciones de derivación deliberada en metadatos. Los 11.942 casos registrados de 18 unidades siguen coincidiendo al revisar sus registros locales. El inventario automático mantiene [1.288 entradas en Windows](results/Windows/obligations.json) y [1.289 en Linux](results/Linux/obligations.json) sin cobertura reconocida, con cero exenciones.
- **Alcance.** Se midieron salidas con dos trabajadores solicitados, queda por equiparar la planificación de las capturas y el uso de `--cache-dir`. Si un destino de sesión contiene datos distintos, la publicación nativa evita reemplazarlos y puede devolver 125. Pendientes las pruebas con cartas reales, la diferencia MTF, los controles y el diseño de las tres pestañas, Linux de escritorio, macOS y los instaladores. La [referencia visual anterior](../migration/results/Windows/comparacion.png) sigue siendo parcial.

## Compilaciones locales

[Windows ZIP](../target/probraw-0.4.4-rust-windows-x64-_8mqxwil.zip) · [Linux en WSL2 TAR.GZ](../target/probraw-0.4.4-rust-wsl2-linux-x64-jt3zcnrj.tar.gz) · [Fuentes y verificaciones ZIP](../target/probraw-0.4.4-rust-fuentes-_8mqxwil.zip) · [SHA-256 de los fuentes](../target/probraw-0.4.4-rust-fuentes-_8mqxwil.zip.sha256)

Los paquetes requieren las dependencias locales indicadas en la [guía de compilación](../README.md). Windows incluye 29 ficheros y el manifiesto, Linux incluye los dos ejecutables y el manifiesto. Pueden depender de las rutas de compilación. La consola conserva el retorno a Python para combinaciones pendientes salvo con `PROBRAW_NATIVE_ONLY=1`. El escritorio impone esa variable. Los lanzadores originales siguen disponibles. Esta entrega queda en local, sin instalación ni publicación.
