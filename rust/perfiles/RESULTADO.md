# ProbRAW 0.4.4 · Volver a procesar un lote y validar el perfil

15 de diciembre de 2026 · Migración en validación · Referencia Python `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8`

[Windows x64](../target/probraw-0.4.4-rust-windows-x64-eas6unz6.zip) · [Ubuntu x64 bajo WSL2](../target/probraw-0.4.4-rust-wsl2-linux-x64-pzovre20.tar.gz) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-eas6unz6.zip) · [Reproducción](REPRODUCIR.md) · [Huellas](paquetes.sha256) · [Comparador del escritorio](../target/probraw-interaccion-gi8gs8zf.html)

**La consola autónoma de Rust permite repetir un lote sobre sus resultados anteriores.** La revisión previa devolvía 125 al repetir el revelado, el perfilado automático y la construcción de un ICC. El fallo se reprodujo en Windows y en Linux. Con los paquetes nuevos, los 20 casos de repetición por sistema devuelven el mismo código que la referencia. Dos rechazos de perfil en cada sistema son resultados esperados.

## Qué cambia en el trabajo de una sesión

- Al ejecutar `batch-develop` se conservan los TIFF, las auditorías y las firmas previas. La siguiente versión libre se reserva conjuntamente para la imagen y la auditoría. La prueba de colisiones deja ocupadas la imagen 002 y la auditoría 003 y obtiene la versión 004.
- El archivo auxiliar conserva la fecha de creación, las 50 últimas salidas, los perfiles de ajuste, el análisis MTF y las muestras de color. La prioridad de lectura es ProbRAW, NexoRAW e ICCRAW. Una migración desde un nombre antiguo guarda el archivo actual por separado.
- `build-profile` puede volver a escribir el conjunto formado por el ICC, sus metadatos y el informe. Para reutilizarlo, se exige la cabecera ICC, la correspondencia de los dos JSON y la identidad de las rutas. Durante la escritura se comprueba que las versiones recogidas al preparar la operación siguen en disco. Si falla la publicación se intenta deshacer lo instalado, evitando eliminar datos modificados por terceros. Son comprobaciones por archivo. No garantizan una transacción de varias carpetas frente a cortes de alimentación o escrituras simultáneas.
- En `auto-profile-batch`, un cambio del umbral de error medio ΔE2000 de 5 a 0,1 rechaza la carta sintética de prueba. Se actualizan el estado y la evaluación, se devuelve 2 y se conserva el manifiesto con sus imágenes y firmas anteriores. En el recorrido inverso se valida la carta y se obtiene la primera exportación. La prueba de cámara usa una copia local del NEF de 8.288 × 5.520 del proyecto.

## Resultados de la comparación

| Prueba | Windows x64 | Ubuntu 22.04 x64 en WSL2 |
| --- | ---: | ---: |
| Cargo en la consola autónoma con el NEF incluido | [41/41](results/windows/release.json) | [41/41](results/linux/release.json) |
| Comandos de referencia con éxitos y errores | 40/40 | 40/40 |
| Archivos de diez exportaciones del escritorio tras extraer el paquete | [40/40](results/windows/unpacked.json) | [40/40](results/linux/unpacked.json) |
| Informes del inspector y guardado de sesiones al extraer | 5/5 y 6/6 | 5/5 y 6/6 |
| Repeticiones idénticas con reloj real, incluidos todos los archivos y mensajes | [2/20](results/windows/repeat.json) | [5/20](results/linux/repeat.json) |
| Códigos, salida estándar y salida de error con reloj real | 20/20, 4/20 y 18/20 | 20/20, 7/20 y 20/20 |
| TIFF finales y auditorías con reloj real | 33/34 | 33/34 |
| Firmas Proof verificadas en la repetición de Rust | 17 anteriores y 17 nuevas | 17 anteriores y 17 nuevas |
| Repeticiones idénticas con horas comunes en el informe de sesión, Proof e historial | 19/20 | 19/20 |
| Perfiles independientes sin caché con fecha CTI3 y segundo de ArgyllCMS comunes | [6/6](results/windows/pairs.json) | [6/6](results/linux/pairs.json) |
| Exportaciones completas de los cinco perfiles admitidos en esa prueba | 5/5 | 5/5 |

Las comparaciones se hacen dentro de cada sistema con los mismos datos, opciones y claves temporales. Los dos motores no comparten archivos de salida. En la primera serie se permite reutilizar la caché del primer perfil salvo en el caso `nocache`. Se midieron de nuevo los archivos de los tres recorridos de cada caso, con 2.574 lecturas verificadas por sistema. Los avisos de Colour por la ausencia de Matplotlib en los procesos auxiliares de Python afectan a los casos `mixed` y `parallel` de Windows.

El análisis de [Windows](results/windows/diagnostic.json) y [Linux](results/linux/diagnostic.json) localiza la diferencia del TIFF sin caché en el ICC incrustado. Coinciden los píxeles, los segmentos de TIFF que rodean el perfil y las secciones del ICC externas a las fechas de cabecera y de creación de la tabla de medidas. Cambian las huellas derivadas y las firmas. Se conservan las comparaciones de los archivos completos.

Una prueba adicional generó seis pares de perfiles con sus propias tablas CTI3 y procesos reales de ArgyllCMS. Coincidieron los argumentos, las tablas, los ICC, la documentación y los mensajes. Cinco parejas exportaron y la sexta rechazó el perfil. La prueba sincroniza las entradas temporales antes de calcular los resultados. El control de tiempo es exclusivo de los ensayos. Los resultados directos permanecen abiertos a revisión.

## Límites del cierre

El único binario cambiado en cada paquete es la consola. Se ha cotejado la huella del escritorio con la [revisión de interacción](../interaccion/RESULTADO.md). Se mantienen las 43 ventanas generales coincidentes en X11 y las cinco diferencias de tiempo entre 18 vistas de nitidez. La interfaz utiliza Rust y el adaptador C++ de Qt. La referencia Python sigue disponible en los fuentes.

Los destinos desconocidos, incoherentes, enlazados o ajenos al trabajo reconocido pueden devolver 125. No se ha certificado la reutilización de todos los archivos intermedios cuando cambian las capturas o la receta. Los ensayos se limitan a Windows y Linux en WSL2. Continúan pendientes la validación en macOS, las pruebas con monitor y cartas físicas y las [diferencias previas](../HANDOFF.md). Rust Anything continúa señalando 1.288 entradas sin evidencia reconocida en Windows y 1.289 en Linux. No se han aplicado exenciones ni se han sustituido los lanzadores de la aplicación publicada.
