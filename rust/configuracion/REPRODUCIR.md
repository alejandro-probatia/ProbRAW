# Repetir la verificación de Configuración global

Desde la raíz del proyecto, ejecutar con Python 3.12 y sin `-O`.

```text
python rust/verify_units.py --sources
python rust/configuracion/comprobar.py
python rust/configuracion/comprobar.py --packages
python rust/configuracion/comprobar.py --strict
```

El primer control compara los fuentes de las unidades con el registro local. El segundo comprueba las huellas y las condiciones declaradas por las pruebas conservadas. El tercero requiere los cuatro paquetes y el HTML indicados en [paquetes.sha256](paquetes.sha256) dentro de `rust/target/configuracion-uzw0ghuf`. Vuelve a abrir ZIP, TAR.GZ y DEB, compara su contenido con los inventarios y revisa el identificador de Inno Setup. El último devuelve 1 mientras queden diferencias, entradas pendientes o sistemas sin validar. La verificación de resultados conservados no ejecuta la aplicación.

## Construcción y comparación independiente

Usar la [guía del entorno](../distribucion/REPRODUCIR.md) para el SDK de Qt, Cargo, las bibliotecas nativas, las pruebas con NEF y los empaquetadores. En esta revisión se usaron Windows x64 y Ubuntu 22.04 amd64 en WSL2. Conservar los ejecutables y el directorio privado de cada ejecución. En macOS sigue siendo necesaria una compilación y una prueba en el sistema de destino.

1. Preparar las grabaciones de [Proof](../proof-rs/README.md) con las rutas del equipo si no se conservan. Revisar `rust-anything rules .`. Ejecutar `rust-anything build rust/proof-rs`, `rust-anything diff rust/proof-rs`, `rust-anything fuzz rust/proof-rs --seed 38029565`, `rust-anything bench rust/proof-rs` y `rust-anything gate rust/proof-rs`. Con las 18 grabaciones disponibles, ejecutar `python rust/verify_units.py`. Guardar la salida completa de `rust-anything obligations . --check --json`.
2. Compilar con `python rust/build_local.py --standalone` en Windows y añadir `--bundle-qt` en Linux. Repetir las operaciones de distribución, regresión, credenciales y argumentos de la guía enlazada. Usar directorios nuevos y conservar la referencia Python. No ejecutar un instalador sobre la aplicación de trabajo.
3. Definir `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` como rutas absolutas a `probraw-local` y `probraw-desktop` de la compilación, con la extensión correspondiente. Usar `QT_QPA_PLATFORM=offscreen`, `ICC_DETERMINISTIC=1`, el directorio absoluto `src` en `PYTHONPATH` y el entorno de compilación de Qt al construir cada sonda. Tener `colprof` en PATH con su perfil de referencia ProPhoto. Usar una ruta local nueva y privada en lugar de PRIVADO. El arnés de prueba genera información de identidad sintética. No distribuir los directorios privados.
4. Ejecutar por orden. Las sondas instrumentadas reutilizan el mismo destino de Cargo y cada construcción sustituye la sonda anterior. Los paquetes de distribución se mantienen intactos.

```text
python rust/configuracion/sonda.py
python rust/configuracion/comparar.py PRIVADO/ajustes
python rust/muestras/sonda.py
python rust/desktop/tests/layout.py
python rust/revelado/check.py
python rust/muestras/recoger.py CARPETA_LAYOUT CARPETA_CHECK PRIVADO/visual
python rust/configuracion/firmar.py PRIVADO/firmas
```

En Linux, retirar `LD_LIBRARY_PATH` del SDK al ejecutar las pruebas de la referencia PySide6. Para `layout.py` y `check.py` dirigir `PROBRAW_NATIVE_QT_LIB_DIR`, `QT_PLUGIN_PATH` y `QT_QPA_PLATFORM_PLUGIN_PATH` a `qt/lib`, `qt/plugins` y `qt/plugins/platforms` del paquete. Restaurar el SDK al compilar la sonda siguiente. Sustituir CARPETA_LAYOUT y CARPETA_CHECK por las rutas emitidas. Si se repite una ejecución, conservar también las imágenes y registros de la primera.

La [sonda de preferencias](dialog.inc) acciona el diálogo real en una copia de compilación temporal. [La referencia](referencia.py) reproduce las mismas acciones. Se comparan los controles y sus rectángulos, las cinco imágenes RGB completas y los valores restaurados al abrir un proceso nuevo. El campo de idioma contiene un valor antiguo `en` y el formulario debe mostrar el español habilitado por la aplicación. La huella que muestra cada diálogo se comprueba contra el DER de su propia clave pública aleatoria. El arnés usa una frase aleatoria de prueba, comprueba los permisos en Unix y retira el directorio temporal al acabar.

La [prueba de exportación](firmar.py) utiliza las verificaciones originales de [gui.py](../signing/gui.py), un servidor RFC 3161 en la interfaz local, un TIFF y un DNG sintético. Se necesita `openssl` en PATH. La sonda activa una miniatura mediante `itemActivated`. El controlador actual retrasa la selección simple 250 ms. En la variante externa se genera además una identidad Proof cifrada desde el formulario antes de las exportaciones. Se conserva solo `gui.json` como `firmas.json`. Los certificados, las claves y los datos de prueba quedan en PRIVADO.

## Prueba de escritorio de Ubuntu

Con `xvfb-run`, `xdotool`, `xauth` y Pillow con X11 disponibles, retirar las variables del SDK y apuntar EJECUTABLE a la aplicación de distribución. Las dos órdenes crean su propio servidor Xvfb con autenticación. La prueba se detiene si no se reconoce un entorno privado. No se debe pasar la opción interna `--private`.

```text
python rust/configuracion/ventana.py EJECUTABLE PRIVADO/xconfig3
python rust/plataformas/x11.py EJECUTABLE PRIVADO/general
```

Conservar la primera prueba Windows en `windows`, la repetición en `repeticion`, Ubuntu en `linux` y las pruebas de Configuración en `ajustes`, `antes`, `evidence_linux/ajustes` y `evidence_linux/antes`. Las carpetas anteriores a la corrección proceden de una captura de la revisión [c1mnu_1l](../target/probraw-0.4.4-rust-fuentes-c1mnu_1l.zip), con el protocolo inicial de configuración, sin la ampliación de caché. Los valores publicados se conservan en los dos `antes.json` y las imágenes están incrustadas en el visor. No hace falta volver a generar claves sin protección para consultar esa comparación.

`python rust/configuracion/comparador.py PRIVADO VISOR.html` comprueba cada huella y cuenta los píxeles distintos antes de escribir en un destino nuevo. La orden requiere las capturas originales con los nombres y huellas de esta ejecución. Para consultar las capturas sin esos archivos, utilizar el [HTML autónomo](../target/configuracion-uzw0ghuf/ProbRAW-configuracion.html). El visor incluye las comparaciones de ambas pasadas y no modifica las imágenes.
