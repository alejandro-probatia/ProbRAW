# ProbRAW 0.4.4 · Cuentagotas Lab y mediciones

15 de diciembre de 2026 · Migración en validación · Referencia Python `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8`

[Windows x64](../target/probraw-0.4.4-rust-windows-x64-qaatre9e.zip) · [Ubuntu x64 bajo WSL2](../target/probraw-0.4.4-rust-wsl2-linux-x64-wfe5lure.tar.gz) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-qaatre9e.zip) · [Comparador de 221 parejas](../target/probraw-muestras-qaatre9e.html) · [Reproducción](REPRODUCIR.md) · [Huellas](paquetes.sha256)

La aplicación de escritorio usa Rust para los datos y las operaciones, y un adaptador C++ para Qt 6 Widgets. Las dos compilaciones autónomas contienen los mismos binarios de consola y las mismas bibliotecas de la [revisión de opciones](../opciones/RESULTADO.md). Cambió el ejecutable de escritorio de cada sistema. Python sigue disponible como referencia y controlador de pruebas. Los lanzadores históricos permanecen en su sitio.

## Cambios observables

- El icono Lab conserva el panel lateral y el foco de teclado. La pestaña Muestras queda preparada al abrir Diagnóstico. Sin imagen, los dos botones recuperan su estado y se muestra el aviso original.
- La máscara de recorte se dibuja con la misma transformación que la imagen. En la rampa RGB de prueba desaparecieron los 583 píxeles distintos del borde saturado. El cambio se limita a la vista.
- Se recuperaron el progreso al medir, los avisos de precisión, el diálogo del gráfico, la edición de marcadores y los mensajes al eliminar o limpiar. El historial recupera el resumen de muestras y la selección.
- Las muestras nuevas guardan el nombre visible de la sesión, la ruta de la copia del perfil y el orden de campos de la referencia. Los ICC elegidos directamente conservan su ubicación. El [código de copia](../desktop/src/photo.rs) verifica el contenido antes de reutilizar el ICC estándar. Si aparece otro fichero con el mismo nombre y distinto contenido, Rust conserva el fichero y comunica el conflicto. La referencia reutiliza archivos del mismo tamaño o copia encima si el tamaño difiere. Esta diferencia sigue pendiente de revisión.

## Pruebas sobre los paquetes locales

| Prueba | Windows x64 | Ubuntu en WSL2 |
| --- | ---: | ---: |
| Pruebas Rust de escritorio, incluido NEF | 43/43 | 43/43 |
| Casos de consola al compilar, con 20 errores esperados | 40/40 | 40/40 |
| Modos de consola del paquete autónomo | 23/23 | 23/23 |
| Archivos idénticos al extraer el paquete, 10 entradas por 4 salidas | 40/40 | 40/40 |
| Informes del inspector | 5/5 | 5/5 |
| Casos de sesión, cola y perfiles | 6/6 | 6/6 |
| Controles con geometría coincidente por tamaño | 25/25 | 25/25 |
| Ventanas Qt sin pantalla con los mismos píxeles | 36/36 | 36/36 |

[Construcción de Windows](results/windows/release.json) · [Paquete extraído](results/windows/extracted.json) · [Vistas de Windows](results/windows/visual.json) · [Construcción de Linux](results/linux/release.json) · [Paquete extraído](results/linux/extracted.json) · [Vistas de Linux](results/linux/visual.json)

En la primera ejecución directa de Cargo con la función `standalone`, tres pruebas MTF no localizaron OpenBLAS en el directorio del ejecutable de prueba. [El controlador](escritorio.py) reúne el ejecutable y las dependencias verificadas del paquete en una carpeta temporal. Las 43 pruebas incluyen los tres casos y el NEF de 8.288 × 5.520. El enlazador de Windows conserva un aviso de `chart-pixels` sobre la sección `.drectve`.

