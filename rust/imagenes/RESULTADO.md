# Entradas JPEG y PNG y análisis MTF de RAW

15 de diciembre de 2026 · ProbRAW 0.4.4 · Equivalencia estricta pendiente

[Windows x64](../target/probraw-0.4.4-rust-windows-x64-1zazape9.zip) · [Linux x64 en WSL2](../target/probraw-0.4.4-rust-wsl2-linux-x64-_om9ihr1.tar.gz) · [Fuentes y resultados](../target/probraw-0.4.4-rust-fuentes-1zazape9.zip) · [Comparador sin conexión](../target/probraw-imagenes-1zazape9.html) · [Huellas](paquetes.sha256) · [Repetir las pruebas](REPRODUCIR.md)

## Qué ha cambiado

En las [pruebas iniciales de Windows](results/windows/before.json) y [Linux](results/linux/before.json), la consola autónoma devolvía 125 al revelar un JPEG, procesar un lote, detectar una carta y leer un JPEG inválido. El escritorio rechazaba la apertura. El programa de referencia admite JPG, JPEG, PNG, TIF y TIFF en el explorador. Se ha restablecido el recorrido de la fotografía hasta la salida.

- El [lector de JPEG](../jpeg12/src/decoder.rs) usa la biblioteca estática libjpeg-turbo ya incluida en la compilación. Lee RGB de 8 bits, gris y CMYK. El [lector común](../chart-rs/src/raster.rs) suministra los mismos valores al revelado, el procesamiento por lotes, la detección y el muestreo de cartas y las regiones de análisis.
- El explorador, el selector de imágenes, los perfiles y la cola admiten JPEG. Las miniaturas usan orientación EXIF, fondo blanco para transparencia y la reducción y caché del explorador. La exportación sigue el orden de los píxeles de la referencia. La caché distingue el formato y la huella del original.
- El lote admite imágenes procesadas aunque falte ExifTool. En el ensayo secuencial con tres originales, el error de la segunda imagen conserva la primera salida firmada e impide crear la tercera y el manifiesto. En un lote con una única entrada dañada queda el directorio de auditoría vacío.
- El [proceso MTF](../app/src/roi.rs) lee el RAW a plena resolución con LibRaw y aplica la receta antes de recortar la región. Los archivos ya revelados se leen directamente, aunque la solicitud incluya una receta. Se conserva el formato NPZ, incluida la clave de origen Unicode.

## Comparación con la referencia

Se han usado los casos reproducibles, los ejecutables autónomos y la revisión Python `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8`. La revisión sigue Rust Anything y el trabajo por recorridos de Craft Anything. Se comprueba cada operación desde el punto de entrada hasta los archivos creados, los mensajes y el estado de salida. Los resultados con reloj real y hora común permanecen separados.

| Ensayo | Windows x64 | Linux x64 en WSL2 |
| --- | ---: | ---: |
| Procesos con igualdad íntegra, reloj real | [36/39](results/windows/images.json) | [38/39](results/linux/images.json) |
| Códigos, salida de error y nombres de archivos | 39/39 | 39/39 |
| Errores esperados, incluidos RAW ausente e inválido | 13/13 | 13/13 |
| TIFF finales y auditorías lineales idénticos | 38/38 | 38/38 |
| Lotes con hora de firma común | 3/3 | 3/3 |
| Regiones NPZ de un NEF real | [5/5](results/windows/nef.json) | [5/5](results/linux/nef.json) |
| Vista original, vista ajustada, receta y TIFF de escritorio | 48/48 | 48/48 |
| Comprobaciones de argumentos y ayuda | [1.492/1.492](results/windows/arguments.json) | [1.492/1.492](results/linux/arguments.json) |
| Comparaciones adicionales entre procesos | [32/32](results/windows/processes.json) | [32/32](results/linux/processes.json) |
| Pruebas de Rust, incluidas las de NEF | [92/92](results/windows/release.json) | [92/92](results/linux/release.json) |
| Ventanas Qt en la comprobación final | [36/36](results/windows/visual.json) | [36/36](results/linux/visual.json) |

