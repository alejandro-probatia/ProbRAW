# Nitidez y fecha de medición en ProbRAW

**17 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2**

[Comparar las tres pestañas](../target/barra-mtf-q2516rdi/ProbRAW-comparacion.html) · [Paquetes](../README.md) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-barra-mtf-q2516rdi.zip) · [Huellas](paquetes.sha256) · [Revisión anterior](../distribucion_ui/RESULTADO.md)

**Resultado.** El paso de píxel y el control de enfoque vuelven a ocupar la posición de la beta. La rueda deja intacta la calibración al pasar sobre un campo sin seleccionarlo. La fecha de una medición se conserva al copiarla, exportarla y recuperarla. Las diferencias con la beta están abiertas a revisión. La validación de macOS se aplaza por decisión del usuario.

## Medición y conservación del original

1. La beta y el escritorio anterior obtenían la hora al crear cada informe. Al volver a la misma foto, la beta registró otra hora en ambas plataformas. En Rust, el contenido completo antes y después de volver coincide byte a byte. La hora se obtiene al completar el análisis. Las horas guardadas con desfase se conservan y la ausencia de fecha se representa con una cadena vacía. Se reprodujeron dos fallos con las nuevas aserciones de [las pruebas del editor](../desktop/src/editor/mtf.rs) antes de corregir el código. Después pasaron las cuatro pruebas del módulo en ambos sistemas.
2. En cada sistema se compararon cinco recorridos de 57 estados en total por aplicación, con 28 activaciones. Cubren selección de borde, cambio de ancho, medición y optimización, exportación, cancelaciones, sustitución de archivos, limpieza y recuperación. En la imagen grande de prueba, Rust midió la región de 99 × 99 en (310, 190). La beta quedó sin datos para copiar. El resultado MTF50 de esa región en Rust coincide con el del mismo borde en el recorte más pequeño. Los archivos son sintéticos. [Windows](results/windows/recorridos/mapeo.json) · [Ubuntu](results/linux/recorridos/mapeo.json).
3. Al elegir el TIFF original como destino de un CSV y confirmar, la beta lo sustituyó por texto. Rust rechazó la escritura, mantuvo el SHA-256 del original y sí permitió reemplazar el CSV tras confirmar. Al cambiar de imagen se rechazaron las órdenes de exportar y copiar sin medición. [Windows](results/windows/recorridos/destino.json) · [Ubuntu](results/linux/recorridos/destino.json).
4. Por sistema, las copias de la medición inicial, optimizada y editada coinciden en las seis curvas. Al cotejar cada informe completo solo difiere la hora. Cada CSV de los dos ensayos tiene 1.613 registros. La fila 18 contiene la fecha. La beta de Windows escribe además CR CR LF en las 1.613 filas y Rust escribe CR LF. Se conserva el SHA-256 directo y se identifica por separado la causa de las diferencias. La comparación estricta sigue detectándolas. El MTF50 tras la edición es 0,09970987019913331 en Windows y 0,0997098696397622 en Ubuntu en ambos motores. [Windows](results/windows/informes.json) · [Ubuntu](results/linux/informes.json).

## Rueda y persistencia

Con la cabecera fija, tres campos quedaban fuera del formulario desplazable. Se comprobaron dos puntos del control, siete alturas, tres campos y dos estados de foco. En cada sistema la versión anterior cambió 12 valores en 42 gestos sin foco. Acortar la barra sin proteger los campos aumentó los cambios a 15 en Windows y 18 en Ubuntu. Tras corregir el foco y el tratamiento de la rueda hubo **0 cambios en 42 gestos por sistema**. Los 21 gestos con foco sobre la flecha pasaron de 4 a 4,1. Los 21 en el centro mantuvieron el valor. [Windows](results/windows/rueda-actual.json) · [Ubuntu](results/linux/rueda-actual.json).

Una primera corrección pasaba las pruebas de Qt, pero al usar eventos de X11 el campo adquiría el foco con la rueda. El [primer informe](results/linux/x11/ensayo4/informe.txt) y el [segundo](results/linux/x11/ensayo4/rueda.txt) muestran el paso de una escala desconocida a 0,1 µm y 5.000 lp/mm. En el siguiente ensayo la escala se conservó y aún cambió la hora. Se guardan los [dos](results/linux/x11/ensayo5/informe.txt) [informes](results/linux/x11/ensayo5/rueda.txt) de esa etapa.

