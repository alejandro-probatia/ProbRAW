# Nitidez y tamaño de píxel en ProbRAW

**17 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2**

[Paquetes](../README.md) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-sensor-9pgfpyv4.zip) · [Huellas](paquetes.sha256) · [Comparar las tres pestañas](../target/sensor-9pgfpyv4/ProbRAW-comparacion.html) · [Versión anterior](../reperfilado/RESULTADO.md)

El [manual](../../docs/MANUAL_USUARIO.es.md) indica que ProbRAW intenta obtener el tamaño de píxel de los metadatos para convertir ciclos/píxel en lp/mm. Antes de este cambio, el escritorio de Rust dejaba el campo vacío en los cinco TIFF con datos útiles y en el NEF de prueba. Ahora identifica los seis en ambos sistemas. La comprobación estricta de la aplicación sigue abierta. Se aplaza la validación de macOS y se mantiene el soporte previsto.

## Qué se puede comprobar

1. Al abrir Nitidez, [Rust](../desktop/src/editor/pitch.rs) consulta con ExifTool solo las etiquetas necesarias, en segundo plano. Comprueba la identidad del original antes de entregar el resultado. Prefiere el tamaño físico del sensor, después la resolución de plano focal y finalmente la equivalencia de focal en 35 mm. Descarta la resolución de impresión. La estimación se limita a 0,1–30 µm.
2. Un valor guardado o introducido manualmente tiene prioridad sobre la consulta. La medida espera si la consulta está en curso. Al cambiar de original o cancelar la selección de borde, se descarta la orden pendiente. Las dimensiones físicas introducidas en milímetros utilizan la imagen completa. El cálculo automático no usa una vista reducida.
3. Borrar el paso de píxel deja la medida en ciclos/píxel. La beta y el Rust anterior mantenían un aviso de espera indefinido. El escritorio ahora indica que no hay dato y se conservan solo los valores sin escala física. Es una diferencia de texto intencionada y sigue sujeta a revisión.

| Prueba de Nitidez | Beta | Rust anterior | Rust actual |
| --- | ---: | ---: | ---: |
| Plano focal, 5.080 píxeles por pulgada | 5 µm | Sin dato | 5 µm |
| Plano focal, 2.500 por cm | 4 µm | Sin dato | 4 µm |
| Plano focal, 125 por mm | 8 µm | Sin dato | 8 µm |
| Dos ejes, archivo con tilde y ñ | 4,5 µm | Sin dato | 4,5 µm |
| Focal de 4 mm y equivalente de 60 mm | 5 µm | Sin dato | 5 µm |
| TIFF sin información de sensor al inicio | Sin dato | Sin dato | Sin dato |
| NEF de prueba, focal equivalente | 4,345 µm | Sin dato | 4,345 µm |
| Pasar del NEF con valor manual de 6 µm al TIFF sin escala | 6 µm | Sin dato | Sin dato |

En el último caso Rust evita atribuir una escala a la imagen siguiente. Una estimación por focal equivalente depende del redondeo de la cámara y del recorte. El NEF permite contrastar el cálculo en la interfaz. No certifica la dimensión física del sensor. El original y sus capturas se excluyen del ZIP de fuentes. El ensayo comprueba el SHA-256 del original y de cada copia.

## Mediciones y archivos

[Windows](results/windows/sensor.json) · [Ubuntu](results/linux/sensor.json) · [NEF en Windows](results/windows/camara.json) · [NEF en Ubuntu](results/linux/camara.json)

Por sistema se compararon 19 pasos en una copia instrumentada de cada escritorio y la beta, con seis TIFF de borde inclinado. Coincidieron valores, orígenes, nombres de imagen, métricas y sugerencias en los 19. Los dos estados tras borrar el valor difieren en el aviso. Los controles y las capturas completas siguen siendo distintos. Se hicieron además 13 pasos en Rust con cambios rápidos de imagen, cancelación, medida anticipada, entrada y borrado de dimensiones manuales y copia sin escala. El NEF se probó en cuatro pasos por versión. Las acciones se ejecutan con Qt fuera de pantalla. Los controladores de ensayo no forman parte del producto.

