# ProbRAW · Consola, regiones MTF y protección de archivos

17 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2 · **En validación**

[Paquetes y fuentes](../README.md) · [Comparador de las tres pestañas](../target/consola-rutas-ausekanw/ProbRAW-comparacion.html) · [Huellas de los paquetes](paquetes.sha256) · [Próximas verificaciones](../HANDOFF.md)

La consola ya procesa los 47 casos de esta serie que antes terminaban con 125. La revisión evita que una caché de nitidez sustituya al original o a su solicitud y que un informe sustituya a la configuración de rendimiento. La comparación estricta sigue abierta. La validación de macOS queda aplazada a petición del usuario.

## Qué se ha medido

| Prueba | Windows | Ubuntu |
| --- | ---: | ---: |
| Casos específicos de consola | 79 | 79 |
| Coincidencias completas de Rust anterior con la beta | 24 | 24 |
| Coincidencias completas de Rust actual con la beta | 60 | 62 |
| Casos que requerían el motor de referencia, antes y ahora | 47 → 0 | 47 → 0 |
| Conflictos detenidos sin escribir | 12 de 12 | 12 de 12 |
| Recortes NPZ con píxeles y metadatos coincidentes | 11 de 11 | 11 de 11 |
| Recorridos generales con coincidencia completa | 86 de 91 | 87 de 91 |
| TIFF idénticos en los recorridos generales | 19 de 19 | 19 de 19 |
| Pruebas de argumentos de los 22 subcomandos | 1.492 de 1.492 | 1.492 de 1.492 |
| Pares de procesos adicionales | 32 de 32 | 32 de 32 |

Las series tienen objetivos y entradas que se solapan. No se suman para calcular un porcentaje de migración. Se comparan el código de salida, los bytes enviados a la salida estándar y de error, los nombres y huellas de los archivos nuevos y los cambios en los anteriores. En la serie específica se comparan además las carpetas y las regiones MTF. Las pruebas de consola nativa retiran Python de la ruta de búsqueda. En las 79 pruebas por sistema se comprobó además que el registro de delegación quedó vacío. La referencia Python se conserva para el cotejo.

| Evidencia | Windows | Ubuntu |
| --- | --- | --- |
| Escenarios y tres ejecuciones por caso | [Resultados](results/windows/pruebas.json) | [Resultados](results/linux/pruebas.json) |
| Cotejo de los 91 recorridos | [Huellas](results/windows/direct.json) | [Huellas](results/linux/direct.json) |
| Diferencias de informes | [Campos](results/windows/campos.json) | [Campos](results/linux/campos.json) |
| Repeticiones de metadatos | [Registros](results/windows/repeticion.json) | [Registros](results/linux/repeticion.json) |
| Argumentos y ejecución | [Argumentos](results/windows/arguments.json) · [Procesos](results/windows/processes.json) | [Argumentos](results/linux/arguments.json) · [Procesos](results/linux/processes.json) |

## Errores reproducidos con material desechable

**Regiones de nitidez.** Al elegir la imagen o la petición JSON como destino, la beta y la consola Rust anterior podían sustituir el archivo por una caché NPZ. La comprobación se realizó sobre copias sintéticas. Se ensayaron los dos destinos con la misma ruta, un tramo `nueva/../`, un enlace físico y una variante de mayúsculas en Windows o un enlace simbólico en Ubuntu. En los enlaces, sustituir el nombre de destino puede dejar intacto el otro nombre. Se registraron ambos. Rust ahora devuelve 2 antes de crear la carpeta o escribir. El destino puede seguir siendo una caché independiente ya existente.

**Informes de rendimiento.** `tune-performance` comprueba la ruta de la política que se va a guardar y la configuración activa antes de publicar el informe. Los cuatro conflictos de la serie terminaron con 2 sin alterar los archivos. Por ejemplo, para guardar ambas salidas, usar nombres separados como `--path politica.json --out informe.json`.

**Recetas.** Ante un JSON roto, los cuatro flujos probados de revelado, lote y creación de perfiles señalan la posición del error. La receta con `"libraw_bright":"NaN"` produce en Python un perfil y una receta calibrada con valores no finitos. Rust conserva los dos archivos anteriores y devuelve 2. También se ha probado el infinito negativo en la prueba unitaria.

