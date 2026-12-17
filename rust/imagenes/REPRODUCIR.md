# Reproducción de la revisión de imágenes

La referencia es ProbRAW 0.4.4 en el commit `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8`. Ejecutar desde la carpeta que contiene `rust` y `src`. Usar Python 3.12 con las dependencias de desarrollo para las comparaciones. Las aplicaciones empaquetadas son autónomas.

## Evidencia archivada

Descomprimir el archivo de fuentes en una carpeta nueva. Para comprobar los paquetes, colocar los dos archivos comprimidos de las aplicaciones y el HTML indicados en [paquetes.sha256](paquetes.sha256) en `rust/target`.

```text
python rust/imagenes/comprobar.py
python rust/verify_units.py --sources
python rust/imagenes/comprobar.py --packages
python rust/imagenes/comprobar.py --strict
```

La primera orden comprueba huellas, versiones, resultados y diferencias. La segunda coteja las unidades de Rust Anything con el inventario registrado. La tercera verifica los miembros de los paquetes y vuelve a calcular las diferencias de cada par PNG integrado. La cuarta devuelve 1 mientras falten plataformas u obligaciones o se conserven discrepancias. Un código 0 de integridad no representa aceptación de las diferencias.

## Construcción y pruebas

Seguir la [preparación de herramientas](../perfiles/REPRODUCIR.md) y las [instrucciones de compilación](../README.md). Preparar el SDK de Qt, Cargo 1.97, los perfiles de ArgyllCMS, ExifTool y las dependencias privadas. Para Windows se usó MinGW y Qt 6.11.0. Linux se probó en Ubuntu 22.04 bajo WSL2 con Qt 6.11.0 en el paquete. Usar una ruta nueva para cada salida.

```text
python rust/build_local.py --standalone
python rust/build_local.py --standalone --bundle-qt
```

La primera orden corresponde a Windows y la segunda a Linux. Se puede extraer el paquete local directamente en una carpeta vacía. Mantener el árbol completo, incluido el directorio de bibliotecas nativas. Desde PowerShell se puede preparar una sesión con estas variables. Sustituir la ruta por la de la extracción o compilación.

```powershell
$pkg = (Resolve-Path -LiteralPath 'rust/target/local-release-1zazape9').Path
$env:PROBRAW_NATIVE_CLI = Join-Path $pkg 'probraw-local.exe'
$env:PROBRAW_NATIVE_GUI = Join-Path $pkg 'probraw-desktop.exe'
$env:PROBRAW_NATIVE_ONLY = '1'
$env:QT_QPA_PLATFORM = 'offscreen'
$env:QT_PLUGIN_PATH = $pkg
$env:QT_QPA_PLATFORM_PLUGIN_PATH = Join-Path $pkg 'platforms'
```

En Linux, evitar que las bibliotecas del SDK sustituyan a las empaquetadas durante la ejecución de la aplicación.

```sh
pkg="$(realpath rust/target/local-release-_om9ihr1)"
unset LD_LIBRARY_PATH QT_PLUGIN_PATH QT_QPA_PLATFORM_PLUGIN_PATH
export PROBRAW_NATIVE_CLI="$pkg/probraw-local"
export PROBRAW_NATIVE_GUI="$pkg/probraw-desktop"
export PROBRAW_NATIVE_ONLY=1 QT_QPA_PLATFORM=offscreen
```

Para las pruebas siguientes, PRIVADO es una carpeta temporal con acceso restringido. No compartir las claves de prueba, los originales ni las carpetas temporales. PAQUETE indica la ruta absoluta de la distribución. Para Cargo se utiliza la sesión del SDK, con `PROBRAW_NATIVE_DEPS` apuntando a las dependencias nativas.

```text
cargo test --manifest-path rust/jpeg12/Cargo.toml --release --locked --offline
cargo test --manifest-path rust/chart-rs/Cargo.toml --release --locked --offline
cargo test --manifest-path rust/app/Cargo.toml --release --locked --offline --features standalone -- --include-ignored
python rust/muestras/escritorio.py PAQUETE --nef
python rust/imagenes/casos.py PRIVADO/casos
python rust/imagenes/nef.py PRIVADO/nef
python rust/opciones/argumentos.py PRIVADO/argv
python rust/opciones/procesos.py PRIVADO/proc
python rust/functional/battery.py PRIVADO/regression --only proof builder icc batch args
rust-anything obligations . --check --json
```

- El [ensayo inicial](inicial.py) reproduce el fallo frente a las distribuciones anteriores de [muestras](../muestras/RESULTADO.md). Ejecutarlo en una salida distinta y con las variables de los dos ejecutables antiguos.
- [casos.py](casos.py) crea los JPEG y el PNG desde la carta sintética y un patrón calculado. Los procesos usan el mismo contenido y los enlaces físicos permiten comparar los metadatos de archivo. El ensayo controla la fecha de acceso en Windows, compara mensajes y archivos, comprueba los originales y registra en `result.json` las huellas de 39 pares. Se compara cada lote directo, y después se proporciona únicamente la fecha de firma observada al control Python secuencial. Los lotes directos válidos usan dos trabajadores. El lote mixto usa uno. Se devuelve 1 si queda una sola diferencia, incluida una fecha.
- [nef.py](nef.py) usa el original local identificado en el script. Se requiere el NEF privado para repetir el revelado. El archivo de fuentes conserva solo sus huellas y los resultados de la comparación. Ejecutar sin un segundo directorio para calcular de nuevo las dos versiones. El programa comprueba cada valor float32, los metadatos, los flujos completos y el NPZ íntegro.
- La [prueba del escritorio](../desktop/tests/verify.py) funciona en Qt fuera de pantalla. Se ejecuta también desde `casos.py` para cada formato y balance. Para repetir la comprobación completa de la distribución extraída, ejecutar las cuatro órdenes indicadas a continuación.

```text
python rust/revelado/independent.py CONSOLA
python rust/desktop/tests/verify.py --balance --nef
python rust/desktop/tests/inspector.py
python rust/desktop/tests/sessions.py
```

## Comparación visual

Usar los [controles de geometría, muestras y nitidez](../muestras/REPRODUCIR.md) con los ejecutables actuales. En Linux ejecutar las siguientes pruebas en la misma sesión de dependencias de ejecución, sin elegir la pantalla de trabajo. Cada controlador arranca un Xvfb privado con autorización y directorio temporal propios.

```sh
python rust/plataformas/x11.py "$PROBRAW_NATIVE_GUI" "$PRIVADO/general"
python rust/imagenes/ventana.py "$PROBRAW_NATIVE_GUI" "$PRIVADO/jpeg" --image-format JPG
python rust/imagenes/ventana.py "$PROBRAW_NATIVE_GUI" "$PRIVADO/png" --image-format png
```

El [comparador](comparador.py) consume las carpetas windows y linux obtenidas con `rust/muestras/recoger.py`, y las carpetas general, jpeg, png, real, control, nitidez y mtf_control. Cada captura debe corresponder al resultado de la misma ejecución. El visor archivado se verifica con `--packages`. Para regenerar otras series en una copia de pruebas, sustituir los informes de captura de esa copia por sus correspondientes `visual.json` y `x11.json` y ejecutar `python rust/imagenes/comparador.py PRIVADO DESTINO.html`. La [prueba del visor](visor-qa.js) recorre todas las opciones de la página en Playwright sin mostrar el navegador.

macOS y Linux de escritorio siguen pendientes de ejecución nativa. No hay un resultado de aceptación para estas plataformas ni una instalación en el equipo de trabajo.
