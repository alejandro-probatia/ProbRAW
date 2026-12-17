# Sesión y explorador de ProbRAW

**17 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2**

[Comparar las rutas](../target/distribucion-ui-x83p18ky/ProbRAW-rutas.html) · [Comparar las tres pestañas](../target/distribucion-ui-x83p18ky/ProbRAW-comparacion.html) · [Paquetes](../README.md) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-distribucion-ui-x83p18ky.zip) · [Huellas](paquetes.sha256) · [Versión anterior](../sensor/RESULTADO.md)

**Resultado.** En los 16 casos con rutas distintas, el formulario de Sesión coincide píxel a píxel con la beta y el árbol de carpetas recupera su posición y su tamaño. El Explorador completo sigue teniendo diferencias. Se mantiene la aplicación Python como referencia de prueba. La validación de macOS se aplaza a una fase posterior.

## Qué ha cambiado

Al abrir una ubicación larga, el texto de la ruta podía quitar hasta 112 píxeles de alto al árbol en Windows y 42 en Ubuntu. La beta también podía recortar el texto. En el [explorador](../desktop/src/widgets.cpp) se conserva el espacio del árbol. Si la ruta completa ocuparía más líneas de las disponibles, se indican los caracteres omitidos con puntos suspensivos y se conserva el final del nombre. Se puede consultar la ruta completa al pasar el puntero y copiarla con Ctrl+C cuando la etiqueta tiene el foco o con «Copiar ruta» en su menú. La ruta accesible y el portapapeles conservan los separadores del sistema.

En [Sesión](../desktop/src/layout.h), la barra vertical aparecía a veces aunque cabía el formulario. El área desplazable ahora calcula la altura mínima con el ancho disponible. Al reducir la ventana por debajo de ese mínimo sigue siendo posible llegar al último campo.

## Prueba con cuatro nombres de carpeta

Se abrió la misma carpeta con la beta, la versión de Rust anterior y la actual. Para cada sistema se probaron los nombres «s», 36 letras i, 36 letras W y 70 letras W, con dos tamaños solicitados. Los nombres de 36 letras ocupan anchos distintos. Las rutas completas medían 109, 144, 144 y 178 caracteres en Windows y 64, 99, 99 y 133 en Ubuntu.

| Medida frente a la beta | Windows antes | Windows ahora | Ubuntu antes | Ubuntu ahora |
| --- | ---: | ---: | ---: | ---: |
| Rectángulos de controles idénticos | 152/200 | 160/200 | 146/200 | 160/200 |
| Árbol idéntico en posición y tamaño | 0/8 | 8/8 | 4/8 | 8/8 |
| Pestaña Sesión idéntica en píxeles | 8/8 | 8/8 | 6/8 | 8/8 |
| Explorador completo idéntico en píxeles | 0/8 | 0/8 | 0/8 | 0/8 |

Las 400 medidas combinan 25 controles, cuatro nombres, dos tamaños y dos sistemas. El paso de 298 a 320 coincidencias mide la distribución en estos casos. Una diferencia se cuenta aunque sea de un solo píxel. En Ubuntu con las letras i se eliminaron 441 841 y 468 264 píxeles diferentes de Sesión en las dos ventanas.

Las solicitudes fueron de 1280 × 700 y 1366 × 768. Para comparar a la misma escala, se usó la ventana efectiva de Python en cada terna. La altura mínima resultó de 890 píxeles en Windows y 858 en Ubuntu. En Windows las 70 W elevaron el ancho a 1399 en ambas solicitudes. El comparador muestra las dimensiones reales y permite pasar de detalle 1:1 a ventana completa. Los registros de [Windows](results/windows/rutas.json) y [Ubuntu](results/linux/rutas.json) incluyen aparte la comparación de las dos versiones de Rust a las dimensiones solicitadas.

## Interacción y diseño

* En una copia de prueba de Qt sin ventana visible se recorrieron cuatro estados de carpeta con caracteres acentuados, nombre largo y regreso a la raíz. Se ensayaron cuatro posiciones del divisor por estado, a 100 %, 125 %, 150 % y 200 % por sistema. El texto visible cabe dentro del área medida en los 128 casos. Se abreviaron 60 rutas en Windows y 16 en Ubuntu. Las 128 copias mediante Ctrl+C y las 128 activaciones directas de la acción conservaron la ruta íntegra. Se comprobaron foco, texto, ayuda y nombre accesible. Se abrió además el menú contextual en cada caso. Las 128 selecciones con Intro copiaron la ruta completa. Las 128 cancelaciones con Escape conservaron el contenido de control.
* Se probó el ejecutable del paquete de Ubuntu en un servidor X11 aislado con portapapeles privado. Se seleccionó la opción con el ratón y con el teclado. Se repitió con Ctrl+C y se probó la cancelación con Escape. Pasaron los cuatro recorridos con rutas de 60 y 141 caracteres. [Ruta larga](results/linux/menu/larga-path.png) · [Menú abierto](results/linux/menu/larga-menu.png) · [Registro](results/linux/menu/x11.json). En Windows la interacción automatizada se limita aquí a la sonda de Qt. Queda comprobar la experiencia en equipos físicos.
* La barra vertical de Sesión desapareció al volver al tamaño normal en las ocho pruebas de escala. Al reducir a 1280 × 700, el recorrido vertical fue de 186 píxeles en Windows y 154 en Ubuntu. El último campo se mantuvo accesible al recibir el foco. No hubo desplazamiento horizontal. [Windows](results/windows/acciones.json) · [Ubuntu](results/linux/acciones.json).
* En la serie general de las tres pestañas se compararon 12 estados por tamaño, cuatro tamaños por sistema. Coinciden las 96 áreas del visor y 16 de las 96 ventanas completas. En cada tamaño siguen cambiando cinco de los 25 controles medidos, correspondientes a la ruta de receta, el método de interpolación RAW, la calidad de bordes, la intensidad de enfoque y el paso de píxel. En Muestras se mantienen 17 diferencias registradas por tamaño. [Windows](results/windows/visual.json) · [Ubuntu](results/linux/visual.json).

