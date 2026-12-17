# ProbRAW · Zoom 1:1 y selección de píxeles

17 de diciembre de 2026 · [Comparar el detalle](comparar.html) · [Cobertura de los 34 grupos](cobertura.html) · [Tres pestañas](../target/pixel-real-alit7daa/ProbRAW-comparacion.html) · [Descargas locales](../README.md)

**Qué cambia para quien usa ProbRAW.** Al pulsar 1:1 se ve un píxel de la imagen por píxel del dispositivo. La escala de la interfaz se conserva. Con Windows o Ubuntu al 150 %, la beta y el Rust anterior mostraban el 100 % en la barra y ampliaban la foto un 50 %. También se corrigieron dos fallos de Rust que afectaban a la posición del cuentagotas y a la selección de un segundo recorte.

## Prueba de la corrección

Se conservaron tres referencias independientes para distinguir una regresión de un defecto heredado. La beta registra la respuesta de los controles, la revisión anterior de Rust sirve para reproducir los fallos y el patrón sintético proporciona las dimensiones y valores esperados. Se usaron las mismas entradas en Windows x64 y en Ubuntu 22.04 amd64 bajo WSL2. La validación de macOS queda aplazada y se excluye de los recuentos.

| Escala de Qt | Aumento tras pulsar 1:1 en la beta y Rust anterior | Rust actual | Dimensiones del patrón en X11 antes | Ahora |
| --- | --- | --- | --- | --- |
| 100 % | 100 % | 100 % | 256 × 144 | 256 × 144 |
| 125 % | 125 % | 100 % | 320 × 180 | 256 × 144 |
| 150 % | 150 % | 100 % | 384 × 216 | 256 × 144 |
| 175 % | 175 % | 100 % | 448 × 252 | 256 × 144 |
| 200 % | 200 % | 100 % | 512 × 288 | 256 × 144 |

- **Imagen.** En cada escala se recorrieron 40 estados de la beta y 45 de cada versión de Rust, con un TIFF de 1440 × 960, otro de 16 × 12 y un DNG de 720 × 480. Se probaron el encaje, 1:1, los botones de aumento, la rueda, el giro, los paneles A/B y la ventana compacta. En Rust actual se compararon 30 vistas de resultado y seis vistas de original a tamaño real por escala. En las 180 observaciones de cada sistema hubo cero píxeles distintos respecto de la imagen preparada para el visor. Se compararon 88.067.726 posiciones en [Windows](results/windows/pixel/actual/150/resultado.json) y 88.725.288 en [Ubuntu](results/linux/pixel/actual/150/resultado.json), contando las repeticiones. Se excluye el borde de un píxel que tapa la imagen en vista simple. Esta medida comprueba la presentación de la foto ya procesada.
- **Cuentagotas.** Una cuadrícula central de 4 × 4 se recorrió con eventos de ratón en cinco estados por escala. Con el escritorio al 150 %, la vista simple de Rust anterior solo distinguía nueve posiciones. Ahora distingue las 16 en los 25 ensayos de cada sistema. Coinciden las coordenadas y el color RGB de los 400 clics por sistema. La sonda intercepta la entrada al muestreo para que los marcadores no tapen la imagen. El ensayo de [lecturas Lab](../estado_muestras/RESULTADO.md) cubre el cálculo por separado.
- **Segundo recorte.** En el DNG, el primer recorte empieza en (480, 320) y mide 180 × 96. Antes el arrastre posterior terminaba en (180, 96), fuera de la zona visible. Ahora empieza en (492, 332) y termina en (644, 397). Se verificaron las coordenadas que recibe la herramienta en las cinco escalas de cada sistema. Falta enlazar esta secuencia concreta con la exportación y la reapertura del TIFF.
- **Formulario RAW.** La ruta de la receta, la interpolación y la calidad del borde son visibles y admiten interacción en el centro de cada control en 45 comprobaciones por sistema. Se inspeccionó la región visible y el destino del puntero en el panel abierto y en ventana compacta, con y sin 1:1.
- **Paquete de Ubuntu.** Se abrió un TIFF independiente con el ejecutable de distribución, en una pantalla privada Xvfb. El clic de ratón en 1:1 mostró las dimensiones previstas. Coincidió el patrón claro y oscuro de las 36.864 posiciones en cada escala. Se conservan [la medición anterior](results/linux/antesX/150/medida.json) y [la nueva](results/linux/realX/150/medida.json). Este ensayo no utiliza la sonda interna.
- **Lecturas guardadas.** Al activar Lab se localiza el origen de la foto en la captura y se acciona el ratón en (51, 41), (98, 88), (143, 53) y (219, 112) respecto a ese origen. El ensayo lee en el JSON de la imagen las coordenadas y los valores RGB y Lab de cada muestra de 5 × 5. Las veinte coordenadas son correctas y cada punto conserva sus valores en las cinco escalas. La prueba de [150 %](results/linux/realX/150/medida.json) y [175 %](results/linux/realX/175/medida.json) detectó durante el desarrollo un desfase de un píxel que pasaba inadvertido al pulsar solo en el centro de las celdas. Se corrigieron el redondeo de la posición y el desplazamiento del visor en la ventana. El contraste mide consistencia entre escalas con una imagen sintética y un perfil genérico. La precisión colorimétrica sigue pendiente de una referencia física.

