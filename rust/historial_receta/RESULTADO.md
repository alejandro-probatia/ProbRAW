# ProbRAW · Recetas, historial y calibración

17 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Paquetes y fuentes](../README.md) · [Cobertura de los 34 grupos](cobertura.html) · [Comparación de las tres pestañas](../target/historial-receta-dahcinr8/ProbRAW-comparacion.html) · [Huellas de la entrega](paquetes.sha256) · [Trabajo pendiente](../HANDOFF.md)

**Cargar y restablecer recetas ya se puede deshacer sin perder las muestras.** En la revisión anterior de Rust, la operación vaciaba el historial. En el DNG de prueba desaparecía la muestra de la tabla en 15 de los 17 estados comunes. Al final quedaba guardado DCB con borde 4 aunque el usuario había elegido interpolación lineal con borde 3. El nuevo ejecutable guarda lineal con borde 3 y exposición +1,25 EV. La validación de macOS queda aplazada y se excluye de los recuentos.

## Ensayo y criterio

Se siguió el inventario de Rust Anything y el ciclo de reproducción, corrección y comprobación de Craft Anything. La beta se conservó para comparar resultados. Para decidir si un cambio mejora la aplicación se contrastó también lo que indicaban los controles con la receta, la foto original, la vista renderizada y los archivos escritos. Sigue pendiente la aceptación de cada diferencia intencionada.

En una sesión temporal se abrió un TIFF o un DNG de prueba y se creó una muestra. Se modificó el borde de 0 a 4, se aplicó una receta JSON con borde 6, se deshizo, se rehízo y se restableció la receta. Se atravesó el historial en ambos sentidos, se intentó cargar un archivo ausente, se guardó un YAML y se comenzó otra edición con borde 3. La aplicación debe conservar la fotografía, la muestra, el último cambio válido y la posibilidad de rehacer tras un error. Una nueva edición debe descartar los cambios futuros.

| Indicador en los 17 estados de cada formato y sistema | Rust anterior, TIFF / DNG | Rust actual, TIFF / DNG |
| --- | ---: | ---: |
| Borde diferente al de la beta | 8 / 8 | 0 / 0 |
| Algoritmo diferente | 9 / 9 | 0 / 0 |
| Exposición diferente | 9 / 9 | 0 / 0 |
| Disponibilidad distinta de Deshacer | 13 / 13 | 0 / 0 |
| Disponibilidad distinta de Rehacer | 7 / 7 | 0 / 0 |
| Cantidad distinta de muestras | 0 / 15 | 0 / 0 |
| Nombre del archivo de receta distinto | 12 / 12 | 9 / 9 |

Las filas se solapan. Son 34 estados comunes por sistema. Cada vez que se volvió a un estado se cotejaron también las dimensiones y el SHA-256 de los píxeles RGB dentro de Rust. Para los ajustes de revelado se contrastaron los controles y la receta interna. Se verificaron los originales de prueba, los archivos de entrada y el YAML existente tras el recorrido.

| Evidencia | Windows | Ubuntu |
| --- | --- | --- |
| TIFF de prueba | [Beta](results/windows/beta-tiff.json) · [Anterior](results/windows/anterior-tiff.json) · [Actual](results/windows/actual-tiff.json) | [Beta](results/linux/beta-tiff.json) · [Anterior](results/linux/anterior-tiff.json) · [Actual](results/linux/actual-tiff.json) |
| DNG de prueba | [Beta](results/windows/beta-dng.json) · [Anterior](results/windows/anterior-dng.json) · [Actual](results/windows/actual-dng.json) | [Beta](results/linux/beta-dng.json) · [Anterior](results/linux/anterior-dng.json) · [Actual](results/linux/actual-dng.json) |
| YAML de la receta TIFF restablecida | [Beta](results/windows/beta-tiff.yml) · [Actual](results/windows/actual-tiff.yml) | [Beta](results/linux/beta-tiff.yml) · [Actual](results/linux/actual-tiff.yml) |
| YAML de la receta DNG restablecida | [Beta](results/windows/beta-dng.yml) · [Actual](results/windows/actual-dng.yml) | [Beta](results/linux/beta-dng.yml) · [Actual](results/linux/actual-dng.yml) |

## Guardado y recuperación

