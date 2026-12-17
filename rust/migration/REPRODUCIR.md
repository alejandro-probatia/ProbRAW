# Repetir la comprobación de ProbRAW 0.4.4

[Resultado](RESULTADO.md) · [Matriz](matriz.html) · [Notas del escritorio](../desktop/README.md)

## Verificar esta entrega

Desde la raíz del proyecto con Python 3.12, sin optimización, ejecutar cada orden por separado.

```text
python rust/verify_units.py --sources
python rust/migration/verify.py
python rust/migration/verify.py --packages
python rust/migration/verify.py --strict
```

Las tres primeras deben terminar con 0 en el entorno de entrega. La última comprueba primero la coherencia de las evidencias y después devuelve 1 por los criterios de aceptación abiertos. Si se produce una excepción anterior hay que resolver la divergencia que señala. Estos controles leen los resultados archivados. La repetición de los ensayos requiere las instrucciones siguientes.

- [sources.json](sources.json) identifica los fuentes, los recursos de referencia y los inventarios utilizados. La revisión se basa en `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8` con el trabajo local de `rust/`. [SHA256SUMS](SHA256SUMS) cubre los ficheros de esta carpeta, excepto el propio manifiesto y las cachés de Python.
- `--packages` requiere los tres archivos de [paquetes.sha256](paquetes.sha256) en `rust/target`. Comprueba el contenedor de la revisión anterior, los dos contenedores actuales y cada archivo de las dos compilaciones actuales contra su manifiesto. Los manifiestos locales carecen de firma externa. Las compilaciones están excluidas de Git.
- El [verificador anterior](../functional/closure/verify.py) corresponde al código anterior. Para repetirlo extraer [la copia conservada](../target/probraw-044-before-native.zip) en un directorio vacío y ejecutar allí `python rust/functional/closure/verify.py`. Los manifiestos de las dos revisiones históricas se comprueban también desde el verificador actual.

## Compilar otra pareja

