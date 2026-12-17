# ProbRAW · Muestras de color y selección

16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Revisar las lecturas](lecturas.html) · [Tres pestañas](../target/lecturas-99iobxqb/ProbRAW-comparacion.html) · [Calibración](../target/lecturas-99iobxqb/ProbRAW-calibracion.html) · [Pantallas compactas](../target/lecturas-99iobxqb/ProbRAW-compacto.html) · [Paquetes](../README.md) · [Huellas](paquetes.sha256)

La [función declarada de Muestras](../../docs/MANUAL_USUARIO.es.md) exige que tabla y fichas comparen cada toma con el conjunto de referencia activo. Las pruebas reproducen dos defectos de la beta que se habían trasladado al escritorio de Rust. Se han corregido ambos y se mantienen las diferencias para revisión. La equivalencia estricta de la aplicación sigue abierta. La validación de macOS queda aplazada y se excluye de las cifras.

## Cambios que requieren revisión

Al cambiar el conjunto o reasignar una toma, la tabla podía seguir mostrando la comparación anterior. En el caso de prueba la primera toma ocupa el píxel (50, 30). La imagen permanece intacta.

| Acción | ΔE76 en Python y Rust anterior | ΔE76 actual | ΔE00 actual | ΔC* actual |
| --- | ---: | ---: | ---: | ---: |
| Referencia inicial | 47.29 | 47.29 | 25.14 | +0.51 |
| Elegir Grises y color | 47.29 | 88.79 | 58.62 | +28.22 |
| Cambiar el grupo de la quinta toma | 47.29 | 138.53 | 69.84 | −1.61 |
| Elegir un conjunto vacío | 47.29 | -- | -- | -- |

Ahora se actualizan juntas la tabla, las fichas y la lectura superior. El resumen de la beta indicaba además +74.50 y +71.31 frente al conjunto vacío. Rust ya mostraba «--» en ese resumen y ahora lo hace también en las lecturas. Al borrar la última muestra se limpia el texto.

Al eliminar una fila quedaba seleccionada la toma que pasaba a ocupar su posición. Una segunda pulsación la borraba. Al elegir varias filas se eliminaba solo una. Con el cambio se valida toda la selección antes de escribir, se borran las filas elegidas en una sola operación, se conserva el orden de las demás y se anula la selección. Deshacer recupera las filas, el orden, los grupos y los valores. La acción «Ver» de una ficha deja seleccionada únicamente esa toma.

En las pruebas de teclado el indicador de foco de Qt en Rust fue verdadero en cuatro estados donde PySide informó falso. La selección se comprobó por separado. Durante el recálculo, limpiar, borrar, renombrar y cambiar la referencia muestran «Color Lab: calculando...» y conservan las tomas. Hay que repetir la acción cuando termina. La [prueba de Windows](results/windows/lab/ocupado.json) y la [de Ubuntu](results/linux/lab/ocupado.json) comprueban el reintento y la reapertura. Esta prueba cubre la espera de un resultado pendiente de integrar en Qt. No mide la duración del trabajo ni la legibilidad del aviso en pantalla física.

## Contraste independiente

Las ventanas se ejecutaron fuera de pantalla con perfiles privados. La sonda compila una copia temporal del mismo código de escritorio. Las aplicaciones distribuidas se ensayan también sin esa instrumentación. Se comprobaron las huellas de los TIFF antes y después. Se usaron seis parches uniformes de 16 bits y las cinco matrices de lectura comprendidas entre 1 × 1 y 17 × 17.

El [cálculo independiente](independiente.py) emplea las coordenadas Lab registradas y los niveles RGB conocidos de los parches. Obtiene ΔE76 por distancia euclídea y ΔC* por diferencia de cromas. Para ΔE00 usa LittleCMS del sistema Ubuntu en ambos conjuntos de registros, con un par de control de resultado 2.0425. Calcula las medias, la dispersión respecto al centro y las distancias mínimas en ambos sentidos para la similitud de conjuntos con umbral ΔE00 ≤ 3. Las pruebas verifican la comparación y la presentación a la precisión mostrada. Por sí solas no certifican la transformación inicial a Lab ni la precisión física de un perfil.

| Resultado por sistema | Beta Python | Rust anterior | Rust actual |
| --- | ---: | ---: | ---: |
| Estados observados | 22 | 22 | 22 |
| Apariciones de una toma en la tabla | 81 | 81 | 86 |
| Celdas ΔE76, ΔE00 y ΔC* incorrectas | 75 de 243 | 75 de 243 | 0 de 258 |
| Fichas con comparaciones incorrectas | 10 de 81 | 10 de 81 | 0 de 86 |
| Resúmenes de grupo con algún error | 2 de 49 | 0 de 49 | 0 de 49 |

