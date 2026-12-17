# ProbRAW 0.4.4 · Opciones con espacios, perfiles y firmas

15 de diciembre de 2026 · Migración en validación · Referencia Python `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8`

[Windows x64](../target/probraw-0.4.4-rust-windows-x64-epcf5_qq.zip) · [Ubuntu x64 bajo WSL2](../target/probraw-0.4.4-rust-wsl2-linux-x64-nhs144kp.tar.gz) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-epcf5_qq.zip) · [Reproducción](REPRODUCIR.md) · [Huellas](paquetes.sha256) · [Comparador del escritorio](../target/probraw-interaccion-gi8gs8zf.html)

**Los dos paquetes autónomos reconocen ahora opciones con espacios detrás del signo igual.** En la revisión anterior, `--lens=50 mm f/2.8` podía provocar que se imprimiera la ayuda en lugar de comunicar un error del archivo de muestras. El mismo defecto impedía generar una identidad Proof cuando la ruta de la clave pública se pasaba con `=` y contenía espacios. Las dos pruebas que detectaron los errores se volvieron a ejecutar sin cambiar sus scripts.

Rust resuelve el nombre de la opción y sus abreviaturas antes de decidir si un argumento con espacios es una ruta. Se conserva la escritura literal del modelo de cámara y del objetivo. Para enteros, números decimales y esquinas manuales de una carta se emplean los bloques de cifras decimales de la versión Unicode de referencia. Se incorporan al construir la consola. Las fracciones y los superíndices reciben el diagnóstico que corresponde al dato original. Ninguna de estas operaciones llama a Python desde el paquete.

## Comprobaciones de los paquetes actuales

| Prueba | Windows x64 | Ubuntu 22.04 x64 en WSL2 |
| --- | ---: | ---: |
| Pruebas de Cargo con el NEF a resolución completa | [43/43](results/windows/release.json) | [43/43](results/linux/release.json) |
| Ayuda y diagnósticos de los 22 subcomandos | [1.492/1.492](results/windows/arguments.json) | [1.492/1.492](results/linux/arguments.json) |
| Pares de procesos, incluidos archivos, códigos y ambos canales | [32/32](results/windows/processes.json) | [32/32](results/linux/processes.json) |
| Pruebas de construcción y de evaluación ICC | [11/11 y 19/19](results/windows/battery.json) | [11/11 y 19/19](results/linux/battery.json) |
| Comparaciones Proof y lotes con claves temporales | 62/62 y 9/9 | 62/62 y 9/9 |
| Comandos de referencia con éxitos y errores | 40/40 | 40/40 |
| Archivos de diez exportaciones del escritorio tras extraer el paquete | [40/40](results/windows/unpacked.json) | [40/40](results/linux/unpacked.json) |
| Informes del inspector y guardado de sesiones al extraer | 5/5 y 6/6 | 5/5 y 6/6 |
| Repeticiones completas idénticas con reloj real | [2/20](results/windows/repeat.json) | [12/20](results/linux/repeat.json) |
| Códigos, salida estándar y salida de error con reloj real | 20/20, 4/20 y 18/20 | 20/20, 13/20 y 20/20 |
| TIFF finales y auditorías con reloj real | 33/34 | 33/34 |
| Firmas de lotes anteriores y nuevos verificadas en la repetición | 17 y 17 | 17 y 17 |
| Repeticiones idénticas con las mismas horas de sesión, Proof e historial | 19/20 | 19/20 |
| Perfiles independientes sin caché con fecha CTI3 y segundo de ArgyllCMS comunes | [6/6](results/windows/pairs.json) | [6/6](results/linux/pairs.json) |
| Exportaciones completas de los cinco perfiles admitidos en esa prueba | 5/5 | 5/5 |

Las series se superponen y no se suman. La matriz de argumentos amplía las 822 comparaciones anteriores con 670 adicionales. Comprueba ayuda y errores. La segunda serie ejecuta las aplicaciones completas en carpetas separadas, con 16 éxitos y 16 errores previstos. Los resultados incluyen la selección manual de esquinas, las rutas de auditoría con espacios y signos de igualdad y la generación de informes y muestras de color.

## Qué impide cerrar la equivalencia

La [repetición de una sesión y el cambio de umbral](../perfiles/RESULTADO.md) se probaron otra vez con los ejecutables actuales. En cada sistema se releyeron 2.574 archivos entre los ensayos directos y sus controles. Con relojes independientes cambian las fechas y las huellas derivadas. En Windows, los procesos auxiliares de Python emitieron además advertencias de Colour sobre la ausencia de Matplotlib. Las coincidencias de reloj real pueden variar entre ejecuciones.

El [análisis de Windows](results/windows/diagnostic.json) y el [análisis de Linux](results/linux/diagnostic.json) localizan la diferencia del TIFF sin caché en la creación del ICC incrustado. Coinciden los píxeles y el contenido fuera de las fechas del perfil. Las tres series mantienen sus huellas completas. Los controles que comparten hora confirman la causa de los cambios y se presentan por separado. Ninguna diferencia se da por aceptada.

En el paquete Linux, el ejecutable del escritorio es idéntico al de la [revisión visual](../interaccion/RESULTADO.md). En Windows, la recompilación modificó los bytes 136, 137, 216 y 217 de un total de 24.355.946. Los dos primeros pertenecen a la fecha de enlace PE y los dos últimos a la suma de comprobación. El verificador conserva las dos huellas y reconstruye en memoria la anterior con esos campos. Las pruebas de los paquetes extraídos usaron los binarios nuevos sin modificar. El comparador conserva las capturas anteriores. En X11 coincidieron 43/43 ventanas generales y 13/18 vistas de nitidez. Las cinco restantes diferían en los tiempos mostrados.

Quedan pendientes la validación en macOS, la comprobación en un escritorio Linux físico y los [recorridos y diferencias por revisar](../HANDOFF.md). Rust Anything continúa registrando 1.288 entradas sin evidencia reconocida en Windows y 1.289 en Linux. La referencia Python sigue disponible. El escritorio utiliza Rust y el adaptador C++ de Qt. No se han sustituido los lanzadores publicados.

## Otras pruebas de la compilación anterior

Se adjuntan las comprobaciones adicionales de la revisión de perfiles con sus propias huellas. La caché se leyó en los dos sentidos en 14 escenarios de [Windows](results/windows/prior-cross.json) y [Linux](results/linux/prior-cross.json). En otros 16 recorridos automáticos de [Windows](results/windows/prior-auto.json) y [Linux](results/linux/prior-auto.json) se obtuvo el estado previsto en todos los casos. Con horas reales coincidieron completamente 2 y 8, respectivamente. Con las mismas horas de firma y documentación coincidieron los 16 por sistema.
