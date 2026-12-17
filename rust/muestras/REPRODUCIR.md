# Reproducir la revisión de muestras

Ejecutar desde el directorio que contiene `rust` y `src`. La revisión de referencia de Python es `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8`.

## Verificar los resultados conservados

Con Python 3.12 y las dependencias de desarrollo de la referencia se puede abrir el archivo de fuentes en una carpeta nueva y ejecutar las comprobaciones siguientes.

```text
python rust/muestras/comprobar.py
python rust/verify_units.py --sources
python rust/muestras/comprobar.py --packages
python rust/muestras/comprobar.py --strict
```

La primera orden comprueba el inventario de fuentes, la evidencia anterior de la misma consola, las pruebas de cada escritorio y los resultados de las imágenes y archivos. La tercera requiere los dos paquetes y el comparador HTML de [paquetes.sha256](paquetes.sha256) en `rust/target`. Comprueba los miembros de los archivos comprimidos, las huellas de cada PNG y todos los píxeles de las parejas del visor. La última orden devuelve 1 mientras haya diferencias o plataformas pendientes. La integridad de las pruebas se comprueba por separado de la aceptación estricta.

## Construir y comprobar los ejecutables

Usar la [preparación de herramientas](../plataformas/REPRODUCIR.md), la [guía del motor de medición](../mediciones/REPRODUCIR.md) y el [ensayo de consola](../opciones/REPRODUCIR.md). Se utilizaron Rust 1.97.0, Qt 6.11.0 para el paquete y la referencia, ArgyllCMS y los perfiles estándar. Configurar las rutas privadas de dependencias, `PYTHONPATH`, `PYO3_PYTHON`, `QMAKE`, `PROBRAW_NATIVE_DEPS`, `PROBRAW_HOME`, `PROBRAW_SETTINGS_DIR` y `QT_QPA_PLATFORM=offscreen`. La preparación de la referencia y el controlador requieren Python. Los procesos autónomos de la aplicación lo excluyen.

```text
python rust/build_local.py --standalone
```

En Linux añadir `--bundle-qt`. Para reproducir la reutilización opcional de la consola añadir `--cli-sha256` seguido de la huella de `probraw-local` o `probraw-local.exe` de la plataforma, consignada en los informes de construcción. El programa comprueba esa huella antes de reutilizar el binario. Sin el parámetro recompila ambas aplicaciones.

Una vez extraído el paquete en una ruta nueva, usar sus ejecutables como `PROBRAW_NATIVE_GUI` y `PROBRAW_NATIVE_CLI`. En Windows apuntar `QT_PLUGIN_PATH` al directorio del paquete y `QT_QPA_PLATFORM_PLUGIN_PATH` a su subdirectorio `platforms`. En Linux retirar las variables del SDK para cargar las bibliotecas distribuidas. En los ejemplos, sustituir PAQUETE y CONSOLA por las rutas correspondientes.

```text
python rust/revelado/independent.py CONSOLA
python rust/desktop/tests/verify.py --balance --nef
python rust/desktop/tests/inspector.py
python rust/desktop/tests/sessions.py
python rust/muestras/escritorio.py PAQUETE --nef
cargo fmt --manifest-path rust/desktop/Cargo.toml -- --check
rust-anything obligations . --check --json
```

La prueba de Rust necesita las dependencias de compilación y el registro local de Cargo disponibles sin conexión. Copia únicamente el ejecutable de prueba y las bibliotecas identificadas en el manifiesto del paquete a una carpeta temporal. Para las órdenes con `--nef` se utilizó la fotografía original de prueba en el árbol privado del proyecto. Los archivos entregados excluyen fotografías privadas, claves, SDK y registros del equipo. Si se omite `--nef`, el recuento cubre menos casos.

## Comparar las tres pestañas en Qt sin pantalla

```text
python rust/desktop/tests/layout.py
python rust/muestras/sonda.py
python rust/revelado/check.py
python rust/muestras/recoger.py LAYOUT SONDA DESTINO
```

