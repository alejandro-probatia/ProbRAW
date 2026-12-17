# Repetir un perfilado sin perder las mediciones anteriores

**17 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2**

[Paquetes](../README.md) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-reperfilado-ig31wujv.zip) · [Huellas](paquetes.sha256) · [Comparar las tres pestañas](../target/reperfilado-ig31wujv/ProbRAW-comparacion.html) · [Revisión anterior](../rutas/RESULTADO.md)

La consola anterior terminaba con el código 125 en 31 de los 34 casos de perfilado ensayados. La nueva resuelve los 34 por sí misma. En cada sistema ha producido 14 resultados válidos y 20 errores concretos. Los 14 TIFF finales y sus 14 perfiles ICC coinciden byte a byte con los de la beta ejecutada en el mismo sistema. Siguen existiendo diferencias en archivos, diagnósticos, color entre sistemas y diseño. **La equivalencia estricta sigue abierta.** La validación de macOS queda aplazada y fuera de estos recuentos.

## Qué cambia en el uso

* `auto-profile-batch` permite repetir el perfilado tras sustituir una captura de entrenamiento o validación, cambiar de receta o ajustar el nivel de artefactos. También se probaron dos trabajadores, rutas personalizadas, valores numéricos entre comillas y los dos nombres de la referencia ColorChecker incluida. Un archivo local con ese nombre tiene prioridad, incluso cuando contiene errores.
* Antes de publicar, [la consola](../app/src/workflow/outputs.rs) comprueba los archivos de entrada y salida, los enlaces al mismo archivo y los datos anteriores. [El registro local](../app/src/workflow/record.rs) en `PROBRAW_HOME/measurements` asocia el directorio de trabajo y el ICC con huellas SHA-256 de rutas y contenidos. Se conservan las entradas de una pasada completa al hacer una mínima. No contiene las fotografías ni los nombres en claro. Es un registro local de comprobación, sin firma.
* Ante una sesión coherente de la beta o del Rust anterior sin ese registro, si cambian los datos de trabajo, se usa una subcarpeta numerada libre. En ambos ensayos `probraw_v002` ya contenía un archivo y se utilizó `probraw_v003`. La siguiente ejecución reutilizó esa versión. Se conservan las mediciones anteriores. Los informes de sesión y el perfil de uso actual se actualizan. Las rutas externas personalizadas ocupadas por archivos sin identificar requieren elegir otro destino.
* Quedan por revisar estas decisiones, incluido el rechazo de conflictos con código 2. Se verifica el contenido antes de sustituirlo y se prepara la publicación en archivos temporales. Las pruebas no cubren cortes de energía, volúmenes sin espacio, modificación concurrente de los destinos o todos los cambios de permisos durante la publicación.

## Comprobación funcional

[34 casos en Windows](results/windows/reperfilado.json) · [34 casos en Ubuntu](results/linux/reperfilado.json) · [Reproductor](probar.py)

Cada caso usa copias de las mismas entradas sintéticas y compara la consola anterior, la beta y la consola actual. Hay 16 casos nuevos y 18 con una sesión anterior. Cuatro se repiten de nuevo. El programa guarda las huellas de los flujos sin normalizar y coteja los archivos creados o modificados, los directorios, el perfil publicado y los campos de los informes. Verifica cada Proof contra su TIFF y su fuente. Las comprobaciones de originales y firmas son independientes del resultado de la beta.

| Indicador de la serie de 34 | Windows | Ubuntu |
| --- | ---: | ---: |
| Código 125 antes de esta revisión | 31 | 31 |
| Código 125 después | 0 | 0 |
| Código final igual a Python | 27 | 27 |
| Salida estándar idéntica | 15 | 20 |
| Salida de error idéntica | 26 | 27 |
| Caso completo idéntico, incluidos archivos y firmas | 13 | 14 |
| TIFF finales idénticos entre los casos con éxito común | 14/14 | 14/14 |
| ICC idénticos en esos casos | 14/14 | 14/14 |
| Archivos idénticos en el directorio de mediciones activo | 305/307 | 305/307 |
| Verificaciones de Proof satisfactorias, contando preparaciones, controles y repeticiones | 58 | 58 |

