# ProbRAW · Balance de blancos y revelado RAW

17 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Paquetes y fuentes](../README.md) · [Comparar las 96 ventanas](../target/cotejo-jp0v3ln2/ProbRAW-comparacion.html) · [SHA-256](paquetes.sha256) · [Pruebas de diseño y perfiles ICC](../diseno/RESULTADO.md) · [Trabajo pendiente](../HANDOFF.md)

La beta y el Rust anterior activaban el balance automático de LibRaw al leer `auto`, `auto_wb` o `libraw_auto`. Solo la primera forma generaba el aviso correspondiente en el modo de perfilado. Una receta podía dar un resultado favorable en `is_scientific_safe` aun cuando la aplicación aplicaba un ajuste automático. El nuevo código comparte el reconocimiento del modo entre el aviso y el revelador, conserva el texto de la receta y mantiene el resto de avisos en el mismo orden.

La validación de macOS está aplazada. Las pruebas de esta fase se limitan a Windows y Ubuntu. Se mantiene Python 0.4.4 como referencia. La equivalencia estricta y la aceptación del diseño continúan abiertas.

## Recetas de revelado

La [prueba con 31 recetas](recetas.py) lee un DNG sintético de 720 × 480, revela a un TIFF de 16 bits por canal y genera otro TIFF para auditoría. Cada orden recibe una copia nueva de la imagen y la receta. Se contrasta la huella de cada entrada antes y después. Se guarda la comparación íntegra de archivos, canales de salida y códigos de retorno. Como diagnóstico adicional, para cada informe correcto se comparan el aviso y los demás campos por separado.

| Resultado por sistema | Windows | Ubuntu |
| --- | ---: | ---: |
| Casos en que el Rust anterior devolvía 125 | 12 | 12 |
| Casos en que el Rust actual devuelve 125 | 0 | 0 |
| Revelados correctos con ambos TIFF idénticos a Python | 20/20 | 20/20 |
| Recetas rechazadas con código 2 y sin archivos nuevos | 11/11 | 11/11 |
| Coincidencia completa de todas las salidas con la beta | 16/31 | 16/31 |
| Casos que difieren solo en el aviso científico y su salida por consola | 6 | 6 |
| Casos que difieren por un rechazo o su mensaje | 9 | 9 |

[Resultados en Windows](results/windows/recetas.json) · [Resultados en Ubuntu](results/linux/recetas.json)

- En la serie de avisos se incluyen los alias con distinta capitalización, espacios, archivos YAML y JSON y dos combinaciones de ajustes adicionales. Sin perfilado se mantiene el comportamiento de la beta. Las pruebas del editor abren cinco recetas y comprueban sus avisos sin modificar el archivo.
- Al escribir los tres o cuatro multiplicadores como números o cadenas numéricas, la aplicación entrega los mismos TIFF que Python. Con tres valores usa el verde para el cuarto canal. La caché de las dos variantes equivalentes con tres multiplicadores tiene la misma clave y contenido. Al repetir la orden con la caché disponible coinciden todos los resultados.
- Se aplican a los archivos RAW los requisitos del editor para el balance fijo, con tres o cuatro multiplicadores positivos que se pueden representar en la precisión de LibRaw. Se rechazan una lista vacía, dos valores, un cuarto valor cero y cinco valores. La beta revelaba las cuatro recetas y las calificaba como aptas. Se rechazan además un modo vacío, dos modos de balance desconocidos y un modo de nivel de negro desconocido. Un texto no numérico sigue devolviendo 2 y se muestra una indicación en español en vez del mensaje de conversión de Python. Los otros dos errores de nivel de negro y blanco coinciden íntegramente.
- Quedan para revisión las seis diferencias de aviso y las nueve de rechazo o mensaje. La coincidencia directa era 19/31 en la compilación previa. La cifra actual de 16/31 incluye las correcciones que cambian una respuesta de la beta. Se conservan los resultados originales de las tres versiones.

El [contrato de receta de Rust Anything](../recipe-rs/README.md) contiene una grabación que acepta `auto_wb` en modo de perfilado. La capa de compatibilidad conserva esta conducta para la comparación. La [evaluación utilizada por las aplicaciones](../shared/white_balance.rs) interpreta los alias antes de emitir el aviso. Se comprobó de forma independiente que el motor declaró `use_auto_wb=true` en las tres variantes. Los TIFF de las tres variantes coinciden entre sí y difieren del producido con el balance fijo de control. Las pruebas se organizan según el [método de análisis de la migración](../migration/RESULTADO.md) y se mantienen las [reglas acordadas](../RULES.md).

