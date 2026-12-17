# ProbRAW 0.4.4 · Selección y exportación en Windows

17 de diciembre de 2026 · [Matriz de 34 grupos y capturas](analisis.html) · [Portátil](../target/foto-windows-sgun41nk/ProbRAW-0.4.4-rust-windows-x64.zip) · [Instalador](../target/foto-windows-sgun41nk/ProbRAW-0.4.4-rust-windows-x64-Setup.exe) · [Huellas](paquetes.sha256)

**Al exportar inmediatamente después de cambiar de foto se podía guardar y firmar la imagen anterior.** El fallo se reprodujo en la [versión de Windows anterior](../cola_windows/RESULTADO.md). La versión corregida produjo 38 TIFF, todos de la foto solicitada. Cada firma de Proof se verificó contra el original y el TIFF correspondientes. Las 60 acciones de control incluyen cancelaciones, archivos dañados, cambios de carpeta y una orden de apertura. Se eligieron para provocar fallos. Sus resultados no estiman la frecuencia del problema en el uso cotidiano.

**Revisión de entregas anteriores.** Cuando se hubiera ordenado la exportación mientras cargaba otra foto, conviene cotejar el campo `subject.source_raw` de Proof, la ruta y la huella SHA-256 del original previsto. Una firma válida permite comprobar los archivos que se firmaron. Por sí sola no acredita qué miniatura eligió el usuario. En este trabajo se utilizaron fotografías de prueba y no se modificaron entregas del usuario.

## Cómo cambia el trabajo en el visor

- Archivo incorpora Abrir imagen y Exportar TIFF, con Ctrl+Alt+O y Ctrl+Alt+S. El botón y el menú utilizan la misma orden de exportación.
- Si B está seleccionada y aún se ve A, el diálogo espera la carga de B. Una segunda petición para la misma foto abre un solo diálogo. Si se selecciona C, se borra la selección o cambia el directorio, se descarta la petición pendiente. La recarga muestra la carpeta actual. El fallo de lectura de B no exporta A.
- Se vuelve a comprobar el origen tras cerrar el diálogo y antes de escribir. Dos rutas de nombre idéntico son dos fotos distintas. El historial de cada DNG registra sus propias entregas.
- La receta recoge la referencia de carta y los argumentos de Argyll visibles. En una sesión abierta, el ICC genérico se conserva en su carpeta de perfiles. En la prueba con calidad alta se registraron `-qh -al -u -R` y la referencia de carta elegida. Sin sesión activa se usa el perfil disponible sin crear una sesión implícita.
- Al exportar un TIFF, PNG o JPEG desde la tira de imágenes se evita aplicar una segunda curva de revelado y se mantienen los ajustes de edición. La ruta de apertura con una receta explícita sigue separada.
- Si falta `c2pa\c2pa_c.dll` en la distribución, la interfaz indica cómo reparar el paquete y reiniciar. Se probó la ausencia del componente en una copia aislada.

## Resultados de Windows

| Grupo del ensayo | Acciones | TIFF anteriores | Origen equivocado antes | TIFF actuales | Origen equivocado ahora |
| --- | ---: | ---: | ---: | ---: | ---: |
| Menú, atajos, botón y repetición | 9 | 7 | 4 | 7 | 0 |
| Cambio de selección y DNG dañado | 8 | 6 | 6 | 3 | 0 |
| Directorios y nombres repetidos | 6 | 5 | 3 | 3 | 0 |
| Lectura en curso y diálogo abierto | 6 | 5 | 2 | 2 | 0 |
| Ajustes y reapertura | 8 | 7 | 2 | 6 | 0 |
| TIFF procesados | 6 | 6 | 3 | 4 | 0 |
| 512 miniaturas | 5 | 3 | 3 | 3 | 0 |
| Sesión, carta e ICC | 3 | 3 | 1 | 3 | 0 |
| Secuencia comparada con Python | 5 | 5 | 3 | 3 | 0 |
| PNG y JPEG | 4 | 4 | 2 | 4 | 0 |
| **Total** | **60** | **51** | **29** | **38** | **0** |

En la carpeta grande se usaron copias idénticas. Para comprobar qué elemento se entregó se comparó la ruta de la selección con la de Proof. Los DNG A y B de una misma carpeta contienen datos diferentes y sus salidas se comparan también por píxeles. La nitidez de B se conservó en 0,73 al reabrir, con la misma matriz RGB. En una segunda prueba B conservó 0,42 y C, 0,25. Otra B en una carpeta distinta mantuvo su propio ajuste.

