# Reproducción de sesiones, cola y compresión

## Comprobar la entrega

Desde la raíz de la copia local o del [ZIP de fuentes](../target/probraw-0.4.4-rust-fuentes-v6ls30zs.zip), con Python sin optimización y Pillow instalado, ejecutar lo siguiente.

```text
python rust/verify_units.py --sources
python rust/sesiones/comprobar.py
python rust/sesiones/comprobar.py --packages
python rust/sesiones/comprobar.py --strict
```

La primera orden coteja las huellas de los contratos. La segunda verifica los registros y sus condiciones. La tercera requiere los cinco ficheros de [paquetes.sha256](paquetes.sha256) en `rust/target/sesiones-v6ls30zs`. Lee los portátiles y el DEB, coteja la cabecera de Inno Setup y reconstruye el HTML a partir de sus PNG. Recalcula la diferencia RGB a resolución original. La cuarta devuelve 1 por los asuntos que continúan abiertos. Estas órdenes verifican la evidencia guardada.

## Repetir las operaciones

Usar la [guía de lectura y dependencias SIMD](../lectura/REPRODUCIR.md), la [de distribución](../distribucion/REPRODUCIR.md) y la [de configuración y firma](../configuracion/REPRODUCIR.md). Se usaron Windows x64 y Ubuntu 22.04 amd64 en WSL2. En cada uno, crear un directorio vacío al que se refiere `PRIVADO`. Los ajustes, el directorio de usuario, las claves de prueba, las cachés, los RAW de prueba y los datos auxiliares quedan fuera del paquete. Definir `QT_QPA_PLATFORM=offscreen`, `ICC_DETERMINISTIC=1`, `PROBRAW_NATIVE_ONLY=1`, `PYTHONUTF8=1` y la ruta absoluta de `src` en `PYTHONPATH` para el intérprete de referencia. Usar los directorios privados de la guía de configuración para `PROBRAW_HOME`, `PROBRAW_SETTINGS_DIR` y `PROBRAW_ARGYLL_CACHE_DIR`.

1. Compilar con `python rust/build_local.py --standalone` en Windows y añadir `--bundle-qt` en Ubuntu. Definir `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con las rutas absolutas de los ejecutables `probraw-local` y `probraw-desktop` de esa compilación, con la extensión correspondiente. Usar las cabeceras y bibliotecas de Qt del SDK al compilar. Retirar `LD_LIBRARY_PATH` del SDK al lanzar PySide6 en Linux.

2. Verificar los tres componentes que cambiaron. Las pruebas del escritorio con el NEF requieren la muestra autorizada de la guía anterior.

```text
cargo test --manifest-path rust/core-rs/Cargo.toml --release --locked --offline
cargo test --manifest-path rust/app/Cargo.toml --release --locked --offline --features standalone -- --include-ignored
python rust/muestras/escritorio.py PRIVADO/COMPILACION --nef
cargo clippy --manifest-path rust/core-rs/Cargo.toml --release --locked --offline --all-targets -- --deny clippy::all
cargo clippy --manifest-path rust/app/Cargo.toml --release --locked --offline --all-targets --features standalone -- --deny clippy::all
cargo clippy --manifest-path rust/desktop/Cargo.toml --release --locked --offline --all-targets --features standalone -- --deny clippy::all
```

3. Compilar la copia desechable del escritorio con el controlador Qt de esta revisión. Se usa una [sesión sintética](prueba.py) y se acciona la referencia Python con [referencia.py](referencia.py). Se comparan los 20 valores de cada vista, el contenido de la cola, los ocho campos de estado elegidos, los metadatos seleccionados y las capturas completas. La variable de directorio temporal se sustituye por `$ROOT` en los datos comparados, sin modificar los PNG. El TIFF simple se solicita directamente al editor con los valores de los controles. La cola se inicia con el botón real. Se alteran los controles tras pulsarlo y antes de que arranque la primera fila.

```text
python -c "import sys;from pathlib import Path;sys.path.insert(0,'rust/configuracion');import sonda;sonda.HERE=Path('rust/sesiones').resolve();sonda.build()"
python rust/sesiones/prueba.py PRIVADO/proyecto
python rust/sesiones/tiff.py PRIVADO/ti1.json
```

La segunda prueba configura explícitamente una URL de bucle local inaccesible. El escritor Python recibe la matriz RGB de la salida sin comprimir y la etiqueta ICC 34675. Se cotejan todos los bytes de los cinco formatos y el contexto de Proof para 1, 3 y 0 hilos. Cada Proof se verifica con la consola nativa. Para volver a probar con firma incrustada, ejecutar `python rust/configuracion/firmar.py PRIVADO/firmas2` con la autoridad local de ensayo. Las sondas de estas guías comparten un destino de Cargo y deben terminar antes de compilar la siguiente.

4. Para reproducir las tres escalas, ejecutar las siguientes órdenes. Sustituir `LAYOUT` y `MUESTRAS` por los directorios impresos por `layout.py` y `esperar.py`. En Linux usar las rutas Qt del paquete para ejecutar las sondas según la guía anterior.

```text
python rust/desktop/tests/layout.py
python rust/muestras/sonda.py
python rust/sesiones/esperar.py
python rust/muestras/recoger.py LAYOUT MUESTRAS PRIVADO/visual
```

[esperar.py](esperar.py) ejecuta la misma prueba de [muestras](../revelado/check.py) y comprueba que la barra de progreso de Python ha vuelto a «Listo» al tomar la muestra. El lado nativo ya comprobaba el fin de la operación. Para repetir el control sin esa espera, usar `python rust/revelado/check.py` en el tercer paso. El resultado depende del tiempo de la carga. En Ubuntu, `python rust/plataformas/x11.py RUTA_GUI PRIVADO/general` compara además las aplicaciones sin instrumentación con un servidor Xvfb privado. El visor se genera con `python rust/sesiones/comparador.py DIRECTORIO DESTINO.html` sobre los PNG originales distribuidos como indica [records](comparador.py). El HTML entregado ya contiene todos sus PNG.

5. Ensamblar, extraer y probar según la guía de distribución. Establecer los ejecutables de la copia del ZIP en Windows y de la copia del DEB en Linux. Repetir `python rust/sesiones/ausente.py PRIVADO/ausente.json`. Se compara la respuesta completa de Python con cien procesos nativos independientes por ruta y se verifica que no se genera el NPZ. El registro `ausente_antes.json` proviene de la compilación intermedia anterior al cambio en [libraw.rs](../app/src/libraw.rs). Las frecuencias de fallo de la versión anterior pueden cambiar al repetir la serie.

6. Repetir la regresión, aislamiento, comandos, firma y diagnóstico de las guías enlazadas. Usar `python rust/verify_units.py` con las grabaciones locales y `rust-anything obligations . --check --json` para el inventario. La validación adicional de `core-rs` se ejecutó con `diff`, `fuzz` con la semilla 81312026, `bench` y `gate` con la semilla de reserva 711414. La [evidencia](results/core.json) detalla exactamente los dos puntos de entrada que cubre ese contrato.
