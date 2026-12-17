# ProbRAW · Protección de originales y comprobación de informes

16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2. La validación de macOS queda aplazada por decisión del usuario. Se mantiene el soporte previsto. El resultado de esta fase depende solo de las comprobaciones de Windows y Ubuntu.

[Paquetes y fuentes](../README.md) · [Comparador de 96 ventanas](../target/informes-e9cjahgk/ProbRAW-comparacion.html) · [Huellas de los paquetes](paquetes.sha256) · [Revisión anterior](../unidades/RESULTADO.md) · [Pendientes](../HANDOFF.md)

## Protección de entradas

La beta podía sustituir una fotografía por el JSON que describía esa misma fotografía. También se reprodujo la pérdida de archivos de muestras, perfiles ICC y documentos Proof. El fallo alcanzaba a la versión anterior de Rust. Los ensayos usan copias privadas de material sintético, con usuarios, claves y rutas de prueba. Nunca se pasa al comando una ruta del conjunto original para que escriba sobre ella.

| Resultado observado en el sistema de archivos | Windows | Ubuntu |
| --- | ---: | ---: |
| Conflictos ensayados por versión | 38 | 39 |
| Casos donde la beta modificó al menos una entrada | 32 | 33 |
| Casos donde el Rust anterior modificó al menos una entrada | 29 | 29 |
| Casos donde el Rust actual modificó alguna entrada | 0 | 0 |
| Rechazo antes de escribir, sin crear archivos ni directorios | 38/38 | 39/39 |
| Controles válidos con todas sus salidas | 13/13 | 13/13 |

Cada caso cuenta una vez aunque dos nombres apunten al mismo archivo. Algunas pruebas solo hacen coincidir dos salidas nuevas. Otras hacen coincidir una salida con un nombre de Proof aún libre. El criterio exige que se conserven las huellas de las entradas, el árbol de directorios y las salidas previas. En cada rechazo se comprobó el código 2, la ausencia de salida normal y el texto de error, incluido el salto de línea de cada sistema.

> ERROR: La salida coincide con un archivo de entrada o con otra salida. Elija una ruta distinta.

El [control de rutas](../app/src/usage/reports.rs) se aplica después del análisis de los argumentos de `metadata`, `detect-chart`, `sample-chart`, `export-cgats`, `compare-qa-reports`, `build-develop-profile`, `build-profile`, `validate-profile` y `proof-keygen`. Incluye la vista previa, la receta calibrada, el documento asociado al perfil y las dos claves incluso con `--overwrite`. Al leer una imagen protege los nombres de Proof de ProbRAW, NexoRAW e ICCRAW. Las entradas de solo lectura pueden repetirse. En las opciones repetidas se comprueba el valor efectivo.

Se ensayaron rutas equivalentes con distintos nombres, «..», carpetas aún sin crear y enlaces físicos. En Windows se incluyó un cambio de mayúsculas y en Ubuntu enlaces simbólicos al archivo y al directorio. La comprobación es previa a la escritura. No cubre la sustitución concurrente de un enlace después de comprobarlo ni evita que se reemplace un informe independiente pedido expresamente como salida. Para revelado y lotes se mantienen las [reglas propias de publicación](../manifiestos/RESULTADO.md).

La serie común de las tres versiones usa la configuración matricial `-ql -as` de Argyll para probar la creación de perfiles y sus tres destinos. En la repetición con los valores predeterminados, Windows reprodujo la sustitución del JSON de muestras. En Ubuntu la [ejecución de la beta](results/linux/espera.json) con la primera carta superó los 1.200 segundos del ensayo y se interrumpió sin resultado. Los binarios actuales rechazaron los conflictos en ambos sistemas antes de calcular el perfil.

En una [prueba adicional de Ubuntu](results/linux/perfil.json) se utilizaron [otras 24 muestras sintéticas](agregadas.json) y el ICC predeterminado del modelo Lab CLUT ya generado para ellas, con la clave de caché original. Con rutas distintas coincidieron el ICC, los dos JSON, la salida estándar, la de error y el código de retorno. Al hacer coincidir los destinos la beta sustituyó las muestras en un caso y el documento del perfil en otro. Rust conservó los archivos. Este ensayo verifica la publicación con caché. El cálculo en frío de la primera carta sigue sin medirse por completo en la beta de Ubuntu. Se conserva el modelo predeterminado del programa. El cambio a código 2 en conflictos y la reserva de nombres implícitos quedan pendientes de revisión junto a las diferencias anteriores.

| Registros de entradas, huellas, errores y archivos creados | Beta | Rust anterior | Rust actual |
| --- | --- | --- | --- |
| Windows | [51 casos](results/windows/rutas-python.json) | [51 casos](results/windows/rutas-anterior.json) | [51 casos](results/windows/rutas-actual.json) |
| Ubuntu | [52 casos](results/linux/rutas-python.json) | [52 casos](results/linux/rutas-anterior.json) | [52 casos](results/linux/rutas-actual.json) |

