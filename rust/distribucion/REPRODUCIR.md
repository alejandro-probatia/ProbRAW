# Reproducir la prueba de distribución

ProbRAW 0.4.4. Partir de la revisión Python `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8` y de los cambios de Rust incluidos en esta entrega. Ejecute las órdenes desde la raíz. Los nombres en mayúsculas representan rutas. Use carpetas privadas distintas para cada ejecución. Los scripts de prueba y de construcción requieren Python 3.12. La consola y el escritorio autónomos se ejecutan sin Python.

## Verificar la evidencia sin compilar

Extraer los [fuentes](../target/probraw-0.4.4-rust-fuentes-c1mnu_1l.zip) en una carpeta nueva y cotejar su [SHA-256](../target/probraw-0.4.4-rust-fuentes-c1mnu_1l.zip.sha256). Para la tercera orden, copiar en `rust/target` los cinco archivos de [paquetes.sha256](paquetes.sha256). Esta comprobación de imágenes requiere Pillow.

```text
python rust/verify_units.py --sources
python rust/distribucion/comprobar.py
python rust/distribucion/comprobar.py --packages
python rust/distribucion/comprobar.py --strict
python rust/distribucion/test_paquetes.py -v
```

Las tres primeras órdenes deben devolver 0. La cuarta devuelve 1 porque hay diferencias documentadas y plataformas pendientes. La última ejecuta nueve pruebas del ensamblador, incluidos los casos de manipulación del inventario y los metadatos de macOS. El control de paquetes verifica las huellas externas, cada archivo del ZIP, del TAR.GZ y del DEB, los lanzadores de Linux, la cabecera del instalador de Windows y los píxeles integrados en el comparador. El instalador EXE se comprueba por su huella e identificación, sin ejecutar el programa de instalación.

## Construcción

Para repetir las pruebas completas se necesita el repositorio, las [dependencias de compilación](../README.md), las [instrucciones de perfiles](../perfiles/REPRODUCIR.md), la referencia Python y el material de prueba autorizado. Los archivos privados no forman parte del ZIP de fuentes. En ambos sistemas se ha empleado Cargo 1.97. Defina `PROBRAW_NATIVE_DEPS` con las dependencias de `build_native_deps.py`, `PYO3_PYTHON` con el intérprete de referencia y `QMAKE` con la ruta de qmake de Qt 6. Compruebe que `colprof` procede de la distribución de ArgyllCMS que se va a empaquetar y que ExifTool está disponible.

**Windows x64.** Se ha usado MinGW, Qt 6.11.0, ArgyllCMS 3.2.0 y ExifTool 12.92 con su directorio completo. El ensamblador necesita ISCC de Inno Setup 6 en PATH o en la instalación por usuario. El recurso del ejecutable se compila con windres en MinGW o rc.exe en MSVC. Solo se ha probado MinGW.

```powershell
python rust/build_local.py --standalone
$pkg = (Resolve-Path -LiteralPath 'rust/target/local-release-c1mnu_1l').Path
$env:PROBRAW_NATIVE_CLI = Join-Path $pkg 'probraw-local.exe'
$env:PROBRAW_NATIVE_GUI = Join-Path $pkg 'probraw-desktop.exe'
$env:QT_QPA_PLATFORM = 'offscreen'
$env:QT_PLUGIN_PATH = $pkg
$env:QT_QPA_PLATFORM_PLUGIN_PATH = Join-Path $pkg 'platforms'
```

**Ubuntu 22.04 amd64.** Se ha usado WSL2 con Qt 6.11.0 en el paquete. El ensamblador requiere las herramientas de construcción de Debian, Pillow, ArgyllCMS y argyll-ref 2.2.0 con sus avisos de distribución. El DEB declara ExifTool del sistema. [Lista de dependencias de ejecución](results/linux/control).

```sh
python rust/build_local.py --standalone --bundle-qt
pkg="$(realpath rust/target/local-release-p5b_imd3)"
unset LD_LIBRARY_PATH PROBRAW_NATIVE_QT_LIB_DIR QT_PLUGIN_PATH QT_QPA_PLATFORM_PLUGIN_PATH
export PROBRAW_NATIVE_CLI="$pkg/probraw-local" PROBRAW_NATIVE_GUI="$pkg/probraw-desktop"
export QT_QPA_PLATFORM=offscreen
```

Sustituir en cada caso la ruta de ejemplo por la carpeta recién emitida. En las siguientes órdenes, COMPILACION es esa carpeta absoluta y DISTRIBUCION debe ser una carpeta nueva. El directorio PRIVADO se usa para la evidencia de pruebas. Los programas no modifican el registro ni ejecutan los instaladores.

```text
python rust/distribucion/aislar.py COMPILACION PRIVADO/aislada
python rust/distribucion/ensamblar.py COMPILACION DISTRIBUCION
python rust/distribucion/probar.py DISTRIBUCION PRIVADO/prueba
python rust/distribucion/diagnostico.py DISTRIBUCION/ProbRAW PRIVADO/diagnostico.json
```

El diagnóstico devuelve 1 por los campos de ubicación del SDK C2PA. `aislar.py` altera exclusivamente una copia temporal al probar el SDK ausente o dañado. `probar.py` extrae y ejecuta localmente los paquetes de construcción propios, sin exponer Python ni ArgyllCMS en PATH. Solo el proceso de referencia usa Python. En Windows APLICACION es `PRIVADO/prueba/Prueba ñ zip/Aplicación`. En Linux es `PRIVADO/prueba/Prueba ñ deb/root/opt/probraw`. Proteger los espacios al escribir esas rutas.

