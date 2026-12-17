# ProbRAW 0.4.4 · Volver a abrir una sesión

**16 de diciembre de 2026. Migración en validación.** En las dos plataformas ensayadas, la aplicación Rust recupera la sesión activa, sus dos trabajos pendientes y las preferencias de la ventana. Antes de esta corrección se abría una carpeta sin sesión y la cola parecía vacía. Los originales se conservaron durante las pruebas.

[Paquetes y fuentes](../README.md) · [Comparador sin conexión](../target/reinicio-4tjjeuri/ProbRAW-reinicio.html) · [Huellas](paquetes.sha256) · [Trabajo pendiente](../HANDOFF.md)

## Resultados

| Ensayo | Windows x64 | Ubuntu 22.04 amd64 en WSL2 |
| --- | ---: | ---: |
| Pruebas del escritorio Rust | 83 de 83 | 84 de 84 |
| Casos de consola, con 20 salidas de error esperadas | 40 de 40 | 40 de 40 |
| Vistas de arranque idénticas antes de corregir | 9 de 24 | 9 de 24 |
| Vistas de arranque idénticas después de corregir | 30 de 30 | 30 de 30 |
| Archivos INI idénticos en bytes | 10 de 10 | 10 de 10 |
| Sesiones reescritas idénticas con horas independientes | 0 de 4 | 0 de 4 |
| Sesiones reescritas idénticas con hora común | 4 de 4 | 4 de 4 |
| Vistas de escritorio idénticas en tres tamaños | 36 de 36 | 36 de 36 |
| Ventanas y teclado en X11 privado | No aplica | 46 de 46 |
| Estados de selección y cola coincidentes | 28 de 28 | 28 de 28 |
| TIFF nuevos idénticos del lote mixto | 4 de 4 | 4 de 4 |
| Informes del panel de lote idénticos | 2 de 2 | 2 de 2 |

Las [mediciones de Windows](results/windows/inicio.json) y [de Ubuntu](results/linux/inicio.json) conservan por separado las huellas de los procesos reales y de los controles. Cada arranque se coteja en **Sesión**, **Ajustar / Aplicar** y **Cola de Revelado** a escala 1. Se comprueba la geometría recibida antes de fijar el tamaño de captura. El análisis RGB usa el área completa sin redimensionar. Las imágenes de distinto tamaño del ensayo inicial cuentan como discrepancias. La comparación inicial abarcó ocho situaciones. Después se añadieron dos más para los paneles laterales.

| Recorrido | Qué se ha comprobado |
| --- | --- |
| Guardar | Dos ficheros, nombre con tilde, iluminación D50, notas, tamaño de miniatura de 164 px, avisos de recorte y separadores ajustados. |
| Reiniciar | Cada aplicación lee su propio INI, el manifiesto y la caché tras cerrar el proceso anterior. |
| Apertura cruzada | Python abre los datos que acaba de escribir Rust y viceversa. |
| Carpeta válida | Si falta la sesión, se recupera la carpeta y el tamaño excesivo se limita a 220 px. |
| Carpeta perdida | Si faltan los dos destinos se usa el directorio personal. Con un tamaño ilegible se recuperan 132 px. |
| Carpeta temporal | Se descartan las rutas temporales sin reabrir el proyecto de prueba. |
| Sesión ilegible | Se conserva el fichero dañado y se recupera la carpeta utilizable. |
| Configuración antigua | Se ignora una distribución obsoleta. El límite de tres hilos TIFF se conserva. Sin ajuste guardado, cero indica reparto automático. |
| Enfocar y cerrar | Al ocultar los paneles laterales, ambas columnas miden cero en pantalla. |
| Recuperar los paneles | La ventana siguiente recibe los tamaños guardados. Las dos columnas vuelven a estar visibles. |

### Qué cambió