La [matriz](analisis.html) distingue ensayos parciales repetidos en 13 grupos y antecedentes en otros 21. Los grupos proceden del manual. No representan un porcentaje de migración. El [registro por archivo](results/windows/contraste.json) enlaza las medidas con los resultados de [Rust anterior](results/windows/antes/rapida.json), [Rust actual](results/windows/actual/rapida.json) y [Python](results/windows/python/beta.json).

## Color e integridad

En el TIFF de control de ocho bits, la diferencia media con el visor al leer la salida como sRGB pasó de 34,181 a 0,0102 niveles sobre 255. En diez comparaciones con TIFF, PNG y JPEG coincidieron 1.817.856 de 1.817.856 muestras decodificadas. La ampliación de ocho a dieciséis bits equivale a multiplicar por 257. No se aplicó una tolerancia a las muestras.

La prueba del visor es distinta. Se compararon 20 vistas con el TIFF convertido mediante su ICC. El máximo fue 3 niveles al redondear a ocho bits antes de la transformación colorimétrica y 14 al conservar el byte alto como hace Pillow al abrir el TIFF. Se guardan ambas mediciones. La segunda supera en algunos casos el umbral máximo de 12 de la beta. El redondeo no sustituye al criterio estricto. Falta validar con cartas físicas, perfiles de monitor y más cámaras.

En las tres exportaciones comunes con Python se compararon una foto A y dos exportaciones de B. Coincidieron la receta, la matriz RGB de 720 × 480 píxeles, el perfil ICC y los primeros 2.076.580 bytes de cada TIFF hasta el segundo directorio de imagen, que contiene la etiqueta C2PA 52545. La firma cambia y los archivos completos tienen huellas diferentes. La identidad de prueba es local y no se usó un servicio externo de sellado de tiempo.

## Diferencias que requieren revisión

1. Python dejó los TIFF y Proof de B en disco y mostró un error de paridad de color antes de actualizar la ficha de ajustes. Su mensaje registró una media de 0,323, percentil 99 de 3 y máximo de 13. Rust conserva las entregas verificadas en la ficha. La nueva prueba coteja los valores de imagen y el visor. No introduce en el ejecutable el rechazo posterior a la firma de la beta.
2. En la secuencia A → B → C, Python ya había iniciado B cuando llegó la siguiente selección. Rust descarta la solicitud si sigue pendiente. Los mensajes de error, los nombres sugeridos y la gestión de la lectura fallida también difieren.
3. Sin sesión activa, Python creó una carpeta de perfiles. Rust usó el ICC disponible, con la misma huella. La ruta auxiliar y las huellas de los ajustes que la incluyen cambian. Las fechas y firmas de nuevas entregas impiden la identidad binaria completa.
4. La cola entregó tres TIFF y señaló dos errores en el lote mixto. Al reparar las entradas se contrastaron cuatro archivos idénticos con la versión anterior. Se comprobó la cancelación, la reapertura y la recuperación. Siguen abiertos los mensajes y las diferencias de compresión con la beta. La revisión de [cierres bruscos](../cola_windows/RESULTADO.md) corresponde a la compilación anterior.

## Alcance técnico

La validación de Windows incluye 182 pruebas ordinarias de escritorio, dos adicionales con NEF, formato y Clippy. La consola conserva su huella. Se validaron 40 casos de consola, con 20 resultados correctos y 20 errores esperados, diez series de cuatro archivos, seis comprobaciones de sesión y los TIFF de referencia DNG y NEF. El ZIP contiene 695 archivos de aplicación y un manifiesto. El instalador se inspeccionó sin instalarlo.

En las cuatro dimensiones ensayadas, de 1280 × 700 a 1800 × 1020, las posiciones de 25 controles coincidieron con Rust anterior. Se mantienen tres diferencias respecto a la beta. De 48 capturas, 37 coincidieron píxel a píxel con la revisión Rust previa. Se priorizó la función. Qt funcionó fuera de pantalla. Se usaron copias instrumentadas para accionar las órdenes y responder a los diálogos de Qt. La edición distribuida se comprobó por separado. El teclado físico, el diálogo nativo de Windows, la instalación y la actualización reales quedan pendientes.

La beta y los scripts de Python se usan para la comparación y para dirigir las pruebas de desarrollo. Las rutas de ejecución nativa se ensayaron con `PROBRAW_NATIVE_ONLY=1`. No se evaluó la integración de Ubuntu ni se validó macOS.

## Comprobación reproducible

