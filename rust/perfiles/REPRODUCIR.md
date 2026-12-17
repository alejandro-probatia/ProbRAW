# Reproducir la repetición de lotes y el perfilado

Trabajar desde la raíz que contiene `rust` y `src`. La revisión se compara con el código Python del proyecto. Ningún comando de este documento necesita publicar datos, firmar con una autoridad remota ni utilizar fotografías de un expediente.

## Verificar los resultados conservados

```text
python rust/perfiles/comprobar.py
python rust/verify_units.py --sources
python rust/perfiles/comprobar.py --packages
python rust/perfiles/comprobar.py --strict
```

La primera orden comprueba fuentes, sumas de verificación, casos, recuentos y coherencia de las comparaciones. La segunda verifica las unidades de las fases anteriores. Para `--packages` colocar los tres archivos de [paquetes.sha256](paquetes.sha256) en `rust/target` y disponer de Pillow. Comprueba los contenidos de ambos paquetes y las 1.578 parejas del comparador. El modo `--strict` devuelve 1 mientras haya diferencias o falte alguna plataforma. Una verificación de integridad correcta no autoriza a sustituir la aplicación.

## Construcción y ensayos nuevos

1. Reunir las [dependencias de plataforma](../plataformas/REPRODUCIR.md) y el entorno de referencia de Python 3.12. Mantener el NEF de prueba original en `testdata/raw/batch`. El archivo de fuentes distribuido excluye el NEF, los SDK, las claves locales y los registros con rutas privadas. El ensayo crea su propio documento de ajustes para una copia del NEF. Se puede seleccionar una parte de los casos con `--only`.
2. Para la aplicación de Windows usar `python rust/build_local.py --standalone`. En Linux usar `python rust/build_local.py --standalone --bundle-qt`. Los paquetes de esta revisión se construyeron para x64 con Qt 6.11.0 en el escritorio. Para los ensayos seleccionar `QT_QPA_PLATFORM=offscreen`. Configurar `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con las rutas absolutas de los ejecutables `probraw-local` y `probraw-desktop` correspondientes, con extensión `.exe` en Windows. Eliminar las variables del SDK de Qt que pudieran cambiar las bibliotecas al usar los paquetes extraídos.
3. Ejecutar las comprobaciones siguientes con el entorno de desarrollo y con `colprof` y `xicclu` de ArgyllCMS disponibles. Sustituir `PRIVADO` por una carpeta nueva local. Las subcarpetas de cada ensayo deben estar libres. Los resultados incluyen claves locales temporales, imágenes y rutas. Mantenerlos fuera del control de versiones. Leer el resultado de cada orden por separado.

```text
cargo test --manifest-path rust/app/Cargo.toml --release --locked --offline --features standalone -- --include-ignored
cargo clippy --manifest-path rust/app/Cargo.toml --release --locked --offline --features standalone --all-targets -- -D warnings
python rust/perfiles/repetir.py PRIVADO/series --strict
python rust/perfiles/diagnostico.py PRIVADO/series
python rust/perfiles/parejas.py PRIVADO/pares
rust-anything obligations . --check --json
```

En esta revisión las pruebas de Cargo y la comparación sincronizada terminan con código 0. La comparación directa, el diagnóstico binario y Rust Anything terminan con 1. La diferencia se considera pendiente aunque todos los códigos de salida de la aplicación coincidan. Para repetir el control de los paquetes extraídos, usar `python rust/revelado/independent.py RUTA_CLI`, `python rust/desktop/tests/verify.py --balance --nef`, `python rust/desktop/tests/inspector.py` y `python rust/desktop/tests/sessions.py` con esas mismas rutas.

## Qué se compara

- [Repetir](repetir.py) crea una sesión de partida, conserva una copia y vuelve a trabajar en la misma ruta relativa con cada programa. Usa el modo autónomo y exige un registro de delegación vacío. Guarda los flujos de salida y sus SHA-256, comprueba los códigos y compara lo escrito contra la copia inicial. Comprueba también cada Proof con su TIFF y su entrada. El registro `direct` corresponde a procesos independientes. Para `controlled`, un tercer proceso proporciona a la referencia las horas observadas en los informes, las firmas y el historial de Rust. En el caso paralelo la hora del trabajo se elige por el índice del manifiesto. El control de tiempo no edita los resultados.
- [Diagnosticar](diagnostico.py) vuelve a leer los tres recorridos y confronta las huellas. En el caso sin caché comprueba el contenido de la etiqueta 34675 del TIFF. Registra los SHA-256 completos y los segmentos delimitados por la cabecera de creación del ICC en el intervalo [24, 36) y la fecha `CREATED` de la etiqueta `targ`. Guarda también las huellas de los píxeles y de los bloques del TIFF anteriores y posteriores al perfil. El diagnóstico conserva el fallo si difieren los TIFF completos.
- [Generar por parejas](parejas.py) compila [un coordinador de prueba](colprof.rs) con `rustc` en un directorio privado. Cada aplicación calcula su tabla de muestras y llama a su propio proceso de ArgyllCMS sin caché. Los directorios de trabajo, perfiles y configuraciones están separados. Python toma la fecha de creación de la tabla de Rust. Ambos procesos reciben la señal para empezar a la vez. La referencia lee las horas de los documentos solo cuando ha finalizado el ejecutable nativo. Hay una comprobación independiente de las tablas, las opciones, los perfiles generados y los TIFF incrustados. Los retrasos de inicio se registran en milisegundos. Una diferencia de segundo se refleja en los bytes completos y hace fallar la prueba.

Los resultados varían con las horas y los avisos de los procesos. Las cifras del [informe](RESULTADO.md) identifican una ejecución concreta. La comprobación de las demás plataformas sigue el [registro de trabajo](../HANDOFF.md).
