# ProbRAW 0.4.4 · Recuperación de la cola en Windows

17 de diciembre de 2026 · [Panel de 34 grupos y capturas](analisis.html) · [Portátil](../target/cola-windows-yw9rchsa/ProbRAW-0.4.4-rust-windows-x64.zip) · [Instalador](../target/cola-windows-yw9rchsa/ProbRAW-0.4.4-rust-windows-x64-Setup.exe) · [Huellas](paquetes.sha256)

**Al reanudar, ProbRAW comprueba las entregas del lote interrumpido antes de volver a revelar.** En 16 escenarios de Windows se pasó de 65 a 51 TIFF. Se evitaron 14 exportaciones repetidas en nueve escenarios. Los originales, las recetas protegidas y el TIFF preexistente conservaron sus huellas. Las cifras corresponden a los archivos de ensayo tras los reintentos.

La aplicación sigue en validación. Se ha repetido al menos un recorrido de 12 de los 34 grupos del [manual](../../docs/MANUAL_USUARIO.es.md). Los otros 22 conservan resultados históricos. Este recuento no mide el porcentaje de migración. La beta se mantiene como referencia. El análisis actual se limita a Windows. Ubuntu y macOS quedan aplazados.

## Cómo usar la recuperación

Al abrir la sesión, leer «TIFF verificados» y «Filas restantes». Revisar cualquier fila marcada «Sin verificar». Antes de volver a procesarla conviene comprobar el original, el TIFF, su documento Proof y el perfil seleccionado. Si el destino existe, se conserva y se genera otra versión. En un RAW, revisar también el historial de exportaciones de su archivo de ajustes.

**Sesiones antiguas.** Si la foto ya constaba como terminada, se puede comprobar el par guardado. Si la interrupción ocurrió antes de registrar esa entrega, una versión antigua puede conservarla como pendiente. Revisar la carpeta de destino antes del reintento. En una de cuatro pruebas de actualización se generó una versión adicional por este motivo.

## Qué se comprobó

El defecto se reprodujo al cerrar el proceso entre la publicación del TIFF y el guardado final de la cola. Ocurría incluso con una fila ya marcada como terminada. La prueba parte de un lote de control con dos perfiles, tres fotos válidas, una ausente y otra ilegible. Hay variantes con un DNG, solo tres fotos válidas o dos trabajos simultáneos. Antes de empezar ya existe un TIFF con el nombre de la primera foto.

El [registro del lote](../desktop/src/session/checkpoint.rs) se crea al iniciar la cola. Cada entrega se vincula a la fila, la ruta de origen, el identificador de perfil y la huella de Proof. El [proceso de entrega](../desktop/src/delivery.rs) prepara el registro junto con los demás archivos y publica el TIFF al final. Al reabrir, se contrastan la firma, los nombres y los contenidos de los archivos y, si procede, el historial RAW. El guardado correcto de la sesión permite retirar los registros reconocidos. El revelado directo desde selección o carpeta queda separado de la cola.

| Prueba | Escenarios | Repeticiones evitadas | Resultado al reabrir o reintentar |
| --- | ---: | ---: | --- |
| Antes de anotar la entrega, después de anotarla y tras procesar dos filas | 3 | 3 | Quedan cuatro filas en cada caso. |
| Tres entregas con dos errores y lote de tres fotos válidas | 2 | 6 | Quedan dos errores en el primer caso y ninguna fila en el segundo. |
| Dos trabajos simultáneos | 1 | 2 | Se recogen las dos entregas antes de actualizar la tabla. |
| Archivo de sesión bloqueado y falta de espacio al guardar la sesión | 2 | 2 | La ventana se desbloquea y conserva cuatro filas. |
| DNG con archivo de ajustes | 1 | 1 | El historial conserva una exportación. |
| Cambio de perfil, cambio de TIFF, modificación de firma y pérdida del par de salida | 4 | 0 | Se señala la fila en los cuatro casos. El usuario puede volver a revelarla. |
| Espacio insuficiente al publicar y destino ocupado por otro archivo | 2 | 0 | Cero entregas al fallar, tres tras corregir el destino. Se conserva el archivo ajeno. |
| Control sin interrupción | 1 | 0 | Tres TIFF, dos errores. |

