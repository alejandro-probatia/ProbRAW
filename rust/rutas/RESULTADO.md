# ProbRAW · Sesiones antiguas, Ctrl+R y control de color

**17 de diciembre de 2026.** Windows x64 y Ubuntu 22.04 amd64 en WSL2. Por decisión del usuario, la validación de macOS queda aplazada y fuera del cómputo de esta fase. El objetivo de compatibilidad se mantiene.

[Paquetes y fuentes](../README.md) · [Comparar las 96 parejas de ventanas](../target/rutas-uxvzpcu9/ProbRAW-comparacion.html) · [Huellas](paquetes.sha256) · [Revisión anterior](../parches/RESULTADO.md) · [Pendientes](../HANDOFF.md)

**Resultado.** Rust vuelve a localizar seis carpetas antiguas y a aplicar los ajustes cuando se pulsa Ctrl+R durante la lectura de la foto. Se ha conservado el diseño del escritorio Rust anterior. La equivalencia estricta con la beta sigue abierta. Las correcciones de la beta se someten a revisión junto con las diferencias de color y de interfaz. La aplicación se distribuye sin delegación en Python. Python se conserva para las pruebas y como referencia temporal.

## Qué cambia en el escritorio

Si una entrada ha desaparecido y el proyecto conserva la estructura de sesión, [la búsqueda](../desktop/src/session.rs) mantiene las subcarpetas y el nombre del archivo.

| Carpeta anterior | Destino buscado |
| --- | --- |
| `raw`, `charts` | `01_ORG` |
| `exports` | `02_DRV` |
| `config` | `00_configuraciones` |
| `profiles` | `00_configuraciones/profiles` |
| `work` | `00_configuraciones/work` |

Una ruta existente tiene prioridad aunque haya otra foto con el mismo nombre. La búsqueda no mueve los originales. Se descartan rutas relativas sin proyecto, componentes `..`, destinos de tipo incorrecto y salidas del proyecto a través de enlaces. El ensayo de enlaces simbólicos se ejecutó en Ubuntu. El explorador actualiza la ruta, la ayuda de la miniatura y los ajustes de la foto antes de guardar el lote.

Con la tira de imágenes activa, Ctrl+R durante la lectura espera al resultado. La aplicación cancela la orden al cambiar de selección o fallar la lectura. Se comprobaron los dos casos y la recuperación siguiente sin generar salidas ni dejar trabajos en cola. La orden sin selección conserva el aviso «Selecciona uno o más archivos para el lote.».

## Pruebas con originales sintéticos

[Windows](results/windows/rutas.json) · [Ubuntu](results/linux/rutas.json) · [Pruebas de teclado](dialog.inc) · [Verificador](comprobar.py)

Se usaron sesiones privadas con una combinación de PNG y cinco DNG de mosaico distinto. Cada serie normal tiene 13 estados y 15 originales. Se cotejaron las huellas de los originales al terminar. Cada fila de exportaciones corresponde a cuatro órdenes sobre cinco DNG. Se pulsó Ctrl+R al seleccionar la foto, después de cargarla, con dos fotos seleccionadas y mientras se leía la última. La prueba sin selección es independiente.

| Exportaciones correctas de 5 | Windows | Ubuntu |
| --- | ---: | ---: |
| Beta con traslado y ruta ASCII | 5 | 5 |
| Beta con traslado y ñ | 0 | 5 |
| Rust anterior con traslado, en cada una de las dos rutas | 0 | 0 |
| Rust anterior sin traslado | 4 | 4 |
| Rust actual con traslado y ruta ASCII | 5 | 5 |
| Rust actual con traslado y ñ | 5 | 5 |
| Rust actual sin traslado | 5 | 5 |

El ensayo con traslado deja la última foto en su sitio para separar el problema de teclado del de carpetas. En el Rust anterior, durante la lectura se perdía la orden y quedaba visible el informe del lote anterior. Los tres primeros recorridos fallaban al trasladar las carpetas. La versión actual produjo 15 TIFF por sistema en las tres series y cinco más en el cruce de perfiles.

En la ruta ASCII coinciden las 11 vistas con imagen y los cinco TIFF completos con la beta de cada sistema. Con ñ coinciden 11 vistas en Ubuntu y 7 en Windows. En Windows la beta informó de cinco errores de lectura de RAW. En selección doble la beta conservó la ruta antigua como activa aunque la selección ya apuntaba al destino. Rust usa la ruta recuperada en ambos lugares.

Se conservaron las huellas originales del texto de cada informe. Los cuatro informes con rutas absolutas difieren en cada repetición. Al expresar sus rutas respecto a la carpeta de prueba se igualan en la serie ASCII. La comparación relativa sirve para localizar la diferencia y queda separada del cotejo estricto. Los Proof incluyen firmas de identidades de prueba independientes.

Se ejecutaron 53 verificaciones positivas de Proof y 53 controles con otro RAW en las series principales, contando beta y ambos Rust. El cruce de perfiles añadió 10 parejas. En los 63 controles con el RAW correcto se obtuvo `ok` y código 0. En los 63 con un RAW distinto se obtuvo `failed` y código 2 aun con firma válida. Se usó la consola autónoma y se comprobó el registro de delegación.