Se ensayó dos veces el programa final de Ubuntu en una pantalla X11 privada con ratón, teclado y portapapeles, sin instrumentar el ejecutable del paquete. El proceso se ejecutó con las herramientas incluidas, sin cargar Python ni PySide. Ambas pruebas conservaron el informe byte a byte. La segunda comprobó también el JSON guardado junto al TIFF.

| Acción sobre el borde de 100 × 100 | Hora UTC del 17 de diciembre | Resultado |
| --- | --- | --- |
| [Medir](results/linux/x11/repeticion/medir.png) | 03:22:53 | Paso desconocido |
| [Rueda sin foco](results/linux/x11/repeticion/rueda.png) | 03:22:53 | Misma copia |
| [Escribir 4 y girar la rueda](results/linux/x11/repeticion/manual.png) | 03:22:53 | 4,1 µm y 121,9512 lp/mm de Nyquist. Se conserva la medición previa en disco |
| [Actualizar](results/linux/x11/repeticion/actualizar.png) | 03:23:00 | Nuevo análisis con 4,1 µm guardado junto al TIFF |
| [Limpiar](results/linux/x11/repeticion/limpiar.png) | 03:23:00 en disco | Panel vacío. Se conserva la última medición guardada |

El MTF50 se mantuvo en 0,07657201052355811 ciclos/píxel. El TIFF conservó su SHA-256. [Registro del ejecutable](results/linux/x11/repeticion/x11.json) · [Informe inicial](results/linux/x11/repeticion/informe.txt) · [Calibración](results/linux/x11/repeticion/manual.txt) · [Medición guardada](results/linux/x11/repeticion/actualizar.txt).

## Tres pestañas y barra de Nitidez

Con 370 píxeles de ancho, la barra recupera la fila de siete acciones de la beta. Los títulos que excedían el espacio pasan a símbolos o textos breves. Se mantiene el nombre completo del botón, su ayuda y el nombre accesible. A 930 píxeles se ven los siete textos completos. La gráfica sigue midiendo 320 píxeles de alto.

Windows, 370 píxeles

![Botones de Nitidez a escala 1 en Windows](results/windows/anchos/1/barra-0.png)

Ubuntu, 370 y 930 píxeles

![Botones de Nitidez a escala 1 en Ubuntu](results/linux/anchos/1/barra-0.png)

![Botones con los títulos completos en Ubuntu](results/linux/anchos/1/barra-9.png)

Por sistema se recorrieron diez anchos de 280 a 930 píxeles y se volvió al inicial, a escalas del 100, 125, 150 y 200 %. Las 308 comprobaciones de botón por sistema incluyen centro pulsable, foco, acceso con Tab y orden inverso. Al volver al ancho inicial la captura coincide en las cuatro escalas. Los 336 pasos de Tab de Nitidez y los 320 de RAW dieron acceso al control completo por sistema. [Windows](results/windows/anchos.json) · [Ubuntu](results/linux/anchos.json).

| Comparación con la beta en cuatro tamaños | Windows | Ubuntu |
| --- | ---: | ---: |
| Posiciones idénticas por tamaño, revisión anterior | 20/25 | 20/25 |
| Posiciones idénticas por tamaño, actual | 22/25 | 22/25 |
| Píxeles distintos en cuatro ventanas de Nitidez, antes | 236.163 | 293.143 |
| Píxeles distintos en cuatro ventanas de Nitidez, ahora | 50.444 | 34.130 |
| Áreas del visor idénticas | 48/48 | 48/48 |
| Ventanas completas idénticas | 8/48 | 8/48 |

Los tamaños solicitados son 1800 × 1020, 1440 × 900, 1366 × 768 y 1280 × 700. Las dos últimas alturas se igualaron a la altura efectiva de la beta, 890 en Windows y 858 en Ubuntu. El registro incluye además la comparación entre las dos versiones de Rust a las alturas reducidas. [Windows](results/windows/parejas.json) · [Ubuntu](results/linux/parejas.json).

En RAW, la ruta de receta, la interpolación y la calidad de los bordes están en posiciones distintas. La beta necesitaba desplazamiento horizontal de 98 píxeles en Windows y 303 en Ubuntu con un ancho de 370. Rust permite acceder a los tres controles en el ancho disponible. Las 17 diferencias de Muestras por tamaño siguen registradas. [Windows](results/windows/visual.json) · [Ubuntu](results/linux/visual.json).