La serie de imágenes incluye JPEG 4∶4∶4, progresivo 4∶2∶0, gris, CMYK, orientación EXIF y PNG. Se han probado dimensiones impares, nombres Unicode, extensiones de caja mixta y la pérdida de uno o dos bytes de la marca final. Hay 26 éxitos y 13 errores esperados. La igualdad de los errores parciales del lote se refiere al código y al diagnóstico. El archivo Proof de la primera imagen válida cambia con la hora.

En Windows difieren los archivos de firma del lote mixto y de los lotes completos con y sin ExifTool. En Linux difieren dos firmas del lote con ExifTool. La huella de cada Proof se propaga al manifiesto y a la salida estándar cuando el lote termina. Se repitió la referencia en serie suministrándole la hora registrada por cada firma nativa. Los archivos y mensajes coincidieron en los tres controles por plataforma. Los resultados directos se conservan con sus discrepancias.

Para el NEF se compararon los cinco NPZ completos y sus matrices de 230 × 308 × 3. Se comprobaron los valores del sensor, el balance y la exposición, la corrección cromática con supresión de falso color, sRGB y gamma 2,2. Los 1.062.600 valores de coma flotante por plataforma coinciden bit a bit. Estos ensayos cubren una cámara.

## Interfaz

En la [primera ejecución de Windows](results/windows/first.json), 13.180 píxeles de la franja de estado de la vista vacía a 1800 × 1020 cambiaron. La misma prueba aislada coincidió con la referencia en las tres resoluciones. Se mantiene la observación inicial por la posible dependencia del momento de captura.

El [comparador](../target/probraw-imagenes-1zazape9.html) reúne 307 parejas. Las 72 capturas finales de Qt incluyen las tres pestañas y 25 controles por tamaño y plataforma. Las restantes se obtuvieron con las aplicaciones completas en pantallas privadas X11, a escala 1 y 96 ppp. Se comprobaron la navegación, el teclado y el tamaño natural de las [614 imágenes](results/visor.json).

| Recorrido X11 | Coincidencia de la ventana completa |
| --- | ---: |
| [TIFF](results/linux/general.json), [JPEG](results/linux/jpeg.json) y [PNG](results/linux/png.json) | 129/129 |
| [Muestras](results/linux/real.json) y [muestras con reloj común](results/linux/control.json) | 70/70 |
| [Nitidez](results/linux/nitidez.json) y [nitidez con reloj común](results/linux/mtf_control.json) | 26/36 |
| Total con las dos series de Qt | **297/307** |

En cada serie de nitidez cambian 140 píxeles en la franja de progreso de cinco estados. La imagen y los paneles coinciden. El tiempo de ejecución sigue avanzando con el reloj monotónico. Con reloj civil real cambian las fechas en los 13 archivos de muestras y los dos de nitidez. Con hora compartida los 15 archivos coinciden byte a byte.

## Límites de la entrega

Las dos distribuciones se verificaron tras extraerlas en carpetas distintas. Pasaron los 23 controles que impiden delegar en Python, las pruebas de edición, el inspector y las sesiones. Las dependencias y recursos coinciden con la [revisión anterior](../muestras/RESULTADO.md). Cambian los dos ejecutables. Después del empaquetado se trasladó al final del archivo un módulo exclusivo de pruebas de cartas. Se comprueban [ambas huellas](results/test-order.json). Se repitieron sus cuatro pruebas, el formato y Clippy.

El lector JPEG nativo se limita a ocho bits de entrada. La codificación de doce bits en TIFF se conserva. Los casos dañados ensayados no cubren todos los cortes interiores ni todas las advertencias de los decodificadores. Quedan pendientes otras cámaras, las diferencias relacionadas con el tiempo, las plataformas físicas, macOS y la revisión de las obligaciones de Rust Anything descritas en [HANDOFF](../HANDOFF.md). Los casos sin implementación de los paquetes autónomos conservan el código 125. Python y sus lanzadores se mantienen como referencia. No se ha instalado ni publicado la versión.