## Color entre sistemas

[Comparación de píxeles](results/sistemas.json) · [Etapas de Windows](results/windows/etapas.json) · [Etapas de Ubuntu](results/linux/etapas.json) · [Windows con perfil de Ubuntu](results/windows/cruce.json) · [Ubuntu con perfil de Windows](results/linux/cruce.json)

Se repitió el revelado con la consola de cada paquete y con ambas copias de ProPhoto.icm en el escritorio. Los cinco DNG, sus recetas y los TIFF de auditoría de cámara tienen las mismas huellas entre plataformas. Se compararon 1.728.000 píxeles RGB de 16 bits, cinco imágenes de 720 × 480. Se cuenta una vez cada píxel que difiere en algún canal.

| Etapa | Píxeles distintos | Máxima diferencia en R, G y B |
| --- | ---: | --- |
| Auditoría de cámara | 0 | 0, 0, 0 |
| ProPhoto lineal | 142.905 | 1, 1, 1 |
| ProPhoto con gamma 1,8 | 142.905 | 4, 3, 4 |
| Cambiar solo el perfil incrustado en un mismo sistema | 0 | 0, 0, 0 |

El primer desacuerdo medido está en la conversión a ProPhoto lineal. La curva amplía algunas diferencias. El cambio de perfil modifica los bytes del TIFF. La diferencia de píxeles entre sistemas persiste con cada uno de los dos perfiles. La consola sin perfil incrustado y el escritorio producen los mismos píxeles finales en cada sistema. Los TIFF de la beta con ruta ASCII reproducen la diferencia entre sistemas. No se ha aplicado tolerancia ni se ha atribuido el resultado a una instrucción concreta de la biblioteca. Este ensayo con DNG es independiente del [ensayo anterior con otro formato de cámara](../color_nef/RESULTADO.md).

## Interfaz y paquetes

Las tres pestañas se midieron a escala 1 en cuatro tamaños, con 12 capturas por tamaño. Para las peticiones de 1366 × 768 y 1280 × 700 el alto común efectivo fue 890 en Windows y 858 en Ubuntu. Los otros dos tamaños fueron 1800 × 1020 y 1440 × 900. Las ventanas compactas de Rust se registraron además a su altura solicitada.

| Comparación | Windows | Ubuntu |
| --- | ---: | ---: |
| Controles con posición y tamaño de la beta, en cada tamaño | 19/25 | 20/25 |
| Ventanas completas idénticas a la beta | 8/48 | 8/48 |
| Regiones del visor sin diferencias | 48/48 | 48/48 |
| Posiciones conservadas respecto al Rust anterior, por tamaño | 25/25 | 25/25 |
| Capturas idénticas entre versiones Rust, incluidas las compactas | 39/48 | 38/48 |

En Windows, la ruta visible en el explorador de la beta se corta en `rust\target` en la captura de 1440 × 900. Rust muestra el resto en otra línea. En las cuatro medidas el árbol de Windows empieza 16 píxeles más abajo y pierde esa altura. En ambos sistemas varía la geometría de la ruta de la receta, el demosaico, la calidad de bordes, el enfoque y el tamaño de píxel MTF. Siguen registradas 17 diferencias de lecturas Lab por tamaño. Entre las dos versiones de Rust hay diferencias en las miniaturas y en la franja inferior. Las coordenadas y los recuentos se conservan en las [parejas de Windows](results/windows/parejas.json) y [de Ubuntu](results/linux/parejas.json).

Los ensayos instrumentados usan eventos de Qt en modo fuera de pantalla y el mismo código del escritorio compilado con un controlador de prueba. Las capturas principales comparan los ejecutables de distribución. En dos ciclos de instalación y retirada del DEB en entornos aislados se comprobó además el teclado con X11. Sin selección, las seis capturas coinciden en el área central del diálogo. En «Ajustar» difiere el entorno. En Windows se verificó el bloque de datos del instalador reconstruyéndolo a partir del ZIP. Queda pendiente la instalación en un Windows limpio y la aceptación visual e interactiva.

Pasaron 134 pruebas unitarias de escritorio en Windows y 136 en Ubuntu. Se mantuvieron dos pruebas opcionales de NEF sin ejecutar en cada sistema. Pasaron formato y Clippy. La compilación autónoma comprobó 40 casos, ocho grupos de exportación, seis sesiones y 23 opciones por sistema. La consola, las bibliotecas y los recursos empaquetados conservan sus huellas. El verificador vuelve a examinar los registros anteriores de esa consola. De 91 casos generales coinciden 86 en Windows y 87 en Ubuntu. De 212 casos de muestras coinciden 164 por sistema. Permanecen abiertas las diferencias de [muestras y perfiles](../parches/RESULTADO.md), [recetas y sesiones](../restauracion/RESULTADO.md) e [informes](../informes/RESULTADO.md).

## Comprobación reproducible