Se terminaron once procesos de ensayo de cada versión con salida 77, sin ejecutar el cierre normal. El archivo de sesión estuvo bloqueado mediante un lector real en Windows, con error 5. También se ensayó un destino ocupado, con error 183. **La falta de espacio se simuló** inyectando el error 112 en dos puntos de una copia de pruebas. No se llenó el disco. Quedan por ensayar un volumen limitado, un corte de alimentación y un cierre en mitad de la escritura.

Los 51 TIFF comunes con Rust anterior coinciden por SHA-256, incluido el ejemplar alterado de forma idéntica en ambas versiones. Al verificar las parejas finales se obtuvieron 49 resultados válidos y dos rechazos previstos, uno por cambiar un bit del TIFF y otro por cambiar la firma. Los dos ejemplares alterados se conservaron. Los documentos Proof recién generados difieren entre ejecuciones. La prueba de perfil cambia de A a B y comprueba que la compensación de exposición pasa de −0,50 a +0,75. Aún se debe ensayar la edición de un perfil manteniendo el mismo identificador.

[Prueba actual](results/windows/actual.json) · [Rust anterior](results/windows/anterior.json) · [Reapertura en la beta](results/windows/beta.json) · [Sesiones antiguas en Rust actual](results/windows/legado.json)

## Otras funciones y diferencias

- **Referencia Python.** Se abrieron en la beta tres sesiones interrumpidas con el Rust anterior. Al repetir la cola quedaron 4, 4 y 6 TIFF. La beta indicó «Completado» pese a los dos errores. Con la recuperación nueva, al interrumpir y reanudar en la misma versión quedaron tres TIFF por escenario y los dos errores visibles. Se contrastan las decisiones de recuperación y los mensajes por separado.
- **Cancelación y perfiles.** Se canceló antes del primer trabajo y durante el lote. Se comprobó el estado de los botones, la reapertura, los perfiles y el siguiente intento. Las pruebas de [cola](results/windows/cola/actual.json) y [recetas](results/windows/perfiles/recetas.json) conservan los resultados por fila.
- **Revelado directo.** En selección y carpeta coinciden 12 TIFF con Python. Con el reloj fijado coinciden 14 JSON. Con el reloj real cambian las fechas y las firmas derivadas. El monitor identifica los fallos parciales. Los comparadores de [perfil](results/windows/cola/perfil.json) y [ajuste manual](results/windows/cola/manual.json) devuelven 1 en modo estricto.
- **Compresión.** Coinciden con Python los cuatro TIFF sin compresión. Al pedir ZIP, Rust comprime y la beta omite el ajuste. Los píxeles coinciden. Los archivos ZIP coinciden con el Rust anterior.
- **C2PA.** Sin su biblioteca, el primer intento da cinco errores, incluidos los dos archivos de entrada defectuosos. Tras reparar las entradas quedan cuatro errores de soporte y cero TIFF. El [mensaje heredado](results/windows/cola/sin-firma.json) recomienda pip. En el portátil debe extraerse el ZIP completo con `c2pa/c2pa_c.dll`. Queda pendiente adaptar ese mensaje. La biblioteca está incluida en la distribución comprobada.
- **Recorte, giro y nivelado.** Ocho recorridos con escalas del 100 al 200 % produjeron 50 TIFF idénticos al Rust anterior. Los informes coinciden tras normalizar las rutas temporales. Las huellas originales de los informes y de Proof difieren.
- **Firma Proof.** Con los mismos 50 conjuntos válidos y 150 alterados, la beta y el ejecutable del ZIP coinciden en los 200 códigos de salida, la salida normal y los errores. Se ensayaron por separado otro DNG, un TIFF alterado y una firma modificada. [Resultados](results/windows/firmas200.json).
- **Escritorio.** Las posiciones de 25 controles se conservan frente al Rust anterior en los cuatro tamaños. Tres difieren de la beta. De 48 capturas, 37 coinciden con la edición Rust anterior y 11 tienen diferencias de píxeles que quedan abiertas. [Mediciones](results/windows/parejas.json). Las pruebas instrumentadas se ejecutaron con Qt fuera de pantalla. Falta la comprobación en un escritorio físico.
- **Distribución.** Se verificaron 40 casos de consola, 20 válidos y 20 errores esperados, 178 pruebas ordinarias de escritorio y dos con NEF. Se comprobaron diez series de archivos, seis sesiones y las referencias TIFF DNG y NEF. La compilación autónoma se probó sin delegar en Python. El ZIP contiene 695 archivos más su manifiesto. Solo cambió `probraw-ui.exe` frente a la edición anterior. Se comprobó el contenido del instalador sin ejecutarlo en el sistema de trabajo. Dos empaquetados del instalador tienen distinta huella. [Pruebas del escritorio](results/windows/escritorio.json) · [Autonomía](results/windows/autonomia.json) · [Paquete](results/windows/packages.json) · [Instalador](results/windows/instalador.json).

