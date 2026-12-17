# ProbRAW 0.4.4 · Medición con el ratón en el editor de Rust

15 de diciembre de 2026 · Migración en validación · Referencia Python `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8`

[Windows x64](../target/probraw-0.4.4-rust-windows-x64-gi8gs8zf.zip) · [Linux x64 en WSL2](../target/probraw-0.4.4-rust-wsl2-linux-x64-j_5xcv4p.tar.gz) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-gi8gs8zf.zip) · [Comparador visual](../target/probraw-interaccion-gi8gs8zf.html) · [Reproducción](REPRODUCIR.md) · [Huellas](paquetes.sha256)

**El editor mide ya la misma zona al arrastrar sobre el TIFF de prueba.** El defecto se encontró al comparar la interacción completa después de haber verificado por separado el [motor de medición y sus gráficas](../mediciones/RESULTADO.md). Para verlo, abrir el comparador, seleccionar «Antes de la corrección» y después «Medir un borde». El control de escala 1∶1 permite examinar cada píxel.

## Recorrido del editor

Se abrió un TIFF RGB de 720 × 480 y 16 bits por canal, con un borde inclinado sintético y un pequeño desplazamiento entre canales. Se usaron los programas completos con ventanas de 1440 × 900 en una pantalla X11 privada, a 96 ppp y escala 1. El ensayo recorre los errores de selección, la activación del botón, el arrastre, las cuatro gráficas, la tabla, la ampliación, el ajuste automático, el cambio de panel y la limpieza de la medición. Se comprobó también la selección de una región sin contraste.

- En la [versión inicial](results/linux/inicial.json) el rectángulo de Rust abarcaba 103 × 103 píxeles. La referencia redondea por separado la posición y el tamaño. Con la corrección el mismo arrastre selecciona 101 × 101 desde (309, 188) en ambos programas. El marco azul y su rótulo siguen a la selección y se ocultan al cambiar de panel.
- Para la vista previa interactiva del TIFF de 16 bits se reproduce la conversión previa a RGB de 8 bits de la referencia. La medición y la exportación conservan los datos originales. La fotografía de entrada mantuvo su SHA-256.
- La medición, los errores y el progreso tienen estados propios. El nombre de la sesión procede del campo visible y se conserva la lista de salidas del archivo auxiliar. La repetición de una medición idéntica en la misma sesión evita una escritura redundante. La prueba automatizada comprueba además que un cambio de nombre de sesión sí se guarda.
- El ajuste automático de este ejemplo elevó MTF50 de 0,07655570541399818 a 0,10087720331317271 ciclos por píxel en ambas versiones. Son resultados de una señal de prueba.

## Evidencia de la compilación local

| Comprobación | Windows x64 | Ubuntu 22.04 x64 en WSL2 |
| --- | ---: | ---: |
| Pruebas del editor con Cargo | [41/41](results/windows/release.json) | [40/40](results/linux/release.json) |
| Transferencia con NEF y escritura de CSV por separado | 2/2 | 2/2 |
| Consola con éxitos y errores | 40/40 | 40/40 |
| Archivos de 8 exportaciones | 32/32 | 32/32 |
| Informes del inspector y guardado de sesiones | 5/5 y 6/6 | 5/5 y 6/6 |
| Mediciones y errores del motor en esta revisión | [25/25](results/windows/measures.json) | [25/25](results/linux/measures.json) |
| Candidatos de nitidez en dos búsquedas de referencia | [244/244](results/windows/auto.json) | [244/244](results/linux/auto.json) |
| Gráficas en Qt 6.11.0 con y sin datos y puntero | [736/736](results/windows/plots.json) | [736/736](results/linux/plots.json) |
| Ventanas completas de las tres pestañas y menús en X11 | Sin prueba X11 | [43/43](results/linux/x11.json) |
| Ventanas completas del recorrido de nitidez | Sin prueba con ratón | [13/18](results/linux/interaccion.json) |

Los controles numéricos y de gráficas usan los programas de prueba de esta revisión y el mismo código de cálculo y dibujo que el producto. Las últimas modificaciones de la persistencia se verificaron con el editor y la ventana completa. El primer intento del ensayo general se interrumpió al [consultar la geometría con xdotool](results/linux/intento.json), antes de generar parejas válidas. Se repitió desde el principio. En el recorrido específico, las 18 áreas de imagen y los 18 paneles de controles coincidieron. Se mantuvo la comparación de todas las ventanas completas. En cinco hubo 140 píxeles distintos en los tiempos de preparación y cálculo. El visor conserva dos [series](results/linux/serie1.json) [intermedias](results/linux/serie2.json) con las diferencias de tiempo y de mensaje durante el recálculo. Identifica también la [serie inicial](results/linux/inicial.json) con el error de selección.

En la medición inicial y tras el ajuste coinciden los valores de las seis curvas y 35 de los 36 campos del resumen. Las dos mediciones se realizaron en instantes diferentes. En los dos archivos auxiliares cambiaron `created_at`, `updated_at` y `mtf_analysis.summary.measured_at`. Sustituir en memoria esas fechas explica todos los bytes distintos. El verificador conserva las cuatro huellas originales y contabiliza ambos archivos como diferentes. La prueba con hora fijada del motor y esta prueba con reloj real se contabilizan por separado.

## Alcance del objetivo

Los paquetes locales ejecutan la consola y el escritorio sin delegar en Python. Rust utiliza un adaptador C++ de Qt 6 Widgets y bibliotecas de cálculo nativas. La compilación, el contraste y los ensayos usan Python. Se conservan la referencia y sus lanzadores. ArgyllCMS, sus perfiles y ExifTool son dependencias externas.

La [matriz funcional](../migration/matriz.html) y el [registro de diferencias](../HANDOFF.md) siguen abiertos. La consola conserva la huella de la [revisión de plataformas](../plataformas/RESULTADO.md). Persisten las limitaciones de caché, Unicode en Windows, TIFF con perfiles ICC generados independientemente, firma y metadatos. Faltan más combinaciones de edición y cámaras, controles físicos y validación nativa en Linux y macOS. El ensayo sobre WSL2 no cubre esos entornos. No se han aceptado diferencias, retirado Python, instalado los paquetes ni publicado una versión.
