# ProbRAW 0.4.4 · Apertura, ajustes y exportación en Windows

17 de diciembre de 2026 · [Matriz de 34 grupos y capturas](analisis.html) · [Portátil](../target/apertura-windows-3n10u7sh/ProbRAW-0.4.4-rust-windows-x64.zip) · [Instalador](../target/apertura-windows-3n10u7sh/ProbRAW-0.4.4-rust-windows-x64-Setup.exe) · [Huellas](paquetes.sha256)

## Resultado de la revisión

La consola y el escritorio de Windows se ejecutan sin intérprete Python en los recorridos comprobados. Python sigue como referencia de la beta y herramienta de pruebas. **Sigue abierta la validación funcional.** La [matriz del manual](analisis.html#groups) identifica los 16 de 34 grupos con controles repetidos en esta revisión. Los otros 18 conservan evidencia de compilaciones anteriores. El recuento no equivale al porcentaje de migración.

La prueba compara la [revisión anterior](../cambio_foto/RESULTADO.md) con la actual. Cada una ejecutó 112 acciones en 15 escenarios. Se comprobaron los 60 TIFF individuales, dos TIFF de lote y 20 PNG de cada revisión. Qt se ejecutó en Windows en modo `offscreen`. La instrumentación está en una copia de pruebas del escritorio. La consola, el ejecutable distribuido y el paquete portátil se verificaron por separado.

**Si se utilizó una versión anterior**, conviene revisar los TIFF guardados desde Archivo a partir de imágenes ya procesadas. En la tira y los lotes conviene contrastar la exposición declarada en Proof con el resultado esperado. Los defectos se reprodujeron con imágenes de prueba y no se modificaron entregas del usuario.

## ¿Entregan la misma foto el menú y la miniatura?

Para cada archivo se utilizó Abrir imagen, se guardaron PNG y TIFF, se eligió la misma foto por la tira, se exportó de nuevo y se repitió la apertura desde Archivo. Se comparó cada TIFF con el original decodificado o el revelado del DNG. La tabla muestra la diferencia máxima absoluta por muestra en 16 bits frente a la imagen ya procesada. Para convertir una muestra de 8 a 16 bits se multiplica por 257.

| Entrada | Menú anterior | Menú actual | Miniatura actual | Muestras RGB por salida |
| --- | ---: | ---: | ---: | ---: |
| TIFF de 8 bits | 13.970 | 0 | 0 | 259.200 |
| PNG de 8 bits | 13.970 | 0 | 0 | 259.200 |
| JPEG decodificado | 13.970 | 0 | 0 | 259.200 |
| Rampa TIFF de 16 bits | 13.970 | 0 | 0 | 1.152 |
| DNG revelado | Coincide con Python | Coincide | Coincide | 1.036.800 |

Al guardar por el menú se aplicaba de nuevo gamma 1,8. En el TIFF de control, la diferencia media con la vista sRGB bajó de 34,175637 a cero sobre una escala de 255. En los cuatro originales procesados se conservan las 778.752 muestras RGB por recorrido. Coinciden por las tres vías los píxeles, el ICC, la receta, la configuración de revelado y los bytes anteriores a la firma de cada uno de los cinco TIFF. La fecha, las firmas y los documentos Proof completos varían. Se comprobaron por separado la selección y la verificación criptográfica local de las entregas.

## Cambios observables en Windows

| Operación | Resultado comprobado |
| --- | --- |
| Exposición de la tira | Antes el visor y la exportación podían ignorar el ajuste. Ahora +1 EV duplica las muestras hasta 65.535. Deshacer y Rehacer restauran exactamente ambas versiones. |
| Curva | La curva sRGB, la exposición y su combinación dan el mismo resultado desde Archivo y desde la tira. Se comprobaron cuatro resultados distintos sobre la foto de control. |
| Receta | Al importar la receta sRGB se recuperan su espacio y curva. El ICC y los píxeles coinciden con la apertura directa con receta. Deshacer vuelve a ProPhoto RGB y Rehacer restaura sRGB. |
| Asignación de ICC | Al elegir sRGB, Adobe RGB o ProPhoto RGB cambia el ICC y se conservan las muestras. Es una asignación de perfil. La conversión de color entre perfiles requiere otra operación. |
| Nitidez | Volver a abrir la misma foto conserva su nitidez del 73 %. La sustitución por otra foto con el mismo nombre ya no hereda la nitidez del 70 % del ensayo de sustitución. |
| Cambios en disco | Si el original cambia con la foto abierta, ambas vías impiden guardar. Al restituirlo se permite la entrega. Solo se sustituyeron copias generadas para la prueba. |
| Lote | Antes, incluso desactivando los ajustes se registraba −1 EV. Ahora la opción activada entrega la foto a −1 EV y desactivada conserva el original a 0 EV. La medición independiente redondea al entero par en los empates. |
| PNG | Las 20 vistas guardadas coinciden con las muestras sRGB del visor. Las cinco comparables con Python coinciden byte a byte. |

El [contraste](results/windows/contraste.json) conserva las huellas previas y posteriores a la zona de firma y los cinco cálculos independientes de exposición. Se compararon 259.200 muestras por cálculo. Las fotografías finales y las claves de prueba se mantienen fuera del archivo de fuentes.

## Decisiones que requieren revisión

- Las fotos ya procesadas sin receta empiezan con una curva identidad y balance fijo con multiplicadores unitarios. Los informes indican que no se han aplicado ganancias de la cámara. Se respetan las recetas explícitas y los ajustes guardados. Se revisó la expectativa de una prueba antigua que aún pedía balance de cámara en una rampa TIFF y se añadió una prueba específica de ambas vías de apertura.
- Para un TIFF procesado que recibe explícitamente una receta científica de RGB de cámara, la exportación fotográfica utiliza sRGB, igual que la vista sin perfil. Este comportamiento provisional evita etiquetar la foto como una medición de cámara. No se modificó el revelado científico de originales RAW. Falta revisar la política de perfiles en esta situación.
- La beta carece de la misma orden de apertura. Se utilizaron 15 acciones en sus cinco recorridos comunes de miniatura, PNG y revelado. Python generó cinco TIFF firmados. En cuatro casos comunicó después un error de paridad de color y en el DNG no registró la entrega en el historial. En ese DNG, descartar los 8 bits bajos produce una diferencia media de 0,322678 y máxima de 13 niveles sobre 255. Al redondear como el visor antes de convertir a sRGB, las 1.036.800 muestras coinciden. En la rampa procesada la beta aplicó la segunda curva sin mostrar el aviso. La beta sigue intacta para reproducir los resultados.
- Queda abierta la comparación estricta de TIFF e informes firmados, fechas, rutas auxiliares, mensajes, cancelación, compresión e historial. La firma de ensayo es local. Siguen pendientes la confianza externa, el sellado de tiempo, más cámaras y perfiles, los diálogos del sistema, el escalado en monitores físicos y la instalación real. Ubuntu y macOS quedan aplazados.

## Controles de regresión

- Se repitieron 60 acciones de selección y se confirmaron 38 TIFF con la misma foto, detalle, dimensiones y píxeles que en la corrección anterior. Los 19 estados de historial de TIFF y 23 de DNG reproducen los de la [prueba de recetas](../historial_receta/RESULTADO.md).
- Se probaron una cola mixta, su cancelación y recuperación y la ausencia de C2PA. Coinciden los cuatro TIFF de control de la prueba de cola. No se repitieron los once cierres forzados de una revisión anterior.
- Las 187 pruebas ordinarias de escritorio y dos con NEF pasaron. También pasaron el control de formato, Clippy, 40 casos de consola y la prueba autónoma con cinco bibliotecas y 23 opciones. Se conservó la consola de la revisión anterior comprobando su SHA-256. En el ZIP se repitieron 1.492 comparaciones de argumentos y 32 pares de procesos sin diferencias.
- La versión portátil contiene 695 archivos de carga y el manifiesto. Solo cambió el ejecutable gráfico respecto al manifiesto anterior. Se comprobó el contenido del instalador y de una segunda compilación del instalador. No se instaló. Las huellas de ambos instaladores difieren.
- En cuatro tamaños de ventana coinciden con la revisión Rust previa las posiciones de 25 controles. Hay tres diferencias de geometría con la beta por tamaño. Coinciden exactamente 38 de las 48 capturas comparadas entre las dos compilaciones Rust. Se comprobó además la navegación del panel a 1.440 y 390 píxeles de ancho.

## Comprobación reproducible

Desde la raíz, preparar las [dependencias de desarrollo](../distribucion/REPRODUCIR.md). El verificador controla fuentes y resultados guardados. El [paquete de fuentes](../target/probraw-0.4.4-rust-fuentes-apertura-windows-3n10u7sh.zip) contiene el código y los controles. El [registro de reconstrucción](../target/probraw-0.4.4-rust-comprobacion-apertura-windows-3n10u7sh.json) se guarda por separado junto al ZIP. La opción `--packages` requiere los dos archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/apertura-windows-3n10u7sh`. El control `--strict` devuelve 1 por las diferencias pendientes. El inventario de Rust Anything se compara sobre el ZIP de fuentes en un directorio nuevo. Los 1.306 identificadores de referencia permiten comprobar la continuidad del inventario.

```powershell
python rust/apertura_windows/comprobar.py
python rust/estado/generar.py --check
python rust/verify_units.py --sources
python rust/apertura_windows/comprobar.py --packages
python rust/apertura_windows/comprobar.py --strict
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
Set-ProbRawQaBuild "rust/target/local-release-sgun41nk"
python rust/apertura_windows/sonda.py "$prueba/previa" rust/target/probraw-0.4.4-rust-fuentes-foto-windows-sgun41nk.zip
python rust/apertura_windows/probar.py "$prueba/antes" "$prueba/previa"
python rust/apertura_windows/probar.py "$prueba/python" --beta
Set-ProbRawQaBuild "rust/target/local-release-3n10u7sh"
python rust/apertura_windows/sonda.py "$prueba/nueva"
python rust/apertura_windows/probar.py "$prueba/actual" "$prueba/nueva"
python rust/apertura_windows/contrastar.py "$prueba/antes" "$prueba/actual" "$prueba/python" "$prueba/contraste.json"
python rust/cambio_foto/sonda.py "$prueba/seleccion"
python rust/cambio_foto/probar.py "$prueba/regresion" "$prueba/seleccion" perfil beta rapida cambio carpeta lectura ajustes raster grande formatos
python rust/historial_receta/sonda.py "$prueba/recetas"
python rust/historial_receta/probar.py "$prueba/tiff" tiff "$prueba/recetas" --dialog
python rust/historial_receta/probar.py "$prueba/dng" dng "$prueba/recetas" --dialog
python rust/cola_interrumpida/sonda.py "$prueba/cola"
python rust/cola_interrumpida/probar.py "$prueba/mixta" "$prueba/cola"
python rust/cola_interrumpida/probar.py "$prueba/reanudar" "$prueba/cola" --cancel
New-Item -ItemType Directory -Path "$prueba/aislada" | Out-Null
Copy-Item -LiteralPath "$prueba/cola/probraw-desktop.exe" -Destination "$prueba/aislada/probraw-desktop.exe"
python rust/cola_interrumpida/probar.py "$prueba/incompleta" "$prueba/aislada" --without-c2pa
python rust/mandos/diseno.py "$PWD/rust/target/local-release-sgun41nk/probraw-desktop.exe" --sizes 1800x1020 1440x900 1366x768 1280x700
```

El [plan de acciones](probar.py), el [controlador Qt](ensayo.inc) y la [referencia Python](referencia.py) permiten reconstruir el ensayo. La prueba de Qt se ejecuta en modo `offscreen` y requiere un directorio identificado como prueba. El receptor de sellado se fija a una dirección local no disponible para que la comparación no envíe archivos. Los controles no acreditan confianza externa ni sustituyen la revisión de las diferencias.
