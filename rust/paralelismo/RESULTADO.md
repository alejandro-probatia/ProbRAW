# ProbRAW 0.4.4 en Rust · Revelado simultáneo

16 de diciembre de 2026 · [Aplicaciones e instaladores](../README.md) · [Comparador visual](../target/paralelismo-f8d8yx6a/ProbRAW-paralelismo.html) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-f8d8yx6a.zip) · [Huellas](paquetes.sha256)

La revisión corrige el reparto de tareas de `batch-develop` y de la fase de revelado en `auto-profile-batch`, que usan la misma función de preparación. La serie nueva prueba directamente el primer comando. Para la aceptación global siguen pendientes los [recorridos sin verificar](../HANDOFF.md), las diferencias con reloj real, las incidencias de la interfaz y la ejecución nativa de macOS.

## Cambio de comportamiento

La [versión anterior](../recorridos/RESULTADO.md) procesaba en serie cuando se omitía `--workers` o se indicaba cero. El número de hilos de compresión inscrito en Proof podía ser incorrecto. Ante un RAW ilegible, podía faltar una imagen posterior válida.

Con tres originales, 32 CPU utilizables y un máximo de tres trabajos, la referencia asignó 10 hilos por TIFF. Rust registraba 32 y ahora registra 10. Con una política que limita el grupo a dos trabajos, ambos registran 16. La elección tiene en cuenta la afinidad, la política guardada, la reserva de memoria, el tamaño del archivo mayor, el tipo de captura, el método de interpolación y el uso de caché. Los valores explícitos tienen prioridad. Cero o un número negativo piden la resolución automática aunque exista una variable de entorno.

Si el segundo de tres DNG está dañado, se conserva el error de salida 2. En modo paralelo se terminan el primero y el tercero. En serie solo se termina el primero. Si falla el primer DNG y ya se han programado los tres, se terminan los otros dos. Ninguno de estos fallos publica el manifiesto de un lote completo. Las tareas correctas conservan el orden de entrada.

El [grupo de trabajadores](../app/src/parallel.rs) es común a la medición de cartas y al lote. La consola y el escritorio comparten la [consulta de memoria libre](../shared/worker_memory.rs). Se mantiene la estimación previa de la cola de escritorio y la consola calcula el coste con los archivos disponibles.

## Pruebas sobre los paquetes extraídos