## Lotes y Proof

En [11 pruebas de lote](lotes.py) por sistema se ejecutaron las tres versiones sobre copias de un DNG, con salida sRGB y una clave de prueba efímera. Se eligió `--no-c2pa` para esta serie. La comprobación de Proof es independiente de la firma C2PA. La serie general sí comprueba entradas firmadas con C2PA.

En los ocho lotes válidos coinciden con la beta el TIFF sRGB, el TIFF de auditoría y el perfil ICC. Se comparan por separado la receta guardada y los parámetros efectivos de LibRaw. Los dos verificadores validan cada Proof frente al DNG, al TIFF y a la clave pública, con salida 0 y los mismos mensajes. Se mantienen las diferencias binarias del manifiesto, Proof y el historial de revelado. Para los otros tres lotes se comprobaron un multiplicador cero, un modo desconocido y una lista incompleta. La beta produjo archivos, el Rust anterior devolvió 125 y el actual terminó con código 2 sin publicar archivos.

[Registros de Windows](results/windows/lotes.json) · [Registros de Ubuntu](results/linux/lotes.json)

## Consola y distribución

Se repitieron los 91 casos generales con los paquetes anteriores y con los paquetes finales. Coinciden el código de retorno y la salida de error en los 91 casos de cada sistema. Se mantiene la misma lista de diferencias de la [revisión de informes](../informes/RESULTADO.md#comparación-de-informes). No se ha dejado de comparar ningún campo.

| Comprobación | Windows | Ubuntu |
| --- | ---: | ---: |
| Casos generales idénticos a Python | [86/91](results/windows/actual.json) | [87/91](results/linux/actual.json) |
| Casos generales del paquete anterior | [86/91](results/windows/previa.json) | [87/91](results/linux/previa.json) |
| Pruebas de Rust de consola | 63 | 64 |
| Pruebas de Rust de escritorio y NEF | 130 + 2 | 131 + 2 |
| Ejemplos de consola en modo autónomo | 40/40 | 40/40 |
| Series del editor con cuatro archivos idénticos | 8/8 | 8/8 |
| Sesiones reproducidas sin diferencias | 6/6 | 6/6 |

Se comprobó el formato de Rust y se ejecutó Clippy con avisos tratados como errores. Tras ordenar la declaración del módulo se repitieron la compilación y las pruebas de consola. El ejecutable de Ubuntu mantuvo su SHA-256. En Windows solo cambiaron la marca de tiempo y la suma de comprobación de la cabecera PE. Se repitieron la generación de paquetes y los ensayos sobre los ejecutables finales. El verificador puede reconstruir en memoria los dos ejecutables anteriores a la ordenación a partir del ZIP final y de los [datos de consola](results/windows/pe.json) y [escritorio](results/windows/pe-ui.json), y comprueba las cuatro huellas.

El instalador de Windows se volvió a compilar a partir del ZIP. Las dos compilaciones de Inno Setup tienen huellas diferentes, con bloques comprimidos idénticos y los mismos 205.847.081 bytes descomprimidos. No se instaló en el equipo del usuario. En Ubuntu se hicieron dos ciclos aislados de dpkg con 236 archivos y enlaces. Se probó el acceso con otra cuenta local sin privilegios. El componente opcional AMaZE sigue indicando la falta de GPL3 en el paquete de Ubuntu, con salida 2 igual que la beta.

## Ventanas y controles

Se midieron las tres pestañas a la misma escala. En la [serie final](../target/cotejo-jp0v3ln2/ProbRAW-comparacion.html) coinciden 20 de 25 controles, 8 de 48 ventanas completas y 48 de 48 zonas de imagen por plataforma. Difieren la ruta de la receta, la interpolación, la calidad de bordes, el tamaño del píxel para MTF y la nitidez. Permanecen las 17 diferencias de la [edición de una referencia Lab](../lecturas_lab/RESULTADO.md). Los comparadores de controles, calibración y modo compacto conservan sus pruebas históricas.

En una serie adicional de Windows cambió la altura de la ruta que precede al árbol. Al abrir la misma carpeta la beta dejó de mostrar la parte final del nombre. Rust reservó 16 píxeles más. Coincidieron 19 de 25 controles en esa ejecución. En la primera serie y en la última, el árbol coincidió en ambos sistemas. Se conservan la [medición adicional](results/windows/variante.json) y los PNG completos de Ajustar a 1440 × 900.

| Ejecución de Windows | Python | Rust |
| --- | --- | --- |
| Primera serie | [Captura](results/windows/antes-python.png) | [Captura](results/windows/antes-native.png) |
| Diferencia de 16 píxeles | [Captura](results/windows/variante-python.png) | [Captura](results/windows/variante-rust.png) |

Estas mediciones utilizan Qt fuera de pantalla y X11 aislado. Quedan pendientes la evaluación visual y de interacción sobre pantallas físicas, la comparación con otras cámaras y la instalación interactiva en Windows limpio. Se excluye la validación de macOS de esta fase.

## Comprobación reproducible

Desde la raíz de las fuentes con Python 3.12, Pillow y las dependencias del proyecto, ejecutar sin optimización. La comprobación sin opciones revisa la evidencia guardada. Para `--packages` se necesitan los ocho archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/cotejo-jp0v3ln2/`. El modo estricto conserva las discrepancias y devuelve 1 con un aviso de revisión pendiente. Una excepción indica un fallo del verificador y debe investigarse.

```text
python rust/cotejo/comprobar.py
python rust/cotejo/comprobar.py --packages
python rust/cotejo/comprobar.py --strict
python rust/verify_units.py --sources
rust-anything obligations . --evidence --json
```

Para repetir la prueba, preparar el [entorno nativo](../monitor/REPRODUCIR.md) y seguir la [construcción y extracción de paquetes](../reservas/RESULTADO.md#comprobación-reproducible). Usar como ANTERIOR la consola de la [entrega de diseño](../diseno/RESULTADO.md) y como ACTUAL la de [esta entrega](../README.md). PRUEBA debe ser una ruta privada nueva y local. Los ensayos generan material sintético y claves de prueba. Eliminar las copias temporales solo tras comprobar las huellas. No usar fotografías de un expediente en estas pruebas.

```text
python rust/recorridos/material.py ACTUAL PRUEBA/material
python rust/recorridos/comparar.py ANTERIOR PRUEBA/material PRUEBA/antes
python rust/recorridos/comparar.py ACTUAL PRUEBA/material PRUEBA/ahora
python rust/cotejo/recetas.py ANTERIOR ACTUAL PRUEBA/material PRUEBA/recetas
python rust/cotejo/lotes.py ANTERIOR ACTUAL PRUEBA/material PRUEBA/lotes
```

Los dos comparadores generales devuelven 1 al guardar diferencias. Los scripts de recetas y lotes conservan los resultados de cada programa. Los informes con fechas, nombres de carpetas, tiempos de acceso, memoria disponible y firmas efímeras pueden cambiar entre ejecuciones.

Para la revisión de escritorio utilizar el [entorno Qt](../unidades/RESULTADO.md#comprobación-reproducible) y los ejecutables correspondientes, con `QT_QPA_PLATFORM=offscreen`. Ejecutar las órdenes siguientes. Para Ubuntu sustituir las dos alturas de 890 por 858. Usar como VENTANAS y LECTURAS los directorios impresos por los programas. La última comparación de lecturas devuelve 1 al registrar diferencias. El perfil de color y el NEF se requieren para las pruebas de cámara de la guía de escritorio.

```text
python rust/altura/ventana.py --sizes 1800x1020 1440x900 1366x768 1280x700
python rust/muestras_panel/sonda_zoom.py
python rust/lecturas_lab/visual.py --sizes 1800x1020 1440x900 1366x890 1280x890
python rust/altura/recoger.py VENTANAS LECTURAS PRUEBA/SISTEMA
python rust/barra/zonas.py PRUEBA SISTEMA
```

La altura efectiva se toma de la beta y se usa para los dos programas. Se conservan además las dimensiones compactas solicitadas. SISTEMA vale `windows` o `linux`. Para la prueba de instalación seguir la [reproducción del instalador y de dpkg](../diseno/RESULTADO.md#comprobación-reproducible) con el ZIP, el instalador, el DEB y los registros de esta entrega.
