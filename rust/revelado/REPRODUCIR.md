# Reproducir la revisión de revelado y escritorio

## Verificación sin recompilar

Ejecutar desde la raíz con Python 3.12 y las aserciones habilitadas. Para revisar una copia en otra carpeta, descomprimir [fuentes y evidencias](../target/probraw-0.4.4-rust-fuentes-glknuyku.zip) y comparar su [huella](../target/probraw-0.4.4-rust-fuentes-glknuyku.zip.sha256) antes de usarla.

```text
python rust/verify_units.py --sources
python rust/revelado/verify.py
python rust/revelado/verify.py --strict
python rust/revelado/verify.py --packages
```

Las dos primeras órdenes comprueban las huellas y los datos guardados. La tercera devuelve 1 por las diferencias pendientes y los sistemas sin validar. La cuarta comprueba los contenedores y las capturas, y requiere los tres archivos de [paquetes.sha256](paquetes.sha256) en `rust/target`. Si se modifica el código, verificar cada revisión en su propia copia. La [revisión previa a los cambios de caché](../target/probraw-0.4.4-rust-fuentes-8_bxd5ne.zip) conserva los diagnósticos de clave y los ensayos del escritorio. La [revisión anterior del escritorio](../target/probraw-0.4.4-rust-fuentes-d1m1ferz.zip) conserva la serie de 15 ensayos paralelos de Windows y las pruebas previas de diseño. La [instantánea de firma](../target/probraw-0.4.4-rust-fuentes-_f3p83e6.zip) permite revisar la fase anterior con su verificador. Los resultados históricos dependen de sus fuentes exactos.

## Generar otros binarios

