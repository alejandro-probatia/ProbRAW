# ProbRAW 0.4.4 · Firma y lectura de metadatos

15 de diciembre de 2026 · [Reproducción](REPRODUCIR.md) · [Comparador local](../target/probraw-comparacion-_f3p83e6.html) · [Huellas](paquetes.sha256) · [Trabajo pendiente](../HANDOFF.md)

**Estado de la migración — parcial.** Los paquetes de Windows x64 y Linux x64 bajo WSL2 permiten firmar, exportar y volver a inspeccionar los TIFF de prueba desde Rust. La comparación estricta sigue abierta. Se mantienen los lanzadores de referencia. No se ha instalado ni publicado la aplicación.

| Entrega local | Ficheros comprobados, sin contar SHA256SUMS | Registros |
| --- | ---: | --- |
| [Windows x64](../target/probraw-0.4.4-rust-windows-x64-_f3p83e6.zip) | 32 | [entorno](results/Windows/build.json) · [ensayos](results/Windows/battery.json) · [NEF](results/Windows/package.json) |
| [Ubuntu 22.04 en WSL2](../target/probraw-0.4.4-rust-wsl2-linux-x64-lxx7msg5.tar.gz) | 5 | [entorno](results/Linux/build.json) · [ensayos](results/Linux/battery.json) · [NEF](results/Linux/package.json) |

Los paquetes llevan su biblioteca C2PA y el aviso de licencia. Se ha comprobado el rechazo de una copia de ensayo dañada del SDK. En Windows se enlaza OpenSSL de forma estática. Se siguen utilizando componentes nativos localizados al compilar, entre ellos LibRaw y OpenBLAS. En Linux hace falta también Qt. La CLI conserva la ruta de compatibilidad para combinaciones sin cubrir. Las pruebas nativas la bloquean con `PROBRAW_NATIVE_ONLY=1`. El editor utiliza un adaptador Qt 6 Widgets en C++. Se conserva Python como referencia, para preparar la compilación, para ejecutar las comparaciones y para la compatibilidad pendiente.

## Qué ha cambiado

- El [módulo común](../c2pa-io/src/lib.rs) incrusta C2PA antes de generar la firma Proof. Usa el archivo resultante para calcular las huellas. Permite identidad local, certificados aportados, claves cifradas y opciones de entorno. El lector funciona sin consultas remotas. El firmante puede enviar una solicitud al servidor de sellado configurado. Todos los ensayos de firma utilizaron un servidor de prueba en el equipo, sin contactar con un tercero.
- En la [configuración de firma](../desktop/src/preferences.inc) se puede guardar sin cerrar la ventana y utilizar una contraseña durante la sesión. La prueba busca su valor en los ajustes guardados. Se exportó un TIFF y un DNG individualmente y un DNG desde la cola con cada una de las dos identidades. Cada serie conservó los originales y registró los dos resultados del DNG.
- La vista [Metadatos](../desktop/src/metadata.inc) recupera Resumen, EXIF, GPS, C2PA y Todo. La carga rápida omite la consulta al SDK. **Leer metadatos** y **Ctrl+I** solicitan el informe completo. La vista Todo ordena las claves como el original. La consola conserva el orden recibido del SDK.
- El lector de la imagen distingue una segunda imagen de un directorio final que contiene únicamente la etiqueta 52545 con la cabecera JUMBF. La presentación de la imagen y la comprobación de la firma son operaciones distintas. Se corrigió así la reapertura de TIFF firmados por el SDK 0.80.0 en Windows.

## Resultados reproducibles

Los recorridos y controles comparan ambos programas contra la misma entrada. La coincidencia de campos, muestras o controles con reloj compartido se indica por separado de la igualdad de las ejecuciones independientes.

| Comprobación | Windows | Linux en WSL2 |
| --- | ---: | ---: |
| Contratos de Rust Anything repetidos tras el cambio | 488/488 y 688/688 | Sin repetir las grabaciones |
| Pruebas Rust de consola, NEF, directorio TIFF, identidad y escritorio | 54 | 53 |
| Grupos de regresión en la primera ejecución del paquete | 13/14 | 14/14 |
| Casos generales idénticos, incluidos errores | [22/28](results/Windows/paths.json) | [23/28](results/Linux/paths.json) |
| Perfilado automático directo | [2/16](results/Windows/auto.json) | [6/16](results/Linux/auto.json) |
| Perfilado con los tiempos observados en Rust | 16/16 | 16/16 |
| Escenarios de firma con salida completa idéntica | [8/20](results/Windows/signed.json) | [9/20](results/Linux/signed.json) |
| Errores de firma previstos con el mismo código y salida | 8/8 | 8/8 |
| Pares de verificaciones sobre el mismo archivo, incluidos negativos | 54/54 | 54/54 |
| Exportaciones con el editor instrumentado y sin ventanas visibles | [6/6](results/Windows/gui.json) | [6/6](results/Linux/gui.json) |
| Lecturas independientes de metadatos firmados idénticas en bytes | [0/4](results/Windows/inspect.json) | [4/4](results/Linux/inspect.json) |
| Nuevas repeticiones del NEF con balance manual, sin diferencias | [3/3](results/Windows/balance.json) | [3/3](results/Linux/balance.json) |