La comparación de los 37 campos localizó otro fallo de Rust. Al guardar la receta quedaban vacíos `chart_reference` y `argyll_colprof_args`. El diálogo ahora recoge los valores visibles sin aplicar la calibración al resto de la sesión. En el TIFF, el YAML restablecido coincide byte a byte con la beta en cada sistema. En otro guardado con el diálogo de Qt se eligieron una referencia propia, calidad alta, modelo `-ag` y el argumento `-D 'Serie A'`. Tras cambiar los controles se abrió esa misma receta y se recuperaron los cuatro valores. [YAML de Windows](results/windows/dialogo-dng.yml) · [YAML de Ubuntu](results/linux/dialogo-dng.yml).

La prueba instrumentada añadió dos estados de Rust por formato, guardado por diálogo y reapertura. En el DNG se probaron además cuatro estados con una receta científica. Su carga suspende el autoguardado mientras está activa y deshacer recupera la edición del RAW. Si se sustituye el original, se rechaza la nueva lectura. Se ensayaron cambios fallidos, repetidos y durante la carga. El archivo de receta asociado a un paso se recupera sin volver a leer un YAML que pudo cambiar desde entonces.

En Ubuntu se ejecutó aparte el binario empaquetado sin instrumentar sobre un servidor X11 privado. Se usaron ratón, teclado, Tab, Ctrl+Z y Ctrl+Y. En [13 estados con capturas](results/linux/teclado-receta/x11.json) se comprobaron la identidad del DNG, el perfil ICC, el algoritmo, el borde y la exposición guardados. Al [reiniciar](results/linux/teclado-receta/reopen.png) se conservaron los valores y se pudo [deshacer otro cambio](results/linux/teclado-receta/restored.png). El recuento de muestras corresponde al ensayo instrumentado. En Windows se usó Qt fuera de pantalla. Los diálogos del sistema operativo y una sesión de usuario con monitor físico siguen pendientes.

## Decisiones pendientes

La interfaz de edición de RAW conserva el perfil de salida al restablecer. La beta usó el modo científico, que en esta escena no tenía perfil genérico de salida. Se preservaron ambos YAML para decidir qué debe hacer el botón. Verificar también la operación con otro perfil y con más cámaras.

| Campo al restablecer el DNG | Beta | Rust propuesto |
| --- | --- | --- |
| `white_balance_mode` | `fixed` | `camera_metadata` |
| `tone_curve` | `linear` | `gamma:1.8` |
| `output_linear` | `true` | `false` |
| `output_space` | `scene_linear_camera_rgb` | `prophoto_rgb` |
| `profiling_mode` | `true` | `false` |

- La ruta visible de la receta acompaña al paso restaurado. La beta mantiene el último nombre cargado o guardado. Se observaron nueve diferencias por formato y sistema.
- La beta permite sobrescribir un archivo elegido. En la comparación se indicó a Python el nombre versionado. Rust recibió un nombre ocupado y creó `_v002.yml`. Se cotejó la salida y se conservó el original. Queda por revisar esa política.
- La mochila de la muestra TIFF de Rust identifica el original por su huella. En el resultado de la beta ese campo se leyó como nulo. El ensayo con archivo inexistente comprueba el rechazo y la conservación del historial. No acredita igualdad literal del texto de todos los errores.
- Continúan abiertos la selección de imágenes, los marcadores y el cálculo de diferencias de color, así como la adaptación de tres controles RAW al panel. Ver [selección](../archivo_visor/RESULTADO.md), [mediciones](../marcadores_lab/RESULTADO.md) y [comparador del formulario](../target/historial-receta-dahcinr8/ProbRAW-formulario.html).

## Alcance de las comprobaciones

| Prueba | Windows | Ubuntu |
| --- | --- | --- |
| Pruebas de escritorio de Rust | [155 ordinarias y 2 con NEF](results/windows/escritorio.json) | [157 ordinarias y 2 con NEF](results/linux/escritorio.json) |
| Casos de consola | [20 éxitos y 20 errores esperados](results/windows/autonomia.json) | [20 éxitos y 20 errores esperados](results/linux/autonomia.json) |
| Capturas completas idénticas frente a la beta | [8 de 48](results/windows/visual.json) | [8 de 48](results/linux/visual.json) |
| Estados con coincidencia en la zona medida del visor | [48 de 48](results/windows/zonas.json) | [48 de 48](results/linux/zonas.json) |
| Entrega local de prueba | [ZIP](results/windows/packages.json) · [Datos de Inno Setup](results/windows/instalador.json) | [TAR y DEB](results/linux/packages.json) · [Ciclo 1](results/linux/deb1/result.json) · [Ciclo 2](results/linux/deb2/result.json) |

