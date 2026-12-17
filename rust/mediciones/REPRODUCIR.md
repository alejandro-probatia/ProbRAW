# Reproducción de la medición MTF

Usar Python 3.12 para las verificaciones y situarse en la raíz de la copia que contiene `rust` y `src`. Las dos primeras órdenes se pueden ejecutar en el ZIP de fuentes descomprimido. Para la tercera hacen falta Pillow y los tres archivos de [paquetes.sha256](paquetes.sha256) en `rust/target`.

```text
python rust/mediciones/comprobar.py
python rust/verify_units.py --sources
python rust/mediciones/comprobar.py --packages
python rust/mediciones/comprobar.py --strict
```

La primera comprueba los resultados, las huellas de los fuentes y los registros originales. La tercera vuelve a leer cada miembro de las distribuciones, contrasta los píxeles de las gráficas y las huellas de las ventanas completas con el visor. La última devuelve 1 mientras falten plataformas o haya [asuntos abiertos](pendientes.json). Para repetir la ejecución completa en vez de verificar los registros, seguir los pasos siguientes.

## Entorno y compilación

Partir de la revisión original `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8` junto con estos fuentes. El ZIP de fuentes excluye las fotos privadas, las identidades de prueba, las grabaciones locales y los SDK. Usar la [preparación de herramientas y datos](../plataformas/REPRODUCIR.md#construcción) y las [grabaciones de consola](../consola/REPRODUCIR.md). Preparar las dependencias de escritorio y de cálculo con las versiones de la referencia. Se usaron Rust 1.97.0, NumPy 2.4.6 con OpenBLAS ILP64, OpenCV 4.13.0 y PySide6 6.11.0. Configurar `QMAKE`, `PYO3_PYTHON`, `PROBRAW_NATIVE_DEPS`, `PROBRAW_HOME`, `PROBRAW_SETTINGS_DIR` y `PYTHONPATH` con rutas absolutas. Usar ubicaciones privadas vacías para los ajustes y resultados. Mantener `QT_QPA_PLATFORM=offscreen` durante las pruebas de desarrollo.

Ejecutar `python rust/build_native_deps.py`. El [preparador](../build_native_deps.py) verifica el archivo de NumPy 2.4.6 y extrae la cabecera y licencia de pocketfft. [El compilador](../mtf/build.rs) verifica la huella de la cabecera y configura la aritmética de Windows. Si las dependencias ya están descargadas se puede usar `--offline`.

| Entorno | Construcción local |
| --- | --- |
| Windows x64, Rust GNU, MinGW y Qt 6.11.0 | `python rust/build_local.py --standalone` |
| Ubuntu 22.04 x64 en WSL2, SDK Qt 6.2.4 y ejecución Qt 6.11.0 | `python rust/build_local.py --standalone --bundle-qt` |

Definir `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con los binarios absolutos de la carpeta generada. Establecer `PROBRAW_NATIVE_ONLY=1`. Mantener todos los componentes de la distribución juntos. El escritorio se llama `probraw-desktop` y la consola `probraw-local`, con extensión `.exe` en Windows. Las pruebas de firma se realizan exclusivamente contra el servidor local de los ensayos.

## Motor y editor

```text
cargo test --release --locked --manifest-path rust/desktop/Cargo.toml
cargo test --release --locked --manifest-path rust/desktop/Cargo.toml -- --ignored
cargo test --release --locked --manifest-path rust/mtf/Cargo.toml --features standalone
cargo build --release --locked --manifest-path rust/mtf/Cargo.toml --features standalone --examples
```

La segunda orden necesita el NEF de prueba original. La prueba TIFF de la primera orden genera su propia fotografía sintética. Se ejecutaron también `cargo fmt --manifest-path RUTA -- --check` y `cargo clippy --locked --release --manifest-path RUTA --features standalone --all-targets -- -D warnings` con cada uno de los dos archivos Cargo.toml.

Para los dos ejemplos, colocar una copia exacta del subdirectorio `native` del paquete que se acaba de generar en `rust/mtf/target/release/examples/native`. La biblioteca de cálculo se comprueba por su huella. Usar directorios nuevos para cada serie. Reemplazar `PRIVADO` por la carpeta de resultados y `PAQUETE` por la de los binarios.

```text
python rust/mediciones/comparar.py PRIVADO/casos
python rust/mediciones/nitidez.py PRIVADO/auto
```

En Windows usar el SDK Qt de MinGW y los complementos del paquete registrado en `PROBRAW_NATIVE_GUI`.

```text
python rust/mediciones/graficas.py --case all PRIVADO/casos PRIVADO/windows
```

En Linux, si el SDK requiere un directorio de bibliotecas privado, guardar primero su ruta en `PROBRAW_QT_SDK_LIBS`. Retirar las variables del SDK antes de importar PySide6. El siguiente ensayo de ventana completa necesita Xvfb, xauth, xdotool, ArgyllCMS y los perfiles. Se crea una pantalla privada sin acceso al escritorio habitual. Cada ventana se prueba con el mismo tamaño y escala para las dos versiones.

```sh
export PROBRAW_QT_SDK_LIBS="$LD_LIBRARY_PATH"
unset LD_LIBRARY_PATH PROBRAW_NATIVE_QT_LIB_DIR QT_QPA_PLATFORM_PLUGIN_PATH QT_PLUGIN_PATH
python rust/mediciones/graficas.py --case all PRIVADO/casos PRIVADO/linux --qt PAQUETE/qt
python rust/plataformas/x11.py PAQUETE/probraw-desktop PRIVADO/x11
```

Cada comparación numérica produce un `result.json` y conserva los archivos de ambas implementaciones. Comparar con [Windows](results/windows/measures.json) y [Linux](results/linux/measures.json) por separado. Las huellas de los binarios pueden cambiar al recompilar. No mezclar estos registros con una ejecución nueva.

## Visor y otros sistemas

El [visor incluido](../target/probraw-nitidez-sfdb0pw9.html) es autónomo. Para regenerarlo desde capturas guardadas usar `python rust/mediciones/visor.py PRIVADO DESTINO.html` con las dos carpetas de gráficas `windows` y `linux`, las ventanas `x11` y la pareja de la ejecución anterior en `before/1440x900/{python,rust}-nitidez.png`. El programa toma el índice de los resultados conservados. La [prueba del visor](visor-qa.js) se ejecutó en Chromium sin ventana mediante Playwright CLI, sirviendo únicamente ese archivo en un puerto temporal de la interfaz de bucle local. Verifica los controles, el número de parejas y la escala de cada imagen.

Para macOS seguir la [preparación de las dos arquitecturas](../plataformas/REPRODUCIR.md), preparar también la cabecera de pocketfft y repetir las mediciones y las pruebas del editor en Mac. La inspección de dependencias realizada en Linux no cubre esa ejecución. Para Linux nativo y Windows faltan las pruebas de monitor, integración con el escritorio y entrada física. La [matriz funcional](../migration/matriz.html) conserva los recorridos que deben comprobarse antes de reemplazar los lanzadores.