```text
python rust/distribucion/regresion.py APLICACION PRIVADO/regresion.json
```

La regresión con NEF requiere el archivo original de prueba `testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF` con SHA-256 `6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7`. Las claves se crean temporalmente para las pruebas de firma. Conserve fuera del repositorio los directorios privados, imágenes y claves. No publique sus contenidos.

## Regresión de operaciones y firma

En una sesión del SDK, repetir para app y desktop los controles de formato y Clippy con `--all-targets --release --features standalone --offline --locked -- --deny clippy::all`. Usar la compilación original antes de añadir herramientas externas para probar el caso sin ExifTool. Las comprobaciones de firma posteriores utilizan los ejecutables de los paquetes extraídos.

```text
cargo test --manifest-path rust/app/Cargo.toml --release --locked --offline --features standalone -- --include-ignored
python rust/muestras/escritorio.py COMPILACION --nef
python rust/imagenes/casos.py PRIVADO/casos
python rust/imagenes/nef.py PRIVADO/nef
python rust/opciones/argumentos.py PRIVADO/argv
python rust/opciones/procesos.py PRIVADO/proc
python rust/functional/battery.py PRIVADO/regression --only proof builder icc batch args
rust-anything obligations . --check --json
```

Cambiar `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` a los archivos `probraw` y `probraw-ui` de APLICACION, añadiendo `.exe` en Windows. En Linux mantener fuera del entorno las bibliotecas de Qt del SDK.

```text
python rust/revelado/credentials.py PRIVADO/c2pa c2pa
python rust/revelado/credentials.py PRIVADO/proof proof
```

Los ensayos de firma usan un servidor de sellado local. Los dos devuelven 1 ante diferencias binarias. Cada caso debe superar también [las comprobaciones de comportamiento](../revelado/credential_checks.py). Conservar los dos archivos de resultados con los 22 y 27 casos. Otras salidas con código 1 son las de obligaciones, los casos de imagen con fechas diferentes y las series X11 que conserven discrepancias.

## Diseño

Repetir la [prueba de las tres pestañas y las cinco vistas instrumentadas](../muestras/REPRODUCIR.md). Guardar cada carpeta de `recoger.py` como PRIVADO/windows o PRIVADO/linux. En Ubuntu usar los ejecutables extraídos en un Xvfb privado con autorización. RELOJ corresponde a la biblioteca verificada de [la serie anterior](../muestras/REPRODUCIR.md). No se cambia el reloj del equipo. Las pruebas sin `--clock` usan los tiempos reales. Las dos últimas series se ejecutan sin otras compilaciones en curso.

```sh
python rust/plataformas/x11.py "$PROBRAW_NATIVE_GUI" "$PRIVADO/general"
python rust/imagenes/ventana.py "$PROBRAW_NATIVE_GUI" "$PRIVADO/jpeg" --image-format JPG
python rust/imagenes/ventana.py "$PROBRAW_NATIVE_GUI" "$PRIVADO/png" --image-format png
python rust/muestras/ventana.py "$PROBRAW_NATIVE_GUI" "$PRIVADO/nitidez" --mtf
python rust/muestras/ventana.py "$PROBRAW_NATIVE_GUI" "$PRIVADO/mtf_control" --mtf --clock "$RELOJ"
python rust/muestras/ventana.py "$PROBRAW_NATIVE_GUI" "$PRIVADO/real"
python rust/muestras/ventana.py "$PROBRAW_NATIVE_GUI" "$PRIVADO/control" --clock "$RELOJ"
python rust/muestras/ventana.py "$PROBRAW_NATIVE_GUI" "$PRIVADO/nitidez2" --mtf
python rust/muestras/ventana.py "$PROBRAW_NATIVE_GUI" "$PRIVADO/mtf_control2" --mtf --clock "$RELOJ"
```

Para generar un comparador nuevo, en una copia de pruebas coloque los dos `visual.json` en `rust/distribucion/results/SISTEMA` y los nueve archivos `x11.json` con los nombres de sus series en `rust/distribucion/results/linux/SERIE.json`. Conserve los originales de esta entrega separados. Ejecute `python rust/distribucion/comparador.py PRIVADO DESTINO.html`. La prueba [visor-qa.js](visor-qa.js) se ejecuta en Playwright CLI con la página servida en localhost y `run-code --filename=visor-qa.js`. Devuelve el número de opciones y diferencias por serie.

## macOS

Seguir la [preparación de Intel y Apple Silicon](../plataformas/REPRODUCIR.md). En esta revisión solo se repitió `python rust/plataformas/inspect_mac.py DEPENDENCIAS RUEDAS PRIVADO/inspection.json` con LLVM. Las pruebas de metadatos del ensamblador usan datos simulados. Falta ejecutar las siguientes órdenes en macOS, con Qt 6 nativo y las herramientas de Apple.

```sh
python rust/build_local.py --standalone
python rust/distribucion/ensamblar.py COMPILACION DISTRIBUCION
```

El [ensamblador](macos.py) prepara ProbRAW.app, el icono y los marcos con [macdeployqt](https://doc.qt.io/qt-6/macos-deployment.html). Mantiene las bibliotecas de cálculo y firma con sus huellas, genera un ZIP por arquitectura y lo somete a extracción y prueba de carga fuera de pantalla. No realiza notarización ni firma con certificados de distribución. También quedan pendientes el arranque desde Finder, los menús, las pantallas, la interacción y las comparaciones de operaciones y archivos. La validación no se puede sustituir por el análisis de binarios desde Linux.
