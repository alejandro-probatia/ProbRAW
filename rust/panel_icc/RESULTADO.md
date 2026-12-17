# ProbRAW · Color y calibración

16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Panel ICC a tamaño real](../target/calibracion-y8ejy7ru/ProbRAW-calibracion.html) · [Comparador general](../target/calibracion-y8ejy7ru/ProbRAW-comparacion.html) · [Ventanas compactas](../target/calibracion-y8ejy7ru/ProbRAW-compacto.html) · [Paquetes](../README.md) · [Huellas SHA-256](paquetes.sha256)

La beta y la versión anterior de Rust exigían desplazamiento horizontal para usar «Color y calibración» en la anchura de inicio. La corrección permite leer las indicaciones y recorrer el formulario completo en vertical. Cambia la colocación de los controles y aumenta el recorrido vertical. La aceptación del diseño queda pendiente. La validación de macOS se aplazó y queda fuera de los recuentos.

## Fallo reproducido

En «Ajustar / Aplicar», abrir «Color y calibración», elegir «Generar perfil ICC» y estrechar el panel hasta 280 píxeles. Quedan 266 útiles. En la beta, empezar en «Carpeta de referencias colorimétricas» y recorrer los controles con Tab hasta el resultado JSON. Al volver con Mayús+Tab, solo 4 de las 50 posiciones quedan totalmente visibles con el desplazamiento horizontal a cero. Sucede lo mismo en el Rust anterior. El caso no requiere una cámara ni cargar una fotografía.

| Comprobación | Windows | Ubuntu |
| --- | ---: | ---: |
| Ancho mínimo anterior del contenido | 552 px | 629 px |
| Exceso en el panel de 280 px | 286 px | 363 px |
| Tamaños con desbordamiento horizontal en la beta y el Rust anterior | 9/11 | 10/11 |
| Tamaños con desbordamiento horizontal en la versión actual | 0/11 | 0/11 |
| Pasos totalmente visibles sin desplazamiento horizontal en la beta | 137/550 | 92/550 |
| Pasos totalmente visibles en el Rust anterior | 137/550 | 92/550 |
| Pasos totalmente visibles en el Rust actual | 550/550 | 550/550 |
| Cambios directos de foco con el campo visible en Rust | 275/275 | 275/275 |
| Alto del contenido a 280 px, anterior y actual | 1367 y 1919 px | 1325 y 1921 px |

Se midieron cuatro tamaños iniciales y siete ajustes del separador, incluido el retorno de 820 a 300 píxeles. Cada medida incluye 25 posiciones de ida y las 25 de vuelta. Se verificaron 52 elementos del formulario por tamaño, ausencia de solapamientos, botones completos, el orden de teclado y el alcance mediante desplazamiento vertical. Las pulsaciones de ratón llegan al indicador «Generar perfil ICC», restauran el modelo `-al`, la calidad media y los argumentos `-u -R` y borran los puntos de marcado. La prueba adicional de nombre largo emplea 128 letras W y el sufijo `-á.icc`.

El adaptador Qt de escritorio mide los controles con el estilo y la fuente reales. Usa la función [control_rows de Rust](../desktop/src/viewport.rs) para distribuir botones. En espacio reducido la etiqueta pasa encima del campo y el selector de archivo queda a su lado. Cuando cabe se recupera la cuadrícula. A 820 px los 24 controles medidos desde la carpeta hasta los botones de ruta recuperan su posición y tamaño anteriores. Los dos selectores superiores empiezan dos píxeles más a la izquierda. Las rutas editables conservan el desplazamiento interno del cursor. En listas largas la ayuda emergente permite leer la selección completa. Los mensajes de estado admiten nombres sin espacios en varias líneas.

La fila «Referencia carta JSON» de la versión de Rust anterior anunciaba «Abrir carpeta». Se recupera la distinción de la beta entre seleccionar directorio, seleccionar archivo y elegir ruta de salida, incluida la descripción accesible.