La primera orden utiliza el ejecutable distribuible. La sonda se compila en una copia de pruebas y solo modifica la secuencia de interacción del controlador. En Linux configurar `PROBRAW_NATIVE_QT_LIB_DIR` con `PAQUETE/qt/lib` y los complementos Qt con `PAQUETE/qt/plugins` y su subdirectorio `platforms` para el ensayo instrumentado. LAYOUT y SONDA son las dos carpetas indicadas por las órdenes primera y tercera. DESTINO debe ser una carpeta nueva. El verificador recoge los PNG completos y mide las diferencias por tamaño y control. Para repetir el primer ensayo de acciones desiguales utilizar en la segunda orden `rust/revelado/probe.py` y conservar sus resultados aparte.

## Recorridos de las aplicaciones sin instrumentación en Linux

Los ensayos necesitan Xvfb, xauth, xdotool, los perfiles de ArgyllCMS, PySide6, NumPy, tifffile y Pillow con X11. El controlador exige una pantalla privada y un archivo de autorización propio. Utilizar directorios de resultados nuevos. La variable PRIVADO apunta a un directorio dedicado.

```sh
unset LD_LIBRARY_PATH PROBRAW_NATIVE_QT_LIB_DIR QT_QPA_PLATFORM_PLUGIN_PATH QT_PLUGIN_PATH
python rust/plataformas/x11.py "$PROBRAW_NATIVE_GUI" "$PRIVADO/general"
python rust/muestras/ventana.py "$PROBRAW_NATIVE_GUI" "$PRIVADO/real"
python rust/interaccion/ventana.py "$PROBRAW_NATIVE_GUI" "$PRIVADO/nitidez"
python rust/muestras/ventana.py "$PROBRAW_NATIVE_GUI" "$PRIVADO/control" --clock "$RELOJ"
python rust/muestras/ventana.py "$PROBRAW_NATIVE_GUI" "$PRIVADO/mtf_control" --mtf --clock "$RELOJ"
```

En los ensayos con `--clock`, RELOJ identifica `libfaketime.so.1` de Ubuntu 22.04 x86-64, versión 0.9.8-9. Se extrajo el paquete en una carpeta de pruebas con `dpkg-deb -x` tras cotejar su SHA-256 `6b40deb66eef11e2e289a57ecaf87582c8fc9a97b7d5b7d86e9e6aadef23876a` con el índice de APT. El controlador comprueba la huella de la biblioteca antes de usarla. Se fija la hora civil al mediodía UTC del 15 de diciembre de 2026 en los dos procesos de prueba. Se conservan el reloj monotónico y los tiempos del sistema de archivos. Los ensayos directos se ejecutan sin la biblioteca.

Los códigos de salida previstos en el orden anterior son 0, 1, 1, 0 y 1 en la serie documentada. Cada código 1 requiere comprobar `x11.json` y los registros. Una diferencia de un solo píxel o de los bytes de un archivo hace fallar el recorrido. Los tiempos transcurridos y la deduplicación de escrituras dentro del mismo segundo pueden variar entre ejecuciones.

## Revisar las capturas

El comparador se abre sin conexión. Para reconstruirlo se necesitan las capturas exactas de la revisión. El directorio PRIVADO debe contener las carpetas `windows` y `linux` de la recogida de Qt y las cinco carpetas de los ensayos X11. La orden `python rust/muestras/comparador.py PRIVADO DESTINO.html` comprueba cada huella y rechaza imágenes de otra ejecución. Para una serie nueva utilizar sus propios informes en una copia de trabajo separada.

La prueba [visor-qa.js](visor-qa.js) se ejecuta con Playwright CLI sin ventana sobre el HTML servido exclusivamente en la interfaz de bucle local. Alterna los dos programas, acciona la línea de separación con el teclado y comprueba la escala 1∶1 de las siete series. El ensayo no precisa publicar el comparador.
