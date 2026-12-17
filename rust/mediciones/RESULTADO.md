# ProbRAW 0.4.4 · Medición y nitidez automática en Rust

15 de diciembre de 2026 · Migración en validación · Referencia Python `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8`

[Windows x64](../target/probraw-0.4.4-rust-windows-x64-sfdb0pw9.zip) · [Linux x64 en WSL2](../target/probraw-0.4.4-rust-wsl2-linux-x64-m1hmwl1i.tar.gz) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-sfdb0pw9.zip) · [Comparador visual](../target/probraw-nitidez-sfdb0pw9.html) · [Reproducción](REPRODUCIR.md) · [Huellas](paquetes.sha256)

La pestaña **Ajustar / Aplicar** vuelve a medir el borde de la selección y a buscar los ajustes de nitidez. El [cálculo](../mtf/src/lib.rs) y su [integración en el editor](../desktop/src/editor/mtf.rs) usan Rust. Qt 6 Widgets se conecta mediante CXX. El [adaptador de la transformada](../mtf/src/dsp.cpp) usa pocketfft y el ajuste por mínimos cuadrados usa OpenBLAS. Los paquetes se ejecutan sin delegar en Python. La preparación de la compilación y la referencia de las pruebas siguen usándolo. Los perfiles de ArgyllCMS y ExifTool son dependencias externas.

## Resultado observado

| Prueba | Windows x64 | Ubuntu 22.04 x64 en WSL2 |
| --- | ---: | ---: |
| Medición, tablas, JSON, CSV y reapertura | [23/23](results/windows/measures.json) | [23/23](results/linux/measures.json) |
| Errores de contraste y tamaño | 2/2 | 2/2 |
| Candidatos de nitidez en dos búsquedas | [244/244](results/windows/auto.json) | [244/244](results/linux/auto.json) |
| Comparaciones de gráficas Qt 6.11.0 | [736/736](results/windows/plots.json) | [736/736](results/linux/plots.json) |
| Pruebas del editor con Cargo | [41/41](results/windows/release.json) | [40/40](results/linux/release.json) |
| Transferencia con NEF y prueba de CSV por separado | 2/2 | 2/2 |
| Consola, 20 éxitos y 20 errores esperados | 40/40 | 40/40 |
| Ocho exportaciones con cuatro archivos cada una | 32/32 | 32/32 |
| Informes del inspector y guardado de sesiones | 5/5 y 6/6 | 5/5 y 6/6 |
| Ventanas completas en X11 privado | No corresponde | [43/43](results/linux/x11.json) |

Se comparan siempre las dos versiones en el mismo sistema. Para repetir el informe se fijaron el instante y la geometría del documento en ambos programas. Se compararon íntegros los archivos de los casos válidos, el espectro extendido, seis series de valores y la lectura del JSON guardado. Se incluyeron bordes de distintas orientaciones, desenfoque, textura, desplazamiento de color, halos y doce tamaños adicionales. El error de acutancia de la [revisión inicial](../migration/RESULTADO.md) no se reprodujo en esta batería. Las frecuencias que superan Nyquist se mantienen como exploración.

En la primera búsqueda se evaluaron 111 combinaciones y en la segunda 133. Los dos informes de candidatos coinciden byte a byte con los originales de cada plataforma. Ambos ejemplos eligieron cantidad 1,20 y radio 1,0. La prueba del editor escribió un TIFF RGB de 16 bits en un directorio temporal, abrió la imagen, midió una región de 100 × 100, aplicó el ajuste y comprobó el aumento de MTF50. Al volver a abrir recuperó la región, el paso de píxel de 4 µm, las curvas y los valores posteriores a Nyquist. Los bytes de la fotografía de entrada permanecieron intactos.

## Comparación visual

El [visor autónomo](../target/probraw-nitidez-sfdb0pw9.html) permite alternar Python y Rust, mover la separación y ver la escala 1∶1. Para cada uno de los 23 casos se compararon ESF, LSF, MTF y aberración cromática lateral con dos tamaños y cuatro estados. La comparación incluye la gráfica vacía, con datos, con el puntero encima y después de borrar. La prueba de cada gráfica ejecuta el mismo control compilado en un programa de prueba.

La prueba X11 ejecutó los dos programas completos en una pantalla aislada a 96 ppp y escala 1. Recorrió las tres pestañas, los siete menús, una carta, la comparación A/B y operaciones de edición. La [primera ejecución](results/linux/x11-before.json) mostró 1.248 píxeles distintos en Nitidez a 1440 × 900. Al consultar una propiedad ausente el adaptador creaba una entrada nula y dibujaba ejes sin datos. Se corrigió la lectura y se añadieron los estados vacío y borrado. Se repitieron los tres tamaños, sin máscaras ni recortes. Las 43 ventanas finales coinciden. El visor conserva también la pareja que expuso el defecto. Playwright recorrió 1.516 parejas y comprobó las dimensiones de 3.032 imágenes a tamaño real.

## Condiciones para el cierre

Las compilaciones de consola conservan exactamente las huellas de la [revisión de plataformas](../plataformas/RESULTADO.md). Sus resultados anteriores sobre cámaras, caché y firma se conservan con sus propios ejecutables y fechas. La tabla distingue las pruebas repetidas en este paso. Las observaciones en WSL2 y en pantallas virtuales no acreditan el comportamiento en monitores físicos. Siguen abiertos [los requisitos de cierre](pendientes.json) y el [registro de diferencias](../HANDOFF.md). Ninguna diferencia se ha aceptado ni excluido. El ejecutable de prueba no sustituye al lanzador publicado.