Desde la raíz, preparar las [dependencias de desarrollo](../distribucion/REPRODUCIR.md). El verificador controla fuentes y resultados guardados. La opción `--packages` requiere los dos archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/foto-windows-sgun41nk`. El control `--strict` devuelve 1 por las diferencias pendientes. El inventario de Rust Anything se compara sobre el ZIP de fuentes en un directorio nuevo. Los 1.306 identificadores de referencia permiten comprobar la continuidad del inventario.

```powershell
python rust/cambio_foto/comprobar.py
python rust/cambio_foto/comprobar.py --packages
python rust/cambio_foto/comprobar.py --strict
rust-anything obligations . --evidence --json
```

Para repetir las interacciones, preparar la [compilación local](../cache_visible/RESULTADO.md#comprobación-reproducible), activar el entorno de la beta y adaptar las dos rutas de compilación a sus directorios reales. La [sonda](sonda.py) usa una copia temporal del escritorio y admite el ZIP de fuentes de la revisión anterior para repetir el fallo. Construir una sonda cada vez. Las claves locales, las fotografías generadas para este ensayo, las entregas completas y los registros sin filtrar quedan fuera del archivo de fuentes. El [comparador](contrastar.py) requiere las carpetas privadas completas de las tres ejecuciones.

```powershell
$prueba = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $prueba | Out-Null
New-Item -ItemType Directory -Force -Path tmp | Out-Null
$env:QT_QPA_PLATFORM = "offscreen"
$env:PROBRAW_QA_VISOR = "1"
$env:PROBRAW_NATIVE_ONLY = "1"
$env:ICC_DETERMINISTIC = "1"
$env:PYTHONPATH = "$PWD/src"
$env:PYTHONUTF8 = "1"
$env:PROBRAW_HOME = "$prueba/home"
$env:PROBRAW_SETTINGS_DIR = "$prueba/settings"
$env:PROBRAW_ARGYLL_CACHE_DIR = "$prueba/cache"
$env:C2PA_TIMESTAMP_URL = "http://127.0.0.1:1/stamp"
function Set-ProbRawQaBuild([string]$base) {
    $base = (Resolve-Path -LiteralPath $base).Path
    $env:PROBRAW_NATIVE_GUI = "$base/probraw-desktop.exe"
    $env:PROBRAW_NATIVE_CLI = "$base/probraw-local.exe"
    $env:QT_PLUGIN_PATH = $base
    $env:QT_QPA_PLATFORM_PLUGIN_PATH = "$base/platforms"
}
Set-ProbRawQaBuild "rust/target/local-release-yw9rchsa"
python rust/cambio_foto/sonda.py "$prueba/previa" rust/target/probraw-0.4.4-rust-fuentes-cola-windows-yw9rchsa.zip
python rust/cambio_foto/probar.py "$prueba/antes" "$prueba/previa" perfil beta rapida cambio carpeta lectura ajustes raster grande formatos
python rust/cambio_foto/probar.py "$prueba/python" --beta
Set-ProbRawQaBuild "rust/target/local-release-sgun41nk"
python rust/cambio_foto/sonda.py "$prueba/nueva"
python rust/cambio_foto/probar.py "$prueba/actual" "$prueba/nueva" perfil beta rapida cambio carpeta lectura ajustes raster grande formatos
python rust/cambio_foto/contrastar.py "$prueba/antes" "$prueba/actual" "$prueba/python"
python rust/cola_interrumpida/sonda.py "$prueba/cola"
python rust/cola_interrumpida/probar.py "$prueba/mixta" "$prueba/cola"
python rust/cola_interrumpida/probar.py "$prueba/reanudar" "$prueba/cola" --cancel
New-Item -ItemType Directory -Path "$prueba/aislada" | Out-Null
Copy-Item -LiteralPath "$prueba/cola/probraw-desktop.exe" -Destination "$prueba/aislada/probraw-desktop.exe"
python rust/cola_interrumpida/probar.py "$prueba/incompleta" "$prueba/aislada" --without-c2pa
python rust/mandos/diseno.py "$PWD/rust/target/local-release-yw9rchsa/probraw-desktop.exe" --sizes 1800x1020 1440x900 1366x768 1280x700
```

El [plan de acciones](probar.py), el [controlador Qt](ensayo.inc) y la [referencia Python](referencia.py) permiten reconstruir el ensayo. La prueba de Qt se ejecuta en modo `offscreen` y requiere un directorio identificado como prueba. El receptor de sellado se fija a una dirección local no disponible para que la comparación no envíe archivos. Los controles no acreditan confianza externa ni sustituyen la revisión de las diferencias.