La [selección de la ruta](../desktop/src/browser.rs) comprueba el directorio y admite manifiestos actuales y anteriores. El [adaptador de Qt](../desktop/src/startup.inc) recupera la geometría y los tres separadores, comparte los ajustes con Python y consulta los ajustes nativos antiguos cuando falta una clave. La lista de proyectos recientes conserva los escapes Unicode y los espacios de la referencia. La comparación en bruto del INI permitió localizar diferencias que desaparecían al interpretar sus valores. Se conservan las [huellas intermedias de Windows](results/windows/ini.json) y [de Ubuntu](results/linux/ini.json).

La [tira de imágenes](../desktop/src/thumbnail.rs) aplica la interpolación lineal al ampliar una miniatura pequeña y reutiliza el icono que ya está en memoria al mover el control. La clave de la caché usa la ruta relativa al proyecto, la marca de modificación y la longitud del archivo. Se verifican el contenido RGB de las dos entradas de disco y su lectura cruzada. Cinco patrones pequeños, incluidos casos con una dimensión de un solo píxel, se contrastaron con OpenCV.

### Alcance del comparador

Se incluyen 178 pares de arranque, escritorio y X11. El recorrido adicional de carpetas aporta 56 pares directos y 56 controles de tiempo. El [primer orden](results/windows/normal.json) deja activo el TIFF y el [orden inverso](results/windows/reves.json) deja activo el DNG. Se comprueban los dos órdenes también en [Ubuntu](results/linux/normal.json) con [la selección invertida](results/linux/reves.json). Un TIFF preexistente y las dos entradas de la cola se conservan. Se comprueban la huella de cada TIFF nuevo y su perfil ICC.

En la compilación entregada coinciden **278 de 290** parejas RGB. Coinciden **222 de las 234** comparaciones directas. Las doce diferencias se limitan al tiempo de «Último ajuste» de tres capturas por recorrido. Coinciden los 56 controles de navegación que usan el mismo valor de tiempo. En [dos pruebas anteriores de Windows](results/windows/tiempos_previos.json) la referencia llegó a mostrar `-- ms` bajo carga, en un caso al medir directamente y en el otro al repetir la prueba. El comparador de esta revisión incluye solo la compilación entregada.

Con horas independientes, los ocho manifiestos reescritos difieren en `metadata.updated_at`. En el lote mixto cambian las fechas de los documentos auxiliares y las firmas que cubren esas fechas. El control de sesión repite Python desde su entrada original con la hora registrada por Rust. El control de lote repite la referencia con las fechas y el indicador de duración comunes. Estos controles permiten aislar el origen de la diferencia. Los resultados directos determinan la aceptación.

### Distribución y limitaciones

El [inventario de Windows](results/windows/packages.json) corresponde al ZIP de 678 archivos. Se ha generado y verificado la huella de Inno Setup sin ejecutar el instalador en el equipo de trabajo. El [inventario de Ubuntu](results/linux/packages.json) corresponde al TAR.GZ y al DEB de 208 archivos. En el [primer ciclo](results/linux/deb1/result.json) y el [segundo ciclo](results/linux/deb2/result.json) de instalación y retirada en aislamiento se cotejaron 223 archivos y enlaces instalados. Las aplicaciones de los paquetes se probaron en modo autónomo. El escritorio utiliza Rust y un adaptador C++ de Qt 6. Python sigue proporcionando la referencia y las herramientas de prueba.

En los [diagnósticos de Windows](results/windows/diagnostico.json) y [de Ubuntu](results/linux/diagnostico.json), `check-amaze` coincide con Python en el informe, la salida, los errores y el código. Windows devuelve 0. Ubuntu devuelve 2 y `missing_gpl3` por la biblioteca LibRaw disponible. En Ubuntu queda sin probar el revelado con AMaZE habilitado. En `check-c2pa` ambos devuelven 0 y coinciden los errores. El informe y la salida difieren en `module_path` y `native_libraries`. Las verificaciones de firma emplean identidades de prueba y un servicio de sellado local.