Desde la raíz extraída, con las dependencias de desarrollo, ejecutar las órdenes siguientes. Para `--packages` colocar los cuatro paquetes y los cuatro HTML en [rust/target/rutas-uxvzpcu9](../target/rutas-uxvzpcu9).

```text
python rust/rutas/comprobar.py
python rust/rutas/comprobar.py --packages
python rust/rutas/comprobar.py --strict
python rust/estado/generar.py --check
python rust/verify_units.py --sources
rust-anything obligations . --evidence --json
```

Las dos primeras verifican el registro y los paquetes con código 0. La tercera devuelve 1 por las diferencias abiertas. La última identifica 1.306 obligaciones en las fuentes. Es el inventario de Rust Anything. Para cada cambio se relacionan el defecto observado, la prueba antes y después, los controles negativos y los resultados pendientes. El inventario por sí solo no acredita aceptación.

Para repetir los recorridos, usar el [entorno de desarrollo](../restauracion/RESULTADO.md#comprobación-reproducible), `PYTHONPATH` con la ruta de `src`, `PROBRAW_QA_VISOR=1`, `QT_QPA_PLATFORM=offscreen`, `PROBRAW_NATIVE_ONLY=1`, `ICC_DETERMINISTIC=1`, `C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp` y directorios privados nuevos. Definir `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con las rutas absolutas de los ejecutables autónomos y configurar las bibliotecas Qt de la plataforma. Mantener las herramientas Argyll disponibles. En Ubuntu añadir `--bundle-qt` a la compilación. CONSOLA y HUELLA corresponden a la consola de la entrega anterior del mismo sistema, comprobada con el manifiesto del paquete. ANTERIOR es el [ZIP de fuentes anterior](../target/probraw-0.4.4-rust-fuentes-parches-amhw7hk9.zip). Usar directorios independientes para NUEVO y PREVIO. LAB es una carpeta privada de prueba cuya ruta base está formada por caracteres ASCII.

```text
cargo test --offline --locked --manifest-path rust/desktop/Cargo.toml --release --features standalone
python rust/build_local.py --standalone --cli-source CONSOLA --cli-sha256 HUELLA
python rust/rutas/compilar.py NUEVO
python rust/rutas/compilar.py PREVIO ANTERIOR
python rust/rutas/recorrido.py LAB/betaU NUEVO python unicode
python rust/rutas/recorrido.py LAB/betaN NUEVO python ascii
python rust/rutas/recorrido.py LAB/previaU PREVIO rust unicode
python rust/rutas/recorrido.py LAB/previaN PREVIO rust ascii
python rust/rutas/recorrido.py LAB/previaC PREVIO rust control
python rust/rutas/recorrido.py LAB/pruebaU NUEVO rust unicode
python rust/rutas/recorrido.py LAB/pruebaN NUEVO rust ascii
python rust/rutas/recorrido.py LAB/actualC NUEVO rust control
python rust/rutas/recorrido.py LAB/actualCancel NUEVO rust cancel
python rust/rutas/registrar.py LAB CONSOLA LAB/rutas.json
python rust/rutas/cruzar.py LAB/cruce NUEVO ICC_OTRO
python rust/rutas/etapas.py LAB/pruebaN/Sesion CONSOLA LAB/etapas
```

ICC_OTRO es `tools/argyll/ref/ProPhoto.icm` del otro paquete. Para cotejar ambos sistemas reunir las carpetas de laboratorio en W y L y conservar los informes y TIFF en sus subdirectorios. El programa calcula las diferencias directamente sobre los valores de cada canal.

```text
python rust/rutas/sistemas.py W/pruebaN/Sesion/02_DRV L/pruebaN/Sesion/02_DRV W/cruce/Sesion/02_DRV L/cruce/Sesion/02_DRV W/etapas L/etapas sistemas.json
```

Para la interfaz, usar el escritorio anterior como VIEJO. Las órdenes de diseño y lecturas imprimen sus respectivos directorios DISENO y LECTURAS. En Ubuntu cambiar las alturas 890 por 858 y SISTEMA por `linux`. En Windows usar `windows`. La comparación de lecturas termina con código 1 al detectar las diferencias ya descritas.

```text
python rust/mandos/diseno.py VIEJO --sizes 1800x1020 1440x900 1366x768 1280x700
python rust/muestras_panel/sonda_zoom.py
python rust/lecturas_lab/visual.py --sizes 1800x1020 1440x900 1366x890 1280x890
python rust/altura/recoger.py DISENO LECTURAS DESTINO/SISTEMA
python rust/barra/zonas.py DESTINO SISTEMA
python rust/muestras_panel/zoom.py LECTURAS DESTINO/SISTEMA
```

Conservar `DESTINO/zonas.json` junto al resultado de SISTEMA antes de repetir la prueba en otra plataforma. Las firmas, horas, directorios, textos del estado y tiempos de generación de miniaturas pueden cambiar entre ejecuciones. Los verificadores de esta entrega comprueban las huellas de los registros originales. Las repeticiones se guardan por separado.