Los denominadores cambian por la eliminación y su historial. Una misma toma se observa en varios estados. Los archivos de [Windows](results/windows/lab/calculo.json) y [Ubuntu](results/linux/lab/calculo.json) conservan las huellas y los resultados por estado. Coinciden los registros de ambos sistemas para cada una de las tres versiones.

## Resultados de la aplicación completa

| Prueba | Windows | Ubuntu |
| --- | ---: | ---: |
| Unitarias de consola y escritorio superadas | 48 + 125 | 47 + 126 |
| Contratos de consola y NEF de resolución completa | 11 + 1 | 11 + 1 |
| Comparaciones de consola idénticas | [86/91](results/windows/diferencias.json) | [87/91](results/linux/diferencias.json) |
| Mismo código de salida y error estándar | 91/91 | 91/91 |
| Ventanas completas idénticas a igual escala | 8/48 | 8/48 |
| Otras ventanas donde solo cambia el zoom | 9/48 | 9/48 |
| TIFF e informes idénticos en ocho secuencias de selección | 26/26 y 22/22 | 26/26 y 22/22 |
| Imágenes internas y vistas idénticas en selección | 60/60 y 59/60 | 60/60 y 59/60 |
| Rendimiento idéntico en comparación directa | 15/39 | 2/39 |
| Lotes idénticos con relojes independientes | 0/24 | 8/24 |
| Lotes idénticos con fechas controladas | 24/24 | 24/24 |

Estos ensayos tienen alcances diferentes. Se conserva la comparación directa incluso cuando hay un control que explica la diferencia. Las discrepancias de consola afectan al inventario de C2PA, a la política de rendimiento y su guardado, a la fecha de creación de CGATS y, en Windows, al orden de parámetros del manifiesto C2PA. El ensayo histórico de 23 casos mantiene siete discrepancias. Se verificaron por sistema 39 controles de política, 128 TIFF de lote y 36 exportaciones firmadas. En la [prueba específica del motor RAW](../motor_raw/RESULTADO.md) se repitieron el control de cámara, la conversión, la caché, el historial y la firma con las consolas actuales. Los TIFF de la prueba con C2PA antes y después de ampliar difieren en bytes aunque se verificaron sus firmas. Se usaron claves locales de ensayo y se excluyó el sellado externo.

El caso de selección con vista distinta corresponde al cambio de imagen tras ampliar. Rust conserva el tamaño real. Se mantienen las diferencias de altura en Nitidez. El cotejo cuenta los píxeles de las filas sin pareja, incluidos los 14.240 de un panel de Windows y los 28.480 de Ubuntu. El área de imagen de las 48 comparaciones de escritorio por sistema sigue coincidiendo. En cada tamaño, el ensayo específico de color registra 15 celdas corregidas y dos textos distintos de la beta. El [control de paneles](zonas.py) compara las discrepancias por posición y color. Fuera de ambos paneles se conserva la misma huella de las discrepancias entre beta y Rust en las vistas de tabla y fichas. El recuento global conserva también los cambios en los paneles. El comparador reúne 362 pares en total, con 160 idénticos.

Pasaron Clippy y las pruebas de los paquetes autónomos. Se conservan los avisos de enlace de MinGW en la compilación de pruebas de Windows. El DEB se instaló y retiró dos veces en entornos aislados. La instalación completa de Windows y la revisión en pantallas físicas siguen pendientes. El panel ICC mantiene su recorrido de 550 pasos por sistema. Faltan la revisión de diseño y de las discrepancias de interacción, ampliar las pruebas de cámaras y formatos y completar los [recorridos funcionales](../estado/cobertura.html). No se ha publicado ni instalado la aplicación en el sistema del usuario.

## Comprobación reproducible