## Paquetes y límites

Solo cambió el ejecutable de escritorio dentro de cada paquete. La consola conserva la misma huella SHA-256. En cada sistema pasaron 40 comparaciones de consola, incluidas 20 salidas de error previstas, ocho exportaciones de cuatro archivos idénticos byte a byte y seis sesiones guardadas. Se verificaron 23 opciones de consola y la ejecución autónoma sin delegar en Python. Pasaron 140 pruebas de escritorio en Windows y 142 en Ubuntu, más dos con NEF en cada sistema. Clippy terminó sin errores. En Windows se mantuvo el aviso del enlazador sobre `.drectve` de `chart-pixels`.

Se revisaron los archivos portátiles extraídos y se reprodujo el bloque de datos del instalador de Windows desde el ZIP. El instalador completo varía entre compilaciones. En Ubuntu se ensayaron dos ciclos de instalación, reinstalación, eliminación y purga del DEB en entornos aislados. Los paquetes son locales. El equipo del usuario se mantiene sin instalación y la publicación sigue pendiente.

Los recorridos de perfilado, color, nitidez y conservación de archivos de revisiones anteriores se comprueban a partir de sus registros conservados. La revisión de esta entrega se centra en la distribución y la interacción. Quedan por resolver o revisar diferencias visuales, las mediciones y la persistencia de ajustes, informes, mensajes, rutas, errores, lotes, perfiles ICC y ProPhoto entre sistemas. Los cambios que corrigen defectos de la beta también quedan identificados para revisión. Véanse [pendientes](../HANDOFF.md) y [cobertura](../estado/cobertura.html).

## Comprobación reproducible

Desde la raíz del proyecto, situar los nueve archivos del [manifiesto](paquetes.sha256) en `rust/target/distribucion-ui-x83p18ky/`. El primer comando comprueba las fuentes, los registros y los paquetes y recalcula las diferencias de las capturas. El segundo devuelve 1 mientras existan diferencias bajo el criterio estricto.

```text
python rust/distribucion_ui/comprobar.py --packages
python rust/distribucion_ui/comprobar.py --strict
```

Para repetir las pruebas, preparar el [entorno](../restauracion/RESULTADO.md#comprobación-reproducible) y los ejecutables locales con la opción `standalone`. Fijar `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` a las rutas absolutas de la consola y el escritorio, usar `QT_QPA_PLATFORM=offscreen` y carpetas de configuración aisladas. En Ubuntu usar las bibliotecas Qt del paquete. VIEJO es el ejecutable de escritorio de la [revisión anterior](../sensor/RESULTADO.md). Usar directorios nuevos para las salidas. Los dos ensayos con NEF requieren la muestra local y el perfil ProPhoto de las pruebas anteriores.

```text
cargo test --offline --locked --release --manifest-path rust/desktop/Cargo.toml --features standalone
cargo test --offline --locked --release --manifest-path rust/desktop/Cargo.toml --features standalone -- --ignored --test-threads=1
cargo clippy --offline --locked --release --manifest-path rust/desktop/Cargo.toml --features standalone -- -D warnings
python rust/distribucion_ui/ancho_ruta.py SALIDA VIEJO
python rust/distribucion_ui/sonda.py SONDA
python rust/distribucion_ui/acciones.py INTERACCION SONDA
```

En Ubuntu, con Xvfb, xauth, xdotool, PySide6 y Pillow con XCB, ejecutar `python rust/distribucion_ui/menu_x11.py RUTA_AL_PAQUETE/probraw-ui SALIDA_X11`. El controlador crea su propia pantalla y usa el ejecutable extraído sin instrumentarlo. Si cambian la fuente o los márgenes de Qt, comprobar sobre las capturas que los clics siguen dentro de la etiqueta. La cantidad de rutas abreviadas de la sonda también depende de la longitud del directorio temporal.

Para la serie general repetir la [captura de las tres pestañas](../rutas/RESULTADO.md#comprobación-reproducible). Conservar cada `paired.json` junto a los resultados. Los tiempos, la ruta base, las métricas de la fuente y las dimensiones reales pueden cambiar al repetir las pruebas.

Para regenerar la comparación de rutas, trabajar en una copia separada. Reunir las dos salidas de `ancho_ruta.py` en `CAPTURAS/windows` y `CAPTURAS/linux` y guardar cada `paths.json` como `results/SISTEMA/rutas.json` en la copia. Crear una carpeta de entrega vacía. Ejecutar `python rust/distribucion_ui/galeria.py CAPTURAS ENTREGA`. El HTML incorpora las 96 capturas correspondientes a 58 PNG distintos. Se verificaron las 32 combinaciones de controles en cada una de dos ventanas de Chrome sin interfaz, de 1440 × 900 y 390 × 844, por servidor local. Con el comparador cargado en Playwright CLI se puede repetir mediante `playwright-cli run-code --filename=rust/distribucion_ui/visor.js`. [Registro del navegador](results/navegador.json).
