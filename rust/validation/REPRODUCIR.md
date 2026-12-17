# Repetir la comprobación de perfilado

[Informe de resultados](RESULTADO.md) · [Configuración del entorno](../migration/REPRODUCIR.md#compilar-otra-pareja) · [Criterios](../RULES.md)

## Revisar los registros conservados

Usar Python 3.12 desde la raíz y ejecutar cada orden por separado, sin la opción de optimización.

```text
python rust/verify_units.py --sources
python rust/validation/verify.py
python rust/validation/verify.py --packages
python rust/validation/verify.py --strict
```

La segunda orden verifica las fuentes de esta instantánea, los registros, las comparaciones y las huellas de las revisiones históricas. La tercera necesita los dos contenedores locales de [paquetes](paquetes.sha256) dentro de `rust/target`. Comprueba cada fichero de los paquetes, incluidos sus manifiestos. La última devuelve 1 mientras queden las discrepancias y tareas detalladas en el informe. La verificación de integridad no reproduce el revelado.

El [ZIP de fuentes](../target/probraw-0.4.4-rust-fuentes-_8mqxwil.zip) sirve para ejecutar las dos primeras órdenes en una carpeta vacía. Para repetir el verificador de la [revisión del día 14](../migration/RESULTADO.md) usar su [propia copia de fuentes](../target/probraw-0.4.4-rust-fuentes-zdjkt6n2.zip), que conserva el código original de esa fecha. Los archivos locales de construcción están fuera de Git. Las huellas son controles de integridad locales.

## Medir con otra compilación

En cada sistema preparar el [entorno nativo y de referencia](../migration/REPRODUCIR.md#compilar-otra-pareja) con ArgyllCMS, el NEF de prueba y Qt en modo `offscreen`. Usar una carpeta privada nueva para `PRIVADO` y una carpeta distinta de estos resultados para `SALIDA`. Sustituir `PAQUETE` por el directorio absoluto que imprime `build_local.py`. Para Windows se usó Python 3.12.4 con Qt 6.8.3 y para Ubuntu 22.04 en WSL2 Python 3.12.12 con Qt 6.2.4. No se ha realizado la medición en macOS.

Guardar la salida estándar y de errores de estas órdenes en sus respectivos registros de `PRIVADO`.

| Orden | Registro |
| --- | --- |
| `python rust/build_local.py` | `package-a.log` |
| `cargo test --release --locked --manifest-path rust/app/Cargo.toml` | `app-tests-a.log` |
| `cargo test --release --locked --manifest-path rust/app/Cargo.toml -- --ignored` | `nef-tests-a.log` |
| `cargo clippy --release --locked --manifest-path rust/app/Cargo.toml --all-targets -- -D warnings` | `app-clippy-a.log` |

Apuntar `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` a los ejecutables de la compilación. Ejecutar desde la raíz primero los ensayos y luego el recolector.

```text
python rust/functional/closure/check_package.py PAQUETE PRIVADO/package-a.json
python rust/functional/closure/paths_checked.py PRIVADO/paths-a --nef
python rust/functional/closure/groups.py PRIVADO/groups-a
python rust/migration/controls.py PRIVADO/controls-a
python rust/validation/auto.py PRIVADO/auto03 --cache PRIVADO/cache
rust-anything obligations . --check --json
python rust/validation/collect.py PRIVADO SALIDA PAQUETE
```

Guardar exclusivamente el JSON de la salida estándar de Rust Anything 6.0.0 en `PRIVADO/obligations.json` como UTF-8, antes de ejecutar el recolector. En Windows se puede usar `python -c "import pathlib,subprocess,sys; p=subprocess.run(['rust-anything','obligations','.','--check','--json'],stdout=subprocess.PIPE); pathlib.Path(sys.argv[1]).write_bytes(p.stdout); sys.exit(p.returncode)" PRIVADO/obligations.json`. El inventario devolvió 1 en ambos entornos. El recolector vuelve a probar la petición pendiente de C2PA en un directorio aislado. Verifica las huellas de los informes frente a los ficheros producidos, los registros de las baterías y el paquete.

La primera generación de perfiles puede tardar varios minutos. El ensayo crea DNG sintéticos y prepara para cada caso las mismas entradas en la misma ubicación. Se ejecuta Rust con `PROBRAW_NATIVE_ONLY=1`, se verifica cada Proof y después se ejecuta `python -m probraw`. Por último se invoca la consola Python con los tiempos observados en la operación nativa. El control solo sustituye los proveedores de tiempo de perfil, Proof y registro lateral en ese proceso de referencia. La caché local de perfiles evita crear ICC con otras fechas internas al repetir la medición. Para diagnosticar un caso aislado añadir, por ejemplo, `--only held_out` a la orden de `auto.py` con una carpeta de salida nueva. Las cifras directas pueden cambiar entre ejecuciones y deben revisarse con los informes por campo.

Conservar en privado los originales, las claves generadas y los registros de ejecución. Comparar las salidas agregadas con [Windows](results/Windows) o [Linux](results/Linux). Los criterios numéricos del verificador se refieren a esta instantánea. No sustituir una serie histórica al repetir una prueba.
