# Muestras y porcentaje del visor

ProbRAW 0.4.4 · 16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Paquetes y fuentes](../README.md) · [Antes y después en Rust](../target/muestras-4v9j22ui/ProbRAW-fichas.html) · [Python y Rust](../target/muestras-4v9j22ui/ProbRAW-muestras.html) · [Ventanas pequeñas](../target/muestras-4v9j22ui/ProbRAW-compacto.html) · [Huellas](paquetes.sha256)

**En Diagnóstico → Muestras se puede cambiar de vista, crear un conjunto y leer las fichas sin desplazar el panel hacia los lados.** Los botones se distribuyen en filas según el ancho disponible. «Ver» deja seleccionada únicamente la lectura elegida. Se mantienen los nombres, las notas, el color del marcador, los datos RGB y Lab y las quince columnas de cada tabla. La comprobación se limita a Windows y Ubuntu. La validación de macOS queda aplazada.

## Cómo se reprodujo el fallo

Se probaron cuatro ventanas de 1280 × 700, 1366 × 768, 1440 × 900 y 1800 × 1020. En la mayor también se cambió el ancho del panel izquierdo a 270, 390, 630 y de nuevo 280 píxeles. La prueba lee cinco posiciones de una imagen sintética con las cinco matrices del cuentagotas. Utiliza dos conjuntos con muestras y un tercero vacío, una nota y un nombre largo que incluye 70 caracteres sin espacios. El [control de Qt](dialog.inc) se ejecutó tanto con los fuentes del [escritorio anterior](../color_nef/RESULTADO.md) como con los actuales.

| Medida en los ocho tamaños de cada sistema | Windows anterior | Windows actual | Ubuntu anterior | Ubuntu actual |
| --- | ---: | ---: | ---: | ---: |
| Máximo desplazamiento horizontal del panel, en píxeles | 213 | 0 | 248 | 0 |
| Máximo desplazamiento horizontal de las fichas, en píxeles | 399 | 0 | 486 | 0 |
| Tamaños con los siete controles superiores completos al inicio | 1/8 | 8/8 | 1/8 | 8/8 |
| Recorridos que llegan con Tab desde el cuentagotas hasta «Limpiar tomas» | 0/8 | 8/8 | 0/8 | 8/8 |
| Salidas hacia atrás desde la primera celda de cada tabla | 0/16 | 16/16 | 0/16 | 16/16 |

La versión anterior seguía dentro de la tabla después de 240 pulsaciones. Ahora se llega al último botón en 130 pulsaciones cuando se recorren todas las celdas de ambas tablas. Cambiar de tamaño conserva el orden del teclado. Al pasar por las fichas se comprobaron 120 botones por sistema. En cada tamaño se seleccionaron todas las filas, se enfocó «Ver» en la quinta ficha y se pulsó en el centro del botón visible. Quedó seleccionada solo la quinta fila. Los 21 textos de las cinco fichas tuvieron altura suficiente. Al final del ensayo se vació la tabla mediante «Limpiar tomas».

La colocación de controles reutiliza el [cálculo de filas de Rust](../desktop/src/viewport.rs). El [adaptador de Qt](../desktop/src/samples.inc) mantiene el foco dentro del área visible en las fichas y el panel exterior. En el [gráfico Lab](../desktop/src/samples.h), la leyenda pasa debajo de los ejes en espacios estrechos. El texto completo está disponible al situar el puntero sobre el gráfico. En ventanas pequeñas sigue siendo necesario desplazarse hacia abajo. Las tablas conservan su desplazamiento horizontal interno.

[Windows anterior](results/windows/anterior.json) · [Windows actual](results/windows/panel.json) · [Ubuntu anterior](results/linux/anterior.json) · [Ubuntu actual](results/linux/panel.json)

## Qué significa el porcentaje

La fotografía de prueba mide 720 × 480. La escala de encaje es el menor de dos cocientes, el ancho útil entre 720 y la altura útil entre 480. El indicador redondea la escala multiplicada por cien. La [prueba](zoom.py) compara ese cálculo con la transformación aplicada, la anchura y altura dibujadas, el texto de Qt y los píxeles del indicador en la galería. En A/B se usa el espacio de la imagen resultante tras descontar la separación. En una ventana de 1440 × 900 en Windows, la imagen encajada mide 693 × 462, lo que corresponde al 96,25 %. Al comparar, su ancho pasa a 379 píxeles, equivalentes al 52,64 %.

| Ancho de ventana | Windows encajada | Ubuntu encajada | A/B en ambos | Etiqueta de la beta |
| --- | ---: | ---: | ---: | ---: |
| 1280 | 84 % | 84 % | 42 % | 100 % |
| 1366 | 94 % | 89 % | 48 % | 100 % |
| 1440 | 96 % | 98 % | 53 % | 100 % |
| 1800 | 121 % | 123 % | 78 % | 100 % |

Para cotejar ventanas iguales se usaron las alturas efectivas de la beta. En los dos anchos menores eran 890 píxeles en Windows y 858 en Ubuntu. Los tamaños de 700 y 768 se comprobaron además en Rust. En 1280 la etiqueta de la beta desborda la barra. Se conserva la huella del rectángulo completo y se comprueba por separado la parte visible. El indicador de Rust ya se ajustaba a la geometría. La discrepancia con el 100 % de la beta sigue registrada para revisión. El modo 1:1 se verificó aparte en 33 mediciones por sistema.

