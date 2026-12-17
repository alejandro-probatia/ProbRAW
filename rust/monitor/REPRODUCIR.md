# Reproducir la navegación, los ajustes y la prueba de cola

## Comprobar la copia recibida

Desde la raíz de la copia de trabajo o del [ZIP de fuentes](../target/probraw-0.4.4-rust-fuentes-tux5baj7.zip) extraído, usar Python 3.12 sin optimización y Pillow.

```text
python rust/verify_units.py --sources
python rust/monitor/comprobar.py
python rust/monitor/comprobar.py --packages
python rust/monitor/comprobar.py --strict
```

La primera orden coteja el origen de las grabaciones. La segunda verifica la integridad y las condiciones de las pruebas archivadas. Para la tercera, colocar los cinco ficheros de [paquetes.sha256](paquetes.sha256) en `rust/target/carpetas-tux5baj7`. Se cotejan el ZIP, el TAR.GZ y el DEB, la cabecera y la huella de Inno Setup y los PNG originales del comparador, con recálculo de la diferencia RGB. La última orden devuelve 1 por las diferencias, el inventario pendiente y la falta de una prueba de macOS. Ninguna de estas cuatro órdenes vuelve a procesar fotografías.

## Repetir los ensayos

Se utilizaron Windows x64 y Ubuntu 22.04 amd64 en WSL2. Seguir las instrucciones de [dependencias y SIMD](../lectura/REPRODUCIR.md), [compilación y pruebas de Cargo](../sesiones/REPRODUCIR.md), [firma](../configuracion/REPRODUCIR.md) y [empaquetado](../distribucion/REPRODUCIR.md) para el sistema de destino. El ejecutable de entrega y la copia con control de pruebas se compilan por separado. Estas órdenes se ejecutan desde la raíz con el entorno de referencia activado y una carpeta de ensayo privada vacía, indicada como `PRIVADO`.

