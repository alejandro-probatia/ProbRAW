# ProbRAW · Recuperación de sesiones y fidelidad del visor

17 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Comparar las fotos](comparar.html) · [Comparar las tres pestañas](../target/restauracion-2tvzd7im/ProbRAW-comparacion.html) · [Aplicación, instaladores y fuentes](../README.md) · [Huellas SHA-256](paquetes.sha256) · [Diferencias abiertas](../HANDOFF.md)

**El orden de apertura ya no altera el brillo de la fotografía en el ensayo.** Con dos recetas distintas para la misma señal RAW, el Rust anterior mostraba 345.600 píxeles diferentes sobre 345.600 al llegar a la segunda toma desde la primera en lugar de abrirla directamente. Con la corrección coinciden todos. El problema afectaba al visor y podía inducir al usuario a compensar un brillo que ya se aplicaba correctamente al TIFF.

La beta sigue siendo la referencia de comparación. Para detectar sus fallos contrastamos cada caso con una segunda prueba independiente del resultado que queremos explicar. Se mantienen los registros de las versiones anteriores, los [contratos de Rust Anything y la adaptación de Craft Anything](../migration/RESULTADO.md) y las [reglas de revisión](../RULES.md). El alcance de esta entrega se limita a Windows y Linux. La validación de macOS se ha aplazado y queda fuera de todos los recuentos.

## Qué se ha corregido

| Prueba | Problema observado | Comprobación tras el cambio |
| --- | --- | --- |
| Navegar entre fotos | La vista anticipada de la segunda foto se preparaba con el brillo 1 de la primera. Una clave parcial la daba por buena aunque la segunda receta pidiera 0,35. | La [caché RAW](../desktop/src/editor/cache.rs) usa el contenido del original, la extensión, la consola y todos los ajustes de la receta lineal que recibe el revelador. La apertura directa y dos visitas desde la primera foto coinciden. Se han constatado aciertos de caché al volver. |
| Leer una receta antigua | La mochila de ICCRAW con unos expresados como texto daba un TIFF distinto del obtenido con valores numéricos. | El [lector de canales compartido](../shared/white_balance.rs) reconoce ambas representaciones. Con salida estándar y sin ICC de cámara, el [editor y la cola](../desktop/src/photo/queue.rs) aplican el balance de cámara al balance fijo unitario, como en Python. Un balance fijo distinto de uno conserva sus canales. |
| Cargar un balance automático | La ayuda de Rust indicaba «Balance fijo». La beta sustituía ambos alias por el balance de cámara al recuperar las fotos de la serie. | El [editor](../desktop/src/editor.rs) indica «Balance automático de LibRaw». Se preservan los alias. Al cargar las recetas de perfilado se muestra una sola advertencia. La vista y el TIFF de ambos alias coinciden con la receta de control que usa `auto` en Python y en Rust. |
| Rechazar una receta dañada | Cinco multiplicadores, los cuatro primeros iguales a uno, se convertían en un balance de cámara sin advertencia. | Se exige el mismo número de canales que en consola. La prueba registra el error en el historial, conserva la selección y los píxeles de la foto anterior, comprueba que no se han escrito ajustes y abre la siguiente foto válida. |
| Recuperar una edición | Se ensaya un balance fijo de 1,3, 1 y 1,1 en tres canales. | Deshacer restaura los píxeles anteriores. Rehacer, cambiar de foto, volver y reabrir el proyecto en otro proceso conservan los nuevos valores y píxeles. Las recetas externas temporales no sustituyen los ajustes guardados. |
| Usar una ruta con tilde | En la beta de Windows el mismo DNG funciona en «Sesion» y falla en «Sesión» con `Input/output error` de LibRaw/rawpy. | Rust ya admitía la ruta. En ambos sistemas, la versión actual abre la foto y genera el mismo TIFF por cualquiera de las dos rutas. Se verifica la firma con el original. |

## Resultados del escritorio

