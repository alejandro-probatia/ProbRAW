# Repetir y verificar la migración de firma

[Resultados](RESULTADO.md) · [Criterios](../RULES.md) · [Dependencias de compilación](../migration/REPRODUCIR.md#compilar-otra-pareja)

## Verificar la instantánea sin revelar imágenes

Ejecutar desde la raíz con Python 3.12 y sin optimización de aserciones.

```text
python rust/verify_units.py --sources
python rust/signing/verify.py
python rust/signing/verify.py --packages
python rust/signing/verify.py --strict
```

Las dos primeras órdenes se pueden ejecutar también descomprimiendo el [archivo de fuentes y evidencias](../target/probraw-0.4.4-rust-fuentes-_f3p83e6.zip) en una carpeta vacía. La tercera comprueba cada elemento de ambos contenedores en `rust/target` contra [sus huellas](paquetes.sha256) y sus manifiestos internos. El código 1 del modo estricto deja pendientes las diferencias y los ensayos de aceptación. Esta verificación lee resultados guardados. Las grabaciones de Rust Anything, los originales de cámara, los certificados y las claves de prueba se conservan fuera del archivo de fuentes.

Para verificar el [perfilado anterior](../validation/RESULTADO.md) ejecutar su verificador desde su [archivo de fuentes](../target/probraw-0.4.4-rust-fuentes-_8mqxwil.zip). Usar el [archivo del día 14](../target/probraw-0.4.4-rust-fuentes-zdjkt6n2.zip) para la revisión de [funciones](../migration/RESULTADO.md) de esa fecha. Los recolectores históricos realizan pruebas sobre combinaciones que han cambiado de comportamiento. Para las pruebas de firma actuales se debe usar el recolector de este directorio.

## Preparar el equipo

Partir del proyecto completo y el [entorno de referencia](../migration/REPRODUCIR.md#compilar-otra-pareja). Las pruebas usan el NEF de `testdata/raw/batch`, ExifTool, ArgyllCMS, `openssl` en la ruta y las dependencias de imágenes del proyecto. Preparar directorios nuevos para cada serie. En los ejemplos `PRIVADO` representa una carpeta absoluta de pruebas con acceso limitado, `PAQUETE` la salida de compilación y `SALIDA` otra carpeta nueva. Establecer `QT_QPA_PLATFORM=offscreen`, `PYTHONUTF8=1`, `ICC_DETERMINISTIC=1`, `PYTHONPATH` en la carpeta absoluta `src` y `PROBRAW_HOME`, `PROBRAW_SETTINGS_DIR` y `PROBRAW_ARGYLL_CACHE_DIR` en subcarpetas de la prueba. Se generarán secretos de ensayo. No apuntar estos directorios a identidades ni sesiones de trabajo.

| | Windows x64 | Ubuntu 22.04 x64 en WSL2 |
| --- | --- | --- |
| Python | 3.12.4 | 3.12.12 |
| Qt del ejecutable | 6.8.3 MinGW | 6.2.4 |
| c2pa-python y SDK nativo | 0.32.3 y 0.80.0 | 0.39.1 y 0.92.4 |
| OpenSSL de Rust | Archivos estáticos GNU para Windows | Compilación vendorizada |

Rust 1.97 utiliza `Cargo.lock`. Con Windows GNU se prepararon archivos estáticos de OpenSSL 3.6.3 desde la copia de `openssl-src-300.6.1+3.6.3` de Cargo en Linux, con herramientas MinGW x64 y Perl para Linux. [winssl.sh](winssl.sh) recoge la configuración. Llamar con Bash, el directorio `openssl` dentro del paquete de Cargo y un prefijo de destino nuevo. Copiar ese prefijo a una carpeta accesible por Windows y establecer `OPENSSL_NO_VENDOR=1`, `OPENSSL_STATIC=1` y `OPENSSL_DIR` apuntando al prefijo. Comprobar con `objdump -p` que la CLI no importa las DLL de OpenSSL. Los archivos de importación de Strawberry Perl se llaman también `.a` y requieren DLL externas. En Linux se dejó que Cargo compilara OpenSSL.

Ejecutar `python rust/build_local.py`. En Windows la última ejecución reutilizó una CLI ya compilada y verificada con `--cli-sha256 150e839805a0a74d3c671522eea164b255d9f5468cc096f73ceac3dbc35ce451` para evitar que la compilación sustituyera el archivo en uso. Una compilación nueva puede tener otra huella. Apuntar `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` a los archivos absolutos del paquete comprobado. No recompilar esos archivos durante los ensayos.

## Ejecutar las comparaciones

Se emplearon Rust Anything para contratos, registros y comparación, y Craft Anything para comprobar recorridos completos con entradas concretas, revisar los resultados visibles y conservar las incidencias. Repetir `rust-anything build`, `diff`, `fuzz`, `bench` y `gate` con `rust/core-rs` y `rust/c2pa-rs` por separado. `python rust/verify_units.py` consulta las 18 comprobaciones locales cuando están disponibles las grabaciones. Registrar el inventario con `rust-anything obligations . --check --json`, guardando su salida estándar en UTF-8 como `PRIVADO/obligations.json`. La revisión dio código 1.

Para las pruebas siguientes conservar la salida conjunta de cada proceso en un registro. Usar `package-c.json` en Windows y `package-b.json` en Linux para la comprobación del NEF. El recolector recibe la ruta explícita del paquete.

```text
python rust/functional/closure/check_package.py PAQUETE PRIVADO/package-c.json
python rust/functional/closure/groups.py PRIVADO/groups-b
python rust/functional/closure/paths_checked.py PRIVADO/paths-b --nef
python rust/migration/controls.py PRIVADO/controls-b
python rust/validation/auto.py PRIVADO/auto-b --cache PRIVADO/cache
python rust/signing/panel.py PRIVADO/panel
python rust/signing/compare.py PRIVADO/cases-b
python rust/signing/gui.py PRIVADO/gui-b
python rust/signing/inspect_file.py PRIVADO/gui-b PRIVADO/inspect-b
python rust/signing/balance.py PRIVADO/balance-c
python rust/desktop/tests/layout.py
```

Guardar la salida de `compare.py` en `PRIVADO/cases-b.log` y la de `layout.py` en `PRIVADO/layout-b.log`. Si ocurre el fallo de escritorio, mantener la primera salida y ejecutar `python rust/functional/battery.py PRIVADO/repeat-desktop --only desktop`. El ensayo aislado de balance guarda las muestras discrepantes en privado. La primera lectura de los perfiles de ArgyllCMS puede tardar varios minutos. La caché se reutiliza solo para comparar los mismos perfiles.

El servidor RFC 3161 de la prueba escucha únicamente en `127.0.0.1` con credenciales temporales. Las pruebas comparan código de salida, salida estándar, errores y ficheros. Se exige igualdad de Proof al regenerarlo con los datos del TIFF y las marcas temporales observadas. Se conservan por separado las diferencias de emisiones independientes y de lectura repetida de metadatos. `gui.py` genera una copia desechable del editor con acciones de prueba. Los ejecutables de distribución se comprueban además directamente con las pruebas de escritorio.

En el control adicional de Linux se usaron las bibliotecas y los complementos Qt 6.11.0 del entorno de PySide6 para ambos procesos. Ajustar `LD_LIBRARY_PATH` y `PROBRAW_NATIVE_QT_LIB_DIR` al directorio `PySide6/Qt/lib`, `QT_PLUGIN_PATH` a `PySide6/Qt/plugins` y `QT_QPA_PLATFORM_PLUGIN_PATH` a su subdirectorio `platforms`. Repetir `gui.py PRIVADO/sharedqt --reuse` con el mismo binario instrumentado y guardar la segunda salida de `layout.py` en `PRIVADO/same-layout.log`. Para la comparación normal evitar que PySide6 cargue la versión de Qt de la distribución durante la importación.

## Validar y recopilar

Para cada ruta de Cargo usar `cargo test --release --locked --manifest-path RUTA` con los argumentos de la tabla. Para Clippy usar `cargo clippy --release --locked --manifest-path RUTA --all-targets -- -D warnings`. En el módulo de firma se añade la misma opción de directorio de compilación antes de `--all-targets`.

| RUTA | Opciones de prueba | Registro de prueba | Registro Clippy |
| --- | --- | --- | --- |
| `rust/app/Cargo.toml` | Ninguna | app-tests-a.log | app-clippy-a.log |
| `rust/app/Cargo.toml` | `-- --ignored` | nef-tests-a.log | — |
| `rust/desktop/Cargo.toml` | Ninguna | desktop-tests-a.log | desktop-clippy-a.log |
| `rust/c2pa-io/Cargo.toml` | `--target-dir rust/app/target` | io-tests-a.log | io-clippy-a.log |
| `rust/core-rs/Cargo.toml` | `--no-default-features --target-dir rust/app/target --lib manifest_tests` | core-tests-a.log | — |

Guardar los registros en `PRIVADO` y ejecutar `python rust/signing/collect.py PRIVADO SALIDA PAQUETE`. El recolector coteja las huellas, lee un TIFF firmado con la copia local del SDK y comprueba el rechazo de una biblioteca dañada dentro de una carpeta temporal. No cambia la biblioteca del paquete. En una nueva medición revisar cualquier variación antes de sustituir resultados históricos.

Para regenerar el [comparador](../target/probraw-comparacion-_f3p83e6.html) con las capturas correspondientes a los informes, ejecutar `python rust/signing/visual.py CAPTURAS_WINDOWS CAPTURAS_LINUX CAPTURAS_QT_COMPARTIDO DESTINO.html`. Cada directorio de capturas es la ruta impresa por `layout.py`. El programa verifica las huellas de las 132 imágenes, conserva los píxeles de los dos originales y genera un único HTML local. Se ejecutó [visual-qa.js](visual-qa.js) con Playwright sin ventanas, sobre una copia de ese HTML servida en el bucle local. Las capturas muestran rutas de la sesión sintética. El HTML se conserva fuera del archivo de fuentes.