* Definir `PYTHONPATH` con la ruta absoluta de `src`, `PYTHONUTF8=1`, `ICC_DETERMINISTIC=1`, `QT_QPA_PLATFORM=offscreen` y `PROBRAW_NATIVE_ONLY=1`. Usar directorios privados separados para `PROBRAW_HOME`, `PROBRAW_SETTINGS_DIR` y `PROBRAW_ARGYLL_CACHE_DIR`. Las claves efímeras y los datos auxiliares quedan en el entorno de ensayo.
* Definir `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con las rutas absolutas de `probraw-local` y `probraw-desktop` de la compilación autónoma, con extensión `.exe` en Windows. Usar el SDK de Qt para compilar. En Ubuntu retirar la ruta de bibliotecas del SDK al ejecutar PySide6 y usar la copia de Qt del paquete para el programa nativo. El controlador [ejecutar.py](ejecutar.py) establece esas rutas en los procesos hijos. La sonda del visor se compila en `rust/target/functional-visor`. Las sondas de sesión y de muestras comparten `rust/target/functional-desktop`. Terminar cada grupo antes de cambiar la sonda que utiliza.

### Navegación y selección

Desde el entorno de compilación de la sonda de cámara, ejecutar la primera orden. El [compilador de navegación](../carpetas/compilar.py) incluye también los ensayos de cámara y del visor. Para la misma serie de pruebas compilar una sola vez y reutilizar la sonda resultante. Usar el entorno de ejecución del paquete descrito abajo y una carpeta privada nueva para cada orden del recorrido.

```text
python rust/carpetas/compilar.py
python rust/carpetas/recorrido.py PRIVADO/normal
python rust/carpetas/recorrido.py PRIVADO/reves --inversa
```

El [recorrido](../carpetas/recorrido.py) usa una copia sintética y un servicio de sellado limitado al bucle local. El ensayo inverso retira la copia de 04.png y la repone. Cada carpeta contiene las imágenes PNG, los tiempos, los informes y la repetición de control. Un código 1 con el informe completo indica diferencias directas. Conservar los resultados de cada ejecución, incluidos los que solo difieren en las fechas. Para contrastar los resultados archivados se usa el [verificador de carpetas](../carpetas/comprobar.py) integrado en `python rust/monitor/comprobar.py`.

En Windows repetir ambas órdenes bajo una ruta de salida más larga con la misma escala y tipografía. En esta revisión se compararon dos carpetas de salida de distinta longitud. La ruta de la subcarpeta de trabajo de una de ellas ocupa cuatro líneas. Comprobar el final del nombre y la posición del árbol en `subcarpeta`, `retirada` y `repuesta`. Revisar el tiempo mostrado en `grupo`, `revelada` y `cola`. El valor puede faltar en una de las pasadas. La repetición de control mantiene la ausencia de medición cuando la referencia no ha calculado una duración.

### Cambio de perfil de cámara

Usar la misma compilación de consola autónoma y el mismo entorno Qt que en las pruebas del visor. Reservar un directorio nuevo por ejecución. Para preparar la sonda se necesita el SDK de Qt. Para ejecutar, usar el entorno del paquete, `QT_QPA_PLATFORM=offscreen`, `PROBRAW_QA_VISOR=1`, `PROBRAW_NATIVE_ONLY=1`, `ICC_DETERMINISTIC=1` y `PYTHONUTF8=1`. Mantener `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` apuntando a los binarios de la compilación. Se utilizan archivos y claves de prueba temporales y una URL de sellado local.

```text
python rust/camara/fotografia.py PRIVADO/camara
python rust/camara/fotografia.py PRIVADO/camara_manual --manual
python rust/camara/fotografia.py PRIVADO/camara_activar --activar
python rust/camara/fotografia.py PRIVADO/camara_vincular --vincular
python rust/camara/fotografia.py PRIVADO/camara_generico --generico
python rust/camara/comprobar.py
python rust/camara/comprobar.py --strict
```

Cada ejecución escribe `report.json`, `icc.json` y las capturas propias en el directorio indicado. El código 1 con informes completos indica una diferencia directa. El subdirectorio `control` contiene una segunda referencia, sincronizada con los instantes de los documentos Rust. Si las dos aplicaciones midieron un ajuste interactivo se repite la medición de Rust al mostrar el indicador. Si la referencia no midió un ajuste, el valor se deja vacío. Las fechas, los tiempos y la planificación de las tareas varían entre ejecuciones. Los dos últimos comandos comprueban las evidencias archivadas.

En Windows se repitió `--vincular` en `PRIVADO/camara_sola` y `PRIVADO/camara_repetida`. Los datos comparados se conservan en `camara_intermitente.json` y `camara_vincular.json`. El ensayo `camara_carga.json` procede de la revisión anterior. Se conserva también la serie de Linux sobre la variación del error de la referencia cuando falta el RAW.

### Entorno de las herramientas

Ejecutar `rust/imagenes/casos.py` y `rust/functional/battery.py` de la guía de distribución primero con la compilación autónoma y después con el paquete extraído. Conservar en directorios distintos los inventarios generados por `rust/monitor/inventario.py`. En Windows ejecutar después estas pruebas en PowerShell con `$app` apuntando a la ruta absoluta de la carpeta de la aplicación extraída. El primer comando solo lee el ensayo del paquete con la ruta del sistema restringida. El segundo ensayo comparte el ExifTool integrado con la referencia.

```powershell
python rust/camara/herramientas.py PRIVADO/casos PRIVADO/exiftool.json
$env:PROBRAW_TOOL_DIR = Join-Path $app 'tools/exiftool'
python rust/imagenes/casos.py PRIVADO/mismaherramienta
python rust/monitor/inventario.py PRIVADO/mismaherramienta PRIVADO/arbolmismaherramienta.json
```

Utilizar un proceso separado para el cambio de variable. En la creación del DEB el directorio de control debe permitir lectura y acceso. Para reproducir esta serie se utilizó `umask 022` en el proceso de ensamblado. Los directorios de datos privados y claves se mantuvieron restringidos. La [prueba de instalación](../instalacion/README.md) verifica el DEB y sus dos ciclos de uso sin modificar el gestor de paquetes anfitrión.

### Selección, acción de menú, carpeta y visor

Reutilizar la sonda de navegación de esta revisión y seleccionar su directorio para los cinco bloques de ajustes, visor, aplicación directa, perfiles de revelado y monitor. En PowerShell usar `$env:PROBRAW_QA_VISOR="1"`. En Bash usar `export PROBRAW_QA_VISOR=1`. Esta variable se consulta en el controlador de pruebas. Los ejecutables de distribución se comprueban aparte.

```text
python rust/ajustes/paneles.py PRIVADO/final2
python rust/ajustes/paneles.py PRIVADO/cierre
python rust/visor/abrir.py PRIVADO/visor
python rust/visor/abrir.py PRIVADO/propios --manual
python rust/visor/orden.py PRIVADO PRIVADO/orden.json
```

[El ensayo de perfiles](../ajustes/paneles.py) exige una carpeta de salida nueva. Crea una identidad Proof temporal para los tres procesos aislados, prepara la sesión para cada ejecución y compara dos fotografías DNG distintas. Los 23 estados se recorren mediante los controles de Qt. Cada paso guarda una captura y las copias de la sesión y de las dos mochilas. El informe indica los campos distintos y las huellas SHA-256 de los archivos completos. Se vuelve a leer el TIFF y se verifica cada Proof con la consola nativa. El código 1 se mantiene si hay diferencias en las ejecuciones directas.

En la tercera ejecución, que repite la referencia Python, se aportan solo las horas registradas de la sesión, los perfiles, las mochilas y los Proof. Las escrituras de ajustes pendientes anteriores al lote no consumen los dos instantes de exportación. El [verificador](../ajustes/comprobar.py) contrasta los 69 pares intermedios y los 12 finales, comprueba los 23 estados de los controles y valida las diferencias de la comparación independiente. Los archivos de control se guardan bajo `control`. Se retiran únicamente los directorios temporales del ensayo, incluidas las identidades de prueba.

[El ensayo del visor](../visor/referencia.py) abre la primera fila DNG, espera a las tareas y a la precarga, activa la acción asignada a Ctrl+R y vuelve a la imagen. En cada modalidad se conservan tres ejecuciones, Python, Rust y el control con los instantes de Rust. El autoguardado del hilo de interfaz usa su reloj propio. La hora aportada al control solo se consume al emitir la mochila desde el trabajador del lote. Se comprueba que la salida figure en el historial y que coincidan las huellas SHA-256 de los cuatro ficheros del control. El código 1 se mantiene si difieren las ejecuciones con los relojes de cada programa. [orden.py](../visor/orden.py) obtiene la posición del primer byte distinto o `null` cuando las mochilas del control coinciden.

En el visor, cotejar cada uno de los cinco estados de ambos perfiles. El resultado de la sonda conserva la representación numérica del giro que escribe cada biblioteca JSON. Verificar también el tipo y el valor en el fichero de la mochila. Para las acciones sobre un conjunto de miniaturas, continuar con la misma sonda.

```text
python rust/aplicar/acciones.py PRIVADO/directa
python rust/aplicar/acciones.py PRIVADO/manual --manual
```

[El ensayo](../aplicar/acciones.py) crea una sesión temporal con dos entradas pendientes. Primero se usa el perfil A y después los ajustes actuales. Hay un único trabajador por lote. El [recorrido de Python](../aplicar/referencia.py) y el [de Qt en Rust](../aplicar/dialog.inc) accionan los botones y la acción asociada a Ctrl+R. Las capturas son de 1440 × 900 a escala 1. Se compara cada imagen en RGB sin recortarla ni ocultar zonas. El campo `report_hash` se calcula sobre el texto original del panel en UTF-8 antes de sustituir la ruta de trabajo por `$ROOT` en la copia de consulta.

El proceso compara los ficheros sin modificar y devuelve 1 si hay diferencias, incluidas las horas documentales. En `report.json`, comprobar `direct`, `same_times`, `states`, `screens` y las huellas de `files`. La repetición de control alimenta al escritor Python con los seis instantes de Proof y los dos de la mochila que emitió Rust. El verificador local recibe tanto el TIFF como su original. Las identidades de prueba, los documentos individuales y las rutas completas se quedan en la carpeta privada. El sellado de prueba se limita a la dirección de bucle local.

La sonda anterior ya contiene las pruebas de perfiles y del monitor. Conservarla durante toda la serie para poder verificar la misma huella de ejecutable. Las [fuentes de la revisión previa](../target/probraw-0.4.4-rust-fuentes-eju8lvl2.zip) permiten repetir los ensayos de esa versión.

En Ubuntu, con Xvfb y xdotool, se puede comprobar el atajo real sobre el ejecutable de entrega. Ejecutar fuera del entorno de bibliotecas del SDK. El [controlador](../aplicar/teclado.py) crea una pantalla X11 privada y un directorio personal temporal sin fotografías. Pulsa Ctrl+R desde cada pestaña y comprueba que Esc cierre el diálogo. Compara los PNG completos y comprueba la ausencia de libpython y PySide en el proceso nativo.

~~~sh
python rust/aplicar/teclado.py "$PROBRAW_NATIVE_GUI" PRIVADO/teclado
~~~

### Perfiles de ajuste y procesamiento simultáneo

```text
python rust/grupos/lote.py PRIVADO/serie
python rust/grupos/lote.py PRIVADO/inicio-paralelo --workers 2
python rust/grupos/lote.py PRIVADO/doble --workers 2 --preparar-icc
```

[El controlador](../grupos/lote.py) crea los ocho DNG en una carpeta temporal vacía. Usa una identidad efímera común por comparación y limita el sellado al bucle local. La segunda ejecución paralela instala un ICC sRGB solo en la carpeta temporal de cada sesión. La prueba sin ICC previo puede mostrar una incidencia de acceso compartido en Windows. El resultado depende del orden de ejecución de los hilos. Cada prueba deja un `report.json`, capturas completas y archivos auxiliares en el directorio privado que se haya indicado. El código 1 señala diferencias directas incluso cuando la reproducción con las mismas fechas coincide. La prueba de control consume los instantes por fila en el orden de los grupos. No usa el orden de finalización de los hilos.

[La sonda conjunta](../ajustes/compilar.py) incluye los recorridos del monitor. La compilación de la entrega se ensaya aparte. La primera serie histórica se conserva en las [fuentes anteriores](../target/probraw-0.4.4-rust-fuentes-o15th0xw.zip). Las pruebas de carreras de la identidad C2PA y las de asignación de nombres, perfiles, balance de blancos y cancelación se repiten con los comandos siguientes.

```text
cargo test --manifest-path rust/c2pa-io/Cargo.toml --release --locked --offline
python rust/muestras/escritorio.py RUTA_COMPILACION --nef
```

### Repeticiones de Windows

Usar siempre directorios nuevos. Si un proceso falla, conservar su salida, el código, las capturas y el registro de eventos local. Un informe incompleto no permite declarar equivalencia. La [sonda Python](../grupos/referencia.py) ahora solicita el cierre de la ventana después de guardar los resultados. Antes se limitaba a ocultarla. El segundo ensayo de paneles en ambos sistemas comprueba el recorrido con el cierre nuevo. La aplicación original sigue intacta.

En Windows se conservaron los intentos fallidos `directa` y `doble` en la carpeta privada. Se ejecutaron las siguientes repeticiones.

```text
python rust/aplicar/acciones.py PRIVADO/directa2
python rust/grupos/lote.py PRIVADO/doble2 --workers 2 --preparar-icc
python rust/aplicar/acciones.py PRIVADO/directa3
```

El [comparador](comparador.py) usa las doce vistas de `directa2` para el grupo de orden de carpetas y las de `directa3` para la serie final de aplicación con perfil. Las cuatro del lote paralelo de Windows proceden de `doble2`. El orden inicial de las carpetas y los fallos al terminar el proceso de Python pueden variar entre ejecuciones. La captura completa se conserva sin alterar el árbol de directorios. Los registros de las pruebas locales solo incluyen huellas y detalles de diagnóstico de los cierres.

### Monitor y trabajos parciales

```text
python rust/monitor/reanudar.py PRIVADO/reanudar
python rust/monitor/cola.py PRIVADO/cola
python rust/monitor/cola.py PRIVADO/reloj
python rust/monitor/cola.py PRIVADO/raw --nef
python rust/monitor/auditoria.py PRIVADO/audit
```

[reanudar.py](reanudar.py) comprueba dos procesos nativos, los originales y las salidas de ambos. [cola.py](cola.py) ejecuta la referencia, la copia nativa y un segundo control de la referencia. La carpeta de resultados debe ser nueva. La identidad de prueba es común. La URL de tiempo C2PA se limita al bucle local inaccesible. Se verifican con la consola los documentos Proof de las dos primeras ejecuciones. Las rutas temporales se sustituyen por `$ROOT` en el registro de los controles. Los ficheros de salida se comparan por SHA-256 sin cambiar su contenido. El ensayo registra `report.json`, las capturas completas y el detalle de los ajustes.

La prueba de cola devuelve 1 ante diferencias en los informes con reloj real, aunque la repetición controlada coincida. Revisar `different`, `proof_differences`, `emissions` y `same_instants`. El reloj del tercer proceso solo cambia en el módulo de emisión de Proof de la referencia. Verificar que se han consumido los dos instantes y que el conjunto de salidas coincide. El registro `reloj.json` corresponde a la repetición con medición de intervalos. Los ensayos iniciales `antes.json` e `individual.json` son históricos. El segundo empleó identidades separadas. Para repetir la secuencia en otra carpeta, usar un nombre de salida nuevo.

Las últimas dos órdenes requieren la muestra NEF de la [guía de imágenes](../imagenes/REPRODUCIR.md) en su ubicación de ensayo dentro de `testdata/raw/batch`. Se trabaja sobre copias temporales. Con `--nef` se verifica también el archivo auxiliar, con sus tiempos dentro del intervalo de la ejecución y un segundo control que aporta la misma hora de escritura al módulo de la referencia. `raw0.json` conserva la comparación anterior a la corrección. La orden de auditoría habilita `PROBRAW_BATCH_AUDIT=1` solo en el proceso de ensayo y verifica las huellas del manifiesto y la presencia de la salida lineal. Conservar los detalles y las rutas de ensayo en la carpeta privada.

### Sesiones, escritura, firma y pantallas

```text
python rust/monitor/compilar.py sesiones
python rust/sesiones/prueba.py PRIVADO/proyecto
python rust/sesiones/tiff.py PRIVADO/ti1.json
python rust/monitor/firmar.py PRIVADO/firmas2
python rust/desktop/tests/layout.py
python rust/muestras/sonda.py
python rust/sesiones/esperar.py
python rust/muestras/recoger.py LAYOUT MUESTRAS PRIVADO/visual
```

La prueba de compresión vuelve a añadir la imagen antes de cada nuevo lote porque la cola retira los éxitos. La prueba de firma solicita expresamente el manifiesto mediante `PROBRAW_BATCH_AUDIT=1`, utiliza la autoridad local aislada y comprueba la transición a finalizada antes de que se retire la fila. Sustituir `LAYOUT` y `MUESTRAS` por los directorios impresos por `layout.py` y `esperar.py`. En Linux ejecutar además `python rust/plataformas/x11.py RUTA_GUI PRIVADO/general` con su servidor Xvfb aislado. Usar `python rust/monitor/comparador.py DIRECTORIO DESTINO.html` para reunir las capturas que correspondan a los registros de [records](comparador.py). El HTML distribuido contiene sus propios PNG.

### Pruebas sobre los paquetes

Extraer los archivos según la [guía de distribución](../distribucion/REPRODUCIR.md). Usar las rutas de los programas extraídos del ZIP en Windows y del DEB en Ubuntu. Repetir `python rust/sesiones/ausente.py PRIVADO/ausente.json` y las pruebas de aislamiento, regresión, argumentos, lotes, credenciales y diagnóstico de las guías anteriores. Una vez acabada la batería de imágenes, ejecutar `python rust/monitor/inventario.py PRIVADO/casos PRIVADO/arbol.json` antes de retirar los directorios de ensayo. Esta prueba contrasta las carpetas y vuelve a calcular las huellas en los tres lotes de referencia, de Rust y de control. El control de las 18 unidades se ejecuta con `python rust/verify_units.py` en el repositorio de las grabaciones. El inventario se genera con `rust-anything obligations . --check --json`. El archivo de fuentes incluye las huellas y las pruebas vinculadas, sin claves, originales NEF ni bibliotecas privadas. Para macOS seguir la [preparación por arquitectura](../plataformas/REPRODUCIR.md#macos). Esta entrega carece de un ensayo en un Mac nativo.