[Escala en Windows](results/windows/zoom.json) · [Escala en Ubuntu](results/linux/zoom.json) · [Prueba de tamaño real](../escala/RESULTADO.md)

## Equivalencia y límites

- En las tres pestañas se compararon 48 pares de ventanas por sistema. En cada sistema coinciden 11 ventanas y en 15 solo cambia el porcentaje. En las restantes hay diferencias en la barra estrecha, Nitidez o Muestras. En ninguna comparación se encontró un píxel diferente dentro del rectángulo del visor. Los cambios visuales siguen pendientes de revisión.
- En ocho recorridos de selección y exportación por sistema coinciden 26 TIFF, 22 informes y las 60 imágenes internas. Coinciden 59 de las 60 fotografías dibujadas. En un TIFF pequeño se conserva el tamaño real. Los paneles y la navegación dejan diferencias en las 60 ventanas completas de este conjunto.
- En la consola, por sistema, coinciden 87 de 91 comparaciones completas, los 91 códigos de salida y los 91 resultados de error estándar. En [Windows](results/windows/diferencias.json) difieren el diagnóstico C2PA, dos marcas de tiempo y el orden de parámetros del manifiesto firmado. En [Ubuntu](results/linux/diferencias.json) difieren el diagnóstico C2PA, las fechas de CGATS y ajustes y la memoria disponible en dos mediciones.
- Se repitieron 40 comprobaciones autónomas por sistema. Pasaron 123 pruebas de escritorio y 42 de consola en Windows, 124 y 41 en Ubuntu, además de Clippy. Los paquetes conservan todos los archivos de la entrega anterior salvo el ejecutable del escritorio. Se repitieron las pruebas de navegación y revelado del NEF de 8288 × 5520. La referencia Python y las pruebas de calibración del ejecutable de consola sin cambios se reutilizaron con sus huellas anteriores. En la prueba separada de firma, los TIFF con Proof coinciden antes y después de ampliar. Los TIFF con C2PA difieren en bytes y ambas firmas se verifican. La validación con una cámara sigue siendo limitada.
- Se comprobaron los paquetes portátiles y se repitieron dos ciclos de instalación, reinstalación, retirada, instalación y purga del DEB en entornos aislados. Del instalador de Windows se verificaron estructura y huella. Quedan la instalación nativa completa, los diálogos del sistema, el escalado en pantallas físicas y los demás [pendientes](../HANDOFF.md). Las capturas y las acciones de Qt se obtuvieron fuera de pantalla.

## Comprobación reproducible

Desde la raíz de los fuentes extraídos, con Python 3.12 y Pillow, ejecutar las comprobaciones sin optimizaciones. Para la segunda orden, colocar los siete archivos indicados en [paquetes.sha256](paquetes.sha256) en `rust/target/muestras-4v9j22ui`.

```text
python rust/muestras_panel/comprobar.py
python rust/muestras_panel/comprobar.py --packages
python rust/muestras_panel/comprobar.py --strict
rust-anything obligations . --evidence --json
```

Las dos primeras órdenes deben devolver 0 y la estricta devuelve 1 mientras haya diferencias o pruebas pendientes. El inventario de 1306 identificadores de Rust Anything conserva las obligaciones originales. La presencia de un identificador no demuestra que se haya validado la función.

Para repetir las acciones con imágenes de prueba, preparar el [entorno de Qt](../monitor/REPRODUCIR.md) y las [dependencias](../color_nef/RESULTADO.md#comprobación-reproducible). Definir `PROBRAW_NATIVE_GUI` y `PROBRAW_NATIVE_CLI` con rutas absolutas al escritorio y la consola de cada compilación. Usar `QT_QPA_PLATFORM=offscreen`, `PROBRAW_NATIVE_ONLY=1`, `ICC_DETERMINISTIC=1` y `PYTHONPATH=src` en un perfil temporal. Cada directorio de salida debe ser nuevo.

```text
python rust/muestras_panel/compilar.py rust/target/probraw-0.4.4-rust-fuentes-j3m4eol6.zip
python rust/muestras_panel/probar.py PRUEBA/anterior
```

Cambiar ambas rutas de ejecutables a la entrega actual. Compilar y ejecutar por orden, ya que se reutiliza la ubicación de la copia instrumentada.

```text
python rust/muestras_panel/compilar.py
python rust/muestras_panel/probar.py PRUEBA/panel
python rust/altura/ventana.py --sizes 1800x1020 1440x900 1366x768 1280x700
python rust/muestras_panel/sonda_zoom.py
python rust/sesiones/esperar.py --sizes 1800x1020 1440x900 1366x890 1280x890
python rust/altura/recoger.py VENTANAS MUESTRAS PRUEBA/windows
python rust/barra/zonas.py PRUEBA windows
python rust/muestras_panel/zoom.py MUESTRAS PRUEBA/windows
```

Usar como VENTANAS y MUESTRAS los directorios que imprimen `ventana.py` y `esperar.py`. En Ubuntu sustituir `windows` por `linux` y las dos alturas de 890 por 858. El [procedimiento de exportación, comparación y distribución](../color_nef/RESULTADO.md#comprobación-reproducible) detalla el resto de pruebas. Las copias instrumentadas registran sus propias huellas y las de los ejecutables distribuidos. El Python de estas órdenes pertenece al banco de pruebas.