## Distribución y límites

El único archivo cambiado en el contenido de cada paquete es el ejecutable de escritorio. La consola conserva su SHA-256. Por sistema se repitieron 40 comparaciones de consola, incluidas 20 salidas de error previstas, ocho exportaciones con cuatro archivos idénticos byte a byte, cinco informes del inspector y seis sesiones guardadas. Pasaron las comprobaciones autónomas con 23 opciones, 140 pruebas de escritorio en Windows y 142 en Ubuntu, más dos con NEF por sistema. Clippy terminó sin errores. En Windows continúa el aviso del enlazador sobre `.drectve` de `chart-pixels`.

Se verificaron los paquetes portátiles extraídos. El bloque de datos del instalador de Windows se reconstruyó desde el ZIP y coincidió. La huella del instalador completo cambia al compilarlo. Se probaron dos ciclos de instalación, reinstalación, eliminación y purga del DEB en entornos privados. Los paquetes permanecen locales. Quedan pendientes la instalación completa en Windows, la interacción física, la revisión del diseño y las diferencias funcionales del [plan de validación](../HANDOFF.md). Las galerías de rutas, ventanas compactas, mandos y calibración se conservan como documentación de las versiones correspondientes. El comparador de las tres pestañas contiene las 96 parejas nuevas. La referencia Python se mantiene durante la validación.

## Comprobación reproducible

Colocar los nueve archivos del [manifiesto](paquetes.sha256) en `rust/target/barra-mtf-q2516rdi/`. Desde la raíz del proyecto o de las fuentes extraídas, ejecutar los dos comandos. El primero comprueba fuentes, pruebas, capturas y paquetes. El segundo devuelve 1 por diferencias pendientes de revisión.

```text
python rust/barra_mtf/comprobar.py --packages
python rust/barra_mtf/comprobar.py --strict
```

Para generar pruebas nuevas, preparar el [entorno de compilación](../restauracion/RESULTADO.md#comprobación-reproducible). Usar una copia de trabajo aislada, los ejecutables `standalone`, `PROBRAW_NATIVE_GUI` y `PROBRAW_NATIVE_CLI` con rutas absolutas, `QT_QPA_PLATFORM=offscreen` y carpetas privadas de configuración. Las pruebas con NEF necesitan la muestra y el perfil local. La sonda se compila aparte y debe usar las bibliotecas nativas del paquete, incluido OpenBLAS. Emplear directorios de salida nuevos.

```text
cargo test --offline --locked --release --manifest-path rust/desktop/Cargo.toml --features standalone
cargo test --offline --locked --release --manifest-path rust/desktop/Cargo.toml --features standalone -- --ignored --test-threads=1
cargo clippy --offline --locked --release --manifest-path rust/desktop/Cargo.toml --features standalone -- -D warnings
python rust/barra_mtf/sonda.py SONDA
python rust/barra_mtf/anchos.py ANCHOS SONDA
python rust/barra_mtf/anchos.py RUEDA SONDA --wheel
python rust/barra_mtf/ejercicios_mtf.py RECORRIDOS SONDA
python rust/barra_mtf/analisis.py RECORRIDOS
```

Para repetir la rueda con la versión anterior usar sus ejecutables y añadir el [ZIP de fuentes anterior](../target/probraw-0.4.4-rust-fuentes-distribucion-ui-x83p18ky.zip) como segundo argumento de `sonda.py`. Los registros de prototipos intermedios sirven de diagnóstico. Para las tres pestañas repetir la [captura general](../rutas/RESULTADO.md#comprobación-reproducible) y conservar cada `paired.json`.

En Ubuntu, con Xvfb, xauth, xdotool, PySide6 y Pillow con XCB, ejecutar `python rust/barra_mtf/paquete_x11.py RUTA_AL_PAQUETE/probraw-ui SALIDA_X11`. El controlador crea su propia pantalla y su propio TIFF. Comprobar las coordenadas si cambian las fuentes o los márgenes. El recorrido incluye «Actualizar» y la comprobación de persistencia de la segunda ejecución. Las rutas temporales y las horas reales cambian entre ejecuciones.