Partir del proyecto completo en la revisión Python `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8` junto con los fuentes de esta entrega. Las pruebas nuevas requieren el NEF de `testdata/raw/batch`, que se conserva fuera del archivo de fuentes, el entorno Python del proyecto, ExifTool, ArgyllCMS y OpenSSL. Usar [la guía de entorno](../migration/REPRODUCIR.md#compilar-otra-pareja) y [la preparación del SDK de firma](../signing/REPRODUCIR.md#preparar-el-equipo). La compilación requiere CMake, Ninja, Qt 6 con Widgets y el ejecutable qmake correspondiente. El cargador valida las bibliotecas nativas antes de usarlas.

| Componente | Windows x64 | Ubuntu 22.04 x64 en WSL2 |
| --- | --- | --- |
| Python de control | 3.12.4 | 3.12.12 |
| Paquete que aporta LibRaw | rawpy-demosaic 0.10.1 | rawpy 0.28.0 |
| Cabeceras de LibRaw | [0.18.7](https://raw.githubusercontent.com/LibRaw/LibRaw/0.18.7/libraw/libraw_types.h) | [0.22.2](https://raw.githubusercontent.com/LibRaw/LibRaw/0.22.2/libraw/libraw_types.h) |
| NumPy para las bibliotecas OpenBLAS | 2.4.6 | 2.4.6 |
| Qt del escritorio y de PySide6 | 6.11.0 MinGW y 6.11.0 | 6.2.4 y 6.11.0 |
| SDK C2PA de la plataforma | 0.80.0 | 0.92.4 |

En Windows se utilizó Rust GNU 1.97.0 y OpenSSL estático compilado para GNU. Usar `OPENSSL_NO_VENDOR=1`, `OPENSSL_STATIC=1` y `OPENSSL_DIR` apuntando al prefijo preparado. En Linux se utilizó OpenSSL compilado por Cargo. Para un SDK de Qt fuera del sistema, configurar `QMAKE`, `LIBRARY_PATH`, `LD_LIBRARY_PATH`, `PROBRAW_NATIVE_QT_LIB_DIR` y los directorios de complementos durante la compilación.

Para el control en Windows, instalar Qt 6.11.0 MinGW x64 o extraer la distribución de desarrollo en una carpeta privada. El [índice de Qt](https://download.qt.io/online/qtsdkrepository/windows_x86/desktop/qt6_6110/qt6_6110_mingw/) identifica el componente `qt.qt6.6110.win64_mingw` y la revisión `6.11.0-0-202603180535`. Las [huellas del índice y los tres archivos usados](qt-windows.sha256) identifican la versión de la prueba. Si se extrae manualmente, situar `qt.conf` junto a `qmake.exe` con la sección `[Paths]` y `Prefix=..`. Verificar la versión con `qmake -query QT_VERSION` y seleccionar ese `qmake` mediante `QMAKE`. La comprobación de cada carpeta empaquetada usó sus propios complementos de Qt.

Establecer `PROBRAW_NATIVE_DEPS` en la carpeta absoluta de dependencias, `PYO3_PYTHON` en el intérprete de referencia, `PYTHONPATH` en el directorio absoluto `src`, `QT_QPA_PLATFORM=offscreen`, `ICC_DETERMINISTIC=1` y `PYTHONUTF8=1`. Utilizar directorios privados nuevos para `PROBRAW_HOME`, `PROBRAW_SETTINGS_DIR` y `PROBRAW_ARGYLL_CACHE_DIR`. Se utilizó `PROBRAW_ARGYLL_COLPROF_CACHE=yes`. Ejecutar sin identidades, carpetas ni configuraciones de trabajo.

```text
python rust/build_native_deps.py
cargo fmt --manifest-path rust/c2pa-io/Cargo.toml -- --check
cargo test --manifest-path rust/c2pa-io/Cargo.toml --release --locked
cargo clippy --manifest-path rust/c2pa-io/Cargo.toml --release --locked --all-targets -- -D warnings
cargo fmt --manifest-path rust/app/Cargo.toml -- --check
cargo fmt --manifest-path rust/desktop/Cargo.toml -- --check
cargo test --manifest-path rust/app/Cargo.toml --release --locked --features standalone
cargo test --manifest-path rust/desktop/Cargo.toml --release --locked
cargo clippy --manifest-path rust/app/Cargo.toml --release --locked --features standalone --all-targets -- -D warnings
cargo clippy --manifest-path rust/desktop/Cargo.toml --release --locked --all-targets -- -D warnings
python rust/build_local.py --standalone
```

La primera orden verifica los archivos de libjpeg-turbo, OpenCV y LibRaw por SHA-256. Se puede usar `--offline` con los originales ya guardados. El último paso crea una nueva carpeta bajo `rust/target/local-release-*`. Conservar completa esa carpeta. El ejecutable suelto de Cargo carece de las bibliotecas adyacentes que se necesitan para el revelado. Configurar `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con los nombres absolutos de `probraw-local` y `probraw-desktop` de la carpeta nueva, añadiendo `.exe` en Windows. El paquete Linux usa el Qt del entorno.

Para repetir el contrato NEF de tamaño completo, comprobar que el ejecutable de `rust/app/target/release` tiene la misma huella que el del paquete. En un directorio de compilación privado, copiar el subdirectorio `native` del paquete junto a ese ejecutable sin sustituir archivos existentes. Es necesario el NEF de prueba original en `testdata/raw/batch`. El paquete de fuentes conserva su huella y excluye las fotografías RAW.

```text
cargo test --manifest-path rust/app/Cargo.toml --release --locked --features standalone --test contract real_nef_matches_reference_output_and_audit -- --ignored --exact
```

## Repetir los recorridos

Sustituir `CLI` por la ruta absoluta de la consola y `PRIVADO` por una carpeta nueva. El verificador de independencia retira Python de la ruta para procesar el NEF y comprueba también el rechazo de la ruta de retorno con un intérprete disponible. Los escenarios de firma se ejecutan con un servidor local de prueba y material desechable. Mantener la carpeta privada fuera de cualquier distribución.

```text
python rust/revelado/exercise.py PRIVADO/exercise.json
python rust/revelado/camera.py CLI PRIVADO/camera
python rust/lotes/cache.py PRIVADO/cache
python rust/lotes/cross.py PRIVADO/cruzada
python rust/lotes/profiles.py PRIVADO/perfilado
python rust/lotes/independent.py PRIVADO/perfiles-independientes
python rust/signing/balance.py PRIVADO/repeats --count 3
python rust/signing/compare.py PRIVADO/proof
python rust/revelado/credentials.py PRIVADO/pruebas-proof proof
python rust/revelado/credentials.py PRIVADO/pruebas-c2pa c2pa
python rust/revelado/password.py PRIVADO/contrasena
python rust/revelado/batch.py PRIVADO/lote
python rust/revelado/probe.py
python rust/desktop/tests/layout.py
python rust/revelado/check.py
rust-anything obligations . --check --json
```

El ensayo de cámara conserva los archivos discrepantes cuando los hay. Se ejecuta con un solo hilo de OpenBLAS y OpenMP. El balance toma el original de SHA-256 `6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7`. Las verificaciones de firma distinguen la comprobación de cada activo de la comparación binaria entre ejecuciones distintas. Evitar el servidor externo de sellado al repetir ensayos con material sintético.

### Caché de demosaico y planificación de capturas

Las cuatro órdenes de `rust/lotes` utilizan rutas nuevas y subdirectorios temporales para los datos de trabajo. Se necesita el NEF indicado arriba para el recorrido `nef`. En los scripts que admiten selección de casos se pueden añadir sus nombres después del directorio. La prueba independiente siempre realiza los tres recorridos. Se comparan el código, la salida estándar, la salida de error y los archivos. Conservar los JSON aunque la orden termine con 1 por diferencias de ejecución independiente. Una excepción requiere revisar el registro y comprobar el número de casos antes de dar la serie por terminada.

- [cache.py](../lotes/cache.py) genera `cache.json` con 19 casos. Los ocho lotes válidos incluyen una tercera ejecución con los instantes de Proof y de los archivos auxiliares de Rust. La prueba `small` depende del reloj monotónico del sistema. Con menos de 120 segundos desde el arranque se pospone la primera limpieza.
- [cross.py](../lotes/cross.py) genera `cross.json`. En cada uno de sus 14 escenarios se ejecutan dos parejas, con Rust y con Python como primer escritor. La prueba `sentinel` pone a cero solo una copia sintética y exige el mismo resultado negro en la segunda lectura. La prueba `corrupt` exige la reconstrucción exacta del archivo truncado.
- [profiles.py](../lotes/profiles.py) genera `profiles.json` con doce escenarios. El control de tiempo utiliza [la comparación de perfilado](../validation/auto.py). Se crea una caché privada de ArgyllCMS que comparten los procesos de un mismo escenario. Los directorios de trabajo originales, los temporales y las claves de prueba permanecen separados de los paquetes.
- [independent.py](../lotes/independent.py) genera `icc.json` con tres casos adicionales. Fuerza `PROBRAW_ARGYLL_COLPROF_CACHE=no` en los procesos, comprueba los 14 registros del perfil y el ICC incrustado en cada TIFF y calcula las huellas SHA-256 de los píxeles leídos con tifffile y de los bloques que rodean al perfil. Se registran todas las posiciones diferentes dentro del ICC. El verificador reconstruye las posiciones esperadas a partir de las dos fechas y exige que sean exactamente las observadas. Se mantienen los archivos completos en la comparación estricta por huella.

Para probar el reemplazo concurrente de la caché, ejecutar la siguiente prueba. Se repitió 40 veces en Windows con el mismo ejecutable de prueba y un directorio temporal nuevo en cada intento.

```text
cargo test --manifest-path rust/app/Cargo.toml --release --locked --features standalone --bin probraw-local raw::cache::tests::concurrent_publication_is_atomic_and_leaves_no_temporary_files -- --exact
```

### Firmas

Las dos órdenes de `credentials.py` producen `proof.json` y `variants.json`. Ejecutarlas por separado. Devuelven 1 ante cualquier diferencia binaria independiente, incluso si los controles con reloj común, los mensajes o las verificaciones cruzadas son correctos. Una excepción indica que se ha incumplido una comprobación adicional o que falta evidencia. Verificar los 27 y 22 registros completos. La opción `--only` permite aislar casos. Por ejemplo, añadir `--only private_only public_only empty_private` al final de la orden de Proof, con un directorio de salida distinto. `password.py` repite cinco veces el rechazo de una contraseña C2PA y compara los flujos completos. Las claves y los secretos se generan en cada ejecución y se mantienen fuera del informe. En Linux se conservó la primera comparación Proof interrumpida en `proof-first.json` y se repitió la serie completa en una carpeta nueva. El mensaje de una contraseña errónea puede variar según la clave cifrada de la prueba.

En Windows se ejecutó dos veces la serie general de 20 casos, la segunda en `PRIVADO/repeat-suite`. El [diagnóstico de la copia del perfil](diagnosis.py) va en un proceso aparte. Recoge únicamente el tipo de error, los códigos y los nombres de archivos, funciones y líneas de la traza de Python. Primero se ejecuta el lote en un directorio vacío y después con el perfil copiado en la ruta prevista. Los 12 lotes son independientes. Devuelve 1 al observar diferencias entre los programas. La cantidad de conflictos de acceso puede variar entre pasadas.

```text
python rust/revelado/diagnosis.py PRIVADO/diagnostico 6
```

Conservar la salida del lote paralelo y todas las comparaciones terminadas, incluidas las repeticiones que fallen en la referencia. En Windows se repitió la orden siguiente con tres destinos independientes y después se guardaron las huellas de los dos procesos con `parallel.py`. Esta última orden utiliza el mismo escenario local de firma. Devuelve 1 al detectar diferencias y deja el diagnóstico en `parallel.json`.

```text
python rust/signing/compare.py PRIVADO/otra-ejecucion --only parallel
python rust/revelado/parallel.py PRIVADO/diagnostico
```

La prueba de lote usa dos sesiones aisladas. Comprueba los controles de exposición, el preajuste de contraste suave, el intervalo de entrada, la edición de un punto con eventos de ratón y el restablecimiento. Durante el arrastre del punto y del límite de entrada se exige que la imagen cambie, que los ajustes guardados se conserven y que baste una sola acción para deshacer el gesto. A continuación aplica el mismo recorte con la opción de ajustes activada y desactivada. Verifica los píxeles, los indicadores de proceso y la firma de los TIFF. Ejecutar esta prueba antes de compilar la sonda de muestras. Ambas utilizan la misma ruta de ejecutable de prueba.

La sonda de escritorio instrumenta una copia temporal de los fuentes y deja su ejecutable en `rust/target/functional-desktop/release`. La prueba de diseño utiliza el escritorio del paquete. En Linux con SDK propio, conservar los directorios de Qt en las variables indicadas y usar `env -u LD_LIBRARY_PATH python` para iniciar los dos ensayos que importan PySide6. Para el control con Qt común repetir ambos con las bibliotecas y los complementos de Qt de PySide6 también en el proceso nativo. En Windows conservar el SDK y los complementos accesibles para la sonda. La primera línea de cada ensayo muestra la carpeta de capturas. El ensayo instrumentado añade la comparación A/B y la curva, con la primera fila del gráfico situada 30 píxeles por debajo del borde superior de la zona desplazable en las dos aplicaciones. El recuento utiliza toda la ventana. La sonda espera a que se retire el indicador temporal de carga en ambos procesos. La prueba de Qt espera a que terminen los hilos de Python antes de eliminarlos. Si el hilo no termina en 30 segundos, la prueba falla. Se conservan las huellas de la [observación de la barra de progreso](results/sharedqt/progress.json). En un control independiente se comparan título, tiempo, fase, rango y valor con una estimación de dos segundos. Se observan 0, 0,5, 1,5 y 3,2 segundos, con finalización correcta y con error. La prueba Lab comprueba el mensaje del cuentagotas con y sin caché, la lectura inicial, el cambio de referencia y el refresco. Las 15 diferencias entre los dos momentos deben ser idénticas en ambos programas. Se compara también el texto del último muestreo. El inventario automático devuelve 1 mientras falte cobertura.

## Crear y comprobar otro comparador

Conservar la primera carpeta de cada ejecución de diseño y de muestras. Pasar las seis carpetas por pares, primero Windows, después Linux con Qt propio y por último Linux con Qt común. Usar destinos nuevos.

```text
python rust/revelado/visual.py RESULTADOS VISOR.html WIN WIN_LAB LINUX LINUX_LAB QT_COMUN QT_COMUN_LAB
```

La generación comprueba el número de píxeles distintos antes de integrar los PNG completos. Para repetir el control de uso, servir solo el archivo local en la interfaz de bucle local, abrirlo con Chromium sin pantalla y ejecutar [visual-qa.js](visual-qa.js) con `playwright-cli run-code --filename=RUTA_ABSOLUTA` en esa sesión. Se esperan 108 pares y 216 imágenes. Los informes de las dos plataformas, el control compartido y el archivo de fuentes conservan las huellas comprobadas. La repetición de las pruebas se documenta como una observación nueva.