Usar los [requisitos de compilación](../README.md#compilación-y-pruebas-locales) y el [entorno de ensayo](../functional/closure/REPRODUCIR.md#entorno-de-ensayo). Windows x86-64 usó Python 3.12.4, Rust 1.97.0 GNU y Qt 6.8.3 con MinGW. Ubuntu 22.04 x86-64 bajo WSL2 usó Python 3.12.12 y Qt 6.2.4. Cada sistema necesita su propio entorno y un directorio privado nuevo. Reservar varios GB por los TIFF y las copias de trabajo. Usar el NEF indicado en [battery.py](../functional/battery.py), con SHA-256 `6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7`.

1. Activar el entorno de referencia, con `PYTHONPATH` apuntando a `src`, `PYO3_PYTHON` y `RUST_ANYTHING_PYTHON` al intérprete de prueba. Usar `PYTHONUTF8=1`, `PYTHONDONTWRITEBYTECODE=1`, `ICC_DETERMINISTIC=1` y `QT_QPA_PLATFORM=offscreen`. Mantener `PROBRAW_HOME` y `PROBRAW_SETTINGS_DIR` en dos carpetas privadas. No reutilizar identidades de producción.
2. Preparar CMake, Ninja, el compilador y `QMAKE` de Qt 6. Ejecutar `python rust/build_native_deps.py` para compilar las bibliotecas estáticas de OpenCV y libjpeg-turbo. El [script](../build_native_deps.py) comprueba la huella de cada archivo fuente. Usar `--offline` si ya se dispone de ellos. Mantener `PROBRAW_NATIVE_DEPS` apuntando al directorio indicado durante toda la compilación y las pruebas instrumentadas.
3. Ejecutar `python rust/build_local.py`. Usar la carpeta verificada que imprime como `PAQUETE`. Definir `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con las rutas absolutas de sus ejecutables `probraw-local` y `probraw-desktop`, con extensión `.exe` en Windows. Conservar los demás ficheros y las bibliotecas del equipo de compilación.
4. Para repetir los contratos de Rust Anything, seguir [la guía de unidades](../HANDOFF.md#reproducir-las-unidades). `python rust/verify_units.py` comprueba los registros de las 18 unidades en el equipo que los conserva. `--sources` solo coteja los fuentes de la instantánea.

## Repetir los recorridos

Sustituir `PRIVADO`, `PAQUETE` y `SALIDA` por rutas absolutas. Usar `SALIDA` distinta de la carpeta de resultados de esta entrega. Ejecutar desde la raíz y sin `python -O`.

```text
python rust/functional/closure/check_package.py PAQUETE PRIVADO/package.json
python rust/functional/closure/check.py PRIVADO/allflow
python rust/functional/closure/check.py PRIVADO/allreal --real --reuse
python rust/functional/closure/paths_checked.py PRIVADO/verified --nef
python rust/functional/closure/groups.py PRIVADO/alltests
python rust/migration/editing.py PRIVADO/edits
python rust/migration/controls.py PRIVADO/controls
python rust/migration/boundaries.py PRIVADO/boundaries
```

El primer recorrido comprueba la aplicación distribuida sin forzar la ruta de consola. Los dos siguientes usan una copia de ensayo que recoge estados de los controles Qt. Omitir `--reuse` si cambiaron los fuentes desde el recorrido sintético. El cuarto compara procesos independientes, con sus relojes y atributos de archivo. Los controles de tiempo compartido se conservan por separado. La prueba de reserva deja un DNG ilegible al final de la selección para detectar si se utiliza por error durante el entrenamiento.

Guardar la salida estándar y la de errores de cada orden en el registro indicado dentro de `PRIVADO`. En WSL2, si se usa un SDK de Qt separado, configurar sus rutas de bibliotecas y complementos como en el ensayo anterior. Quitar `LD_LIBRARY_PATH` solo al iniciar el comparador `layout.py` para que PySide6 cargue sus propias bibliotecas. Mantener `PROBRAW_NATIVE_QT_LIB_DIR` para el ejecutable nativo.

| Orden | Registro |
| --- | --- |
| `python rust/desktop/tests/layout.py` | `all-layout.log` |
| `cargo test --release --locked --manifest-path rust/app/Cargo.toml` | `all-app-tests.log` |
| `cargo test --release --locked --manifest-path rust/desktop/Cargo.toml` | `all-desktop-tests.log` |
| `cargo test --release --locked --manifest-path rust/jpeg12/Cargo.toml` | `jpeg12.log` |
| `cargo test --release --locked --manifest-path rust/app/Cargo.toml -- --ignored` | `ready-nef-tests.log` |
| `cargo clippy --release --locked --manifest-path rust/app/Cargo.toml --all-targets -- -D warnings` | `all-app-clippy.log` |
| `cargo clippy --release --locked --manifest-path rust/desktop/Cargo.toml --all-targets -- -D warnings` | `all-desktop-clippy.log` |
| `python rust/functional/closure/reopen.py 60 --reader` solo en Windows | `all-stress.log` |
| `python rust/functional/closure/reopen.py 60` solo en Windows | `all-stress-normal.log` |

Guardar solo la salida estándar JSON de `rust-anything obligations . --check --json` en `PRIVADO/obligations.json`. La herramienta 6.0.0 devolvió 1 al quedar obligaciones abiertas. Conservar los diagnósticos aparte.

Finalmente ejecutar `python rust/migration/collect.py PRIVADO SALIDA PAQUETE` en cada sistema. Comparar las nuevas carpetas con [Windows](results/Windows) y [Linux](results/Linux). Los registros privados pueden contener claves de prueba, imágenes, datos de máquina y rutas locales. Mantenerlos fuera de los resultados compartidos. El [renderizador](render.py) genera la matriz a partir de resultados revisados. El [verificador](verify.py) aplica las expectativas de esta revisión, que deben reconsiderarse si cambia la cobertura. Una nueva medición puede cambiar el número de coincidencias por el reloj, el sistema de archivos y la memoria disponible.
