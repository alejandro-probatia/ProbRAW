# ProbRAW · Trazabilidad del revelado RAW

16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Paquetes](../README.md) · [Comparador de las tres pestañas](../target/motor-ipg2r8zp/ProbRAW-comparacion.html) · [Calibración](../target/motor-ipg2r8zp/ProbRAW-calibracion.html) · [Ventanas compactas](../target/motor-ipg2r8zp/ProbRAW-compacto.html) · [Huellas SHA-256](paquetes.sha256)

**Resultado.** El NEF de prueba conserva su auditoría de cámara. En Windows las nuevas salidas documentan qué motor recuperó la matriz de cámara. La comprobación de ese dato abarca el revelado individual, la reutilización de caché, los lotes, el historial de cada archivo y las firmas. La equivalencia estricta continúa abierta. La validación de macOS se aplaza y queda fuera de las cifras.

## Problema y corrección

El [ensayo anterior de color](../color_nef/RESULTADO.md) reprodujo un fallo de la beta en Windows. Para este NEF, LibRaw 0.18.7 carecía de una matriz de cámara útil y la salida ProPhoto lineal coincidía con los datos de cámara. Rust ya recuperaba la calibración con LibRaw 0.22.2. En la [compilación anterior](results/windows/previa.json) la conversión era correcta, pero el inventario de compatibilidad seguía indicando la biblioteca antigua. Ni la receta ni ese inventario permiten deducir por sí solos qué motor intervino en cada operación.

En Windows se añade `libraw_execution` cuando se recupera la matriz. La clave contiene el motivo, las versiones del motor de interpolación, de la conversión y de los coeficientes, y el uso de caché. Si se solicita la auditoría lineal queda descrita por separado. Los informes anteriores se conservan sin reinterpretarlos.

| Operación comprobada | Interpolación y conversión de color | Coeficientes de cámara | Auditoría lineal |
| --- | --- | --- | --- |
| DCB con recuperación en Windows | 0.22.2 | 0.22.2 | 0.18.7 |
| AMaZE con recuperación en Windows | 0.18.7 | 0.22.2 | 0.18.7 |
| DCB en Ubuntu | 0.22.2 | 0.22.2 | 0.22.2 |

La prueba DNG de control y el decodificador ordinario de Ubuntu conservan el esquema previo. AMaZE en Ubuntu sigue declarando `missing_gpl3` con salida 2, igual que la referencia de esa plataforma.

Se separaron las entradas de caché de los espacios RGB estándar de Windows. La primera lectura de estos datos tras actualizar vuelve a calcular el color y reutiliza la auditoría de cámara. La segunda reutiliza ambos resultados. Los archivos anteriores de la caché no se borran expresamente. En Ubuntu las dos claves se conservan. La prueba parte de una caché creada por la compilación de [Color y calibración](../panel_icc/RESULTADO.md). En todos los casos las huellas de los dos TIFF se mantienen.

## Control del color y las firmas

- **Cámara.** En Windows, con AMaZE, el [TIFF de la beta](results/windows/camara-beta.json) de 274.498.784 bytes coincide por SHA-256 con la auditoría de Rust. Se usó rawpy 0.10.1 con LibRaw 0.18.7. Para DCB se repitió el ensayo con rawpy 0.28.0 y LibRaw 0.22.2 en un entorno separado. La [medición de Windows](results/windows/lineal.json) y la [medición de Ubuntu](results/linux/lineal.json) coinciden en mosaico, cámara y ProPhoto.
- **AMaZE.** Se obtuvo la matriz de los metadatos con LibRaw 0.22.2 y se calculó la transformación a partir de las muestras de cámara con [NumPy](conversion.py), sin utilizar el revelador de Rust para generar los valores esperados. En [cada espacio lineal](results/windows/conversion.json) se compararon 8288 × 5520 × 3 valores de 16 bits. En ProPhoto RGB, Adobe RGB y sRGB hubo cero diferencias, con un error máximo de cero. El ensayo comprueba la aritmética de la conversión con esos coeficientes. La exactitud física de la calibración y la generalización a otras cámaras requieren otras pruebas.
- **Lotes.** Las pruebas de [Windows](results/windows/recorridos.json) y [Ubuntu](results/linux/recorridos.json) usaron copias de un NEF y un DNG sintético con dos trabajadores. Se cotejaron el manifiesto, el historial, los ajustes de procesado y el contexto de Proof. En Windows se conservaron los registros de DCB al añadir los de AMaZE. Los seis Proof originales se verificaron con la clave pública. Cambiar o añadir únicamente los datos del motor en cada copia produjo seis rechazos con estado `failed` y salida 2.
- **Escritorio.** Se exportó antes y después de ampliar a tamaño real. En [Windows](results/windows/gui.json) y [Ubuntu](results/linux/gui.json) se verificaron Proof y C2PA. Se leyó una copia aislada de cada TIFF sin informes adyacentes. Los ajustes de revelado incrustados coincidieron con los de Proof, incluida la información del motor cuando procedía. Los píxeles coinciden entre los dos estados de cada sistema. Los bytes de los TIFF firmados difieren. Se conservaron ambas huellas. Se usó firma local, sin acreditar un sello de tiempo externo.

## Comparación directa con la beta

| Prueba | Windows | Ubuntu |
| --- | ---: | ---: |
| Unitarias de consola y escritorio superadas | 48 + 123 | 47 + 124 |
| Comparaciones exactas de consola | [86/91](results/windows/diferencias.json) | [87/91](results/linux/diferencias.json) |
| Códigos de salida y error estándar iguales | 91/91 | 91/91 |
| Ventanas completas idénticas a igual escala | 8/48 | 8/48 |
| Otras ventanas donde solo difiere el zoom | 9/48 | 9/48 |
| TIFF e informes iguales en ocho secuencias de selección | 26/26 y 22/22 | 26/26 y 22/22 |
| Imágenes internas y vistas iguales en selección | 60/60 y 59/60 | 60/60 y 59/60 |
| Ensayos directos de rendimiento idénticos | 15/39 | 2/39 |
| Lotes completos idénticos con relojes independientes | 0/24 | 5/24 |
| Lotes completos idénticos con fechas controladas | 24/24 | 24/24 |

