# Cómo repetir la segunda comprobación

[Resultado](RESULTADO.md) · [Matriz](matriz.html) · [Primera medición](../REPRODUCIR.md)

## Comprobar lo entregado

Desde la raíz del repositorio, con Python 3.12 sin optimizar, ejecutar por separado

```text
python rust/functional/closure/verify.py
python rust/functional/closure/verify.py --strict
```

La primera orden debe terminar con código 0. Comprueba la integridad de ambas revisiones, las huellas de los fuentes enumerados en [sources.json](sources.json), los inventarios y el contenido de los resultados. Comprueba también que la tabla HTML procede de esos resultados. La segunda devuelve 1 tras confirmar la integridad porque quedan ocho casos por sistema y pruebas de aceptación abiertas. Cualquier excepción previa requiere investigar el fichero señalado. Estas órdenes leen las evidencias guardadas. Para volver a revelar hay que repetir los ensayos.

El [manifiesto](SHA256SUMS) cubre esta carpeta, salvo el propio manifiesto y cachés. Se puede comprobar desde aquí con `sha256sum -c SHA256SUMS`. Los manifiestos locales permiten detectar cambios y carecen de firma externa. Los de cada paquete están en su raíz y en `results/<sistema>/binarios.sha256`. En Windows se comprobaron 29 archivos y en Linux dos ejecutables. La comparación directa de consola guardó también la huella del escritorio disponible entonces. En ese ensayo solo se invocó la consola. Las mediciones posteriores de escritorio y las 14 baterías identifican la pareja final.

## Entorno de ensayo

Se utilizó la [preparación local de Rust y Qt](../../README.md) y la versión Python 0.4.4 del repositorio. Windows x86-64 usó Python 3.12.4 y Qt 6.8.3 con MinGW. Ubuntu 22.04 x86-64 bajo WSL2 usó Python 3.12.12 y Qt 6.2.4. Se necesitan los recursos de LibRaw, los perfiles ICC, ArgyllCMS, ExifTool, los paquetes de pruebas de Python y el NEF de [battery.py](../battery.py). Su SHA-256 debe ser `6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7`.

Usar un directorio privado nuevo por sistema y compilación. En los ejemplos, sustituir `PRIVADO` por su ruta absoluta. Reservar varios GB para copias de prueba, TIFF y compilación. Situarse en la raíz, activar el entorno de referencia y configurar las variables siguientes en la sesión de pruebas.

| Variable | Valor |
| --- | --- |
| `PYTHONPATH` | Ruta absoluta de `src` |
| `PYO3_PYTHON` y `RUST_ANYTHING_PYTHON` | Ruta absoluta del intérprete del entorno |
| `PYTHONUTF8`, `PYTHONDONTWRITEBYTECODE` e `ICC_DETERMINISTIC` | `1` |
| `PROBRAW_HOME` y `PROBRAW_SETTINGS_DIR` | Directorios privados diferentes para datos y ajustes |
| `QT_QPA_PLATFORM` | `offscreen` |
| `QMAKE` | Ruta de qmake de Qt 6 del compilador elegido |
| `PROBRAW_QT_COMPILER` | Carpeta de MinGW en Windows |

En WSL2 se usó un SDK local con sus bibliotecas en `LD_LIBRARY_PATH` y `PROBRAW_NATIVE_QT_LIB_DIR`. Configurar las rutas de complementos de Qt según el SDK. Python usa las bibliotecas de PySide6. El ejecutable de consola puede usar bibliotecas nativas de ese entorno aunque se impida delegar el cálculo al intérprete.

## Repetir las pruebas

1. Ejecutar `python rust/build_local.py`. Conservar el directorio nuevo que indica al terminar. Definir `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con las rutas absolutas de `probraw-local` y `probraw-desktop` de la compilación a probar, con extensión `.exe` en Windows. Para comprobar y reunir la pareja exacta en otra carpeta, ejecutar `python rust/functional/closure/prepare.py DIRECTORIO_COMPILADO`. El escritorio del directorio debe coincidir con el seleccionado.
2. Ejecutar los recorridos en este orden. Sustituir `PAQUETE` por la ruta de la carpeta de la pareja final. Evitar solapar los revelados completos en equipos con poca memoria.

```text
python rust/functional/closure/check_package.py PAQUETE PRIVADO/package.json
python rust/functional/closure/check.py PRIVADO/allflow
python rust/functional/closure/check.py PRIVADO/allreal --real --reuse
python rust/functional/closure/paths_checked.py PRIVADO/verified --nef
python rust/functional/closure/groups.py PRIVADO/alltests
python rust/desktop/tests/layout.py
```

La primera orden abre el NEF de prueba con el ejecutable final sin indicarle la ruta del CLI y comprueba cuatro archivos contra Python. La segunda orden compila una copia instrumentada en `rust/target/closure-desktop`, genera el DNG sintético y prueba la cola y la carta. La tercera reutiliza exclusivamente esa compilación con la captura NEF real. Omitir `--reuse` si cambió algún fuente. La cuarta ejecuta las 28 comparaciones y registra los campos distintos. En Windows reintenta el cambio de nombre de una carpeta cuando el sistema tarda en liberarla. Conserva todos los bytes del cotejo. La quinta reúne las 14 baterías y sus registros. La sexta genera capturas sin pantalla y los mapas de coordenadas. Guardar ambos canales de esta última en `PRIVADO/all-layout.log`.

3. Ejecutar las pruebas y el análisis estático. Guardar los dos canales de cada orden en el fichero correspondiente de la tabla.

| Orden | Registro en PRIVADO |
| --- | --- |
| `cargo test --release --locked --manifest-path rust/app/Cargo.toml` | `all-app-tests.log` |
| `cargo test --release --locked --manifest-path rust/desktop/Cargo.toml` | `all-desktop-tests.log` |
| `cargo test --release --locked --manifest-path rust/app/Cargo.toml -- --ignored` | `ready-nef-tests.log` |
| `cargo clippy --release --locked --manifest-path rust/app/Cargo.toml --all-targets -- -D warnings` | `all-app-clippy.log` |
| `cargo clippy --release --locked --manifest-path rust/desktop/Cargo.toml --all-targets -- -D warnings` | `all-desktop-clippy.log` |
| `python rust/functional/closure/reopen.py 60 --reader` en Windows | `all-stress.log` |
| `python rust/functional/closure/reopen.py 60` en Windows | `all-stress-normal.log` |

4. Ejecutar `python rust/functional/closure/collect.py PRIVADO SALIDA_NUEVA PAQUETE`. Indicar otra ubicación de salida para conservar la medición histórica. En Windows, el control de 12 errores procede del registro previo a la corrección, `lock.log`. Si falta se omite ese control en la nueva medición. Los datos de esta revisión se conservan en [reopen.json](results/Windows/reopen.json).
5. Comparar las dos carpetas de resultados con las conservadas aquí. Revisar las diferencias, el inventario del manual, las conclusiones del informe y las etiquetas de cada fila antes de generar otra matriz con [render.py](render.py). Los controles de [verify.py](verify.py) corresponden a esta revisión concreta. Una mejora o un retroceso en la cobertura exige actualizar sus expectativas después de revisarlo.

Los ficheros de trabajo pueden contener material fotográfico, rutas locales y claves de ensayo. El informe conserva huellas, estados y una comparación de la interfaz con un patrón de prueba. Mantener los originales, las claves y los registros íntegros en el área privada.