Los 307 archivos incluyen los que permanecen en la carpeta tras la pasada mínima. En dos `development_profile.json` cambian las rutas de las recetas de perfilado y revelado al versionar una sesión antigua. En la prueba mínima se escribieron o modificaron 18 archivos y en la completa, 24. Se verificaron 124 huellas por sistema de TIFF, auditorías lineales, Proof y manifiestos en los 18 casos con historial, incluidas las nuevas versiones.

### Decisiones para revisar

| Situación | Observación de la beta | Comportamiento de Rust |
| --- | --- | --- |
| Muestras, informe de validación o ICC modificado externamente, tres casos | Termina con éxito y reemplaza el archivo | Detiene la operación antes de publicar |
| Receta de salida dirigida al original o a un enlace físico suyo, dos casos | Cambia la receta de entrada | Conserva la entrada y el enlace |
| Receta y muestras en el mismo destino | Admite la colisión | Pide destinos distintos |
| Registro local ilegible | La beta desconoce el registro | Detiene la operación para evitar sustituciones sin comprobar |
| Un directorio ocupa el destino de la receta | Código 2 con seis archivos parciales | Mismo mensaje y código, sin archivos parciales |
| Falta el directorio de imágenes de destino | Conserva el perfil y sus mediciones | Mismo código 2 y 25 archivos de perfilado, sin TIFF de salida |
| Umbral más estricto sobre una sesión válida | Publica la evaluación de rechazo | Mismo resultado, se actualizan tres informes |

En los siete conflictos de las cuatro primeras filas la beta termina con 0. Rust devuelve 2 sin crear archivos o directorios en la sesión y sin modificar los existentes. La prueba de registro corrupto es específica de la nueva versión. Con una captura dañada se conserva el resultado anterior.

### Separación de horas y datos

[Control de Windows](results/windows/control.json) · [Control de Ubuntu](results/linux/control.json) · [Código](control.py)

En una serie separada se repitieron los 14 éxitos por sistema. Se proporcionó exclusivamente al proceso Python la hora real observada en el perfil y la firma de Rust. Se mantuvieron intactas las comparaciones directas. Coincidieron los 14 Proof y las 14 imágenes. Los cinco casos nuevos fueron idénticos. En siete repeticiones solo se añadió una copia exacta del manifiesto previo. En los dos casos históricos también se conservó el manifiesto y cambiaron las rutas de trabajo. En Windows el proceso Python con trabajadores paralelos había emitido además una advertencia de su entorno durante el cotejo directo.

La [batería independiente](../validation/auto.py) comprueba 16 recorridos por sistema, incluidos rechazos, caducidad, captura dañada, validación, destinos RAW y modelo predeterminado. Se obtuvieron los resultados previstos en 16 de 16 y se verificaron nueve Proof por sistema. En el cotejo directo coincidieron por completo [2 de 16 en Windows](results/windows/auto.json) y [7 de 16 en Ubuntu](results/linux/auto.json). Con horas compartidas coincidieron los 16 en ambos sistemas. No se contabilizan esos controles como coincidencias directas.

## Color entre sistemas

[Comparación de los 14 pares](results/sistemas.json) · [Tablas de Windows](results/windows/tables.json) · [Tablas de Ubuntu](results/linux/tables.json)

Los 14 destinos TIFF de esta serie son imágenes sintéticas de 24 × 16 con tres canales de 16 bits. Entre Windows y Ubuntu coinciden las 384 posiciones RGB en los 14 pares. Los 14 archivos difieren. El perfil incrustado en cada TIFF es exactamente el ICC generado en su sistema, y estos perfiles difieren entre sistemas. La igualdad de muestras RGB por sí sola no acredita el mismo color.

Hay tres perfiles distintos en cada serie de 14. Se extrajeron las seis tablas originales de la etiqueta `targ`, y se pasaron las mismas seis secuencias de bytes dos veces a cada `colprof` distribuido, fuera de ProbRAW. Los registros identifican los ejecutables por SHA-256. Las filas de medición de cada pareja se igualan al separar la fecha de creación y los finales de línea. Se utilizaron las tablas originales sin modificar para las 24 ejecuciones.