**Solicitudes y nombres.** Se admiten rutas que empiezan por guion, opciones abreviadas admitidas por la gramática y opciones repetidas en los diagnósticos. Se conservan los interruptores independientes. El proceso MTF acepta coordenadas numéricas en texto y redondea los empates al entero par. Trata los TIFF según su extensión y admite las imágenes ensayadas sin extensión o con una extensión distinta. Un TIFF ausente en MTF se identifica por su ruta absoluta. El revelado conserva el mensaje con ruta relativa cuando se le pasa una ruta relativa.

En cada recorte correcto se comprobó el tamaño, el tipo RGB de coma flotante, la posición de la región dentro del margen y los píxeles contra un recorte independiente de la rampa. Hay once cotejos de contenido correctos y diez coincidencias completas de esos casos. En el undécimo, el contenido coincide y Rust conserva un archivo vecino que la beta elimina.

## Diferencias que requieren revisión

| Causa de diferencia en los 79 casos | Windows | Ubuntu |
| --- | ---: | ---: |
| Protección de imagen, petición y política | 12 | 12 |
| Rechazo del brillo no finito | 1 | 1 |
| La beta deja `carpeta.tmp` si la salida es un directorio. Rust anticipa el error y cambia el mensaje | 1 | 1 |
| Conservación de `antes.npz.tmp` al renovar la caché | 1 | 1 |
| Ubicación del módulo y las bibliotecas C2PA | 2 | 2 |
| Hora de último acceso devuelta por ExifTool | 2 | 0 |
| **Total** | **19** | **17** |

En Windows, comprobar las huellas de entrada después de fijar la fecha de acceso puede modificar ese dato. En una serie adicional se fijó la fecha después de leer las entradas. Se alternó el orden de ejecución. Coincidieron los ocho pares de informes sin firma en cada sistema. Las huellas originales se mantienen. En la copia legible de los mensajes de error se representa la carpeta privada mediante `$ROOT`, después de calcular las huellas de los bytes originales.

En los **91 recorridos generales**, todos los códigos de salida y los bytes de error coinciden. Difieren estos informes y, en algunos casos, el texto de salida.

- El diagnóstico C2PA identifica las bibliotecas cargadas por cada aplicación.
- El CGATS cambia en la línea `CREATED`. Al guardar la política de rendimiento cambia `generated_at` y, en Ubuntu, la memoria disponible.
- La consulta sin guardar distingue la política activa de la recomendación solicitada. En el ensayo conservador, Rust recomienda seis hilos en ambas plataformas. La beta indica doce en Windows y ocho en Ubuntu. El [análisis de rendimiento](../rendimiento/RESULTADO.md) recoge el criterio de la corrección.
- Solo en Windows cambia además el orden de claves de los parámetros C2PA del TIFF firmado. Con el mismo archivo, cuatro ejecuciones de cada motor produjeron cuatro órdenes por motor. Las ocho lecturas coinciden en valores. En Ubuntu coincidieron los cuatro pares byte por byte. Se mantienen las huellas directas y el cotejo de valores por separado.

Los errores de AMaZE en Ubuntu se contabilizan como respuestas coincidentes cuando ambos programas comunican la indisponibilidad de la función. Esa compilación de LibRaw no ofrece AMaZE. La [prueba de diagnóstico](../recorridos/RESULTADO.md) documenta el límite.

## Escritorio y distribución

Los cambios de código de esta revisión se concentran en la consola. Se generaron de nuevo los dos ejecutables y se comparó la interfaz con la beta y la revisión previa, sin abrir ventanas en el escritorio del usuario.

