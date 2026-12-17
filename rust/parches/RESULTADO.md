# ProbRAW · Muestras de carta, CGATS y perfiles ICC

**17 de diciembre de 2026. Windows x64 y Ubuntu 22.04 amd64 en WSL2.** La validación de macOS se aplaza. La revisión conserva el soporte previsto para esa plataforma. El objetivo de equivalencia completa sigue abierto.

[Paquetes y fuentes](../README.md) · [Comparar el escritorio](../target/parches-amhw7hk9/ProbRAW-comparacion.html) · [Revisión anterior](../restauracion/RESULTADO.md) · [Huellas de los paquetes](paquetes.sha256)

## Resultado

En cada sistema se compararon la beta, la consola Rust anterior y la nueva. Cada caso usa un directorio independiente, la misma entrada sintética y los mismos argumentos relativos para los tres programas. Se comparan los códigos de salida, las huellas SHA-256 de stdout y stderr y los nombres y huellas de los archivos escritos. Las explicaciones sobre el origen de las diferencias se calculan después y se conservan las comparaciones originales.

| Serie por sistema | Casos | Código 125 anterior | Código 125 actual | Éxitos actuales | Coincidencias estrictas con la beta |
| --- | ---: | ---: | ---: | ---: | ---: |
| Exportar muestras a CGATS | 50 | 34 | 0 | 14 | 29 |
| Calibrar el revelado y guardar la receta | 50 | 27 | 0 | 18 | 45 |
| Validar un perfil ICC | 50 | 31 | 0 | 16 | 45 |
| Construir un perfil con un motor inexistente | 50 | 33 | 0 | 0 | 45 |
| Construir un perfil real con Argyll | 12 | 6 | 0 | 8 | 0 |
| **Total** | **212** | **131** | **0** | **56** | **164** |

El código 125 indica que el ejecutable autónomo pedía el motor de referencia. En esta serie la consola nueva devolvió 0 en 56 casos y 2 en 156. Los 164 resultados idénticos comprenden 34 éxitos y 130 errores. De las 131 peticiones de la versión anterior, 114 se han resuelto con coincidencia estricta. El resto se detalla más abajo. Los 50 ensayos de motor inexistente comprueban el rechazo de la entrada o del motor. Solo las 12 pruebas finales ejecutan la orden de creación de un perfil con un motor válido.

Las entradas y las respuestas completas tienen su propio registro por plataforma. Se guardan las huellas de los flujos y archivos, los mensajes de error de la consola nueva, los diagnósticos y los parámetros de ejecución. Las salidas originales de la beta se pueden volver a generar con el programa de prueba.

* [Windows](results/windows/parches.json) y [material](data/windows). Coincidieron 193 códigos, 193 salidas estándar y 183 salidas de error.
* [Ubuntu](results/linux/parches.json) y [material](data/linux). Coincidieron 191 códigos, 192 salidas estándar y 183 salidas de error. Para un valor RGB infinito la beta superó el límite de 12 segundos al intentar construir el perfil. El registro conserva el tiempo de espera como tal.

## Diferencias que requieren revisión

Cada fila explica un conjunto disjunto de la serie de 212. Ninguna diferencia se da por aceptada.

| Motivo | Casos por sistema | Evidencia |
| --- | ---: | --- |
| Instante de creación en CGATS | 11 | Solo cambia la línea `CREATED`. Los demás bytes coinciden. |
| Instantes de creación en ICC | 5 | Difieren la hora de la cabecera o la de la tabla incorporada. Coinciden el resto de los bytes, ambos JSON, los flujos, los valores por parche y el resumen de la segunda validación. |
| Espacios, comillas y signo `#` | 6 | Se entrecomillan tres identificadores al exportar y al construir el perfil. La beta produce tres tablas que Argyll rechaza al construir esos tres perfiles. Los JSON conservan el identificador original. |
| Identificadores vacíos, duplicados o con saltos de línea, proporción superior al 100 % y RGB infinito | 20 | Se rechazan antes de procesar la carta en las cuatro series de 50. La beta llega a declarar 24 muestras y escribir 25 filas, exportar un valor infinito o tratar dos parches como uno. |
| Cabecera partida o identificador fuera de ASCII al exportar | 2 | Se rechazan antes de abrir el destino. Un título con caracteres acentuados conserva el tratamiento ASCII de la beta. |
| Cuatro rechazos al construir un ICC real | 4 | Identificador repetido, con salto de línea o fuera de ASCII, y proporción de saturación excesiva. |
| **Total** | **48** | El modo estricto devuelve 1. |

El lector [samples.rs](../app/src/samples.rs) verifica los campos antes de escribir, admite números entre comillas y distingue la representación de una etiqueta en CGATS de su valor en JSON. Por ejemplo, una versión de carta numérica se conserva como número en el informe. Las referencias Lab ausentes se omiten en la generación y validación del perfil. Para el revelado se usan las referencias de la fila neutra. El control de identificadores y proporciones se aplica a la carta completa. Exigir identificadores únicos, rechazar controles y limitar las proporciones al intervalo de 0 a 1 son decisiones de esta revisión que requieren conformidad.

En cada sistema Argyll leyó directamente ocho tablas exportadas y creó un perfil con cada una. Además se construyeron ocho perfiles con `build-profile` y se repitió `validate-profile` sobre los archivos guardados. Se comprobó que coincidieran los 24 errores por parche y el resumen de cada perfil con su segunda lectura. Se usó `colprof -ql -as`, con caché desactivada. Estos resultados corresponden al modelo y a la carta ensayados.