Las cifras corresponden a conjuntos distintos. El control de fechas explica diferencias y se contabiliza por separado. Pasaron Clippy, 40 casos de compilación autónoma, 23 opciones de consola, los límites de las bibliotecas y 39 comprobaciones de política por sistema. En los lotes coincidieron los 128 TIFF de cada plataforma. La comparación histórica de 23 casos conserva siete diferencias. En el conjunto de 91 casos difieren los datos de instalación de C2PA, la medición y el guardado de la política de rendimiento, y la fecha de creación de la carta CGATS. Windows difiere también en el orden de parámetros de un manifiesto C2PA. El ensayo específico de recuperación de color y la adición del campo firmado se evalúan fuera de los 91 casos.

Se conservan las capturas de las tres pestañas. En las 48 ventanas por sistema el rectángulo de la imagen coincide con la beta. Fuera del panel derecho se mantienen las posiciones y los valores RGB de las discrepancias de la entrega anterior. En Ubuntu varió el recuento dentro del panel en cuatro ventanas, entre uno y siete píxeles. Las rutas visibles cambian entre ejecuciones. El [panel ICC](../panel_icc/RESULTADO.md) conserva 550 pasos visibles en once tamaños por sistema. La primera imagen de la galería de calibración corresponde a la beta, la referencia Rust anterior al reajuste se conserva y la última versión se volvió a medir. Hay 352 capturas de calibración, 56 compactas y 362 parejas generales, 160 idénticas. En selección sigue pendiente el paso «cambiar» de la serie 1. En el visor se verificaron 33 mediciones a tamaño real por plataforma.

En [cuatro selecciones tardías de Ubuntu](results/linux/repeticiones.json), la primera ocurrió durante la carga y las otras tres al terminar. La foto seleccionada coincidió en las cuatro. Se completaron [dos](results/linux/deb1/result.json) [ciclos](results/linux/deb2/result.json) de instalación, reinstalación, retirada y purga en un entorno aislado con X11 privado, preservando los datos de prueba. Se verificaron 223 archivos y enlaces. Con Ctrl+R, Sesión y Cola coinciden. En Ajustar difieren 149.628 y 149.627 píxeles dentro del panel derecho y el comparador devuelve 1. En Windows se verificaron la extracción y el contenido del instalador. Quedan pendientes la instalación interactiva de Windows y la observación en pantalla física.

## Comprobación reproducible

Extraer las [fuentes y registros](../target/probraw-0.4.4-rust-fuentes-ipg2r8zp.zip). Desde la raíz usar Python 3.12 con Pillow y sin optimizaciones. Para comprobar la distribución, reunir los siete elementos de [paquetes.sha256](paquetes.sha256) en `rust/target/motor-ipg2r8zp`.

```text
python rust/motor_raw/comprobar.py
python rust/motor_raw/comprobar.py --packages
python rust/motor_raw/comprobar.py --strict
```

Las dos primeras órdenes deben devolver 0. La tercera mantiene la salida 1 por las diferencias pendientes. Rust Anything conserva el inventario de 1306 identificadores. El inventario identifica las obligaciones de migración y no mide su aceptación. Siguiendo Craft Anything, se conservan el caso que reproduce el defecto, los cambios, el contraste independiente y los límites de la evidencia.

Para repetir el procesamiento preparar [Qt y los paquetes](../distribucion/REPRODUCIR.md), [el entorno de pruebas y el NEF local](../reducida/RESULTADO.md#comprobación-reproducible) y la [referencia de color](../color_nef/RESULTADO.md#comprobación-reproducible). El RAW privado, las claves y los entornos de desarrollo quedan excluidos de las fuentes. Usar un directorio privado nuevo `PRUEBA` en una ruta ASCII, definir `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con rutas absolutas y sustituir `CLI_ANTERIOR` por la consola extraída de la entrega de Color y calibración. Usar `PROBRAW_NATIVE_ONLY=1`, `QT_QPA_PLATFORM=offscreen`, `ICC_DETERMINISTIC=1`, `PROBRAW_QA_VISOR=1`, `PYTHONPATH=src` y `C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp`. Las pruebas requieren el entorno de la beta con psutil. No se envían imágenes ni claves a servicios externos.

```text
python rust/motor_raw/recorridos.py CLI_ANTERIOR PRUEBA/recorridos.json
python rust/reducida/compilar.py
python rust/motor_raw/escritorio.py PRUEBA/gui
```

En Windows, ejecutar además las dos órdenes siguientes en el entorno original de la beta. Para reconstruir el registro previo, repetir únicamente la primera con la consola anterior en `PROBRAW_NATIVE_CLI` y un directorio distinto. El cálculo comprueba las huellas de las bibliotecas antes de consultar los metadatos. La [guía de calibración](../panel_icc/RESULTADO.md#comprobación-reproducible) describe los demás controles de escritorio e instalación.

```text
python rust/motor_raw/conversion.py PRUEBA/matrix
python rust/motor_raw/beta.py PRUEBA/matrix
```

La aceptación de las mejoras de la beta, de los cambios de informes y del diseño sigue pendiente. Las pruebas de ejecución autónoma usan los binarios de Rust y sus dependencias nativas, incluido el adaptador de Qt en C++. Python se conserva como referencia y como herramienta de prueba.