Rust Anything mantiene [1.288 entradas en Windows](results/windows/obligaciones.json) y [1.289 en Ubuntu](results/linux/obligaciones.json) sin cobertura reconocida. Entre ellas hay scripts auxiliares y recursos de idiomas. Se cuentan entradas del detector. El [inventario funcional](../migration/matriz.html) sigue siendo una referencia histórica. No se han añadido exenciones.

La validación de macOS necesita un Mac con el SDK y las dependencias nativas. Quedan pendientes el escritorio Linux físico, los dispositivos de visualización reales, la instalación de Windows y la revisión de las diferencias. Se mantiene la referencia Python y sus lanzadores. Esta revisión no se ha publicado.

## Comprobación reproducible

Ejecutar desde la raíz de la copia de fuentes con Python sin optimización y las [dependencias de ensayo](../monitor/REPRODUCIR.md). El verificador ordinario coteja archivos, huellas y registros. La opción de paquetes requiere los cinco archivos de [paquetes.sha256](paquetes.sha256) dentro de `rust/target/reinicio-4tjjeuri`. Relee los contenidos, vuelve a comparar los PNG incluidos en el HTML y comprueba el DEB. La opción estricta devuelve 1 mientras falten pruebas o existan discrepancias.

```text
python rust/reinicio/comprobar.py
python rust/reinicio/comprobar.py --packages
python rust/reinicio/comprobar.py --strict
rust-anything obligations . --check --json
```

Para generar observaciones nuevas, seguir la [guía de compilación](../monitor/REPRODUCIR.md) y el [procedimiento de distribución](../distribucion/REPRODUCIR.md). Usar el SDK de Qt para compilar las sondas. En Windows se utilizó MinGW y Qt 6.11.0. En Ubuntu se compiló con el SDK de Qt 6.2.4 y se ejecutó con Qt 6.11.0 de la distribución. Para las pruebas de Cargo con la característica `standalone`, colocar las bibliotecas `native` de la misma compilación junto al ejecutable de prueba. En Linux se necesita un directorio de compilación independiente del de Windows.

```text
cargo test --manifest-path rust/desktop/Cargo.toml --release --locked --offline --features standalone -- --include-ignored
python rust/reinicio/compilar.py
python rust/explorador/compilar.py
```

Definir `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con las rutas absolutas de la compilación, `QT_QPA_PLATFORM=offscreen`, `PYTHONPATH` con la ruta de `src` y `PROBRAW_NATIVE_ONLY=1`. Usar el entorno de ejecución del paquete, retirando en Ubuntu las rutas del SDK de compilación antes de cargar PySide6. Elegir carpetas privadas nuevas y activar `PROBRAW_QA_VISOR=1` para los recorridos de navegación. `APLICACION` representa la carpeta extraída que contiene ambos ejecutables.

```text
python rust/reinicio/inicio.py PRIVADO/final
python rust/carpetas/recorrido.py PRIVADO/normal
python rust/carpetas/recorrido.py PRIVADO/reves --inversa
python rust/distribucion/diagnostico.py APLICACION PRIVADO/diagnostico.json
```

Cada prueba escribe primero las observaciones y puede devolver 1 por diferencias directas. La [sonda de arranque](compilar.py) utiliza el constructor y el cierre ordinarios con un directorio personal de ensayo y una unidad sintética. Se compila aparte y no forma parte del paquete. Los ensayos de escritorio y X11 siguen la [guía anterior](../monitor/REPRODUCIR.md). El comparador se puede reconstruir a partir de las capturas originales de esta revisión con `python rust/reinicio/comparar.py PRIVADO DESTINO.html`. La carpeta de capturas agrupa Windows en la raíz y Ubuntu en `ubuntu/`. Los registros fijan los SHA-256 de los PNG originales. Con solo los archivos de entrega, la verificación de paquetes reconstruye el HTML en memoria a partir de las imágenes integradas.