## Conservación de trabajos anteriores

Dos ensayos adicionales por sistema parten de un archivo con los bytes `anterior`. Quedan fuera de los 212 para distinguir el rechazo de una entrada del efecto sobre un archivo existente.

| Fallo provocado | Beta Python | Rust anterior | Rust actual |
| --- | --- | --- | --- |
| Identificador `Blánco` al exportar un CGATS ASCII | Código 2, archivo de cero bytes | 125, conserva el original | 2, conserva el original |
| Destino de receta ocupado por un directorio | Código 2, perfil reemplazado | 125, conserva el original | 2, conserva el original |

El perfil de revelado y la receta se preparan y se verifican antes de publicar el conjunto. La consola reutiliza la recuperación de archivos de [publication.rs](../app/src/publication.rs). Las pruebas cubren destinos inválidos y la conservación de archivos anteriores. Una interrupción de alimentación durante la escritura queda fuera de estos ensayos.

## Comprobaciones de regresión

* La compilación autónoma superó 40 comparaciones iniciales, las comprobaciones de ocho exportaciones, seis sesiones y 23 opciones por sistema. Pasaron 68 pruebas de consola en [Windows](results/windows/consola.json) y 69 en [Ubuntu](results/linux/consola.json). También se ejecutaron el control de formato y Clippy con advertencias tratadas como errores.
* [Windows](results/windows/actual.json) mantiene 86 de 91 casos generales exactos y [Ubuntu](results/linux/actual.json) mantiene 87. Coinciden los códigos y los flujos de error. Siguen presentes las diferencias de diagnóstico C2PA, ajuste y escritura de rendimiento, fecha de CGATS y, en Windows, orden de metadatos firmados. Se conserva el [análisis de informes](../informes/RESULTADO.md).
* En las 31 recetas por sistema se mantienen 16 resultados exactos y 20 pares de TIFF idénticos. De 11 lotes por sistema, ocho se completaron con verificación de Proof y tres se rechazaron sin crear salidas. [Recetas de Windows](results/windows/recetas.json) · [Lotes de Windows](results/windows/lotes.json) · [Recetas de Ubuntu](results/linux/recetas.json) · [Lotes de Ubuntu](results/linux/lotes.json).
* Se verificaron los archivos de los paquetes y el contenido del instalador de Windows. Se ejecutaron dos ciclos de instalación y retirada del DEB en entornos aislados. El instalador de Windows se comprobó sin instalarlo en el equipo.
* El ejecutable de escritorio, sus bibliotecas y sus recursos conservan las huellas de la revisión anterior. Se comprueban de nuevo los registros de [diseño y sesiones](../restauracion/RESULTADO.md). Se reutilizan las capturas, con 20 de 25 controles, 8 de 48 ventanas completas y 48 de 48 zonas de visor idénticas por sistema. Siguen abiertos el diseño de los paneles, los controles y las diferencias de interacción, incluida Ctrl+R.

## Comprobación reproducible

Ejecutar desde la raíz del proyecto con las dependencias de desarrollo de ProbRAW. Para revisar los paquetes, disponer de los cuatro archivos de distribución y los cuatro comparadores HTML de [la entrega](../target/parches-amhw7hk9) junto al árbol de fuentes. La primera orden comprueba los registros sin requerir los paquetes.

```text
python rust/parches/comprobar.py
python rust/parches/comprobar.py --packages
python rust/parches/comprobar.py --strict
```

Las dos primeras deben devolver 0. La tercera devuelve 1 y enumera las categorías pendientes para Windows y Ubuntu. Los registros históricos mantienen los alcances de sus fechas. El inventario de Rust Anything se contrasta con las 1.306 obligaciones identificadas en el proyecto. Es una medida del inventario, no una cifra de funciones validadas.

Para regenerar los casos, preparar el entorno de [compilación autónoma](../restauracion/RESULTADO.md#comprobación-reproducible), incluir `src` en `PYTHONPATH`, situar las herramientas de Argyll en `PATH` y usar directorios de prueba nuevos. En Ubuntu añadir `--bundle-qt` a la orden de compilación. ANTERIOR y ACTUAL designan las rutas absolutas de los ejecutables de consola de las dos versiones. DATOS es `rust/parches/data/windows` o `rust/parches/data/linux`.

```text
cargo fmt --manifest-path rust/app/Cargo.toml -- --check
cargo test --offline --locked --manifest-path rust/app/Cargo.toml --release --features standalone --bin probraw-local
cargo clippy --offline --locked --manifest-path rust/app/Cargo.toml --release --features standalone --bin probraw-local -- -D warnings
python rust/build_local.py --standalone
python rust/parches/repetir.py ANTERIOR ACTUAL DATOS SALIDA
python rust/recorridos/material.py ACTUAL MATERIAL
python rust/recorridos/comparar.py ACTUAL MATERIAL COMPARACION
python rust/cotejo/recetas.py ANTERIOR ACTUAL MATERIAL RECETAS
python rust/cotejo/lotes.py ANTERIOR ACTUAL MATERIAL LOTES
```

La comparación general devuelve 1 cuando detecta diferencias. Conservar la salida de cada ejecución. Al repetir la prueba cambian los instantes de creación y las huellas que los incluyen. El programa compara las ejecuciones de una misma serie. El verificador usa las huellas originales guardadas junto al informe.