Se siguió el [método de Craft Anything adaptado al proyecto](../functional/INFORME.md#cobertura-de-la-interfaz-y-método). Se reprodujo primero el fallo, se cotejaron los productos observables en cada recorrido y se volvió a probar la distribución completa. Los enlaces de la tabla contienen huellas de las entradas, argumentos de concurrencia, salidas, errores y ficheros, sin las claves privadas.

| Serie de 24 escenarios | Windows x64 | Ubuntu 22.04 x64 en WSL2 |
| --- | ---: | ---: |
| [Versión anterior en Windows](results/windows/lotes/antes.json) y [Ubuntu](results/linux/lotes/antes.json), con fechas de control | 11/24 | 11/24 |
| Versión actual con fechas de control | [24/24](results/windows/lotes/actual.json) | [24/24](results/linux/lotes/actual.json) |
| Versión actual con reloj real, todos los bytes y código | 0/24 | 14/24 |
| Códigos de salida con reloj real | 24/24 | 24/24 |
| TIFF finales y auditorías lineales idénticos | 64 + 64 | 64 + 64 |
| Proof verificados con el TIFF, su original y la clave pública | 64/64 | 64/64 |
| Resultados previstos de los comandos | 19 éxitos y 5 errores | 19 éxitos y 5 errores |

La serie recorre valores explícitos y automáticos, límites por memoria y política, variables de entorno, compresión ZIP, TIFF sin comprimir, DNG y errores con entradas dañadas. Los casos con fecha común son una segunda ejecución de la referencia. Solo se proporciona a cada trabajo la hora observada en el Proof y el documento auxiliar de esa fotografía. El código de producción y las dos ejecuciones directas mantienen sus relojes. El [auditor](auditar.py) conserva los resultados directos, comprueba los ficheros completos y localiza las diferencias.

En Windows cambiaron las fechas de firma de los 64 Proof y en Ubuntu las de 25. También cambian las firmas y las huellas asociadas en el manifiesto y en la salida de consola. En las mochilas RAW se observaron fechas de creación, actualización y revelado distintas. En Windows, los subprocesos de Python emitieron avisos de Matplotlib en 17 casos. En una [tercera serie con las dependencias opcionales](results/windows/lotes/completa.json) coincidió la salida de error en los 24. Los 24 lotes siguieron difiriendo por el reloj real.

Se preparó el mismo `sRGB.icm` en el destino de cada una de las 24 pruebas. La razón fue un fallo intermitente al copiarlo simultáneamente desde varios procesos de Python. Para medir ese recorrido también se repitió la creación desde una carpeta vacía cuatro veces por plataforma. [En Windows](results/windows/lotes/perfil.json), Python devolvió un error de acceso a `sRGB.icm` en la segunda repetición y dejó dos TIFF finales. [En Ubuntu](results/linux/lotes/perfil.json) completó las cuatro. Rust completó las ocho al preparar una única copia antes de repartir los trabajos. Esta discrepancia se mantiene para revisión. No se ha reproducido deliberadamente la colisión.

## Regresión y cobertura

- Los 91 [casos de consola](../recorridos/RESULTADO.md) mantienen 87 coincidencias exactas por sistema y las [cuatro diferencias en Windows](results/windows/diferencias.json) y [cuatro en Ubuntu](results/linux/diferencias.json). Las diferencias corresponden al diagnóstico C2PA, la hora de CGATS, la política de rendimiento y, según la plataforma, el orden de claves C2PA o la memoria disponible.
- Rust Anything 6.0.0 reprodujo los 40 casos históricos y 84 casos de la serie de 91 en ambos sistemas sin delegación. Los 84 casos forman parte de los 91. El inventario local de 1.306 entradas conserva 1.213 sin acreditar en Windows y 1.215 en Ubuntu. El ensayo aislado documenta 76 y 69 vínculos adicionales, respectivamente. Ese inventario incluye funciones internas, opciones, variables y errores. No es un porcentaje de migración.
- Pasaron 51 pruebas de consola, 5 de cartas, 6 de Proof y 105 de escritorio en Windows o 106 en Ubuntu, además de Clippy. Las dos pruebas con NEF conservaron los cuatro archivos comparados por receta. En Ubuntu sigue faltando el paquete GPL3 que requiere AMaZE, también en la referencia.
- Se cotejaron 25 rectángulos de control y 12 vistas por tamaño en 1800 × 1020, 1440 × 900 y 1366 × 768. Las 72 vistas de las tres pestañas y las 26 imágenes de las cartas coinciden píxel a píxel. Estas vistas estabilizadas dejan abiertas las diferencias observadas durante [el cambio de foto](../seleccion/RESULTADO.md) y [la gradación tras rehacer](../gradacion/RESULTADO.md).
- Se comprobaron los paquetes portátiles, los instaladores extraídos y dos ciclos del DEB en entornos aislados. No se instaló en el equipo anfitrión. Quedan pendientes el instalador Windows en un equipo limpio, el monitor físico y [macOS](../plataformas/REPRODUCIR.md#macos).

## Comprobación reproducible

1. Extraer las fuentes, colocar los cuatro paquetes y el comparador bajo `rust/target/paralelismo-f8d8yx6a/` con los nombres de [paquetes.sha256](paquetes.sha256) y ejecutar desde la raíz con Python 3.12 y las dependencias de ensayo. El primer control comprueba los registros de unidades. El segundo comprueba las fuentes, evidencias, paquetes y parejas del visor. El tercero devuelve 1 por las diferencias abiertas.

```text
python rust/verify_units.py --sources
python rust/paralelismo/comprobar.py --packages
python rust/paralelismo/comprobar.py --strict
```

2. Para volver a compilar, usar la [preparación de Windows y Ubuntu](../monitor/REPRODUCIR.md) y las [órdenes de pruebas de consola, extracción y escritorio](../recorridos/RESULTADO.md#comprobación-reproducible). Usar el SDK de Qt local para compilar, ejecutar las sondas gráficas en serie con `QT_QPA_PLATFORM=offscreen` y aislar las preferencias. En los ensayos nuevos se usaron el mismo material sintético y la misma referencia Python de la revisión anterior.

3. Para repetir los lotes, sustituir `ANTERIOR` y `CLI` por las rutas del ejecutable extraído de cada versión, con la estructura del paquete completa. Usar una ruta `PRIVADO` nueva para los resultados. Las órdenes de comparación guardan el registro antes de devolver 1 si hay discrepancias. Ejecutarlas por separado.

```text
python rust/paralelismo/probar.py ANTERIOR PRIVADO/antes
python rust/paralelismo/probar.py CLI PRIVADO/actual
python rust/paralelismo/perfil.py CLI PRIVADO/perfil
python rust/paralelismo/auditar.py PRIVADO PRIVADO/resumen
```

4. La prueba adicional de Windows se hizo sin cambiar el entorno de la aplicación. En un directorio dedicado se prepararon `matplotlib 3.10.8`, `kiwisolver 1.4.9`, `contourpy 1.3.3`, `cycler 0.12.1`, `fonttools 4.61.1`, `pyparsing 3.2.5`, `python-dateutil 2.9.0.post0` y `six 1.17.0`. Para incluir esa prueba se ejecutan las siguientes órdenes. El programa selecciona el motor Agg sin pantalla y mantiene sus datos temporales en la carpeta privada.

```text
python rust/paralelismo/probar.py CLI PRIVADO/completa --python-dependencies DIRECTORIO
python rust/paralelismo/auditar.py PRIVADO PRIVADO/resumen-ampliado completa
```

Los ensayos usan claves efímeras, `--no-c2pa` y firmas ProbRAW Proof. La comprobación de C2PA se realiza aparte, con el servicio de sellado limitado al equipo local. Los tiempos, la CPU, la memoria libre, los avisos y la posible colisión de copia dependen del entorno. Las cifras de esta entrega son observaciones de los paquetes identificados por su SHA-256.