Desde la raíz de las fuentes, usar Python sin optimización. Para verificar los paquetes situar los siete archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/lecturas-99iobxqb`.

```text
python rust/lecturas_lab/comprobar.py
python rust/lecturas_lab/comprobar.py --packages
python rust/lecturas_lab/comprobar.py --strict
```

Los dos primeros controles deben devolver 0. El tercero devuelve 1 por las diferencias pendientes. Rust Anything identifica 1306 obligaciones en el inventario original. Se controla que se conserve el conjunto de identificadores. La cifra no expresa cobertura superada. Siguiendo Craft Anything, cada corrección se vincula al comportamiento declarado, al caso reproducible, al cambio, al contraste independiente y a sus límites.

Para repetir las mediciones preparar el [entorno nativo y Qt](../distribucion/REPRODUCIR.md) y consultar los [ensayos del motor RAW](../motor_raw/RESULTADO.md#comprobación-reproducible). Usar un directorio privado nuevo `PRUEBA` y rutas absolutas a la consola y al escritorio correspondientes mediante `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI`. Mantener `QT_QPA_PLATFORM=offscreen`, `PROBRAW_NATIVE_ONLY=1`, `PROBRAW_QA_VISOR=1`, `PYTHONPATH=src`, `ICC_DETERMINISTIC=1` y `C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp`. Ejecutar con el entorno de la beta y el SDK nativo. El método de prueba emplea Python y la aplicación autónoma utiliza Rust, el adaptador de Qt en C++ y las bibliotecas nativas.

Para la primera compilación de escritorio usar el [ZIP anterior de fuentes](../target/probraw-0.4.4-rust-fuentes-ipg2r8zp.zip) en lugar de `FUENTES_ANTERIORES` y las rutas de la [entrega anterior](../motor_raw/RESULTADO.md). Cambiar las dos variables de ejecutables a la versión actual antes de compilar sin argumentos.

```text
python rust/lecturas_lab/probar.py PRUEBA/beta python
python rust/lecturas_lab/compilar.py FUENTES_ANTERIORES
python rust/lecturas_lab/probar.py PRUEBA/antes rust
python rust/lecturas_lab/compilar.py
python rust/lecturas_lab/probar.py PRUEBA/lecturas rust
python rust/lecturas_lab/compilar.py --busy
python rust/lecturas_lab/probar.py PRUEBA/ocupado rust
```

Copiar cada `prueba.json` de los tres primeros ensayos como `beta.json`, `antes.json` y `lecturas.json` en un directorio nuevo `LAB` por sistema. Ejecutar el cálculo con LittleCMS en Ubuntu para cada directorio. También puede repetirse con los datos incluidos.

```text
python rust/lecturas_lab/independiente.py LAB PRUEBA/calculo.json
python rust/lecturas_lab/independiente.py rust/lecturas_lab/results/windows/lab PRUEBA/windows.json
python rust/lecturas_lab/independiente.py rust/lecturas_lab/results/linux/lab PRUEBA/linux.json
```

La [comparación directa](visual.py) conserva el comparador histórico y usa una copia temporal para recoger todos los textos distintos sin abortar en el primero. Preparar la sonda de `rust/revelado/probe.py` y ejecutar `python rust/lecturas_lab/visual.py --collect --sizes 1800x1020 1440x900 1366x890 1280x890`. En Ubuntu sustituir las dos alturas de 890 por 858. Las diferencias mantienen la salida 1. Las capturas y las pruebas de acceso de teclado se complementan con los [controles de calibración](../panel_icc/RESULTADO.md#comprobación-reproducible).

Para los contratos de consola elegir una ruta nueva en `CARGO_TARGET_DIR` y copiar el directorio `native` del paquete correspondiente a `CARGO_TARGET_DIR/release/native`. Usar el NEF local del [ensayo de cámara](../reducida/RESULTADO.md#comprobación-reproducible). Este archivo, las claves y las cachés quedan fuera de las fuentes.

```text
cargo test --release --features standalone --offline --locked --manifest-path rust/app/Cargo.toml
cargo test --release --features standalone --offline --locked --manifest-path rust/app/Cargo.toml --test contract -- --ignored
python rust/lecturas_lab/mtf.py CLI_ACTUAL CLI_ANTERIOR CLI_CARGO PRUEBA
```

Para el último control indicar las tres rutas de ejecutables. En Windows una compilación con un directorio antiguo de tres bibliotecas devolvió 125 al buscar un RAW ausente en el análisis MTF. Se guardó el [fallo](results/windows/mtf.json) y se repitió la prueba con el mismo ejecutable y el inventario completo de cinco bibliotecas. En ambas rutas ausentes, incluida una con acento, devolvió 2 sin producir un NPZ. La beta, las dos distribuciones y el contrato repetido en un directorio limpio dieron el mismo resultado. En [Ubuntu](results/linux/mtf.json) las pruebas dieron 2 desde el principio. El comprobador conserva el ensayo negativo de Windows. Una compilación limpia utiliza el inventario correcto.
