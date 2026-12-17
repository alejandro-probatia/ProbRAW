# ProbRAW · Mediciones durante el revelado

17 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Comparar las lecturas antes y después](comparar.html) · [Paquetes y fuentes](../README.md) · [Cobertura de los 34 grupos](cobertura.html) · [Comparar las tres pestañas](../target/estado-muestras-xioc_oi6/ProbRAW-comparacion.html) · [Huellas](paquetes.sha256) · [Pendientes](../HANDOFF.md)

**La tabla podía atribuir a la imagen actual los valores de la exposición anterior.** En la versión de Rust que se usó como punto de partida, la primera muestra del DNG seguía indicando RGB 69, 57, 46 cuando la pantalla ya mostraba la imagen a −0,75 EV. Su valor correcto era 41, 34, 27. Además, el archivo de ajustes podía contener la lectura anterior con estado válido. Si se usó esa versión, conviene volver al original, comprobar la exposición y repetir las mediciones antes de utilizarlas. Esta revisión no modifica en bloque los archivos que se guardaron entonces.

El aviso de espera se muestra desde el cambio de ajuste hasta la lectura exacta. La tabla, las fichas, los resúmenes y la gráfica excluyen las mediciones pendientes. Si llega un cálculo que ha quedado desfasado, se descarta sin anunciar que la lectura está actualizada. La validación de macOS se aplaza y se excluye del recuento.

## Prueba de la corrección

Se utilizó el inventario de Rust Anything y el proceso de Craft Anything para reproducir el problema, medir su efecto, corregirlo y repetir la misma secuencia. Python se conserva como referencia de comportamiento de la beta. El control numérico parte de la medición inicial y de la exposición solicitada. La comparación con la beta se registra por separado.

Dos pruebas nuevas reprodujeron el defecto antes de la corrección en [Windows](results/windows/antes.txt) y [Ubuntu](results/linux/antes.txt). Se obtuvo `ok` en filas que ya debían estar en espera. Ambas pasan ahora junto con una tercera prueba que protege el historial de las anotaciones TIFF.

En cada sistema se usaron un TIFF sintético y una carta DNG, dos muestras de 5 × 5 píxeles por imagen, dos grupos, una nota y un marcador magenta manual. Se contrastaron 15 estados por formato entre la edición anterior y la actual de Rust, de los que 12 también se registraron en la beta. La sonda de Qt permite observar el momento en que ya hay nuevos píxeles y el cálculo aún no ha finalizado. El ensayo fuerza también un guardado intermedio y una respuesta que llega después del siguiente cambio.

| Control por sistema | Rust anterior | Rust actual |
| --- | --- | --- |
| Seis instantes de espera en cada formato | 24 filas con estado válido | 24 filas pendientes en 12 estados |
| Cambio de +0,50 a −1,25 EV antes de recibir la lectura | Mensaje de muestras actualizadas | Se descarta el resultado intermedio |
| Primera muestra del DNG guardada a −1 EV | RGB equivalente a 49, 40, 32 | RGB equivalente a 35, 28, 23 |
| TIFF tras deshacer y rehacer la exposición | Cambiaron las mediciones guardadas | Se conserva la anotación del original |
| RGB y Lab de las dos muestras al reabrir | Hay diferencias con el archivo en ambos formatos | Coinciden con el archivo en ambos formatos |

Para cada imagen se calcularon los valores RGB esperados al terminar, deshacer, rehacer, completar dos cambios rápidos, volver desde otra imagen, volver a editar y reiniciar. La operación fue `clip(RGB_inicial × 2^EV, 0, 1)` en coma flotante de 32 bits. Coincidieron los **84 componentes** por sistema (7 estados × 2 formatos × 2 muestras × 3 canales). Esto comprueba la respuesta a la exposición en estas imágenes. La precisión absoluta de la lectura inicial y la caracterización de la cámara requieren ensayos adicionales. Para Lab se cotejaron las lecturas, la presentación y el archivo. No se hizo una calibración independiente.

En las 30 observaciones por sistema se conservó la huella de los píxeles del visor respecto a la revisión previa de Rust. Al pasar a la otra foto quedó vacía su tabla y se comprobó que no heredaba muestras en su archivo. Se verificaron las huellas de los originales. Las proyecciones JSON permiten cotejar campos relevantes de las mochilas y las huellas de los archivos completos. Estas últimas pueden diferir entre ejecuciones.

| Evidencia | Windows | Ubuntu |
| --- | --- | --- |
| TIFF | [Beta](results/windows/beta-tiff.json) · [Anterior](results/windows/anterior-tiff.json) · [Actual](results/windows/actual-tiff.json) | [Beta](results/linux/beta-tiff.json) · [Anterior](results/linux/anterior-tiff.json) · [Actual](results/linux/actual-tiff.json) |
| DNG | [Beta](results/windows/beta-dng.json) · [Anterior](results/windows/anterior-dng.json) · [Actual](results/windows/actual-dng.json) | [Beta](results/linux/beta-dng.json) · [Anterior](results/linux/anterior-dng.json) · [Actual](results/linux/actual-dng.json) |
| DNG durante el cálculo | [Tabla anterior](results/windows/panel/dng/anterior/painted-table.png) · [Actual](results/windows/panel/dng/actual/painted-table.png) | [Gráfica anterior](results/linux/panel/dng/anterior/painted-plot.png) · [Actual](results/linux/panel/dng/actual/painted-plot.png) |