Se han ejecutado en cada sistema 40 pasos de navegación, apertura, edición, recuperación y exportación, dos con la receta automática de control, dos en la ruta acentuada y tres con una receta inválida. Los 47 pasos incluyen controles específicos de Rust. La comparación con la beta se limita a los pasos compartidos. Los [registros de Windows](results/windows/sesion.json) y [Ubuntu](results/linux/sesion.json) incluyen las huellas de los píxeles, los TIFF y los informes Proof. No se distribuyen identidades privadas ni las sesiones temporales.

| Serie de ocho exportaciones | Windows | Ubuntu |
| --- | ---: | ---: |
| Vistas idénticas a la beta antes de exportar | 5/8 | 5/8 |
| TIFF idénticos a la beta, byte por byte | 6/8 | 6/8 |
| Informes Proof idénticos a la beta, byte por byte | 0/8 | 0/8 |
| Firmas verificadas de la serie, el control automático y la carpeta con tilde en Rust | 10/10 | 10/10 |

El [comparador de sesiones](comparar.html) contiene las vistas reales de cinco casos por plataforma. Las cuatro imágenes de cada caso corresponden a Python, al Rust anterior, al Rust actual y al control. El caso 02 compara las vistas al navegar. En la beta, la serie precargada muestra el brillo de la primera foto incluso cuando se vuelve a abrir la segunda desde la misma caché. El control abre directamente la segunda foto en Rust. El TIFF 02 de las tres versiones coincide y difiere del 01. En 05 y 06 cambia el balance aplicado por la beta. Los TIFF de Rust coinciden con los producidos por ambas aplicaciones al escribir el modo canónico. Los informes también difieren en los parámetros de la receta y la huella del TIFF en estos dos casos.

La comparación directa conserva fechas, rutas, identidades de prueba, huellas y firmas. Se validó cada pareja de TIFF y Proof con `verify-proof` y el DNG correspondiente. Las firmas de las pruebas utilizan identidades locales desechables. No acreditan la identidad profesional del firmante. Las diferencias por campo figuran en `comparison` en los dos registros. Siguen pendientes de revisión el cambio de brillo visible, el tratamiento de los dos alias, el rechazo de la lista malformada, la ruta con tilde y los informes.

## Comprobación con una fotografía de cámara

Se ha repetido el cambio de brillo con el NEF de 53.979.691 bytes del proyecto. Se han utilizado dos copias del mismo original y dos recetas distintas. La prueba compara los 45.749.760 píxeles RGB de cada vista y verifica la huella del NEF y sus copias después de cada recorrido. En [Windows](results/windows/nef.json) y [Ubuntu](results/linux/nef.json) la primera y la tercera selección coinciden entre sí. La segunda, la cuarta y la apertura directa en un nuevo proceso dan la misma imagen entre sí y una distinta de la anterior. El TIFF RGB de 8.288 × 5.520 con 16 bits por canal conserva el brillo 0,35 en el registro de la receta y su firma se verifica frente a la copia del NEF.

En la comparación entre sistemas coinciden los 45.749.760 píxeles RGB de 16 bits. La diferencia máxima de los 137.249.280 valores de canal es cero. Los TIFF completos tienen distinta huella. Al comparar los valores de las 15 etiquetas TIFF solo difieren el perfil ICC incrustado (34675, 2.748 bytes en Windows y 2.948 en Ubuntu) y la posición de los datos de imagen (273). Las huellas RGB del visor también difieren entre sistemas. Estas medidas no establecen una equivalencia de color entre los dos perfiles.

Este ensayo de Rust abarca un archivo real. Se cuenta por separado de los 47 pasos sintéticos, de las dos pruebas de integración de Rust y del contraste directo con Python. Los registros conservan las huellas y las dimensiones. La fotografía, las vistas y el TIFF quedan fuera de la entrega.

## Pruebas de regresión

