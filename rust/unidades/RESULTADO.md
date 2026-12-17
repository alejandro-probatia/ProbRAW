# ProbRAW · Actualización del explorador

16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2. La validación de macOS queda aplazada por decisión del usuario. No interviene en los resultados.

[Comparar el explorador](explorador.html) · [Comparar 96 ventanas](../target/unidades-pwpsuxcg/ProbRAW-comparacion.html) · [Paquetes y fuentes](../README.md) · [Huellas](paquetes.sha256) · [Pruebas anteriores](../manifiestos/RESULTADO.md)

## Qué se ha corregido

El [manual de uso](../../docs/MANUAL_USUARIO.es.md) atribuye a «Actualizar» la relectura de las unidades y del árbol de carpetas. Con la vigilancia de cambios desactivada, la beta y la versión anterior de Rust volvían a enumerar las unidades y seguían usando los datos antiguos del árbol. En ambas se registraron diez pulsaciones y las carpetas retiradas continuaron visibles. Se reprodujo en los dos sistemas.

El [adaptador de Qt](../desktop/src/widgets.cpp) de la aplicación Rust reconstruye el modelo al pulsar «Actualizar». Conserva la selección, las ramas visibles abiertas que siguen existiendo, la carpeta de trabajo y la imagen activa. La acción «Recargar» sigue siendo la que vuelve a leer la lista de imágenes. Si la carpeta actual desaparece, ProbRAW avisa y muestra el antecesor disponible. Cuando vuelve a existir, otra actualización permite localizarla. El ensayo cubre carpetas locales temporales, incluida la eliminación de dos niveles. Quedan por comprobar la retirada física de unidades y las rutas de red.

El botón conserva su icono, nombre y acceso por teclado. Se aprovecha la distribución en filas del [módulo de Rust](../desktop/src/viewport.rs). El selector conserva la ruta completa en la ayuda. La etiqueta inferior puede repartir una palabra larga en varias líneas. Cuando el título completo del recuadro no cabe se lee «Explorador» y se conserva el nombre completo para accesibilidad. El [comparador](explorador.html) usa rutas de muestra para las capturas. Las mediciones se hicieron antes de sustituir los textos.

| Ensayo | Windows | Ubuntu |
| --- | ---: | ---: |
| Botón con ancho suficiente en Python beta | 3/16 | 2/16 |
| Botón con ancho suficiente en Rust anterior | 3/16 | 2/16 |
| Botón y título visibles en Rust actual | 16/16 | 16/16 |
| Puntos del selector y botón que llegan al control correcto | 288/288 | 288/288 |
| Pruebas unitarias de consola | 54/54 | 54/54 |
| Pruebas de escritorio, incluidas las dos con NEF ejecutadas aparte | 129/129 | 130/130 |
| Casos de consola idénticos a Python | 86/91 | 87/91 |
| Códigos de salida y errores idénticos | 91/91 | 91/91 |
| Ventanas completas idénticas a Python | 8/48 | 8/48 |
| Vistas sin diferencias dentro de la región del visor | 48/48 | 48/48 |

Los dieciséis ensayos son seis tamaños de ventana y diez posiciones del separador, incluida una repetición a 280 píxeles. En cada posición se comprobaron nueve puntos del selector y nueve del botón. Se ensayaron ratón, Tab, Espacio y ocho pulsaciones consecutivas. La misma foto y ambas ramas permanecieron activas. En las dos versiones Rust también se probó una selección independiente, la eliminación de la rama seleccionada, una ruta con cien letras seguidas y la desaparición y reaparición de la carpeta activa. El [ensayo en Rust y Qt](dialog.inc) se compila aparte con las fuentes de cada versión. Los ensayos sobre los paquetes y las ventanas completas usan los ejecutables distribuidos.

## Diferencias abiertas