Los controles de perfilado conservaron 55 TIFF y 14 perfiles ICC idénticos por sistema. Los tres análisis Clippy pasaron en ambos entornos. El enlazador GNU de Windows informó de una advertencia `corrupt .drectve at end of def file` al construir `chart-pixels`. En Windows se repitieron las comprobaciones build, diff, fuzz, bench y gate de las dos unidades modificadas. El [resumen de 18 contratos](../units.json) conserva las 11.942 coincidencias acumuladas. Las dos funciones de compresión de la unidad core fueron más lentas cuando se midieron a través de su enlace con Python. Esa medición no evalúa el rendimiento de la aplicación completa.

### Firma, integridad y alcance

En los 20 escenarios de consola por sistema se incluyeron nueve configuraciones con firma, tres sin C2PA incrustado y ocho errores. El lote paralelo produce dos imágenes. Por cada implementación hubo diez TIFF firmados y tres sin firma C2PA. Coincidieron los píxeles de 16 bits y el ICC de las trece salidas. Se comprobó el vínculo RAW, las acciones, los ajustes de revelado y la regeneración de Proof con el TIFF y la hora observados. Las verificaciones negativas usaron un RAW distinto o un píxel alterado con el manifiesto proporcionado. El estado de confianza refleja credenciales de ensayo sin confianza externa acreditada. La prueba de sellado usa PS256. Mostrar el resto de algoritmos en el selector no acredita su ejecución.

Las emisiones independientes generan certificados, identificadores, horas y firmas que pueden cambiar. Sus TIFF firmados, Proof y manifiestos no son idénticos en bytes. En una primera serie paralela Windows la referencia Python terminó con 2 y un archivo de los dos. La serie completa siguiente terminó con 0 y dos archivos. Se mantiene una diferencia en la salida de errores de ese caso. No se ha atribuido una causa única a todas las diferencias.

En la exportación individual el verificador de C2PA devuelve 2 sin informe externo, aunque la firma y el vínculo con el original sean correctos. Para comprobar el resultado con informe se aportó uno **de prueba** construido a partir de Proof. En la cola se verificó el manifiesto real. Ante un fallo del sello local se conserva el estado de error y la firma Proof. Un fallo con certificado solicitado de forma explícita se comunica como error. En caso de identidad local incompleta Rust conserva los ficheros existentes y pide revisión. Python puede regenerarlos. Esta diferencia permanece pendiente de aprobación.

### Incidencia intermitente con el NEF

La [primera ejecución de escritorio en Windows](results/Windows/first-failures.json) informó de un byte distinto entre 274.498.784 en el TIFF del NEF con balance manual. El programa de pruebas original borró la carpeta temporal sin registrar la posición. La [repetición del grupo](results/Windows/repeat.json) coincidió en los diez casos. En otras tres pruebas por plataforma la huella de ambos TIFF fue la misma en todas las ejecuciones. El [nuevo ensayo](balance.py) conserva los dos archivos y las primeras posiciones discrepantes si vuelve a producirse. No se ha determinado la causa ni concedido una tolerancia.

## Diseño e interacción

Se midieron 25 controles y dos planos de 1.036.800 muestras en cada tamaño. Coincidieron geometrías y muestras. También se compararon siete capturas completas por tamaño y la ventana de firma. La tabla muestra **píxeles distintos** a 1.800 × 1.020, con la carta sintética abierta en la pestaña central. El panel de firma se midió a 760 × 620.

| Entorno | Sesión | Ajustar / Aplicar | Cola de Revelado | Firma |
| --- | ---: | ---: | ---: | ---: |
| [Windows](results/Windows/visual.json) | 0 | 36.516 | 222 | 0 |
| [Linux, Qt 6.2.4](results/Linux/visual.json) | 4.329 | 81.560 | 1.547 | 5.201 |
| [Linux, Qt 6.11.0 compartido](results/Linux/sharedqt/visual.json) | 0 | 78.763 | 0 | 0 |

Al solicitar 1.366 × 768 se obtuvo una altura de 890 en Windows y 858 en Linux por el mínimo de la ventana. También se comparó 1.440 × 900. En las vistas de metadatos se cotejaron las cinco pestañas con el mismo contenido de entrada. Por identidad se comprobaron 70 filas de consulta rápida, 52 del ejemplo con GPS y 228 del TIFF firmado en Windows o 177 en Linux. Coincidieron las etiquetas, los valores y el JSON de presentación. El orden de varios parámetros de acciones en la salida directa del SDK de Windows varió incluso entre lecturas de la referencia.

## Condiciones para el cierre

Continúan pendientes las diferencias de revelado y de interfaz, el trabajo de Lab y MTF, la planificación de capturas, la comprobación con cartas físicas y más cámaras, el diagnóstico de los informes y la compatibilidad con Linux de escritorio y macOS. El inventario automático devuelve 1 con [1.288 entradas en Windows](results/Windows/obligations.json) y [1.289 en Linux](results/Linux/obligations.json) distribuidas en seis familias y sin exenciones. Estas cifras describen evidencias que la herramienta no identifica. Una función puede generar muchas entradas. La [matriz histórica de 34 funciones](../migration/matriz.html) sigue siendo el mapa de revisión. No se ha otorgado aceptación visual, pericial ni de distribución.