| Control | Windows | Ubuntu |
| --- | ---: | ---: |
| Rust en consola y escritorio, incluidas dos pruebas con NEF | 64 + 132 + 2 | 65 + 133 + 2 |
| Casos de consola idénticos en todos los resultados | 86/91 | 87/91 |
| Recetas idénticas a la beta en todas las salidas | 16/31 | 16/31 |
| Revelados válidos de la serie de recetas con TIFF final y de auditoría idénticos | 20/20 | 20/20 |
| Lotes válidos con TIFF idénticos y Proof verificado | 8/8 | 8/8 |
| Lotes inválidos rechazados sin generar ficheros | 3/3 | 3/3 |
| Controles con posición y tamaño idénticos a la misma escala | 20/25 | 20/25 |
| Vistas del área de imagen sin diferencias en la serie general de diseño | 48/48 | 48/48 |
| Ventanas completas idénticas en esa serie | 8/48 | 8/48 |

Las cifras de la serie general de diseño y las de la nueva prueba de ocho fotografías corresponden a ensayos distintos. Los cinco controles con diferencias son la ruta de la receta, la calidad de bordes, el método de demosaico, el enfoque y el tamaño de píxel MTF. Se mantienen los cambios de espacio para evitar recortes. El [comparador del escritorio](../target/restauracion-2tvzd7im/ProbRAW-comparacion.html) conserva las 96 parejas. La aceptación del aspecto sigue abierta.

