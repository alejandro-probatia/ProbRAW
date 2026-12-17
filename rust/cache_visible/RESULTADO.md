# ProbRAW 0.4.4 · Análisis funcional en Windows x64

17 de diciembre de 2026 · Versión de prueba · [Explorar 34 grupos y ver las capturas](cobertura.html) · [ZIP portátil](../target/cache-windows-4lsyyw6k/ProbRAW-0.4.4-rust-windows-x64.zip) · [Instalador](../target/cache-windows-4lsyyw6k/ProbRAW-0.4.4-rust-windows-x64-Setup.exe) · [SHA-256](paquetes.sha256)

**El cambio evita presentar como válida una vista antigua cuando se sustituye el RAW abierto.** También se puede detener una carpeta, conservar el trabajo terminado y localizar la imagen que falló. La aplicación sigue en validación. La referencia Python se mantiene disponible para comparar los resultados.

La revisión prioriza las funciones descritas en el [manual](../../docs/MANUAL_USUARIO.es.md). Una divergencia puede señalar un fallo de la beta. Para decidirlo se conserva el caso anterior, se comprueba la acción del usuario y se contrasta el resultado con una medida independiente cuando existe. Las diferencias aún requieren revisión. La apariencia se evalúa por su efecto en el uso, la lectura y el área de trabajo. Quedan aplazadas la integración de Ubuntu y la validación de macOS.

## Alcance de las pruebas

La [matriz](recorridos.txt) sigue los 34 grupos de [funciones declaradas](../functional/matrix.py). En esta compilación se repitieron recorridos de siete grupos. Los otros 27 conservan las pruebas y pendientes anteriores. La clasificación indica el pendiente principal de cada grupo. Hay 22 con diferencias, cinco que requieren ampliar los casos, seis que necesitan pruebas de entorno y uno con una discrepancia documental sobre idiomas. No es un porcentaje de avance.

| Recorrido repetido | Resultado medido en Windows | Límite |
| --- | --- | --- |
| [Consola y distribución](results/windows/autonomia.json) | 40 de 40 casos, 20 válidos y 20 errores esperados. TIFF de DNG y NEF de referencia correctos. ZIP descomprimido y comprobado, incluidas las pruebas de AMaZE, C2PA e ICC. | Entre los 695 archivos de la distribución solo cambió el escritorio. Se contrastó el [contenido del instalador](results/windows/instalador.json) con el ZIP y con una segunda generación. Quedan instalación y actualización reales. |
| [Escritorio](results/windows/escritorio.json) | 173 pruebas ordinarias y dos NEF. Las cuatro nuevas prueban la detención y el cambio del original. Formato y Clippy correctos. | Se utilizó Qt fuera de pantalla. La prueba de una función mediante instrumentación se ejecuta en una compilación auxiliar. El paquete contiene el escritorio ordinario. |
| [Imagen activa](results/windows/actual.json) | 28 estados y 20 rutas. Al deseleccionar A y dejar B, la nitidez 73 se guarda en B. | Siete selecciones difieren de la beta. Se conserva la [justificación de la corrección](../archivo_visor/RESULTADO.md). |
| [Visor](results/windows/pixel/actual) | 180 vistas a 1:1, 88.067.726 posiciones, 400 clics sobre píxeles y cinco recortes. Se probaron escalas del 100, 125, 150, 175 y 200 %. | El cambio entre monitores físicos sigue pendiente. |
| [Recorte, giro y nivelado](results/windows/casos) | Ocho secuencias con 50 TIFF idénticos byte a byte a los de [Rust anterior en Windows](../recorte/RESULTADO.md). Las 50 verificaciones de firma terminaron con código 0. | Los informes coinciden tras sustituir la ruta temporal. Sus huellas originales y las de Proof difieren en los 50 casos. Se conserva abierta la comparación estricta. |
| [Pestañas y controles](results/windows/parejas.json) | Se mantuvieron las 25 posiciones de Rust en los cuatro tamaños. Tres posiciones difieren de la beta. En 48 comparaciones con Python coinciden las regiones medidas del visor y ocho ventanas completas. | Se pidieron 1800 × 1020, 1440 × 900, 1366 × 768 y 1280 × 700. Las dos menores se midieron también con altura 890 para comparar la disposición común. La igualdad global de píxeles queda como diagnóstico. |
| [Muestras y referencias](results/windows/visual.json) | Los cuatro tamaños repiten las mismas 19 diferencias de la versión Rust anterior frente a la beta. Hay 15 celdas, dos mensajes y dos registros de marcador manual. | [Cambio de referencia](../lecturas_lab/RESULTADO.md) y [color manual](../marcadores_lab/RESULTADO.md) siguen pendientes de revisión. |
| [Caché del visor](results/windows/cache.json) | 17 acciones en dos aperturas. Los seis casos iniciales coinciden con la [decisión de la beta](results/windows/referencia.json). | La prueba de Python termina al iniciar el trabajo. Las acciones posteriores se comprueban en Rust, antes y después, con entradas conocidas. |

Las filas separan las pruebas técnicas de los recorridos. No se suman como casos independientes. El [inventario anterior de Rust Anything](../recorte/cobertura.html) se conserva como historial. Un grupo ensayado no acredita automáticamente todas las funciones internas.

## Qué hacer si falla una foto