La región de 99 × 99 píxeles con origen en (190, 110) produjo una MTF50 de 0,07657281294958429 ciclos/píxel. Según el manual, se multiplica por 1.000 y se divide entre el tamaño de píxel en µm. Se comprobaron MTF50, MTF50P, MTF30, MTF10 y Nyquist. El cálculo independiente comprueba la fórmula. La comparación entre motores mantiene los valores sin redondear.

| Escala | MTF50 en lp/mm | Nyquist en lp/mm |
| --- | ---: | ---: |
| 5 µm inferidos | 15,314562589916857 | 100 |
| 4 µm manuales y recuperados | 19,143203237396072 | 125 |
| Sin escala | Sin dato | Sin dato |

* En cada sistema difieren los bytes de las cuatro copias del portapapeles, el CSV y el archivo de ajustes. Se conservan las seis huellas directas. Al aislar las horas, la fecha de modificación y los finales de línea, coinciden las seis comparaciones de diagnóstico. Esta operación no altera el resultado estricto.
* El CSV tiene 1.613 filas no vacías, cabecera incluida. En Windows la beta genera además 1.613 filas vacías por el doble retorno de carro. El de Rust mantiene un solo retorno antes del salto de línea. El campo `source.sha256` del archivo de ajustes de este ensayo queda a nulo en ambos motores. Las huellas de los originales se verificaron por separado.
* Con los mismos TIFF, Windows y Ubuntu coinciden en los indicadores de la tabla. Difieren 18 valores de la curva MTF y 60 de su extensión, con máximo de 1,1102230246251565 × 10⁻¹⁶. También difieren cinco indicadores posteriores a Nyquist. Las curvas ESF, LSF y de aberración cromática coinciden en esta comparación. Las diferencias permanecen registradas.

## Diseño e interacción

En la serie principal, la zona de imagen del visor coincide en los 96 pares. Coinciden 8 de 48 ventanas completas por sistema y 20 de 25 controles por tamaño frente a Python. Los otros cinco son la ruta de receta, dos mandos de demosaico, el deslizador de nitidez y el tamaño de píxel. Se preservan los cambios que dan espacio a los botones del panel y a los controles RAW. Las 17 diferencias de Muestras por tamaño corresponden a 15 celdas y dos mensajes al cambiar la referencia activa. Véase el [contraste de las lecturas](../lecturas_lab/RESULTADO.md).

Frente al ejecutable anterior de Rust, se conservan las 25 posiciones. Coinciden 32 de 48 capturas en Windows y 39 de 48 en Ubuntu. Las variaciones se concentran en el estado, la tira de miniaturas y, en cinco capturas de Windows, la indicación temporal de lectura del sensor. Los PNG se comparan sin enmascarar estas zonas.

[Variación de rutas en Windows](results/windows/rutas.json) · [Variación en Ubuntu](results/linux/rutas.json) · [Segunda ubicación de Ubuntu](results/linux/sesion.json)

Al repetir las dos resoluciones pequeñas con nombres de carpeta controlados, las rutas de 144 caracteres de Windows dejaron el árbol 64 y 80 píxeles más abajo que en Python. Con 178 caracteres, la anchura efectiva de la beta fue 1.401 píxeles. En Ubuntu, dos rutas de 99 caracteres produjeron resultados diferentes. Con letras estrechas se desplazaron cinco campos de Sesión y coincidieron 15 de los 25 controles. Con letras anchas se desplazó el árbol 28 píxeles y coincidieron 19 de 25. Estos ensayos adicionales quedan fuera de los 96 pares. Hay que comprobar el ajuste de las etiquetas, el ancho mínimo y el desplazamiento vertical del formulario antes de cerrar el diseño.

## Autonomía y paquetes

Se recompiló el escritorio. El SHA-256 de la consola coincide con el de la [entrega previa](../reperfilado/RESULTADO.md). Solo cambia el ejecutable de escritorio en el contenido inventariado de cada paquete. Se conservan Qt, el puente C++ y las dependencias nativas. La lectura de metadatos utiliza ExifTool, incluido en Windows y externo en Ubuntu. Python se utiliza para la comparación y la preparación de pruebas.