* Las dos repeticiones de cada entrada producen las mismas etiquetas en su plataforma. Con la tabla local se reproducen todas las etiquetas del perfil original. Se registraron además las huellas completas, que incluyen la cabecera.
* Al cruzar una tabla idéntica entre ambos ejecutables se mantienen diferencias en el punto blanco y en uno o más componentes de la matriz XYZ. En un perfil cambia también el punto negro. La diferencia máxima observada en los componentes comparados fue de 43 unidades de punto fijo sobre 65.536. El ensayo localiza la discrepancia en el cálculo con los ejecutables de Argyll y sus entornos. No permite atribuirla a una opción de compilación concreta ni fijar una tolerancia aceptable.

El [ensayo anterior de cinco revelados RAW en ProPhoto](../rutas/RESULTADO.md) usaba otras entradas y otro recorrido. Sus 142.905 posiciones distintas siguen documentadas de forma separada.

## Regresiones y diseño

| Comprobación | Windows | Ubuntu |
| --- | ---: | ---: |
| Pruebas Rust de consola aprobadas, incluidas las de integración | [82](results/windows/consola.json) | [83](results/linux/consola.json) |
| Pruebas de cartas aprobadas | 5 | 5 |
| Pruebas de escritorio aprobadas | [134](results/windows/escritorio.json) | [136](results/linux/escritorio.json) |
| Casos generales de consola idénticos a la beta | [86/91](results/windows/actual.json) | [87/91](results/linux/actual.json) |
| Recetas idénticas a la beta | [16/31](results/windows/recetas.json) | [16/31](results/linux/recetas.json) |
| Pares de TIFF idénticos de las recetas que se revelan | 20/20 | 20/20 |
| Lotes con firma verificada y rechazos sin escritura | [8 y 3](results/windows/lotes.json) | [8 y 3](results/linux/lotes.json) |
| Posición y tamaño iguales a Python por tamaño de ventana | [20/25](results/windows/visual.json) | [20/25](results/linux/visual.json) |
| Ventanas completas idénticas a Python | 8/48 | 8/48 |
| Capturas idénticas a la entrega Rust anterior, incluidas las compactas | [37/48](results/windows/parejas.json) | [39/48](results/linux/parejas.json) |

Las 40 comparaciones del ejecutable autónomo, ocho grupos de exportación de cuatro archivos, seis sesiones y 23 opciones pasaron en ambos sistemas. Los registros incluyen [Windows](results/windows/autonomia.json) y [Ubuntu](results/linux/autonomia.json). Se comprobaron formato y Clippy. Una prueba de consola y dos de escritorio por sistema quedaron excluidas de la ejecución ordinaria con NEF privados. La serie de 91 mantiene las diferencias en el diagnóstico C2PA, los dos recorridos de ajuste de rendimiento, la fecha de CGATS y, solo en Windows, los metadatos firmados. Las 31 recetas conservan los resultados del Rust anterior.

La comparación principal cubre las tres pestañas a escala 1 con doce vistas por tamaño. Las peticiones de 1800 × 1020 y 1440 × 900 se conservaron. Las de 1366 × 768 y 1280 × 700 se compararon a la misma altura efectiva en ambas aplicaciones, 890 en Windows y 858 en Ubuntu. Coinciden las zonas del visor. Difieren los controles de paso de píxel MTF, algoritmo y calidad de interpolación, nitidez y ruta de receta. También siguen las 17 diferencias de lectura Lab por tamaño. En esta serie coincidió la posición del árbol de directorios. En la anterior dependía de cómo se partía la ruta visible de la beta en Windows.

Las 25 posiciones de Rust coinciden con las de su versión anterior. Las variaciones entre capturas de Rust se concentran en la tira de miniaturas y la barra de estado. Se comprobaron los límites en [Windows](results/windows/areas.json) y [Ubuntu](results/linux/areas.json). Las capturas del [comparador principal](../target/reperfilado-ig31wujv/ProbRAW-comparacion.html) son de esta entrega. Los comparadores de detalle de ICC, controles y tamaños compactos conservan las series anteriores.