## Comparación de informes

La entrega anterior devolvía 125 al leer con `metadata` un Proof o un JSON de muestras. La compilación incorpora ahora el tipo de archivo JSON al inventario de C2PA. Se recuperan las dos lecturas autónomas en ambos sistemas. El informe y la salida de consola coinciden byte a byte con Python para los dos ejemplos. Un documento sin Proof sigue identificándose como tal. Una lectura correcta del documento tampoco implica una firma C2PA válida.

| Comparación directa sin editar las salidas | Windows | Ubuntu |
| --- | ---: | ---: |
| Código de salida y salida de error iguales | 91/91 | 91/91 |
| Coincidencia completa en la serie general | 86/91 | 87/91 |
| Ventanas completas idénticas a escala 1 | 8/48 | 8/48 |
| Áreas de imagen idénticas | 48/48 | 48/48 |
| Geometrías coincidentes por tamaño | 19/25 | 19/25 |

La serie de 91 casos es independiente de los ensayos de conflicto. Los resultados se mantienen sin ordenar claves JSON, sustituir fechas ni descartar diferencias de píxeles. Las cinco operaciones se repitieron 14 veces en total por versión y sistema, seis lecturas del TIFF y dos de cada una de las demás.

| Operación | Diferencia localizada y prueba de contraste |
| --- | --- |
| Metadatos del TIFF firmado | En Windows la diferencia directa se limita al orden de los parámetros de la acción de revelado. Sobre una misma copia, cada programa produjo seis órdenes en seis lecturas. En las repeticiones también varía la fecha de acceso recogida por ExifTool. En Ubuntu los seis informes de cada programa resultaron estables y la comparación directa coincide. |
| Diagnóstico C2PA | Coincide la huella de la biblioteca de cada sistema. Python indica su módulo y enumera seis archivos en Windows, incluida una única DLL. Rust identifica la biblioteca cargada. En Ubuntu la biblioteca es la misma y las rutas son distintas. |
| Simulación conservadora | La beta indica 12 hilos en Windows y 8 en Ubuntu tanto en la recomendación como en la política activa. Rust propone 6 sin cambiar la política equilibrada activa. En Ubuntu también cambia la memoria disponible. Se repitieron los [39 controles de rendimiento](../rendimiento/RESULTADO.md) por sistema. |
| Guardado de política | Difieren la fecha de generación y, en Ubuntu, la memoria disponible. Al suministrar a la beta de prueba la misma hora y, solo en Ubuntu, la misma lectura de memoria, los dos JSON se reprodujeron byte a byte. |
| Exportación CGATS | La única línea distinta fue `CREATED`. El mismo instante de generación reproduce el archivo exacto. |

Las repeticiones de control cambian únicamente las entradas de prueba de la referencia. Sus coincidencias se registran aparte y no alteran los recuentos directos.

[Consola de Windows](results/windows/actual.json) · [Campos de Windows](results/windows/campos.json) · [Control de Windows](results/windows/tiempo.json) · [Consola de Ubuntu](results/linux/actual.json) · [Campos de Ubuntu](results/linux/campos.json) · [Control de Ubuntu](results/linux/tiempo.json)

## Comprobación de la aplicación

- Se recompilaron ambas aplicaciones en cada plataforma. En consola pasaron 59 pruebas en Windows y 60 en Ubuntu. En escritorio pasaron 127 y 128 respectivamente, además de dos pruebas con NEF por sistema. Clippy terminó sin avisos. La compilación autónoma superó los 40 casos de consola, ocho series de cuatro archivos de escritorio y seis sesiones guardadas por sistema. La aplicación de escritorio usa Rust con el adaptador Qt 6 Widgets en C++.
- Se repitieron los 25 escenarios de conservación de archivos por sistema. Coincidieron íntegramente con la beta 3 en Windows y 8 en Ubuntu. En los casos de control con el mismo reloj se reprodujeron 19 archivos en Windows y 26 en Ubuntu. Se conserva la discrepancia de la salida de error de Matplotlib en una prueba de Windows. Se verificaron los TIFF de 48 procesos concurrentes, 21 informes de lote completos y dos interrupciones durante la firma por sistema.
- En las tres pestañas se mantuvieron las diferencias del [explorador](../unidades/RESULTADO.md), los otros cinco controles de distinta geometría y los 17 valores discrepantes del panel de Muestras en cada tamaño. La actualización por ratón y teclado conservó la foto y la selección. El botón de actualización siguió visible en las 16 disposiciones de prueba por sistema. El área central de imagen coincide. En la prueba X11 de Ctrl+R sigue habiendo diferencias en los dos laterales de la pestaña Ajustar.
- El ZIP contiene 695 archivos registrados y el listado de huellas. Se generó un segundo instalador de Windows desde una extracción nueva del ZIP. Coinciden los bloques comprimidos y los 205.854.542 bytes descomprimidos de ambos instaladores. Las huellas de los ejecutables de instalación completos difieren. Esta prueba no ejecuta el asistente ni verifica sus accesos directos. Consultar el [registro de ambas compilaciones](results/windows/instalador.json).
- En Ubuntu se verificaron TAR.GZ y DEB, dos ciclos de instalación, reinstalación, retirada, nueva instalación y purga en raíces aisladas, y una ejecución con un usuario distinto sin privilegios. Los archivos del usuario permanecieron intactos. No se instaló la aplicación en el equipo anfitrión.

