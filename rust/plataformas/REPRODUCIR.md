# Reproducción de la revisión de plataformas

Trabajar desde la raíz de la copia que contiene `rust` y `src`. Las verificaciones de integridad requieren Python 3.12. Las pruebas en vivo usan el entorno de desarrollo y datos de referencia del proyecto. Los programas empaquetados se pueden ejecutar sin Python. Mantener todos los archivos de cada paquete juntos, incluidos los complementos de Qt y el subdirectorio `native`. Ejecutar `probraw-desktop.exe` en Windows o `probraw-desktop` en Linux. La consola se llama `probraw-local`.

## Registros conservados

```text
python rust/plataformas/comprobar.py
python rust/verify_units.py --sources
python rust/plataformas/mtf_reference.py
python rust/plataformas/comprobar.py --packages
python rust/plataformas/comprobar.py --strict
```

La primera orden valida huellas, versiones, recuentos, pruebas numéricas y discrepancias registradas. La segunda coteja las unidades de la migración. La tercera vuelve a obtener el CSV del método de la referencia. La cuarta necesita en `rust/target` los tres artefactos indicados en [paquetes.sha256](paquetes.sha256). Comprueba las huellas externas, cada miembro de los paquetes y las imágenes del comparador. La última devuelve 1 hasta resolver las diferencias y plataformas pendientes. No convierte una comprobación de integridad en ejecución nueva.

## Construcción

Usar una copia completa del original `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8` y los fuentes de esta entrega. El ZIP de fuentes excluye las fotografías RAW privadas, las identidades de prueba, las grabaciones locales de `rust/app-cases`, SDK y compilaciones. Para pruebas nuevas se requieren las grabaciones del sistema de destino, la carta sintética y el NEF de la colección de prueba. Consultar la [preparación de dependencias](../revelado/REPRODUCIR.md) y el [registro de casos](../consola/REPRODUCIR.md). Los verificadores de las fases anteriores se ejecutan sobre las copias de esas fases.