En diez ensayos de salida por sistema coincidieron byte a byte los 40 archivos comparados. El registro recoge el resultado de la comparación. Se verificaron además las huellas TIFF de referencia de DNG y NEF, cinco informes del inspector y seis recorridos de sesión. Las pruebas del paquete usan el ejecutable nativo. Python interviene en la preparación, la beta y la validación. Se repitió la selección de archivos en 28 estados por sistema. El bloque de datos del instalador de Windows se reprodujo desde el ZIP. La instalación y desinstalación interactivas en una máquina Windows independiente quedan pendientes. Los dos ciclos de dpkg se realizaron en raíces aisladas sin cambiar el estado de paquetes del anfitrión.

La comparación directa se hizo en cuatro tamaños por sistema con 12 escenas y las tres pestañas. Coincidieron 22 de los 25 controles por tamaño. El visor y la ventana completa son mediciones distintas. Las 19 discrepancias directas de lecturas por tamaño se conservaron en los resultados. Los totales incluyen la comparación de la tabla cuando cambia la referencia y el campo de marcador manual. La [galería](results/navegador.json) y los [filtros del panel](results/panel.json) se ensayaron a 1440 y 390 píxeles de ancho.

Los 34 grupos del manual y las 1.306 entradas del inventario de Rust Anything miden cosas distintas. Los ensayos de interfaz no asignan cobertura automática a todas las funciones internas. El panel conserva los vínculos históricos, con 1.137 entradas sin vínculo en Windows y 1.146 en Ubuntu. Se mantienen los originales en Python y las desviaciones sin aceptar.

## Comprobación reproducible

Desde la raíz del proyecto, con las [dependencias de desarrollo](../distribucion/REPRODUCIR.md), usar en Windows y Ubuntu las órdenes siguientes. Para `--packages`, colocar los diez archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/historial-receta-dahcinr8`. El control de integridad sin opciones usa las fuentes y los resultados archivados. El control estricto debe devolver 1 mientras haya discrepancias.

```text
python rust/historial_receta/cobertura.py --check
python rust/historial_receta/comprobar.py
python rust/historial_receta/comprobar.py --packages
python rust/historial_receta/comprobar.py --strict
python rust/fixtures/check_native.py EJECUTABLE_CONSOLA
rust-anything obligations . --evidence --json
cargo test --release --features standalone --locked --offline --manifest-path rust/desktop/Cargo.toml
cargo test --release --features standalone --locked --offline --manifest-path rust/desktop/Cargo.toml -- --ignored
```

Seguir la [compilación desde fuentes](../informes_qa/RESULTADO.md#compilación-desde-el-zip) y la [configuración de Qt y bibliotecas nativas](../marcadores_lab/RESULTADO.md#comprobación-reproducible). El NEF original debe estar disponible localmente para los ensayos opcionales. El ZIP de fuentes lo excluye. Para repetir la comparación utilizar una carpeta privada nueva en cada sistema y ejecutar las sondas en serie porque comparten el destino de compilación. Establecer `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` según la revisión contrastada, `QT_QPA_PLATFORM=offscreen`, `PROBRAW_QA_VISOR=1`, `PROBRAW_NATIVE_ONLY=1`, `ICC_DETERMINISTIC=1` y `PYTHONPATH` dirigido a `src`. ANTERIOR es el [ZIP de fuentes previo](../target/probraw-0.4.4-rust-fuentes-marcadores-lab-moweh6s6.zip).

```text
python rust/historial_receta/sonda.py PRIVADO/anterior ANTERIOR
python rust/historial_receta/sonda.py PRIVADO/actual
python rust/historial_receta/probar.py PRIVADO/beta-tiff tiff
python rust/historial_receta/probar.py PRIVADO/anterior-tiff tiff PRIVADO/anterior
python rust/historial_receta/probar.py PRIVADO/actual-tiff tiff PRIVADO/actual --dialog
```

Repetir las tres órdenes de `probar.py` sustituyendo `tiff` por `dng` en las rutas y en el argumento. Comparar `resultado.json`, `restablecida.yml` y, cuando se usa el diálogo, `dialogo.yml`. En Ubuntu con Xvfb y xdotool ejecutar también la prueba siguiente sobre la carpeta descomprimida del paquete. Se crea una pantalla temporal privada y se usan únicamente archivos sintéticos.

```text
python rust/historial_receta/paquete_x11.py PAQUETE/ProbRAW/probraw-ui PRIVADO/teclado-receta
```

Para la [comparación visual y selección](../archivo_visor/RESULTADO.md#comprobación-reproducible) se usaron el ejecutable anterior y el presente. En un servidor local privado abrir la galería y el panel por separado y ejecutar en Playwright [la prueba de galería](../informes_qa/navegador.js) y [la del panel](panel.js) respectivamente.