En la serie de 91 casos difieren el diagnóstico C2PA, los informes de optimización, su escritura y la fecha del CGATS. Windows añade la extracción de metadatos firmados. Se reproducen las [15 diferencias de la serie anterior de balance](../cotejo/RESULTADO.md#recetas-de-revelado) y el conjunto de 31 resultados de la consola Rust permanece idéntico a la compilación anterior de Rust en la nueva ejecución. Los diagnósticos directos siguen disponibles para [Windows](results/windows/actual.json) y [Ubuntu](results/linux/actual.json). Las dos compilaciones autónomas pasaron las pruebas de funcionamiento sin intérprete Python. El módulo opcional AMaZE sigue sin estar disponible en el entorno Ubuntu ensayado.

La verificación de Windows compara el contenido del ZIP, los 695 archivos registrados y el bloque de datos del instalador reconstruido. Falta la instalación interactiva en un Windows limpio. El paquete de Ubuntu incluye 221 archivos registrados. Se probaron dos ciclos aislados de instalación, reinstalación, retirada, instalación y purga con dpkg. El estado del anfitrión permaneció intacto. Son paquetes locales de prueba, sin publicación.

## Comprobación reproducible

Ejecutar desde la raíz del proyecto con Python 3.12 para las pruebas. La comprobación de paquetes requiere los ocho archivos de la [lista de huellas](paquetes.sha256) en `rust/target/restauracion-2tvzd7im`. El archivo de fuentes incluye los informes, las pruebas y el comparador de sesiones. Los paquetes binarios y los comparadores del directorio de distribución se verifican aparte.

```text
python rust/restauracion/comprobar.py --packages
python rust/restauracion/comprobar.py --strict
python rust/restauracion/galeria.py
```

La primera orden debe devolver 0. La segunda devuelve 1 mientras existan las diferencias registradas. La tercera recalcula la huella de las 40 imágenes del comparador. La comprobación estricta nunca concede aceptación automática por tratarse de un defecto de la beta.

Para compilar y repetir las pruebas usar los requisitos de [construcción del escritorio](../desktop/README.md), los perfiles ICC y el NEF de las dos pruebas de integración. Preparar un entorno privado de pruebas con `QT_QPA_PLATFORM=offscreen`, `PROBRAW_NATIVE_ONLY=1`, `ICC_DETERMINISTIC=1`, `PYTHONPATH` apuntando al directorio `src`, y las variables de biblioteca y Qt descritas en la [guía de la revisión de unidades](../unidades/RESULTADO.md#comprobación-reproducible). En Linux añadir `--bundle-qt` a la construcción del paquete local.

```text
cargo test --offline --locked --manifest-path rust/app/Cargo.toml --release --features standalone --bin probraw-local
cargo test --offline --locked --manifest-path rust/desktop/Cargo.toml --release --features standalone
cargo test --offline --locked --manifest-path rust/desktop/Cargo.toml --release --features standalone -- --ignored --test-threads=1
python rust/build_local.py --standalone
python rust/manual_nativo/paquete.py LOCAL PAQUETE
python rust/distribucion/probar.py PAQUETE EXTRACCION
```

Se ejecutaron también el control de formato y Clippy con `-D warnings`. LOCAL es la carpeta indicada por `build_local.py`. PAQUETE y EXTRACCION son carpetas nuevas. Para las 91 pruebas de consola, las 31 recetas, los 11 lotes, la comparación gráfica y los instaladores, seguir la [secuencia de la fase anterior](../cotejo/RESULTADO.md#comprobación-reproducible) con la consola de aquella entrega como ANTERIOR y la nueva como ACTUAL.

El [controlador de Qt](dialog.inc) se inserta exclusivamente en una copia temporal del código de escritorio. No se incorpora al programa distribuido. El controlador ejecuta los controles y sus acciones en memoria. El [comparador de Python](referencia.py) abre la ventana real de la beta con Qt sin pantalla. El [generador](recorrido.py) crea nueve copias de la misma carta de 720 × 480, asigna los valores `AsShotNeutral` de 2/3, 1 y 4/5 y escribe ajustes con los sufijos de ProbRAW, NexoRAW e ICCRAW. Cada invocación usa un nuevo directorio de prueba y una identidad local.

Para repetir la línea base, en la [revisión anterior](../cotejo/RESULTADO.md) usar el archivo de fuentes de `cotejo-jp0v3ln2` con una copia de la carpeta `rust/restauracion` de esta entrega. Definir `PROBRAW_NATIVE_CLI` con la ruta absoluta a la consola de la versión ensayada. BASE es un directorio de trabajo privado con ruta absoluta y sin tildes. Ejecutar las dos primeras líneas con las fuentes y la consola anteriores y el resto con las actuales. CONSOLA es la ruta absoluta al ejecutable actual. En Linux se requieren las bibliotecas Qt de la distribución ensayada.

```text
python rust/restauracion/compilar.py BASE/anterior
python rust/restauracion/recorrido.py BASE/prevC BASE/anterior rust
python rust/restauracion/compilar.py BASE/controlador
python rust/restauracion/recorrido.py BASE/postC BASE/controlador rust
python rust/restauracion/recorrido.py BASE/betaC BASE/controlador python
python rust/restauracion/recorrido.py BASE/betaU BASE/controlador python unicode
python rust/restauracion/recorrido.py BASE/postU BASE/controlador rust unicode
python rust/restauracion/recorrido.py BASE/betaControl BASE/controlador python canonical
python rust/restauracion/recorrido.py BASE/postControl BASE/controlador rust canonical
python rust/restauracion/recorrido.py BASE/postE BASE/controlador rust invalid
python rust/restauracion/verificar_sesion.py BASE BASE/sesion.json CONSOLA
```

El [verificador de sesión](verificar_sesion.py) calcula los resúmenes a partir de las salidas físicas y ejecuta la verificación de cada firma. Para reconstruir el comparador en una copia de trabajo, colocar los datos de Windows en BASE y los de Ubuntu en `BASE/ubuntu`, copiar cada `sesion.json` al directorio de resultados de su sistema y ejecutar `python rust/restauracion/galeria.py BASE`. Las fechas, rutas, identidades y firmas serán propias de cada ejecución.

Para el [ensayo NEF](nef.py), disponer del original de prueba en `testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF` con la huella indicada en el registro de la plataforma. El archivo de fuentes no incluye ese original. El control de integridad lee los registros guardados y no necesita la fotografía. Para repetir la operación sobre nuevas copias utilizar el mismo entorno y controlador de Qt de la serie anterior. El directorio BASE/nef debe estar libre.

```text
python rust/restauracion/nef.py BASE/nef BASE/controlador BASE/nef.json
```