1. Preparar un entorno aislado con Python 3.12, las dependencias de desarrollo y escritorio, PySide6 6.11.0, las bibliotecas de revelado, C2PA y el SDK de Qt Widgets. Instalar en el entorno de desarrollo Rust 1.97.0, CMake, Ninja, un compilador C++17, OpenSSL, ArgyllCMS con su carpeta de perfiles y ExifTool. En Windows se utilizó Rust GNU de 64 bits, MinGW y Qt 6.11.0. En Ubuntu 22.04 bajo WSL2 se usó el SDK Qt 6.2.4 para compilar y la ejecución de Qt 6.11.0 para comparar.
2. Configurar `PYTHONPATH` con la ruta absoluta de `src`, `PYO3_PYTHON` con el intérprete de referencia, `QMAKE` con el de Qt 6 y `PROBRAW_NATIVE_DEPS` con el directorio privado de las dependencias nativas. Usar carpetas temporales para `PROBRAW_HOME` y `PROBRAW_SETTINGS_DIR`. Configurar `QT_QPA_PLATFORM=offscreen` para las pruebas de Qt. Usar `python rust/build_native_deps.py` para JPEG y OpenCV según la guía anterior.
3. En Windows ejecutar `python rust/build_local.py --standalone`. En Linux usar `python rust/build_local.py --standalone --bundle-qt`. Si el SDK de Linux se extrajo en un directorio privado, mantener sus bibliotecas visibles durante la compilación. El paquete de prueba emplea `qt.conf`, `$ORIGIN/qt/lib` y los complementos de Qt. La prueba final retira las variables de búsqueda del SDK. El paquete local sigue necesitando las herramientas y perfiles externos de ProbRAW.
4. Definir `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con las dos rutas absolutas impresas por la construcción. Configurar `PROBRAW_NATIVE_ONLY=1`. Usar una ruta privada vacía como `PRIVADO`. Los registros están vinculados a los binarios por SHA-256.

## Verificación en vivo

Ejecutar en los dos sistemas las [pruebas de consola, cámara, caché y firma](../consola/REPRODUCIR.md) sobre las rutas nuevas. La firma de prueba se realiza únicamente mediante el servidor local de los ensayos. Conservar los intentos fallidos y las repeticiones por separado. Ejemplo de repetición de la firma paralela y comprobaciones adicionales del escritorio.

```text
python rust/signing/compare.py PRIVADO/repeticion --only parallel
python rust/desktop/tests/layout.py
python rust/plataformas/lote.py PRIVADO/lote
python rust/revelado/probe.py
python rust/revelado/check.py
python rust/consola/visual.py PRIVADO/visual.json CARPETA_LAYOUT CARPETA_LAB
rust-anything obligations . --check --json
```

Las dos sondas instrumentadas comparten destino de compilación. Ejecutarlas en el orden indicado. `lote.py` sustituye al ensayo inmediato de clic de la fase anterior y espera el temporizador de selección. Para `layout.py` en Linux usar las bibliotecas del paquete sin variables de Qt del SDK. Para `check.py` establecer `PROBRAW_NATIVE_QT_LIB_DIR` en el directorio de bibliotecas Qt 6.11.0 de la referencia y retirar `LD_LIBRARY_PATH` al arrancar Python. Los dos nombres de carpeta de la última comparación se imprimen al iniciar cada ensayo.

En Linux con Xvfb, xauth, xdotool, Pillow con XCB y ArgyllCMS ejecutar la siguiente prueba adicional. Crea su propio servidor privado de 1920 × 1152, prohíbe conexiones TCP, utiliza un perfil de usuario temporal y opera con eventos de ratón y teclado. No utiliza la pantalla del usuario. La carpeta de resultados debe ser nueva.

```text
python rust/plataformas/x11.py RUTA_DEL_ESCRITORIO PRIVADO/x11
```

Para comprobar el visor, servir exclusivamente el HTML del comparador en una dirección de bucle local. Abrir la página en Playwright CLI sin ventana visible, obtener un snapshot y ejecutar `playwright-cli run-code --filename=rust/plataformas/visor-qa.js`. El resultado debe indicar 118 parejas y 236 imágenes.

Para la prueba especial del NEF, preparar en un destino de Cargo limpio `rust/app/target/release/native` con una copia del subdirectorio `native` del mismo paquete y las mismas bibliotecas de compilación. La prueba de transferencia requiere el perfil ProPhoto y crea copias en una carpeta temporal.

```text
cargo test --manifest-path rust/app/Cargo.toml --release --locked --features standalone
cargo test --manifest-path rust/app/Cargo.toml --release --locked --features standalone --test contract -- --ignored
cargo test --manifest-path rust/desktop/Cargo.toml --release --locked
cargo test --manifest-path rust/desktop/Cargo.toml --release --locked -- --ignored
cargo fmt --manifest-path rust/app/Cargo.toml -- --check
cargo fmt --manifest-path rust/desktop/Cargo.toml -- --check
cargo clippy --manifest-path rust/app/Cargo.toml --release --locked --features standalone --all-targets -- -D warnings
cargo clippy --manifest-path rust/desktop/Cargo.toml --release --locked --all-targets -- -D warnings
```

## macOS

Los archivos de entrada y sus huellas se especifican en [mac_deps.py](mac_deps.py). En un entorno aislado de compilación elegir la arquitectura correspondiente. La preparación de Intel desde los fuentes requiere un Mac Intel, herramientas de desarrollo de Apple y `delocate-wheel`. Las entradas para cada arquitectura se guardan en subdirectorios separados. Las descargas se pueden comprobar después con `--offline`.

```text
python rust/plataformas/mac_deps.py --deps DEPENDENCIAS --arch arm64
python rust/plataformas/mac_deps.py --deps DEPENDENCIAS --arch x86_64
python rust/plataformas/mac_deps.py --deps DEPENDENCIAS --arch x86_64 --build-intel
python rust/plataformas/inspect_mac.py DEPENDENCIAS DEPENDENCIAS PRIVADO/inspection.json
```

`inspect_mac.py` usa LLVM o las herramientas de Apple y las cabeceras nativas. Comprueba arquitecturas, rutas de bibliotecas y símbolos sin cargar código de macOS. El registro Intel de esta revisión corresponde a las fuentes de LibRaw. Instalar en el entorno de compilación local las tres ruedas de la arquitectura elegida, conservando las variantes de NumPy con OpenBLAS. Usar el mismo directorio en `PROBRAW_NATIVE_DEPS`, un Qt 6 nativo y sus marcos de trabajo. Generar los casos dirigidos en ese sistema y ejecutar `python rust/build_local.py --standalone` sin `--bundle-qt`. Comprobar el enlace, el arranque en macOS, el comportamiento de menús del sistema y la distribución de los marcos de Qt antes de aceptar un paquete para Mac. Estas últimas operaciones siguen pendientes.
