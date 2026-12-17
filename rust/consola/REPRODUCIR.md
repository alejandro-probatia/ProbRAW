# Reproducción de la revisión de consola

## Validar los resultados conservados

Usar Python 3.12 para estas herramientas. Ejecutar desde la raíz de la copia que contiene el directorio `rust`.

```text
python rust/consola/comprobar.py
python rust/verify_units.py --sources
python rust/consola/comprobar.py --packages
python rust/consola/comprobar.py --strict
```

Las dos primeras órdenes comprueban los archivos distribuidos y las huellas de las unidades. La tercera requiere los dos binarios empaquetados y el comparador HTML indicados en [paquetes.sha256](paquetes.sha256) dentro de `rust/target`. Verifica cada miembro de los paquetes y las 144 imágenes. La última devuelve 1 por las diferencias pendientes y los sistemas aún sin ensayar. Estas comprobaciones leen resultados guardados. Las ejecuciones en vivo se describen a continuación.

## Compilar y repetir

La referencia de Python corresponde a `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8`. Conservar una copia completa del proyecto para las pruebas que requieren el NEF y las grabaciones locales. El archivo de fuentes excluye las fotografías RAW, las credenciales, las grabaciones privadas de Rust Anything, los SDK y los directorios de compilación. Para validar el [informe de revelado anterior](../revelado/RESULTADO.md), extraer su [archivo de fuentes](../target/probraw-0.4.4-rust-fuentes-glknuyku.zip) en otra ubicación. Los verificadores de cada fase utilizan sus propias huellas.

1. Preparar las dependencias de acuerdo con las [instrucciones de compilación](../revelado/REPRODUCIR.md). Las 40 grabaciones dirigidas de cada entorno se usan en la prueba `check_native.py`. Se necesitan en `rust/app-cases` para ejecutar la comprobación completa de `build_local.py`. El analizador y la prueba de 20 procesos utilizan el catálogo sintético `rust/fixtures/cli.jsonl` y la imagen de prueba de `rust/fixtures/images`.
2. Establecer `PYTHONPATH` en la ruta absoluta de `src`, `PYO3_PYTHON` en el intérprete de referencia, `PROBRAW_NATIVE_DEPS` en la carpeta de dependencias, `QT_QPA_PLATFORM=offscreen`, `PYTHONUTF8=1` e `ICC_DETERMINISTIC=1`. Usar carpetas privadas para configuración, caché y pruebas. Mantener `PROBRAW_ARGYLL_COLPROF_CACHE=yes` excepto en la prueba que lo desactiva expresamente.
3. Ejecutar las órdenes siguientes. Las fuentes del analizador se forman con [reference_env.py](../app/reference_env.py). Cambiar la versión de Python o sus dependencias puede cambiar el texto que se espera. Ejecutar en una carpeta de compilación nueva al cambiar de intérprete.

```text
cargo fmt --manifest-path rust/app/Cargo.toml -- --check
cargo clippy --manifest-path rust/app/Cargo.toml --release --locked --features standalone --all-targets -- -D warnings
cargo test --manifest-path rust/app/Cargo.toml --release --locked --features standalone
python rust/build_local.py --standalone
```

Fijar `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` a las rutas absolutas de los dos ejecutables de la carpeta creada por la última orden. El contrato de resolución completa requiere las bibliotecas nativas junto al binario de prueba como se indica en la [guía del NEF](../revelado/REPRODUCIR.md). En Windows se utilizó x86_64 GNU con Qt 6.11.0. En Ubuntu 22.04 bajo WSL2 se compiló con Qt 6.2.4 y se comparó la interfaz cargando Qt 6.11.0 de PySide6 en los dos procesos. El paquete Linux requiere Qt externo.

## Consola y lotes

Sustituir `PRIVADO` por una carpeta privada nueva y `CLI` por la ruta del ejecutable. Ejecutar una orden cada vez. Las cuatro pruebas de lotes pueden devolver 1 al detectar diferencias directas. Verificar los resultados completos incluso cuando ocurra. El ensayo de firmas usa identidades desechables y el servicio local del propio ensayo.

```text
python rust/lotes/arguments.py PRIVADO/argumentos
python rust/lotes/processes.py PRIVADO/procesos
python rust/fixtures/check_usage.py
python rust/revelado/exercise.py PRIVADO/exercise.json
python rust/revelado/camera.py CLI PRIVADO/camera
python rust/signing/balance.py PRIVADO/balance --count 3
python rust/lotes/cache.py PRIVADO/cache
python rust/lotes/cross.py PRIVADO/cruzada
python rust/lotes/profiles.py PRIVADO/perfilado
python rust/lotes/independent.py PRIVADO/icc
python rust/signing/compare.py PRIVADO/firmas
python rust/signing/compare.py PRIVADO/repeticion --only parallel
rust-anything obligations . --check --json
```

[arguments.py](../lotes/arguments.py) coteja las invocaciones que finalizan en el analizador de Python. El catálogo contiene 546 a 80 columnas y 46 más en cada uno de los anchos 20, 54, 79, 81, 120 y 1000. Los registros `previous.json` conservan la primera pasada a 80 columnas sobre los binarios anteriores. [processes.py](../lotes/processes.py) inicia 20 veces cada programa con los mismos datos, recoge las dos salidas, verifica las entradas y registra los archivos escritos. En Windows se repitió el lote paralelo cuatro veces en carpetas distintas tras el primer fallo. Registrar también los intentos fallidos. Los recuentos pueden variar entre ejecuciones.

## Escritorio

Ejecutar la sonda de los lotes antes de la de vistas, pues comparten el destino temporal de compilación. En Linux configurar el directorio de bibliotecas Qt del escritorio y sus complementos según la [guía de pantalla](../revelado/REPRODUCIR.md). Para el entorno compartido usar las bibliotecas de Qt 6.11.0 en `PROBRAW_NATIVE_QT_LIB_DIR` y retirar `LD_LIBRARY_PATH` al arrancar los dos ensayos que importan PySide6.

```text
python rust/revelado/batch.py PRIVADO/lote
python rust/revelado/probe.py
python rust/desktop/tests/layout.py
python rust/revelado/check.py
python rust/consola/visual.py PRIVADO/visual.json CARPETA_LAYOUT CARPETA_SONDA
```

Las carpetas de los dos ensayos se imprimen al comenzar cada ejecución. El último paso comprueba dimensiones y diferencias RGB de todas las imágenes y registra las huellas PNG. El comparador permite elegir sistema, pantalla y tamaño. La escala 1∶1 conserva los píxeles de la captura. La prueba no acredita el uso con un monitor físico ni con otras configuraciones de escala.