| Registros | Python beta | Rust anterior | Rust actual | Comparación fuera del panel |
| --- | --- | --- | --- | --- |
| Windows | [Referencia](results/windows/referencia.json) | [Antes](results/windows/anterior.json) | [Después](results/windows/icc.json) | [Píxeles](results/windows/cambios.json) |
| Ubuntu | [Referencia](results/linux/referencia.json) | [Antes](results/linux/anterior.json) | [Después](results/linux/icc.json) | [Píxeles](results/linux/cambios.json) |

## Equivalencia estricta

En cada sistema coinciden **8 de 48 ventanas completas** con la beta frente a 11 de 48 en la revisión anterior. En otras 9 solo difiere el indicador de zoom. En 24 ventanas por sistema cambia el número de píxeles distintos debido al panel ICC, incluidas las tres que dejan de ser idénticas. Se conserva el recuento completo de cada ventana. En las 48 comparaciones por sistema hay cero diferencias en el rectángulo medido de la imagen. La posición y el RGB de cada discrepancia frente a la beta fuera del editor derecho coinciden con los de la entrega previa. Las rutas de sesión cambian entre ejecuciones. Los registros incluyen también los recuentos directos entre las dos versiones de Rust.

El comparador específico contiene 352 capturas en 132 combinaciones. Se comprobó la carga y el tamaño original de cada imagen con Chrome sin ventana. De las 44 parejas beta y Rust actuales por sistema, 36 tienen el mismo tamaño y presentan diferencias. Las otras ocho conservan su altura original porque la beta lleva las ventanas de 700 y 768 px hasta 890 px en Windows y 858 px en Ubuntu. Las dos vistas adicionales con nombres largos comparan las dos versiones de Rust. El comparador general contiene 362 pares, 160 idénticos, y la galería compacta conserva 56 capturas.

- Pasaron 123 pruebas de escritorio y 46 de consola en Windows, 124 y 45 en Ubuntu. También pasaron Clippy, los 40 casos de la compilación autónoma, 23 opciones de consola y dos revelados NEF por sistema. El ejecutable de escritorio se enlaza con Qt mediante C++. Python interviene en el banco de pruebas y como referencia temporal.
- Por sistema, en ocho secuencias de selección coinciden los 26 TIFF, 22 informes, 60 imágenes internas y 59 de las 60 vistas. La vista que difiere es el paso «cambiar» de la serie 1, con la foto de 138 × 102 al 100 %. Se conservan también las diferencias de los paneles. Coinciden 13 superposiciones de carta en cada sistema. Se repitieron la navegación, la apertura a escala real, las pruebas de firma y las ocho exportaciones de la cola.
- En [Windows](results/windows/diferencias.json) coinciden 86 de 91 casos directos de consola. En [Ubuntu](results/linux/diferencias.json), 87 de 91. Coinciden todos los códigos de salida y los resultados de error estándar. Se mantienen diferencias en los datos de instalación de C2PA, las políticas de rendimiento y marcas temporales, además del orden de parámetros de un manifiesto firmado en Windows. Se repitió también el ensayo de 23 casos que conserva siete diferencias.
- La consola y las bibliotecas distribuidas mantienen exactamente las huellas de la [entrega anterior](../rendimiento/RESULTADO.md). Solo cambia el ejecutable gráfico del inventario de cada paquete. Para la misma consola se reutilizan los registros inalterados de cámara, salida lineal, integridad y caché donde proceden, y las mediciones de rendimiento, lotes y límites de bibliotecas. Se contrastan por SHA-256. Las cifras de esas mediciones pertenecen a la entrega anterior.

### Casos que requieren distinguir el resultado de la prueba

El ensayo de selección tardía de Ubuntu esperaba que a los 1050 ms el NEF aún estuviera en proceso. En el primer registro ya no había trabajo de decodificación pendiente. En los tres siguientes seguía en curso. Las [cuatro ejecuciones](results/linux/repeticiones.json) se conservan. En todas, el bloqueo de los controles coincidió con el estado observado al elegir el TIFF y la imagen final coincidió con la referencia. Para repetir la comprobación histórica de cambio durante la vista provisional se emplea la primera repetición que reúne ambas condiciones, a los 1055 ms. El verificador adicional comprueba todas las ejecuciones, incluida la que incumplió el supuesto temporal.