La equivalencia estricta continúa abierta. Quedan la revisión de las diferencias de salida y diseño, la comprobación en pantalla física, la instalación nativa completa en Windows y los recorridos pendientes del [inventario de 34 grupos](../estado/cobertura.html). Se conserva Python como referencia temporal. La lista de obligaciones de Rust Anything permite contrastar el inventario de fuentes, sin acreditar por sí sola la cobertura de cada función.

## Comprobación reproducible

Desde la raíz de las fuentes, usar Python 3.12 con el entorno del proyecto, sin optimización. Para verificar los paquetes, colocar los ocho archivos de [la lista de huellas](paquetes.sha256) en `rust/target/informes-e9cjahgk/`. La comprobación normal valida los registros. El modo estricto devuelve 1 por las diferencias de Windows y Ubuntu. Un error de integridad produce un fallo de verificación independiente.

```text
python rust/informes/comprobar.py
python rust/informes/comprobar.py --packages
python rust/informes/comprobar.py --strict
rust-anything obligations . --evidence --json
```

Para volver a ejecutar las pruebas usar la [preparación de los paquetes y el material sintético](../reservas/RESULTADO.md#comprobación-reproducible), el [procedimiento de escritorio y NEF](../unidades/RESULTADO.md#comprobación-reproducible) y los [ensayos de lote y firma](../manifiestos/RESULTADO.md#comprobación-reproducible). Sustituir ACTUAL por la consola de esta compilación y ANTERIOR por la de la revisión del explorador. Usar una ruta PRUEBA nueva y privada en un volumen local con soporte de enlaces. El ensayo de colisiones está diseñado para operar exclusivamente sobre copias desechables de los archivos generados por material.py.

```text
python rust/recorridos/material.py ACTUAL PRUEBA/entrada
python rust/recorridos/comparar.py ACTUAL PRUEBA/entrada PRUEBA/consola
python rust/informes/colisiones.py ACTUAL PRUEBA/entrada PRUEBA/mxpython python --matrix
python rust/informes/colisiones.py ANTERIOR PRUEBA/entrada PRUEBA/mxanterior anterior --matrix
python rust/informes/colisiones.py ACTUAL PRUEBA/entrada PRUEBA/mxactual actual --matrix
python rust/informes/medir.py ACTUAL PRUEBA/entrada PRUEBA/m2python python
python rust/informes/medir.py ANTERIOR PRUEBA/entrada PRUEBA/m2anterior anterior
python rust/informes/medir.py ACTUAL PRUEBA/entrada PRUEBA/m2actual actual
python rust/informes/distinguir.py PRUEBA/consola PRUEBA/consola/direct.json PRUEBA PRUEBA/campos.json
python rust/informes/repetir.py ACTUAL PRUEBA/entrada PRUEBA/tiempo
python rust/rendimiento/ensayo.py ACTUAL ANTERIOR PRUEBA/hilos.json
```

El comparador general puede devolver 1 tras escribir el registro de diferencias. Para el ensayo adicional con el perfil predeterminado omitir `--matrix` y elegir tres rutas de salida nuevas. Para reproducir el control de publicación con la segunda carta de Ubuntu, ejecutar `python rust/informes/agregadas.py ACTUAL PRUEBA/agregadas`. Se admite como tercer argumento la ruta de un ICC de caché generado con las mismas muestras, opciones y ejecutable de Argyll. El programa conserva el nombre original de la clave y comprueba su contenido. En Windows con Inno Setup 6.7.0, para comprobar el instalador a partir del ZIP se puede ejecutar la orden siguiente, sustituyendo ZIP y EXE por sus rutas.

```text
python rust/informes/instalador.py ZIP EXE rust/informes/results/windows/payload.sha256 PRUEBA/instalador.json
```

Las huellas de archivos con claves efímeras y fechas, las medidas de memoria y los órdenes de llegada pueden cambiar entre ejecuciones. Guardar las repeticiones fuera de los registros de esta entrega. El [verificador](comprobar.py) comprueba los resultados conservados de la entrega original.