Se solicitaron tamaños de 1.800 × 1.020, 1.440 × 900 y 1.366 × 768. Qt ajustó la altura mínima de la ventana pequeña a 890 en Windows y 858 en Linux. Cada pareja usa las mismas dimensiones reales y la misma escala. Siete capturas por tamaño proceden del binario distribuible y cinco del ensayo instrumentado de A/B, curva, cuentagotas, tabla y fichas. Se comprueban las cinco matrices y dos grupos, incluidas muestras en el borde y una nota con acentos.

La primera sonda de [Windows](results/windows/first.json) y [Linux](results/linux/first.json) abría Diagnóstico en Python y pulsaba el icono del visor en Rust. Coincidieron 27 de 36 vistas en cada sistema. La [sonda corregida](sonda.py) abre el panel y pulsa el mismo botón en ambas versiones. Espera al final del aviso transitorio de Rust para comparar el estado en reposo. El ensayo independiente con ratón comprueba el icono, la alerta de fin de tarea y el estado en reposo en los programas sin instrumentar.

## Recorridos con teclado y ratón en una pantalla privada

Se ejecutaron los dos programas a escala 1 y 96 ppp con Xvfb. La ruta de herramientas del proceso Rust excluía Python. El comparador conserva las capturas completas, incluidos los mensajes, los relojes y las dos barras de estado.

| Recorrido | Vistas idénticas | Archivos auxiliares idénticos |
| --- | ---: | ---: |
| [Tres pestañas y menús](results/linux/general.json) | 43/43 | Sin escritura evaluada |
| [Muestras con hora real](results/linux/real.json) | 35/35 | 0/13 |
| [Muestras con hora fija](results/linux/control.json) | 35/35 | 13/13 |
| [Nitidez con hora real](results/linux/nitidez.json) | 10/18 | 0/2 |
| [Nitidez con hora fija](results/linux/mtf_control.json) | 13/18 | 2/2 |

El ensayo Lab crea dos conjuntos, cambia la referencia, alterna tabla y fichas, amplía el gráfico, edita el nombre, elimina, deshace, rehace y limpia. También verifica la ausencia de selección, la lectura de un píxel y la cancelación y confirmación de un marcador amarillo. Coincidieron los 13 bloques de datos de color en ambos recorridos. En los archivos con hora real cambiaron únicamente `created_at` y `updated_at`.

En nitidez coinciden las seis curvas y las métricas de una región de 101 × 101 píxeles antes y después del ajuste. Con hora real cambian las dos fechas del archivo y `measured_at`. En tres capturas de la optimización también cambia el estado de guardado al repetirse la operación en el mismo segundo. Las cinco diferencias que permanecen con hora fija corresponden a duraciones medidas en el indicador superior. Los dos informes y sus dos archivos auxiliares sí coinciden byte a byte con la misma fecha de entrada.

El reloj fijo es un ensayo adicional en Linux. La hora del equipo y los archivos originales se mantienen intactos. Una prueba independiente de la versión de libfaketime utilizada devolvió un error al llamar a `time.sleep` desde Python 3.12. Los procesos de ProbRAW completaron ambos recorridos sin mensajes en sus registros. El controlador de la prueba usa el reloj real. Las cifras directas siguen siendo el criterio de aceptación.

## Alcance del cierre

Las 221 parejas del comparador suman 208 coincidencias completas. [Playwright](results/visor.json) recorrió las siete series, decodificó las 442 imágenes y comprobó el tamaño original. El verificador independiente recalcula el número de píxeles distintos a partir de los PNG del HTML.

Se mantiene abierta la [equivalencia estricta](../HANDOFF.md). Los ensayos anteriores de la misma consola conservan 33 de 34 TIFF idénticos por sistema con reloj real. El otro cambia en las fechas del ICC incrustado. Siguen en revisión los mensajes y formatos de firma, las rutas sin cobertura, la protección de perfiles y las diferencias temporales. Rust Anything registra 1.288 entradas sin acreditar en Windows y 1.289 en Linux, sin exenciones. Son entradas del inventario automático y pueden incluir falsos positivos. Faltan macOS nativo, Linux de escritorio, interacción nativa equivalente en Windows, más cámaras, monitor físico e instalación. Ninguna diferencia se da por aceptada.