- Coinciden 22 de los 25 controles medidos en cada tamaño. Siguen desplazados la ruta de receta, el método de interpolación y la calidad de bordes RAW. Las muestras RGB de pantalla y sRGB coinciden en la serie. En cada sistema coinciden 8 de 48 ventanas completas. La galería contiene las 96 parejas de este ensayo. Las otras cuatro galerías conservan las pruebas anteriores.
- Se solicitaron 1800 × 1020, 1440 × 900, 1366 × 768 y 1280 × 700. Para las dos menores, la comparación general usó la altura común efectiva de 890 en Windows y 858 en Ubuntu. Las [parejas de Windows](results/windows/parejas.json) y [Ubuntu](results/linux/parejas.json) registran tamaños y diferencias. En Muestras se mantienen 17 diferencias por tamaño.
- El paquete de Ubuntu se probó con una pantalla X11 aislada. Medir, copiar, pasar la rueda sin foco, fijar 4,1 µm, actualizar y limpiar conservó la medición guardada tras limpiar. [Registro](results/linux/x11/x11.json) · [Captura al actualizar](results/linux/x11/actualizar.png).
- Pasaron 88 pruebas de consola y 140 de escritorio en Windows, 89 y 142 en Ubuntu, más una de consola y dos de escritorio con NEF por sistema. Clippy terminó correctamente. El enlazador de Windows mantiene el aviso de `chart-pixels`. La compilación autónoma comprobó 40 casos, ocho series de cuatro archivos, cinco informes del inspector, seis sesiones guardadas y 23 opciones.
- Se verificaron los portátiles extraídos. Se reconstruyó el contenido del instalador de Windows a partir del ZIP. La huella del instalador completo varía al recompilarlo. Se probaron dos ciclos de instalación, reinstalación, retirada y purga del DEB en entornos privados. Quedan pendientes una instalación completa en Windows limpio y la interacción física en ambos sistemas.

El [registro de continuidad](../HANDOFF.md) conserva los pendientes de color, cámaras, perfiles, sesiones e interfaz. Los resultados históricos del verificador corresponden a las compilaciones indicadas en cada prueba. No se ha publicado ni instalado una versión en el equipo del usuario.

## Comprobación reproducible

Colocar los nueve archivos del [manifiesto](paquetes.sha256) en `rust/target/consola-rutas-ausekanw/`. Ejecutar desde la raíz del proyecto o del ZIP de fuentes extraído, con las dependencias de prueba preparadas según el [entorno de compilación](../restauracion/RESULTADO.md#comprobación-reproducible).

```text
python rust/consola_rutas/comprobar.py --packages
python rust/consola_rutas/comprobar.py --strict
```

La primera orden comprueba las huellas de fuentes, pruebas y paquetes. La segunda devuelve 1 por las diferencias pendientes. Para repetir los ensayos, usar rutas absolutas para los ejecutables autónomos, sus bibliotecas nativas y un directorio de trabajo privado. `ANTERIOR` identifica la [versión de Nitidez](../barra_mtf/RESULTADO.md), `CLI` la nueva. Los ensayos usan material sintético y directorios de salida nuevos. Configurar `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con los ejecutables actuales y `QT_QPA_PLATFORM=offscreen`. Las pruebas NEF requieren la muestra y el perfil local.

```text
cargo test --offline --locked --release --manifest-path rust/app/Cargo.toml --features standalone
cargo test --offline --locked --release --manifest-path rust/app/Cargo.toml --features standalone -- --ignored --test-threads=1
cargo clippy --offline --locked --release --manifest-path rust/app/Cargo.toml --features standalone --all-targets -- -D warnings
python rust/opciones/argumentos.py PRIVADO/argumentos
python rust/opciones/procesos.py PRIVADO/procesos
python rust/recorridos/material.py CLI PRIVADO/entrada
python rust/consola_rutas/probar.py ANTERIOR CLI PRIVADO/entrada PRIVADO/rutas
python rust/recorridos/comparar.py CLI PRIVADO/entrada PRIVADO/general
python rust/consola_rutas/diagnostico.py PRIVADO/rutas PRIVADO/general PRIVADO/campos.json
python rust/consola_rutas/repetir.py CLI PRIVADO/entrada PRIVADO/repeticion
```

`comparar.py` escribe `direct.json` y devuelve 1 al encontrar diferencias. Continuar con el diagnóstico. Para el escritorio, repetir la [captura a la misma escala](../rutas/RESULTADO.md#comprobación-reproducible) y la [prueba del paquete con X11](../barra_mtf/RESULTADO.md#comprobación-reproducible). Los tiempos, memoria disponible y orden de claves pueden variar. No sobrescribir la evidencia previa al repetir los ensayos.