Se realizaron [un primer ciclo](results/linux/deb1/result.json) y [una repetición](results/linux/deb2/result.json) en un entorno aislado con dpkg y X11 privado. Se instalaron y verificaron 223 archivos y enlaces. Se repitió la instalación, se retiró el paquete, se reinstaló y se purgó. Se conservaron los datos del usuario de prueba y el estado del anfitrión. Con Ctrl+R coinciden la posición, el tamaño y el título del diálogo en las tres pestañas. Sesión y Cola coinciden píxel a píxel. Ajustar presenta 149630 y 149629 píxeles distintos, respectivamente, dentro del panel derecho. El comparador original devuelve 1. El [ensayo de instalación](debian.py) registra ese código para poder comprobar la retirada y la conservación de archivos. En Windows se verificaron los paquetes y la extracción del instalador. Sigue pendiente la instalación interactiva completa.

## Comprobación reproducible

Desde la raíz del proyecto o desde la extracción de las fuentes, con las dependencias de pruebas disponibles, ejecutar

```text
python rust/panel_icc/comprobar.py
python rust/panel_icc/comprobar.py --packages
python rust/panel_icc/comprobar.py --strict
```

La primera orden revisa los registros y las huellas. La segunda necesita los cuatro paquetes y tres HTML de [la carpeta de entrega](../target/calibracion-y8ejy7ru) y recalcula las diferencias de las galerías. Ambas deben devolver 0. La tercera devuelve 1 mientras queden discrepancias. El inventario de Rust Anything conserva 1306 identificadores de obligaciones originales. Con el método de Craft Anything se documentan el defecto reproducido, la intervención, los resultados observados y la revisión pendiente. La presencia de un identificador no acredita su validación.

Para repetir la medición, preparar [Qt y el entorno de ensayo](../monitor/REPRODUCIR.md), las [dependencias nativas](../color_nef/RESULTADO.md#comprobación-reproducible) y un perfil temporal sin información personal. Fijar `PROBRAW_NATIVE_GUI` y `PROBRAW_NATIVE_CLI` con las rutas absolutas de la compilación actual y usar `QT_QPA_PLATFORM=offscreen`, `PROBRAW_NATIVE_ONLY=1`, `ICC_DETERMINISTIC=1` y `PYTHONPATH=src`. La primera compilación extrae el escritorio anterior y comprueba cada fuente contra el inventario histórico. El banco de pruebas conserva la huella del escritorio asociado y la de la sonda por separado. Las dos compilaciones usan el mismo destino y se ejecutan por orden.

```text
python rust/panel_icc/compilar.py rust/target/probraw-0.4.4-rust-fuentes-z6dg4o6g.zip
python rust/panel_icc/probar.py PRUEBA/inicial2 --previous rust/target/probraw-0.4.4-rust-fuentes-z6dg4o6g.zip
python rust/panel_icc/compilar.py
python rust/panel_icc/probar.py PRUEBA/nuevo2 --beta
```

Repetir las [capturas de escritorio](../muestras_panel/RESULTADO.md#comprobación-reproducible) por plataforma. Usar los directorios de imágenes previos y actuales para contrastar las diferencias. Cambiar `windows` por `linux` en Ubuntu. El ensayo de instalación requiere el DEB local, su registro de extracción y un destino nuevo en Ubuntu.

```text
python rust/panel_icc/cambios.py PRUEBA ANTERIOR windows
python rust/panel_icc/debian.py PAQUETE.deb PRUEBA/prueba5/proof.json PRUEBA/deb1
python rust/panel_icc/debian.py PAQUETE.deb PRUEBA/prueba5/proof.json PRUEBA/deb2
```

Las [pruebas de selección y color](../color_nef/RESULTADO.md#comprobación-reproducible) y de [cola](../rendimiento/RESULTADO.md#comprobación-reproducible) describen las demás entradas. Para reconstruir las galerías en una copia de trabajo, reunir las imágenes originales de Windows en `PRUEBA` y las de Ubuntu en `PRUEBA/ubuntu`, junto con sus registros correspondientes, y ejecutar `python rust/panel_icc/galeria.py PRUEBA` con destinos nuevos. Los RAW privados, claves y entornos de desarrollo se excluyen del archivo de fuentes.