No se han dado por aceptadas las diferencias de funcionalidad, mensajes, informes o firmas. La [lista de trabajo](../HANDOFF.md) prioriza los ensayos pendientes. Los resultados del [visor](../cache_visible/RESULTADO.md) y la [comparación de firmas anterior](../contraprueba_windows/RESULTADO.md) conservan su propia versión de referencia.

## Comprobación reproducible

Desde la raíz, usar las [dependencias de desarrollo](../distribucion/REPRODUCIR.md). El verificador sin opciones controla fuentes, resultados, capturas y huellas guardadas. Para `--packages` colocar ambos archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/cola-windows-yw9rchsa`. El control estricto devuelve 1 por las diferencias pendientes. El inventario de Rust Anything se compara sobre el ZIP de fuentes extraído en un directorio nuevo. Un identificador inventariado no acredita un recorrido de usuario.

```powershell
python rust/cola_windows/comprobar.py
python rust/cola_windows/comprobar.py --packages
python rust/cola_windows/comprobar.py --strict
rust-anything obligations . --evidence --json
```

Para repetir las pruebas preparar Qt y Cargo, activar el entorno de la beta y seguir la [compilación local](../cache_visible/RESULTADO.md#comprobación-reproducible). Usar destinos de salida privados nuevos. Las sondas modifican una copia temporal del escritorio y comparten el destino de compilación. Compilarlas de una en una. El NEF opcional debe aportarse fuera de los archivos de distribución. El control de interrupción actúa únicamente en la copia instrumentada.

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
Set-ProbRawQaBuild "rust/target/local-release-4lsyyw6k"
python rust/cola_windows/sonda.py "$prueba/previa" rust/target/probraw-0.4.4-rust-fuentes-cache-windows-4lsyyw6k.zip
python rust/cola_windows/probar.py "$prueba/anterior" "$prueba/previa"
python rust/cola_windows/probar.py "$prueba/beta" "$prueba/previa" --beta despues antes todas
Set-ProbRawQaBuild "rust/target/local-release-yw9rchsa"
python rust/cola_windows/sonda.py "$prueba/nueva"
python rust/cola_windows/probar.py "$prueba/actual" "$prueba/nueva"
python rust/cola_windows/probar.py "$prueba/legado" "$prueba/nueva" --legacy "$prueba/previa" despues antes todas raw
```

Ajustar las dos rutas de compilación a las carpetas obtenidas en cada máquina. El [ZIP de fuentes anterior](../target/probraw-0.4.4-rust-fuentes-cache-windows-4lsyyw6k.zip) se comprueba por SHA-256. Los ensayos se pueden ejecutar también por grupos de nombres. Los JSON archivados reúnen los escenarios de cada versión y sustituyen las rutas temporales por `$ROOT`. Las fechas, las firmas y los nombres aleatorios de los registros pueden cambiar entre ejecuciones.

Para los demás recorridos seguir las instrucciones de [cancelación y lotes](../cola_interrumpida/RESULTADO.md#comprobación-reproducible) y de [recorte y firmas](../contraprueba_windows/RESULTADO.md), con la compilación Windows y la consola del portátil actual. La [prueba del panel](panel.js) se ejecuta en Playwright sobre el HTML local, a 1440 y 390 píxeles de ancho. [Registro del navegador](results/navegador.json).