- De los 25 controles medidos en cada tamaño coinciden 19. Al disponer el botón en otra fila, el árbol empieza 32 píxeles más abajo en Windows y 30 en Ubuntu y termina a la misma altura. Siguen las cinco diferencias de Nitidez, receta y demosaico. En Muestras se mantienen las 17 diferencias por tamaño de la [revisión de lecturas](../lecturas_lab/RESULTADO.md). Hay 80 ventanas completas distintas en los 96 pares. En los dos ensayos X11 de Ctrl+R el diálogo mantiene posición y tamaño. La captura de Ajustar tiene cambios a izquierda y derecha, sin cambios en la zona central.
- Siguen abiertos `ext-check-c2pa`, `ext-tune`, `ext-tune-write` y `ext-cgats` en los dos sistemas y `ext-meta-signed` en Windows. Se conservan los resultados directos de [Windows](results/windows/actual.json) y [Ubuntu](results/linux/actual.json). Los otros 40 casos del control de compilación coinciden por sistema, junto con ocho juegos de cuatro archivos y seis sesiones guardadas. Estos conjuntos se informan por separado.
- En los archivos internos de cada paquete solo cambia el ejecutable de escritorio respecto a [la entrega de lotes](../manifiestos/RESULTADO.md). Las huellas de ambas consolas son las mismas. En Windows se reutilizó expresamente el binario verificado. Se cotejaron ZIP, instalador extraído, TAR.GZ y DEB. El DEB superó dos ciclos aislados de instalación, reinstalación, retirada, instalación y purga y una prueba con otro usuario sin privilegios. No se ha instalado en el sistema anfitrión. Falta la instalación interactiva completa en Windows y la revisión en pantallas físicas.
- El cambio del explorador y las diferencias anteriores requieren revisión. Ninguna se da por aceptada. Se conserva la beta y su comparación directa. El aplazamiento de macOS mantiene el soporte previsto.

## Comprobación reproducible

Desde la raíz con el entorno del proyecto, sin optimizar Python, ejecutar las órdenes siguientes. La primera comprueba registros y fuentes. La segunda añade los cuatro paquetes y las capturas incrustadas en el comparador. La última mantiene el código 1 mientras existan diferencias. Para verificar los paquetes junto al ZIP de fuentes deben estar los ocho archivos de [la lista de huellas](paquetes.sha256) en `rust/target/unidades-pwpsuxcg/`.

```text
python rust/unidades/comprobar.py
python rust/unidades/comprobar.py --packages
python rust/unidades/comprobar.py --strict
rust-anything obligations . --evidence --json
```

Para repetir la prueba de carpetas, usar el entorno Qt 6 del [escritorio](../desktop/README.md), la referencia Python y rutas de salida nuevas. Configurar `QT_QPA_PLATFORM=offscreen`, `PROBRAW_NATIVE_ONLY=1` y `ICC_DETERMINISTIC=1`. Apuntar `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` a los binarios de la compilación correspondiente. En Ubuntu incluir las bibliotecas y complementos de Qt del paquete. Cada ensayo crea sus propias carpetas y comprueba la huella de la carta TIFF antes y después. Se usa el ZIP de fuentes anterior únicamente para reconstruir el fallo.

```text
python rust/unidades/probar.py SALIDA/beta python
python rust/unidades/compilar.py rust/target/probraw-0.4.4-rust-fuentes-manifiestos-w0qja91g.zip
python rust/unidades/probar.py SALIDA/anterior rust
python rust/unidades/compilar.py
python rust/unidades/probar.py SALIDA/actual rust
cargo test --offline --locked --manifest-path rust/app/Cargo.toml --release --features standalone --bin probraw-local
cargo test --offline --locked --manifest-path rust/desktop/Cargo.toml --release --features standalone
cargo test --offline --locked --manifest-path rust/desktop/Cargo.toml --release --features standalone -- --ignored --test-threads=1
```

El [procedimiento de compilación y comparación](../manifiestos/RESULTADO.md#comprobación-reproducible) documenta los ensayos generales. Usar [el ensayo de instalación de esta entrega](debian.py) para la captura X11 que incluye el explorador. Las pruebas de NEF necesitan el original local y el perfil ProPhoto. El [comprobador](comprobar.py) mantiene separada la reproducción de la beta del resultado esperado en disco y comprueba las huellas de los PNG, los registros y los ejecutables.
