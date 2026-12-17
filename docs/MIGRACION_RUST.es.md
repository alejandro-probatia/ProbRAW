# Migración de ProbRAW a Rust

[English](MIGRACION_RUST.md) · [Cobertura por función](../rust/beta_windows/COBERTURA.md) · [Compilación y pruebas](../rust/README.md) · [Manual de usuario](MANUAL_USUARIO.es.md)

**17 de diciembre de 2026 · ProbRAW 0.4.4 · Beta de Windows x64**

La consola y el escritorio funcionan en los recorridos ensayados sin delegar en un intérprete Python. La edición Rust se ha instalado en paralelo con la beta Python y está disponible para pruebas controladas. **La equivalencia funcional sigue abierta.** Se conserva Python como referencia y se mantiene la versión publicada 0.4.4. Esta incorporación del código a Git no publica un instalador nuevo ni certifica la aplicación para trabajo pericial.

| Identificación | Valor |
| --- | --- |
| Referencia Python | [`ec38bcf`](https://github.com/alejandro-probatia/ProbRAW/commit/ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8) |
| Beta Rust instalada | `apertura-windows-3n10u7sh` |
| Equipo de validación | Windows x64, compilación autónoma, interfaz Qt 6 |
| Estado de las demás plataformas | Integración de Ubuntu y validación de macOS aplazadas. Las mediciones previas de Ubuntu bajo WSL2 conservan su fecha y su alcance. |
| Distribución | [Huellas de ZIP e instalador](../rust/apertura_windows/paquetes.sha256) y [manifiesto del contenido](../rust/apertura_windows/results/windows/payload.sha256). El instalador local carece de firma Authenticode. |

## Cómo probarla sin comprometer una sesión

1. Duplica una carpeta de prueba con sus fotografías, mochilas `.probraw.json`, perfiles y archivos de sesión. Usa otro directorio para los resultados. El programa guarda ajustes junto al RAW y las dos ediciones pueden trabajar con los mismos formatos.
2. En la instalación de Windows, abre **ProbRAW (Rust)** desde el escritorio o desde su grupo del menú Inicio. La ruta predeterminada es `%LOCALAPPDATA%\Programs\ProbRAW Rust\probraw-ui.exe`. En el mismo directorio, `probraw.exe` corresponde a la consola.
3. Abre una foto desde Archivo y después desde la tira de miniaturas. Cambia la exposición, usa Deshacer y Rehacer y exporta un TIFF con otro nombre. Repite desde la cola activando y desactivando los ajustes de la imagen.
4. Coteja la fotografía solicitada con el origen y la huella de Proof. Comprueba también el perfil ICC, la exposición, los píxeles y el historial tras reabrir la sesión. Una firma válida identifica los archivos firmados. Para determinar si se eligió la foto correcta hace falta contrastar la selección del usuario.
5. Si encuentras una diferencia, anota compilación, pasos, formato de entrada, resultado esperado, resultado observado y mensaje exacto. Usa datos de prueba sin información de casos reales. Cierra la edición Rust antes de volver a la referencia Python.

### Resultados anteriores que conviene revisar

En las versiones de prueba previas a las correcciones de selección, guardar mientras se cargaba otra foto podía exportar y firmar la anterior. Al exportar un TIFF, PNG o JPEG desde Archivo se podía aplicar dos veces la curva. En la tira y en un lote podía registrarse un ajuste de exposición sin que cambiara la imagen. Si se usaron esas compilaciones, cotejar las salidas con los originales y conservar los documentos iniciales. Los ensayos se diseñaron para provocar estos fallos y no permiten estimar su frecuencia en uso normal.

## Proceso y criterios de decisión

La migración partió de dos referencias. El [manual](MANUAL_USUARIO.es.md) describe la función que debe prestar el programa. La beta Python permite observar qué hacía realmente. Cuando ambas discrepan se conserva el caso original, se comprueba por separado el resultado esperado y se registra la diferencia. Una corrección de un defecto de Python requiere la misma trazabilidad que cualquier cambio de comportamiento.

Se aplicó [Rust Anything](https://github.com/erkamyaman/rust-anything) para inventariar entradas, aislar unidades, registrar casos y cotejar el comportamiento. Se adaptó [Craft Anything](https://github.com/storytold/craft-anything) al análisis de recorridos completos. Para cada problema se identifica una acción observable, se reproduce el fallo y se contrasta el resultado del cambio frente al original, la versión anterior y, cuando procede, un cálculo independiente.

| Fecha | Trabajo realizado | Evidencia |
| --- | --- | --- |
| 14 dic. | Inventario de la aplicación Python, definición del alcance y de la equivalencia estricta, separación de unidades y primeros enlaces temporales con PyO3. Revisión de las tareas del manual y de las tres pestañas. | [Análisis inicial](../rust/analysis.md), [decisiones](../rust/DECISIONS.md), [evaluación funcional inicial](../rust/functional/INFORME.md) |
| 15 dic. | Pruebas de sesiones, cola y escritura. Ensamblado autónomo de la consola y del escritorio con bibliotecas, herramientas y perfiles nativos. | [Sesiones](../rust/sesiones/RESULTADO.md), [distribución](../rust/distribucion/RESULTADO.md) |
| 16 dic. | Ajustes y reapertura de sesión, navegación, muestras Lab, nitidez, rendimiento e interacción. Revisión de errores heredados de la beta. | [Recuperación](../rust/recuperacion/RESULTADO.md), [muestras](../rust/lecturas_lab/RESULTADO.md), [mandos](../rust/mandos/RESULTADO.md) |
| 17 dic. | Prioridad funcional de Windows. Pruebas de recorte, giro, nivelado, caché, cancelación, recuperación de lotes, selección rápida, aperturas por menú y miniatura, ajustes, firmas e instalación local. | [Recorte](../rust/recorte/RESULTADO.md), [caché](../rust/cache_visible/RESULTADO.md), [cola](../rust/cola_windows/RESULTADO.md), [selección](../rust/cambio_foto/RESULTADO.md), [apertura](../rust/apertura_windows/RESULTADO.md), [instalación](../rust/beta_windows/instalacion.json) |

### Arquitectura actual

- [La consola](../rust/app/) expone los comandos y coordina las unidades de procesamiento. El modo `--standalone` omite el retorno a la implementación Python.
- [El escritorio](../rust/desktop/) implementa en Rust el estado del editor, la selección, los ajustes, el historial y la coordinación de trabajos. Usa Qt 6 Widgets mediante C++ y el puente CXX. Algunos recorridos llaman a la consola nativa que acompaña al escritorio.
- La distribución incluye bibliotecas y herramientas externas. Se comprueban LibRaw, ArgyllCMS, ExifTool, perfiles ICC y el SDK de C2PA según el recorrido. La compilación de Windows incluye el entorno Perl de ExifTool. Las [instrucciones de construcción](../rust/README.md#compilación-y-pruebas-locales) detallan las dependencias.
- Python interviene en la construcción, los generadores de casos, los adaptadores históricos y las comparaciones. Se comprobó el paquete con Python fuera de la ruta de búsqueda. Las tablas de importación de 9 ejecutables y 63 DLL no declaraban dependencias de Python.

## Resultados de la beta

| Control | Evidencia comprobada | Límite |
| --- | --- | --- |
| Unidades | El [registro](../rust/units.json) recoge 18 unidades y 11.942 casos exactos de las mediciones de migración. | Comprobar las fuentes de ese registro no vuelve a ejecutar los casos. |
| Consola | 40 casos dirigidos, incluidos 20 errores esperados. Otras 1.492 comparaciones de argumentos y 32 pares de procesos coincidieron. | Se comparan argumentos, salidas, errores, códigos y archivos según cada prueba. Las series pueden solaparse. |
| Escritorio | 187 pruebas ordinarias y dos con NEF. En 15 escenarios se ejecutaron 112 acciones por versión Rust. | Qt se ejecutó fuera de pantalla. Falta evaluar el uso interactivo con ventanas reales y periféricos. |
| Imagen y entrega | 60 TIFF individuales, dos de lote y 20 PNG en la campaña de apertura. También se revalidaron 38 TIFF de selección rápida y 42 estados del historial. | Las dos series de exportaciones tienen propósitos distintos. Las huellas de firmas, fechas y documentos completos pueden diferir. |
| Interfaz | Se compararon las tres pestañas en cuatro tamaños. Se conservaron las posiciones de 25 controles frente a Rust anterior. Coincidieron 38 de 48 capturas entre compilaciones Rust. | Se observaron tres diferencias de geometría por tamaño frente a Python. Prima poder realizar cada tarea y comprender su resultado. |
| Inventario | 34 áreas del manual. Hay recorridos recientes en 16 y evidencia anterior o parcial en 18. El inventario técnico conserva 1.306 identificadores. | Un identificador puede ser un parámetro, un símbolo o una ruta de error. Estos números no expresan porcentaje de migración. |

En la [medición histórica de cobertura](../rust/estado/cobertura.html), el cruce de dos series dejó 1.137 identificadores de Windows sin vínculo de prueba en ese inventario. Entre ellos hay elementos de mantenimiento y funciones con ensayos externos. Se mantienen pendientes de trazabilidad. La [matriz actual](../rust/beta_windows/COBERTURA.md) recoge por separado los recorridos del usuario.

## Diferencias y correcciones

- **Selección.** Una prueba de cambios rápidos encontró 29 orígenes erróneos entre 51 entregas de una compilación anterior. La corrección espera a que se cargue la selección y cancela la petición si vuelve a cambiar. Las 38 entregas del recorrido corregido tienen el origen solicitado.
- **Curva, exposición y detalle.** Guardar una foto procesada podía alterar hasta 13.970 niveles de una muestra de 16 bits. En los cuatro originales de control sin ajustes se conservaron las 778.752 muestras RGB por recorrido. Se verificaron +1 EV, −1 EV, la recuperación del historial y el descarte de ajustes en caché al cambiar el contenido de un archivo.
- **ICC y balance.** Importar una receta sRGB restaura el espacio y la curva. Asignar un perfil conserva las muestras y cambia su interpretación. Las fotos procesadas sin receta empiezan con balance fijo unitario. Si se aplica a un TIFF una receta científica de RGB de cámara, la exportación fotográfica asigna provisionalmente sRGB. Esta decisión sigue pendiente de revisión y no modifica la vía científica de RAW.
- **Color y firma.** La beta Python escribió cinco TIFF firmados y mostró un error posterior en cuatro. En el DNG, descartar los ocho bits bajos causaba una diferencia máxima de 13 niveles sobre 255. Redondear como el visor produjo igualdad en 1.036.800 muestras. El diagnóstico se mantiene separado de la validez de la firma y del historial.
- **Informes y errores.** Se conservan las diferencias en fechas, orden de campos, rutas auxiliares, compresión, cancelación, mensajes e historial. La verificación local de Proof y C2PA no acredita por sí sola la confianza en una identidad externa ni un sello de tiempo.

## Instalación, reconstrucción y evidencia

El 17 de diciembre se comprobó la huella SHA-256 del instalador de Inno Setup y se ejecutó para el usuario actual. Devolvió 0 y no requirió reiniciar Windows. La carpeta de instalación, el grupo de Inicio y el desinstalador de Rust son independientes. Los dos accesos apuntan al ejecutable instalado. Se contrastaron ocho archivos de la instalación y los accesos anteriores. Esto permite conservar ambas ediciones. Conviene mantener separadas las carpetas de trabajo.

Se verificaron los 695 archivos de carga y su manifiesto. Pasaron `--version`, `check-tools --strict`, `check-c2pa`, `check-amaze` y la prueba del editor fuera de pantalla. El TIFF, los dos archivos RGB y el JSON de ajustes de la instalación tienen las mismas huellas que los del portátil. Esta comprobación es posterior al informe de compilación que aún indicaba «instalación pendiente».

| Registro | Qué permite comprobar |
| --- | --- |
| [Compilación y comparaciones](../rust/beta_windows/compilacion.json) | Huellas, dependencias, casos, resultados y control estricto del paquete de prueba. |
| [Instalación](../rust/beta_windows/instalacion.json) | Ubicación por usuario, independencia, integridad, herramientas y lectura/escritura del editor con Qt fuera de pantalla. |
| [Repetición desde el índice de Git](../rust/beta_windows/repeticion.json) | Compilación con las dependencias de desarrollo locales, controles de consola y sesiones, TIFF DNG y NEF, pruebas de escritorio, formato y Clippy. |
| [Verificador público](../rust/beta_windows/verificar.py) | Contrasta los registros y sus huellas. Con `--instalacion` coteja además los archivos instalados. Las [órdenes de verificación](../rust/README.md#verificar-desde-git) distinguen esta auditoría de la ejecución de pruebas nuevas. |

La primera reconstrucción desde el ZIP de fuentes usó el DNG sintético. Ese ZIP excluía el NEF. La repetición desde el índice de Git pudo usar también el NEF de referencia y reprodujo los dos TIFF esperados. **Los ejecutables de las reconstrucciones tienen huellas diferentes de las de distribución.** La repetición de los resultados observados no demuestra una compilación idéntica byte a byte.

Los informes de cada etapa se leen con su fecha y su compilación. Los enlaces históricos bajo `target/`, las capturas con rutas del equipo, sus páginas incrustadas y las grabaciones locales requieren archivos privados. Git conserva código, casos de referencia seleccionados, mediciones y huellas. Los informes originales `con.json` de la prueba de lote se distribuyen como `con_ajustes.json` para permitir la descarga con Git en Windows. El verificador público coteja sus bytes con las huellas originales.

## Qué impide cerrar la migración

1. Repetir las áreas históricas de la matriz y ampliar las recientes. Se ha compilado una sonda para el menú de miniaturas. Sigue pendiente confirmar si guardar o pegar ajustes durante el cambio de foto escribe en el destino correcto. Es un riesgo en estudio.
2. Probar más cámaras, cartas, perfiles y monitores. Resolver la política de asignación de ICC y las discrepancias de color, archivos, informes, fechas, errores, historial, compresión y cancelación. Conservar las diferencias propuestas para revisión explícita.
3. Completar la prueba interactiva de Windows con diálogos del sistema, accesos de teclado, varios escalados, actualización y desinstalación en un entorno de prueba. Ampliar la validación externa de firmas y sellos de tiempo.
4. Retomar Ubuntu y macOS cuando corresponda. Documentar la evidencia propia de cada sistema antes de sustituir la referencia Python.

El control de paquetes de la compilación original devolvió 0. La comprobación de equivalencia estricta devolvió 1. La beta permanece en validación y se mantienen las diferencias sin exenciones.