Se verificaron los contenidos del ZIP, TAR.GZ y DEB. En [Windows](results/windows/instalador.json) se reprodujo el bloque de datos del instalador a partir del ZIP. En Ubuntu se realizaron [dos](results/linux/deb1/result.json) [ciclos](results/linux/deb2/result.json) de instalación, retirada, reinstalación y purga en entornos aislados. Coincide el área central del diálogo de teclado en las tres pestañas bajo X11. En Ajustar difiere parte del fondo. Faltan la instalación en Windows limpio, el escritorio Linux físico, pantallas y escalados reales y la aceptación visual e interactiva. Ningún instalador modificó el sistema anfitrión.

## Comprobación reproducible

Desde la raíz de la extracción, colocar los ocho archivos del [manifiesto](paquetes.sha256) en `rust/target/reperfilado-ig31wujv/`. El verificador comprueba las huellas de fuentes, registros y artefactos, las comparaciones por campo y los controles de conservación. El modo estricto debe terminar con 1 mientras haya diferencias. Los informes anteriores se verifican con su propia versión de fuentes.

```text
python rust/verify_units.py --sources
python rust/reperfilado/comprobar.py --packages
python rust/reperfilado/comprobar.py --strict
```

Para generar registros nuevos, seguir el [entorno de desarrollo](../restauracion/RESULTADO.md#comprobación-reproducible). Usar rutas absolutas, entornos privados de pruebas y directorios nuevos para cada salida. Definir `PYTHONPATH` en `src`, `QT_QPA_PLATFORM=offscreen`, `PROBRAW_NATIVE_ONLY=1`, `ICC_DETERMINISTIC=1` y `C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp`. Las claves, la caché y la configuración de laboratorio deben quedar separadas de las de uso habitual. Para las pruebas de integración de Windows se necesitan las DLL de RAW y OpenMP de la compilación nativa junto al ejecutable de prueba.

```text
cargo fmt --manifest-path rust/app/Cargo.toml -- --check
cargo test --offline --locked --manifest-path rust/app/Cargo.toml --release --features standalone
cargo test --offline --locked --manifest-path rust/desktop/Cargo.toml --release --features standalone
cargo test --offline --locked --manifest-path rust/chart-rs/Cargo.toml --release
cargo clippy --offline --locked --manifest-path rust/app/Cargo.toml --release --features standalone -- -D warnings
cargo clippy --offline --locked --manifest-path rust/desktop/Cargo.toml --release --features standalone -- -D warnings
python rust/build_local.py --standalone
```

En Ubuntu añadir `--bundle-qt` a la compilación. Establecer `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con los dos ejecutables autónomos generados. ANTERIOR es la consola de [rutas](../rutas/RESULTADO.md), ACTUAL la de esta compilación. Los registros conservan ambas huellas. La comparación de consola general devuelve 1 cuando observa diferencias.

```text
python rust/reperfilado/probar.py ANTERIOR ACTUAL MEDICIONES
python rust/reperfilado/control.py ANTERIOR ACTUAL CONTROL
python rust/validation/auto.py INDEPENDIENTE
python rust/recorridos/material.py ACTUAL MATERIAL
python rust/recorridos/comparar.py ACTUAL MATERIAL DIRECTOS
python rust/cotejo/recetas.py ANTERIOR ACTUAL MATERIAL RECETAS
python rust/cotejo/lotes.py ANTERIOR ACTUAL MATERIAL LOTES
```

W y L son los directorios MEDICIONES de Windows y Ubuntu. PAQUETE contiene la carpeta `tools/argyll/bin` del sistema en el que se hace la prueba. Ejecutar `tablas.py` en los dos sistemas con las mismas entradas. Para la interfaz, repetir el [procedimiento de captura de las tres pestañas](../rutas/RESULTADO.md#comprobación-reproducible) y conservar la carpeta DISENO con ambas versiones.

```text
python rust/reperfilado/sistemas.py W L sistemas.json
python rust/reperfilado/tablas.py PAQUETE W L SALIDA
python rust/reperfilado/areas.py DISENO areas.json
```

Las horas de creación, firmas, valores derivados y tiempos de carga pueden cambiar entre ejecuciones. Guardar las nuevas series separadas de las originales. Los conteos de igualdad directa describen las ejecuciones conservadas con este informe.