1. En **Ajustar / Aplicar**, pulsar el icono de foto para la imagen abierta o el de carpeta para los RAW visibles. Al cambiar de directorio puede seguir abierta una foto del anterior. El botón de carpeta actúa sobre el directorio visible.
2. Comprobar el número de fotos del aviso. Al rechazarlo no comienza el lote. El TIFF y el archivo de texto de la prueba no entran en el recuento.
3. Para interrumpir, pulsar **Detener caché** o **Esc**. La aplicación termina la foto en curso antes de detenerse. Volver a pulsar la carpeta aprovecha lo terminado.
4. Si aparece **Ver errores de caché**, abrir el detalle para identificar la ruta y copiar el diagnóstico. Si se ha sustituido la imagen abierta, volver a abrirla antes de preparar la vista.

### Evidencia del fallo y de la corrección

| Acción | [Versión anterior](results/windows/anterior-cache.json) | [Versión actual](results/windows/cache.json) |
| --- | --- | --- |
| Intentar rechazar la carpeta | Empezaba sin preguntar. | Solicita confirmación de cuatro RAW. Al rechazar se mantiene el estado inicial. |
| Sustituir el DNG seleccionado por otro en la misma ruta | Indicaba una vista reutilizada. | Comprueba el contenido antes de reutilizar, informa del cambio y pide reabrir. |
| Parar durante el primer archivo | La preparación continuaba. | Tanto con el botón como con Esc termina una foto y deja tres pendientes. Se rechaza el cierre durante el trabajo. |
| Reanudar con un DNG dañado | El resumen anterior daba solo cantidades. | Dos vistas nuevas, una reutilizada y un error copiable. Al repetir, tres reutilizadas y un error. |
| Cambiar una sola receta y reabrir | Se usaba el ajuste de cada foto en Rust. | Se mantiene ese criterio. Una vista nueva, dos reutilizadas y el archivo dañado. La beta aplicaba la receta activa al conjunto. |

Se comprobó la integridad de 18 archivos por apertura. El duplicado que se sustituye deliberadamente está fuera de ese recuento. Entre aperturas solo se modificó la receta de la tercera foto en ese conjunto. Al rechazar la limpieza se reutilizaron las tres vistas válidas. Al confirmarla se retiraron los archivos de caché previstos y se preservaron una nota, un PNG ajeno y la medición MTF. El error sigue incluyendo la identificación histórica LibRaw/rawpy del diagnóstico de consola.

## Prioridad de las siguientes pruebas

1. **Datos y persistencia.** Cambiar de carpeta durante una lectura lenta, reabrir recetas antiguas y repetir con RAW grandes de varias cámaras. Validar las rutas y el guardado con dos instancias. Ensayar falta de espacio en un volumen de prueba y recuperación después de un cierre forzado.
2. **Color e informes.** Repetir con carta fotografiada y monitor calibrado. En la primera fila de la prueba de referencia, ΔE76 pasa de 0,03 en la beta a 41,58 en Rust hasta refrescar. La diferencia se estudia con el conjunto activo. El [ensayo de LibRaw](../color_dng/RESULTADO.md) permanece separado de la distribución. Comparar fechas, rutas y firmas sin ocultar las diferencias del documento completo.
3. **Windows físico.** Revisar teclado, accesibilidad, foco, diálogos nativos, Explorador, perfiles del monitor y recuperación después de la actualización. Comprobar el instalador en una máquina aislada.

## Comprobación reproducible

Desde la raíz, con las [dependencias de desarrollo](../distribucion/REPRODUCIR.md), ejecutar por separado las órdenes siguientes. El control sin opciones comprueba las fuentes, los registros y las imágenes conservadas. Para `--packages` se necesitan los dos archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/cache-windows-4lsyyw6k`. La opción `--strict` devuelve 1 por las diferencias pendientes en Windows.

```powershell
python rust/cache_visible/comprobar.py
python rust/cache_visible/comprobar.py --packages
python rust/cache_visible/comprobar.py --strict
rust-anything obligations . --evidence --json
```

Para repetir la prueba de caché, ajustar la primera ruta a la compilación local con `--standalone` y usar directorios de salida nuevos. Se necesita el entorno de desarrollo de Qt, Cargo y la beta. Los programas de uso normal funcionan sin intérprete Python en las pruebas realizadas.

```powershell
$base = (Resolve-Path "rust/target/local-release-4lsyyw6k").Path
$env:PROBRAW_NATIVE_GUI = "$base/probraw-desktop.exe"
$env:PROBRAW_NATIVE_CLI = "$base/probraw-local.exe"
$env:PROBRAW_QA_VISOR = "1"
$env:PROBRAW_NATIVE_ONLY = "1"
$env:ICC_DETERMINISTIC = "1"
$env:QT_QPA_PLATFORM = "offscreen"
$env:QT_QPA_PLATFORM_PLUGIN_PATH = "$base/platforms"
$env:PYTHONPATH = "$PWD/src"
$env:PYTHONUTF8 = "1"
python rust/cache_visible/referencia.py rust/target/beta-cache.json
python rust/cache_visible/sonda.py rust/target/sonda-cache
python rust/cache_visible/probar.py rust/target/ensayo-cache rust/target/sonda-cache
```

La [sonda](sonda.py) admite como segundo argumento el ZIP anterior de fuentes identificado por SHA-256. El código de [instrumentación](ensayo.inc) se inserta en una copia temporal. Ejecutar por separado los ensayos de imagen activa, lecturas y zoom porque comparten un destino de compilación. Se descartó una primera medición de lecturas interrumpida por la sustitución del ejecutable auxiliar. La repetición aislada completó los cuatro tamaños y conservó las 76 diferencias directas. Las rutas de sesión del ensayo se sustituyen por `$ROOT` en los registros. Las huellas de los documentos originales se guardan por separado.