## Decisiones pendientes

El diseño de las tres pestañas, la posición de los controles RAW y el cambio respecto al zoom de la beta siguen sujetos a revisión. Faltan el cambio de monitor mientras la aplicación está abierta y la prueba en equipos físicos con escalas distintas. Las pruebas de Qt usan un factor de escala fijo por proceso. Se mantienen las [diferencias de cola](../cola_interrumpida/RESULTADO.md#decisiones-pendientes), de mensajes, de firmas y fechas, los ajustes RAW, la selección de imágenes y las lecturas de color. La [cobertura](cobertura.html) detalla cada recorrido. El control estricto conserva el código de salida 1.

## Alcance de las comprobaciones

| Prueba | Windows | Ubuntu |
| --- | --- | --- |
| Pruebas de escritorio de Rust | [165 ordinarias y 2 con NEF](results/windows/escritorio.json) | [167 ordinarias y 2 con NEF](results/linux/escritorio.json) |
| Casos de consola | [20 éxitos y 20 errores esperados](results/windows/autonomia.json) | [20 éxitos y 20 errores esperados](results/linux/autonomia.json) |
| Capturas completas idénticas frente a la beta | [8 de 48](results/windows/visual.json) | [8 de 48](results/linux/visual.json) |
| Estados con coincidencia en la zona medida del visor | [48 de 48](results/windows/zonas.json) | [48 de 48](results/linux/zonas.json) |
| Entrega local de prueba | [ZIP](results/windows/packages.json) · [Datos de Inno Setup](results/windows/instalador.json) | [TAR y DEB](results/linux/packages.json) · [Ciclo 1](results/linux/deb1/result.json) · [Ciclo 2](results/linux/deb2/result.json) |

En diez ensayos de salida por sistema coincidieron byte a byte los 40 archivos comparados. El registro recoge el resultado de la comparación. Se verificaron además las huellas TIFF de referencia de DNG y NEF, cinco informes del inspector y seis recorridos de sesión. Las pruebas del paquete usan el ejecutable nativo. Python interviene en la preparación, la beta y la validación. Se repitió la selección de archivos en 28 estados por sistema. El bloque de datos del instalador de Windows se reprodujo desde el ZIP. La instalación y desinstalación interactivas en una máquina Windows independiente quedan pendientes. Los dos ciclos de dpkg se realizaron en raíces aisladas sin cambiar el estado de paquetes del anfitrión. La prueba de Ctrl+R mantiene diferencias de píxeles en Ajustar en ambos ciclos. La verificación en Windows utilizó Qt fuera de pantalla.

La comparación directa se hizo en cuatro tamaños por sistema con 12 escenas y las tres pestañas. Coincidieron 22 de los 25 controles por tamaño. El visor y la ventana completa son mediciones distintas. Las 19 discrepancias directas de lecturas por tamaño se conservaron en los resultados. Los totales incluyen la comparación de la tabla cuando cambia la referencia y el campo de marcador manual. La [galería](results/navegador.json) y los [filtros del panel](results/panel.json), junto con [los veinte casos de zoom y giro](results/visor.json), se ensayaron a 1440 y 390 píxeles de ancho.

Los 34 grupos del manual y las 1.306 entradas del inventario de Rust Anything miden cosas distintas. Los ensayos de interfaz no asignan cobertura automática a todas las funciones internas. El panel conserva los vínculos históricos, con 1.137 entradas sin vínculo en Windows y 1.146 en Ubuntu. Se mantienen los originales en Python y las desviaciones sin aceptar.

Con Rust Anything se mantuvo el inventario inicial y la comparación estricta. Con Craft Anything se reprodujo la experiencia en el visor, se midió el defecto antes de modificarlo y se repitieron las pruebas en ambas plataformas.

## Comprobación reproducible

Desde la raíz del proyecto, con las [dependencias de desarrollo](../distribucion/REPRODUCIR.md), usar en Windows y Ubuntu las órdenes siguientes. Para `--packages`, colocar los diez archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/pixel-real-alit7daa`. El control de integridad sin opciones usa las fuentes y los resultados archivados. El control estricto debe devolver 1 mientras haya discrepancias.

```text
python rust/pixel_real/cobertura.py --check
python rust/pixel_real/comprobar.py
python rust/pixel_real/comprobar.py --packages
python rust/pixel_real/comprobar.py --strict
python rust/fixtures/check_native.py EJECUTABLE_CONSOLA
rust-anything obligations . --evidence --json
cargo test --release --features standalone --locked --offline --manifest-path rust/desktop/Cargo.toml
cargo test --release --features standalone --locked --offline --manifest-path rust/desktop/Cargo.toml -- --ignored
```

Seguir la [compilación desde fuentes](../informes_qa/RESULTADO.md#compilación-desde-el-zip) y la [configuración de Qt y bibliotecas nativas](../marcadores_lab/RESULTADO.md#comprobación-reproducible). El NEF original debe estar disponible localmente para los ensayos opcionales. El ZIP de fuentes lo excluye. Para repetir la comparación utilizar una carpeta privada nueva en cada sistema y ejecutar las sondas en serie porque comparten el destino de compilación. Establecer `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` según la revisión contrastada, `QT_QPA_PLATFORM=offscreen`, `PROBRAW_QA_VISOR=1`, `PROBRAW_NATIVE_ONLY=1`, `ICC_DETERMINISTIC=1` y `PYTHONPATH` dirigido a `src`. En Ubuntu definir `TMPDIR` con una ruta privada y corta. Usar `C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp` y un directorio de configuración aislado. ANTERIOR es el [ZIP previo](../target/probraw-0.4.4-rust-fuentes-cola-mixta-67k7n58a.zip). La sonda anterior descuenta el borde lógico del visor anterior y la actual el borde de un píxel del dispositivo. Utilizar una carpeta de resultados nueva por versión y porcentaje. Por ejemplo, al 150 % se ejecuta esta secuencia.

```text
python rust/pixel_real/sonda.py PRIVADO/previa ANTERIOR
python rust/pixel_real/sonda.py PRIVADO/actual
python rust/pixel_real/probar.py PRIVADO/beta/150 150
python rust/pixel_real/probar.py PRIVADO/antes/150 150 PRIVADO/previa
python rust/pixel_real/probar.py PRIVADO/despues/150 150 PRIVADO/actual
```

Repetir con 100, 125, 175 y 200, ajustando el destino y el porcentaje. Para la medición del ejecutable de Ubuntu usar `python rust/pixel_real/paquete_x11.py EJECUTABLE PRIVADO/x11/150 150` con Xvfb, xauth y xdotool. Devuelve 1 para el ejecutable anterior con escalas superiores al 100 %. Revisar los archivos `resultado.json` y `medida.json` de cada carpeta. El [verificador](comprobar.py) compara los registros publicados y las capturas de esta revisión.

Para repetir la [comparación visual y selección](../archivo_visor/RESULTADO.md#comprobación-reproducible) usar los dos ejecutables de Rust. Para regenerar la vista de detalle ejecutar `python rust/pixel_real/comparar.py`. Con cada HTML servido localmente por separado, ejecutar en Playwright [la galería](../informes_qa/navegador.js), [el panel](panel.js) y [el detalle de los píxeles](comparar.js).
