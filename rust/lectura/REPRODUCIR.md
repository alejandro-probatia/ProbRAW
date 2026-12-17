# Reproducir la revisión de lectura y caché

## Comprobar la entrega

Ejecutar desde la raíz de la copia local o del [ZIP de fuentes](../target/probraw-0.4.4-rust-fuentes-a9o2lv_b.zip) sin optimizaciones de Python.

```text
python rust/verify_units.py --sources
python rust/lectura/comprobar.py
python rust/lectura/comprobar.py --packages
python rust/lectura/comprobar.py --strict
```

El primer comando coteja los fuentes de las unidades con los registros. El segundo comprueba las huellas y las condiciones declaradas por los resultados guardados. La opción `--packages` requiere Pillow y los cinco archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/lectura-a9o2lv_b`. Abre ZIP, TAR.GZ y DEB, coteja los archivos internos, revisa la cabecera de Inno Setup y reconstruye el HTML local desde las imágenes integradas. Se recalculan geometría, número de píxeles distintos y límites de las diferencias. El modo estricto debe devolver 1 con estos resultados. Ninguno de estos pasos vuelve a ejecutar los recorridos de la aplicación.

## Construcción

Partir de la [guía de distribución](../distribucion/REPRODUCIR.md) y de las [pruebas de configuración](../configuracion/REPRODUCIR.md). Usar el entorno virtual de referencia. Se han probado Python 3.12.4 y Pillow 12.2.0 en Windows x64, Python 3.12.1 y Pillow 13.0.0 en Ubuntu 22.04 amd64 en WSL2. Mantener el archivo NEF autorizado y las claves de prueba fuera de la entrega. Emplear directorios nuevos separados de los ajustes del usuario. Definir `PROBRAW_NATIVE_DEPS` y `PYO3_PYTHON` con rutas absolutas y preparar Cargo, Qt, OpenSSL, ArgyllCMS y ExifTool como en la guía.

1. Preparar NASM en PATH en x64. Se usaron NASM 2.16.01 en Windows y 2.15.05 en Ubuntu. Ejecutar `python rust/build_native_deps.py` en un directorio de dependencias nuevo, o añadir `--offline` cuando se disponga de los archivos verificados. El generador configura libjpeg-turbo 3.1.4 con `WITH_JPEG8`, `WITH_SIMD` y `REQUIRE_SIMD` activos. Mantener las cabeceras en `PROBRAW_NATIVE_DEPS/libjpeg-turbo-3.1.4/src`. En una compilación aparte, dirigir `PROBRAW_JPEG_BUILD` al directorio con `libturbojpeg.a` y `jconfig.h`. Por defecto es `PROBRAW_NATIVE_DEPS/jpeg`.
2. Dejar que el entorno de construcción detecte la versión de Pillow. Si el intérprete de referencia se encuentra en otro sistema, `PROBRAW_PILLOW_MAJOR` permite indicar 12 o 13. Ese ajuste solo interviene al compilar. Conservar el mismo entorno para las sondas. Utilizar `python rust/build_local.py --standalone` en Windows y añadir `--bundle-qt` en Ubuntu. Al terminar, definir `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con las rutas absolutas de `probraw-local` y `probraw-desktop` en la carpeta creada, incluida la extensión `.exe` en Windows.
3. Ejecutar las comprobaciones siguientes. Sustituir PRIVADO por un directorio vacío de prueba. Los archivos de resultados se crean en exclusiva. En Ubuntu retirar `LD_LIBRARY_PATH` del SDK antes de cargar PySide6 y recuperarlo para compilar sondas Qt.

```text
cargo test --manifest-path rust/jpeg12/Cargo.toml --release --locked --offline
cargo test --manifest-path rust/chart-rs/Cargo.toml --release --locked --offline
cargo build --manifest-path rust/chart-rs/Cargo.toml --example raster_series --release --locked --offline
python rust/lectura/serie.py PRIVADO/serie.json
python rust/lectura/serie.py --extended PRIVADO/ampliada.json
python rust/lectura/procesos.py PRIVADO/cli.json
python rust/lectura/limpieza.py --build PRIVADO/cache.json
```

[serie.py](serie.py) genera las entradas, calcula los resultados Python y ejecuta el [lector de prueba Rust](../chart-rs/examples/raster_series.rs) sin intérpretes en PATH. Los archivos RGB contienen muestras float32 en orden little-endian. Se guardan hashes de la entrada, el lector y las muestras. [procesos.py](procesos.py) conserva en hexadecimal ambos flujos completos. [limpieza.py](limpieza.py) compila una copia temporal para accionar el diálogo de preferencias con Qt fuera de pantalla. Se usa una carpeta de caché aislada. Terminar esa prueba antes de usar las demás sondas instrumentadas, que comparten destino en Cargo.

4. Repetir las pruebas de consola, escritorio, configuración, ventanas X11 privadas, firma y empaquetado según las dos guías enlazadas. Usar la carpeta recién producida. Para Cargo se usó `--release --locked --offline`, la característica `standalone` en consola y escritorio, y `--all-targets -- --deny clippy::all` con Clippy. Ejecutar `rust-anything rules .`, `python rust/verify_units.py` si se dispone de las grabaciones locales y `rust-anything obligations . --check --json`. Este último sigue devolviendo 1.
5. Con las variables de ejecutables apuntando a la consola y al escritorio del ZIP o DEB extraído, ejecutar `python rust/lectura/firmas.py PRIVADO/repetir.json`. Se requiere `openssl` en PATH y el entorno de referencia, con `ICC_DETERMINISTIC=1` y `QT_QPA_PLATFORM=offscreen`. Cada algoritmo reutiliza un conjunto temporal de entradas, clave y certificado para cuatro ejecuciones en la misma ruta. La autoridad RFC 3161 solo escucha en la interfaz local. El programa devuelve 1 al detectar diferencias, incluidas las repeticiones independientes de la misma aplicación. El informe conserva huellas y nombres de campos.
6. Para repetir la comparación de compilaciones, construir dos veces. Si se dispone del directorio de la biblioteca escalar anterior, ejecutar `python rust/lectura/entorno.py PRIMERA SEGUNDA JPEG_SIMD JPEG_ESCALAR PRIVADO/entorno.json` con los directorios locales previos al empaquetado y los de las dos bibliotecas. El control negativo exige que la biblioteca anterior se rechace por falta de SIMD. Se comparan todos los archivos y se anotan las posiciones que difieren entre ejecutables sin reescribirlos. En esta revisión se obtuvo 1 en Windows y 0 en Ubuntu.

## Capturas

El visor se genera con `python rust/lectura/comparador.py PRIVADO VISOR_NUEVO.html`. El directorio privado reúne las capturas Qt de `muestras/recoger.py` bajo `windows` y `linux`, las del diálogo bajo `ajustes` y `evidence_linux/ajustes` y las de X11 en `general` y `xconfig`. Los JSON de [results](results) contienen las huellas que debe satisfacer la serie original. Para verificar la entrega distribuida basta el HTML original y la opción `--packages`. Conservar las pruebas de una serie nueva en una copia de trabajo separada.

La prueba física de monitores, los instaladores y macOS requieren sus entornos de destino. Las comprobaciones de Ubuntu en WSL2 cubren el entorno documentado.