| Comprobación ejecutada | Windows | Ubuntu |
| --- | ---: | ---: |
| Pruebas ordinarias de escritorio | 140 | 142 |
| Adicionales con NEF y perfil ProPhoto | 2 | 2 |
| Casos autónomos de consola, incluidos 20 errores esperados | 40/40 | 40/40 |
| Exportaciones de cuatro archivos idénticos | 8/8 | 8/8 |
| Sesiones recuperadas con exactitud | 6/6 | 6/6 |
| Archivos en el inventario del paquete | 695 | 221 |

Se ejecutó Clippy con avisos tratados como errores. En Windows, el enlazador emitió el aviso previo de `.drectve` de `chart-pixels`. Se comprobó la carga útil del instalador y se reprodujo desde el ZIP. El instalador completo varía al recompilarlo. En Ubuntu se hicieron dos ciclos de instalación, reinstalación, eliminación y purga del DEB en entornos aislados. Se verificaron también la extracción, el editor, ICC, AMaZE y C2PA. No se instaló en el sistema del usuario ni se publicó la aplicación.

Los antecedentes de recetas, lotes, perfilado, perfiles y TIFF se volvieron a comprobar a partir de los registros sellados del mismo binario de consola. Quedan pendientes, entre otros, las diferencias de ProPhoto e ICC entre sistemas, los informes, las rutas, los errores y la revisión visual e interactiva en equipos físicos. La comparación con la beta sirve para encontrar diferencias. Las correcciones de defectos requieren revisión antes de aceptar esas diferencias.

## Comprobación reproducible

Desde la raíz, con los ocho archivos del [manifiesto](paquetes.sha256) en `rust/target/sensor-9pgfpyv4/`, verificar el conjunto conservado. El modo estricto devuelve 1 mientras sigan pendientes las diferencias observadas.

```text
python rust/sensor/comprobar.py --packages
python rust/sensor/comprobar.py --strict
```

Para repetir las pruebas usar el [entorno de desarrollo](../restauracion/RESULTADO.md#comprobación-reproducible) y carpetas de salida nuevas. Preparar las herramientas de Qt, ExifTool en PATH, las bibliotecas numéricas y el paquete local `standalone` de cada plataforma. Fijar `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con rutas absolutas a la consola y al escritorio locales. Usar `QT_QPA_PLATFORM=offscreen`, un directorio de configuración aislado y, en Linux, las bibliotecas Qt del paquete. El primer argumento de control identifica una carpeta con el ejecutable de la sonda. ZIP_ANTERIOR es el [ZIP de fuentes anterior](../target/probraw-0.4.4-rust-fuentes-reperfilado-ig31wujv.zip), comprobado por SHA-256.

```text
cargo test --offline --locked --release --manifest-path rust/desktop/Cargo.toml --features standalone
cargo clippy --offline --locked --release --manifest-path rust/desktop/Cargo.toml --features standalone -- -D warnings
python rust/sensor/compilar.py ANTERIOR ZIP_ANTERIOR
python rust/sensor/compilar.py ACTUAL
python rust/sensor/probar.py SALIDA ANTERIOR ACTUAL
python rust/sensor/registrar.py SALIDA sensor.json
python rust/sensor/ensayo_rutas.py RUTAS
```

Con el NEF local de `testdata/raw/batch` identificado en [camara.py](camara.py) y el perfil ProPhoto instalado, se pueden repetir los controles adicionales. Solo se trabaja sobre copias. Falta ampliar la muestra a otras cámaras y a metadatos contradictorios.

```text
cargo test --offline --locked --release --manifest-path rust/desktop/Cargo.toml --features standalone -- --ignored --test-threads=1
python rust/sensor/camara.py NEF ANTERIOR ACTUAL
```

Para el diseño, repetir la [captura de las tres pestañas](../rutas/RESULTADO.md#comprobación-reproducible) y ejecutar `python rust/sensor/areas.py DISENO areas.json` sobre la carpeta que contiene `paired.json` por tamaño. Las horas, las rutas y el instante de captura de tareas en segundo plano pueden variar. La serie incompleta de Muestras de Ubuntu por falta de espacio fue sustituida por una ejecución completa en memoria. Se registraron también los cambios de ubicación en [sesion.json](results/linux/sesion.json).
