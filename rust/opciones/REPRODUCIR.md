# Reproducir la validación de la consola

Trabajar desde la raíz de la copia que contiene `rust` y `src`. Usar Python 3.12 para inspeccionar los resultados. Para comprobar los paquetes hacen falta Pillow y los tres archivos de [paquetes.sha256](paquetes.sha256) en `rust/target`.

```text
python rust/opciones/comprobar.py
python rust/verify_units.py --sources
python rust/opciones/comprobar.py --packages
python rust/opciones/comprobar.py --strict
```

Las dos primeras órdenes comprueban los registros y los archivos de origen. La tercera comprueba también los contenidos de los paquetes y las imágenes del comparador. El modo estricto devuelve 1 al detectar diferencias o la ausencia de macOS. El archivo de fuentes excluye las claves de prueba, las fotografías RAW, los SDK externos y los registros con rutas privadas.

## Ejecutar las pruebas

Preparar el [entorno de construcción y de referencia](../perfiles/REPRODUCIR.md). Para Windows compilar con `python rust/build_local.py --standalone` y para Linux añadir `--bundle-qt`. Seleccionar el paquete con `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` y añadir la carpeta absoluta `src` al `PYTHONPATH` del proceso de pruebas. Elegir `QT_QPA_PLATFORM=offscreen`. La aplicación construida utiliza las bibliotecas nativas. El código de referencia y el registro de los ensayos se ejecutan por separado.

Sustituir `PRIVADO` por una carpeta privada nueva para cada serie. Ejecutar por separado las órdenes para conservar todos los resultados, incluso cuando haya diferencias.

```text
cargo test --manifest-path rust/app/Cargo.toml --release --locked --offline --features standalone -- --include-ignored
cargo clippy --manifest-path rust/app/Cargo.toml --release --locked --offline --features standalone --all-targets -- -D warnings
python rust/opciones/argumentos.py PRIVADO/argv
python rust/opciones/procesos.py PRIVADO/proc
python rust/functional/battery.py PRIVADO/regression --only proof builder icc batch args
python rust/perfiles/repetir.py PRIVADO/series --strict
python rust/perfiles/diagnostico.py PRIVADO/series
python rust/perfiles/parejas.py PRIVADO/pairs
rust-anything obligations . --check --json
```

- [Argumentos](argumentos.py) conserva la [matriz previa](../lotes/arguments.py) y añade opciones con espacios, prefijos, signos de igualdad, límites de sintaxis y los bloques decimales Unicode de la referencia. Ejecuta cada caso de ayuda o error contra la consola autónoma y compara los dos canales y el estado. Una invocación que el analizador Python considera ejecutable se omite de esta serie.
- [Procesos](procesos.py) amplía los [20 recorridos anteriores](../lotes/processes.py) con 12 pares de procesos reales. Se comprueba que las entradas no cambian, que el registro de delegación permanece vacío y que coinciden ambos canales, el estado y los archivos producidos.
- La [batería de regresión](../functional/battery.py) ejecuta las mismas pruebas de Proof, construcción de perfiles, validación ICC, lotes y argumentos en ambas revisiones. Los registros `release.json` conservan la huella de cada ejecutable anterior y el resultado de cada prueba previa. El informe de la serie actual y las huellas de los scripts se guardan en `battery.json`.
- El [protocolo de lotes y perfiles](../perfiles/REPRODUCIR.md) detalla las horas independientes, los controles de hora compartida y la verificación posterior a la extracción. En esta revisión la serie directa en modo estricto, el diagnóstico de los TIFF y Rust Anything terminan con código 1. Los controles sincronizados de las seis parejas independientes de ArgyllCMS terminan con código 0.

Los archivos `prior-auto.json` y `prior-cross.json` corresponden a la revisión anterior indicada en [el informe](RESULTADO.md). Para repetirlos con aquella versión usar `python rust/validation/auto.py PRIVADO/auto` y `python rust/lotes/cross.py PRIVADO/cross` con los binarios de [perfiles](../perfiles/RESULTADO.md). Los casos de firma utilizan identidades temporales. No compartir las carpetas privadas.