En Ubuntu se utilizó también el ejecutable distribuido, sin sonda, con ratón y teclado en una pantalla X11 privada. Al bajar la exposición a −2 EV, los tres componentes RGB guardados se redujeron a una cuarta parte. Ctrl+Z recuperó la lectura original. Ctrl+Y y el reinicio recuperaron exactamente la lectura oscura y la identidad de la foto y del perfil. [Cinco estados](results/linux/teclado-muestras/x11.json) · [Inicio](results/linux/teclado-muestras/original.png) · [Reapertura](results/linux/teclado-muestras/reopen.png).

## Decisiones pendientes

- En la comparación de las tablas se reprodujeron 19 de los 24 estados comunes por sistema. En Python quedaron pendientes dos muestras tras los cambios rápidos en los dos formatos, además de tras deshacer y rehacer el DNG, incluso al dar hasta diez segundos adicionales en cada paso. Rust completó los cálculos. En el quinto estado, al volver al TIFF sin cerrar la sesión, la beta regresó a 0 EV y Rust recuperó −0,50 EV. Al reiniciar, ambos abrieron el TIFF a 0 EV. Se propone conservar la edición temporal mientras dure la sesión.
- En cada formato difieren de la beta los mensajes del panel al deshacer, rehacer, iniciar y sustituir el cálculo rápido y completar la última lectura. El control estricto mantiene abiertas estas diferencias.
- La mochila de un RAW puede conservar temporalmente las cifras anteriores con `reading_status: pending`. Deben excluirse hasta tener una lectura válida. El autoguardado de RAW actualiza la mochila al finalizar. En TIFF, una exposición temporal no debe persistir por el mero hecho de deshacerla y rehacerla. Se mantiene el guardado de las ediciones explícitas de las anotaciones.
- En el TIFF de la beta el magenta elegido a mano pasó a `#383899` tras reiniciar. Rust conservó `#ff00ff`. El marcador automático del segundo punto en Rust difiere en una unidad del canal azul al reabrir el TIFF (`#edb493` en pantalla y `#edb494` en la mochila), con los mismos valores RGB y Lab medidos. Revisar esta conversión y el campo [marker_manual](../marcadores_lab/RESULTADO.md).
- En los recortes de Ubuntu cambia el límite de fila tras el primer cálculo y tras los ajustes rápidos. Los cuatro recortes de tabla difieren en 2.623 y 2.526 píxeles para TIFF y 1.156 y 1.220 para DNG. Los valores de todas las celdas coinciden con Rust anterior en esos pasos. La [comparación](comparar.html) mantiene la escala de los recortes. La tabla se desplazó hasta la columna RGB.
- Siguen abiertas las [decisiones de receta](../historial_receta/RESULTADO.md#decisiones-pendientes), las de [selección](../archivo_visor/RESULTADO.md), ΔE, los controles RAW, las pruebas de otras cámaras y perfiles y la equivalencia visual. Este resultado no acredita la migración completa.

## Alcance de las comprobaciones

| Prueba | Windows | Ubuntu |
| --- | --- | --- |
| Pruebas de escritorio de Rust | [158 ordinarias y 2 con NEF](results/windows/escritorio.json) | [160 ordinarias y 2 con NEF](results/linux/escritorio.json) |
| Casos de consola | [20 éxitos y 20 errores esperados](results/windows/autonomia.json) | [20 éxitos y 20 errores esperados](results/linux/autonomia.json) |
| Capturas completas idénticas frente a la beta | [8 de 48](results/windows/visual.json) | [8 de 48](results/linux/visual.json) |
| Estados con coincidencia en la zona medida del visor | [48 de 48](results/windows/zonas.json) | [48 de 48](results/linux/zonas.json) |
| Entrega local de prueba | [ZIP](results/windows/packages.json) · [Datos de Inno Setup](results/windows/instalador.json) | [TAR y DEB](results/linux/packages.json) · [Ciclo 1](results/linux/deb1/result.json) · [Ciclo 2](results/linux/deb2/result.json) |

En diez ensayos de salida por sistema coincidieron byte a byte los 40 archivos comparados. El registro recoge el resultado de la comparación. Se verificaron además las huellas TIFF de referencia de DNG y NEF, cinco informes del inspector y seis recorridos de sesión. Las pruebas del paquete usan el ejecutable nativo. Python interviene en la preparación, la beta y la validación. Se repitió la selección de archivos en 28 estados por sistema. El bloque de datos del instalador de Windows se reprodujo desde el ZIP. La instalación y desinstalación interactivas en una máquina Windows independiente quedan pendientes. Los dos ciclos de dpkg se realizaron en raíces aisladas sin cambiar el estado de paquetes del anfitrión. Hubo un intento adicional sin registro de teclado que se descartó antes de completar el segundo ciclo. No se determinó la causa. La prueba de Ctrl+R mantiene diferencias de píxeles en Ajustar en ambos ciclos. La verificación en Windows utilizó Qt fuera de pantalla.

La comparación directa se hizo en cuatro tamaños por sistema con 12 escenas y las tres pestañas. Coincidieron 22 de los 25 controles por tamaño. El visor y la ventana completa son mediciones distintas. Las 19 discrepancias directas de lecturas por tamaño se conservaron en los resultados. Los totales incluyen la comparación de la tabla cuando cambia la referencia y el campo de marcador manual. La [galería](results/navegador.json) y los [filtros del panel](results/panel.json), junto con [los 80 recortes](results/visor.json), se ensayaron a 1440 y 390 píxeles de ancho.

Los 34 grupos del manual y las 1.306 entradas del inventario de Rust Anything miden cosas distintas. Los ensayos de interfaz no asignan cobertura automática a todas las funciones internas. El panel conserva los vínculos históricos, con 1.137 entradas sin vínculo en Windows y 1.146 en Ubuntu. Se mantienen los originales en Python y las desviaciones sin aceptar.

## Comprobación reproducible

Desde la raíz del proyecto, con las [dependencias de desarrollo](../distribucion/REPRODUCIR.md), usar en Windows y Ubuntu las órdenes siguientes. Para `--packages`, colocar los diez archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/estado-muestras-xioc_oi6`. El control de integridad sin opciones usa las fuentes y los resultados archivados. El control estricto debe devolver 1 mientras haya discrepancias.

```text
python rust/estado_muestras/cobertura.py --check
python rust/estado_muestras/comprobar.py
python rust/estado_muestras/comprobar.py --packages
python rust/estado_muestras/comprobar.py --strict
python rust/fixtures/check_native.py EJECUTABLE_CONSOLA
rust-anything obligations . --evidence --json
cargo test --release --features standalone --locked --offline --manifest-path rust/desktop/Cargo.toml
cargo test --release --features standalone --locked --offline --manifest-path rust/desktop/Cargo.toml -- --ignored
```

Seguir la [compilación desde fuentes](../informes_qa/RESULTADO.md#compilación-desde-el-zip) y la [configuración de Qt y bibliotecas nativas](../marcadores_lab/RESULTADO.md#comprobación-reproducible). El NEF original debe estar disponible localmente para los ensayos opcionales. El ZIP de fuentes lo excluye. Para repetir la comparación utilizar una carpeta privada nueva en cada sistema y ejecutar las sondas en serie porque comparten el destino de compilación. Establecer `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` según la revisión contrastada, `QT_QPA_PLATFORM=offscreen`, `PROBRAW_QA_VISOR=1`, `PROBRAW_NATIVE_ONLY=1`, `ICC_DETERMINISTIC=1` y `PYTHONPATH` dirigido a `src`. ANTERIOR es el [ZIP de fuentes previo](../target/probraw-0.4.4-rust-fuentes-historial-receta-dahcinr8.zip).

```text
python rust/estado_muestras/sonda.py PRIVADO/anterior ANTERIOR
python rust/estado_muestras/sonda.py PRIVADO/actual
python rust/estado_muestras/probar.py PRIVADO/beta-tiff tiff
python rust/estado_muestras/probar.py PRIVADO/anterior-tiff tiff PRIVADO/anterior
python rust/estado_muestras/probar.py PRIVADO/actual-tiff tiff PRIVADO/actual
```

Repetir las tres órdenes de `probar.py` sustituyendo `tiff` por `dng` en las rutas y en el argumento. Comparar `resultado.json` y los diez recortes de la carpeta `edit` de cada versión instrumentada. Para volver a generar el comparador de la entrega a partir de los recortes archivados, usar `python rust/estado_muestras/comparar.py`. En Ubuntu con Xvfb y xdotool ejecutar también la prueba siguiente sobre la carpeta descomprimida del paquete. Se crea una pantalla temporal privada y se usan únicamente archivos sintéticos.

```text
python rust/estado_muestras/paquete_x11.py PAQUETE/ProbRAW/probraw-ui PRIVADO/teclado-muestras
```

Para la [comparación visual y selección](../archivo_visor/RESULTADO.md#comprobación-reproducible) se usaron el ejecutable anterior y el presente. En un servidor local privado abrir la galería, el panel y el comparador de muestras por separado y ejecutar en Playwright [la prueba de galería](../informes_qa/navegador.js), [la del panel](panel.js) y [la de los recortes](comparar.js) en cada página correspondiente.
