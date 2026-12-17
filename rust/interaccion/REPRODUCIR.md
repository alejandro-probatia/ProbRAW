# Reproducción del recorrido interactivo

Trabajar desde la raíz de la copia que contiene `rust` y `src`. Las verificaciones de integridad requieren Python 3.12. La referencia y los casos de desarrollo siguen disponibles en el proyecto. El archivo de fuentes excluye las fotografías privadas, los SDK, las claves y los registros de llamadas con rutas locales.

## Comprobar la entrega

```text
python rust/interaccion/comprobar.py
python rust/verify_units.py --sources
python rust/interaccion/comprobar.py --packages
python rust/interaccion/comprobar.py --strict
```

La primera orden comprueba fuentes, resultados, recuentos, cambios de sesión, curvas y diferencias observadas. La segunda coteja las unidades de las fases anteriores. La tercera necesita Pillow y los tres archivos de [paquetes.sha256](paquetes.sha256) en `rust/target`. Verifica cada miembro de los paquetes y cada imagen del visor contra los registros correspondientes. La cuarta devuelve 1 por los asuntos pendientes. Las comprobaciones de integridad leen la evidencia conservada. Las siguientes instrucciones producen observaciones nuevas.

## Compilar y repetir las pruebas

1. Partir de la revisión original `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8` junto con estos fuentes. Usar la [guía del motor](../mediciones/REPRODUCIR.md) para el entorno de compilación de Windows y Linux, las bibliotecas nativas, el SDK de Qt, los perfiles y las herramientas. Usar directorios nuevos para resultados y ajustes. Las pruebas de firma se mantienen en el servidor local de pruebas.
2. En Windows x64 ejecutar `python rust/build_local.py --standalone`. En Linux x64 ejecutar `python rust/build_local.py --standalone --bundle-qt`. Los controles de consola y sesiones verifican los programas construidos. Se puede reutilizar la consola de esa plataforma con `--cli-sha256` si coincide con la huella de su registro. Conservar todo el directorio generado. Los ejecutables son `probraw-local` y `probraw-desktop`, con extensión `.exe` en Windows.
3. Definir `PROBRAW_NATIVE_GUI` y `PROBRAW_NATIVE_CLI` con las dos rutas absolutas generadas. Seguir las [pruebas de medición, búsquedas, gráficas y Cargo](../mediciones/REPRODUCIR.md#motor-y-editor) en cada equipo. Incluir la prueba separada con el NEF. El ensayo unitario de lectura y escritura de MTF comprueba la conservación de anotaciones existentes y ajustes en memoria, además del nombre de sesión, una lista de salidas inicialmente vacía y la repetición sin escritura. Para los controles Qt fuera de pantalla usar `QT_QPA_PLATFORM=offscreen`.
4. En Linux instalar en el entorno de ensayo Xvfb, xauth, xdotool, ArgyllCMS y los perfiles. Usar PySide6 6.11.0, tifffile, NumPy y Pillow con soporte X11. Sustituir `PRIVADO` por la ruta de un directorio de resultados nuevo. Los controladores crean su propia pantalla privada, aíslan la carpeta personal y los ajustes y rechazan la ejecución directa del controlador interno contra el escritorio de la sesión.

```sh
unset LD_LIBRARY_PATH PROBRAW_NATIVE_QT_LIB_DIR QT_QPA_PLATFORM_PLUGIN_PATH QT_PLUGIN_PATH
python rust/plataformas/x11.py "$PROBRAW_NATIVE_GUI" PRIVADO/x11
python rust/interaccion/ventana.py "$PROBRAW_NATIVE_GUI" PRIVADO/interaccion
```

La segunda prueba crea dos copias de un mismo TIFF sintético con hora de modificación común. Cada aplicación mide y guarda sus propios datos. La prueba conserva PNG completos, los JSON de las mediciones y los archivos auxiliares antes y después del ajuste. El proceso de Rust tiene una ruta de herramientas sin Python. Se comprueba su ejecutable y la ausencia de libpython y PySide en los módulos cargados.

La salida 1 de `ventana.py` significa que hubo diferencias de píxeles o archivos. Leer `x11.json` y los registros de cada programa para distinguir un fallo de infraestructura de una comparación terminada. Los campos `pixels` y `bounds` corresponden a la ventana completa. Los recuentos por zona permiten localizar una diferencia. Se mantienen los bytes de ambas versiones. El campo `timestamp_diagnostic` indica si sustituir únicamente las tres fechas en una copia en memoria explica la diferencia. Esa sustitución no autoriza la equivalencia del archivo.

## Comparador e historial

El [comparador](../target/probraw-interaccion-gi8gs8zf.html) funciona sin conexión. Para reconstruirlo con las capturas de esta misma serie usar `python rust/interaccion/comparador.py PRIVADO DESTINO.html`. La carpeta debe contener `windows` y `linux` con los PNG del ensayo de gráficas, `x11` para las ventanas generales, `interaccion` para el recorrido actual, `serie1` y `serie2` para las pruebas intermedias, e `inicial` para la primera serie de nueve estados. Las subcarpetas de ventanas se nombran con el tamaño real. Las series anteriores se mantienen separadas. [La prueba de navegación](visor-qa.js) recorre las siete opciones, decodifica cada pareja y comprueba la escala 1∶1 en Chromium sin ventana mediante Playwright CLI.

En macOS se necesita el [entorno de construcción de Apple](../plataformas/REPRODUCIR.md) para verificar las dos arquitecturas, el enlace de Qt, las bibliotecas de cálculo y la aplicación nativa. El controlador de X11 no es una prueba de macOS. El registro de [trabajo pendiente](../HANDOFF.md) conserva los requisitos de equivalencia de consola e interfaz por plataforma.
