# ProbRAW 0.4.4 en Rust · Consola y cartas

16 de diciembre de 2026 · [Paquetes](../README.md) · [Comparador de 98 parejas](../target/recorridos-7st8zw81/ProbRAW-recorridos.html) · [Fuentes](../target/probraw-0.4.4-rust-fuentes-7st8zw81.zip) · [Huellas](paquetes.sha256)

La consola y el escritorio funcionan sin Python en los paquetes probados. La referencia se conserva para el cotejo. El objetivo sigue abierto por las diferencias descritas aquí, las [discrepancias de interacción anteriores](../HANDOFF.md), la cobertura pendiente y la falta de una prueba nativa de macOS.

## Qué se ha corregido

Se ejecutaron los mismos 91 casos contra Python y contra los paquetes de la [revisión de selección](../seleccion/RESULTADO.md). Se corrigieron las 27 operaciones que devolvían 125 en cada plataforma. Las mismas 27 ya reproducen exactamente el resultado de Python, incluidos los errores que debe devolver una entrada inválida.

| Grupo | Casos recuperados | Comportamiento que se compara |
| --- | ---: | --- |
| Proof | 6 | Distinguir clave de otro algoritmo externa o embebida, PEM ilegible y tres codificaciones de firma inválidas. Se mantiene la comprobación estricta Ed25519. |
| Cartas | 9 | Con `ICC_ENABLE_ROTATION=1`, estimar la orientación en la imagen rectificada y proyectar los polígonos a la fotografía. Se respeta el primer máximo en caso de empate. |
| Revelado RAW | 9 | Admitir los nombres de motor de la referencia y niveles numéricos Unicode. Conservar el orden de validación y los mensajes cuando fallan varias opciones. |
| Lotes | 3 | Comprobar espacio de salida y linealidad con y sin perfil asignado, antes de exportar. |

El programa de referencia rectifica a 600 × 400 y vuelve a girar una vista vertical para puntuarla. Dos orientaciones comparten la misma puntuación. La indicación de 90 grados se reproduce tal como la calcula la referencia. La comprobación de paridad no determina si ese giro es la orientación física correcta de una carta desconocida.

## Resultado de la comparación estricta

| Evidencia | Windows x64 | Ubuntu 22.04 x64 en WSL2 |
| --- | ---: | ---: |
| [Paquetes anteriores](../seleccion/paquetes.sha256) | 60/91 | 60/91 |
| Paquetes actuales | [87/91](results/windows/actual.json) | [87/91](results/linux/actual.json) |
| Segundo juego de claves de prueba | [87/91](results/windows/repeticion.json) | [87/91](results/linux/repeticion.json) |
| Códigos de salida y salida de error | 91/91 | 91/91 |
| Éxitos y errores previstos | 40 y 51 | 38 y 53 |
| TIFF de 16 bits idénticos por serie | 19 | 19 |
| Imágenes de detección y archivos JSON dentro de los casos exactos | 13 PNG y 22 JSON | 13 PNG y 22 JSON |
| Perfil de salida reproducido | 1 | 1 |
| Escritorio, tres tamaños y tres pestañas | [36/36](results/windows/visual.json) | [36/36](results/linux/visual.json) |
| Cartas y coordenadas de parches | 13/13 | 13/13 |
| Pruebas de escritorio, consola, cartas y Proof | 105 + 48 + 5 + 6 | 106 + 48 + 5 + 6 |

Cada ejecución compara código de salida, salida estándar, errores y SHA-256 de los archivos generados, incluidos los escritos antes de fallar. El recuento incluye el TIFF de auditoría lineal y el perfil sRGB creados antes del error por falta de una clave Proof. No se modificó ninguna entrada. El segundo juego cambia siete archivos de los 24 originales de prueba, entre ellos las claves públicas, el TIFF firmado y sus documentos. Se mantienen los mismos resultados de imagen y los mismos códigos. El cambio de claves se prueba aparte de los 91 escenarios, sin sumarlo a la cifra de funciones cubiertas.

Se usó el ciclo de [Craft Anything adaptado al proyecto](../functional/INFORME.md#cobertura-de-la-interfaz-y-método) para contrastar recorridos completos y revisar los fallos frente a la [matriz de funciones](../migration/matriz.html). Las comparaciones directas conservan los bytes originales. [El análisis de diferencias](analizar.py) explica las discrepancias sin convertirlas en éxitos.

### Resultados que siguen pendientes de revisión

| Operación | Diferencia observada |
| --- | --- |
| `check-c2pa` | Python identifica su módulo y Rust la biblioteca nativa distribuida. Cambian `module_path` y `native_libraries` en el informe y la consola. |
| `export-cgats` | La única línea que cambia es `CREATED`, que incluye el instante de generación. |
| `tune-performance` al guardar | Cambia `generated_at`. Ubuntu registra también la memoria disponible en el momento de la medida. |
| `metadata` de un TIFF firmado en Windows | Cambia el orden de las claves de `parameters` en una acción C2PA. Los valores coinciden. Dos ejecuciones de Python también cambiaron ese orden. |
| `tune-performance` sin guardar en Ubuntu | Cambia `hardware.available_memory_bytes` entre los procesos. |

Las tres primeras afectan a ambas plataformas. La cuarta solo se observó en Windows y la última en Ubuntu. [Registro de Windows](results/windows/diferencias.json) y [registro de Ubuntu](results/linux/diferencias.json). La compilación de LibRaw de Ubuntu carece del paquete GPL3 que requiere AMaZE. La prueba de diagnóstico devuelve 2 en ambas implementaciones en Ubuntu. Windows dispone de AMaZE.

No se han aceptado diferencias. Las capturas estabilizadas no resuelven los [mensajes transitorios de selección](../seleccion/RESULTADO.md), la [vista al rehacer ajustes](../gradacion/RESULTADO.md), los [nombres de archivo y errores de lectura](../entradas/RESULTADO.md) ni las mediciones de tiempo, fecha y firma de las pruebas anteriores. Las pruebas sin pantalla física dejan pendientes la inspección de un monitor real, otros escritorios, el instalador Windows en un equipo limpio y [macOS](../plataformas/REPRODUCIR.md#macos).

## Rust Anything y trazabilidad

Con Rust Anything 6.0.0, Proof pasó 775 comparaciones grabadas, 48 entradas nuevas y los 20 controles de su contrato. El registro de unidad cubre 210 de 418 líneas de la referencia. También se reprodujeron los 40 casos históricos de consola y 84 de los 91 casos ampliados en cada sistema, sin delegaciones ni comodines. Los 84 forman parte de la comparación directa. Se excluyeron de la grabación repetible tres lecturas de metadatos por las fechas del sistema de archivos, el diagnóstico de C2PA, CGATS y las dos mediciones de rendimiento. Los siete conservan sus resultados directos.

Las trazas de Python se tomaron por separado con `sys.monitoring`. Se vincularon funciones de nivel superior solo si coinciden nombre, archivo y línea de definición y si el recorrido tuvo éxito. Se verificaron 28 errores por tipo, posición, texto emitido y código 2. Para la variable de rotación se exigió tanto la llamada al estimador como el aviso y los archivos de salida. En nueve informes de Windows, la ejecución dentro del repositorio identifica el commit y el directorio aislado informa `unknown`. La comparación Python/Rust fue exacta dentro de cada contexto.

| Inventario de 1.306 entradas | Windows | Ubuntu |
| --- | ---: | ---: |
| Sin acreditar en el proyecto con sus 73 grabaciones locales | 1.213 | 1.215 |
| Vínculos comprobados en el ensayo aislado de 84 casos | [135](results/windows/resultado.json) | [125](results/linux/resultado.json) |
| De esos vínculos, entradas que faltaban en el proyecto local | 76 | 69 |
| Sin cubrir en el ensayo aislado | 1.170 | 1.180 |

El ensayo se grabó en una copia separada y mantiene intactas las grabaciones locales. El archivo de fuentes excluye las claves, las carpetas temporales, los registros privados y las imágenes RAW de usuario. Los vínculos publicados son evidencia de estas ejecuciones y requieren grabaciones nuevas para volver a aplicarse.

## Comprobación reproducible

1. Extraer las [fuentes](../target/probraw-0.4.4-rust-fuentes-7st8zw81.zip). Para comprobar la entrega, situar los cuatro paquetes y el HTML en `rust/target/recorridos-7st8zw81/`, con los nombres de [paquetes.sha256](paquetes.sha256). Desde la raíz, usar Python con Pillow y las dependencias de prueba. Ejecutar por separado.

```text
python rust/verify_units.py --sources
python rust/recorridos/comprobar.py --packages
python rust/recorridos/comprobar.py --strict
```

El verificador comprueba los 879 archivos de [sources.json](sources.json), los registros conservados, la composición de los paquetes y cada pareja del HTML. La última orden devuelve 1 mientras falte acreditar la equivalencia. La comprobación del registro archivado no necesita disponer de las claves originales.

2. Para volver a compilar, seguir la [preparación por plataforma](../monitor/REPRODUCIR.md). En Windows se usó Python 3.12 y Qt 6.11.0. En Ubuntu se compiló con el SDK de Qt 6.2 y se distribuyó Qt 6.11.0. Para la prueba con NEF se requiere el original local de ensayo. En Ubuntu añadir `--bundle-qt`. Usar perfiles temporales y una ruta de sellado local. Ejecutar las sondas gráficas en serie y con `QT_QPA_PLATFORM=offscreen`, ya que comparten un ejecutable auxiliar. En la primera ejecución simultánea se detectó una colisión al reemplazarlo en Windows y una sonda equivocada en Ubuntu. Se repitieron por separado. La distribución se comprueba de forma independiente.

```text
python rust/build_local.py --standalone --nef
python rust/distribucion/ensamblar.py COMPILACION PAQUETES
python rust/distribucion/probar.py PAQUETES EXTRACCION
python rust/distribucion/regresion.py DIRECTORIO_BINARIOS PRIVADO/regresion.json
python rust/monitor/firmar.py PRIVADO/firmas
python rust/desktop/tests/layout.py
python rust/muestras/sonda.py
python rust/sesiones/esperar.py
python rust/muestras/recoger.py LAYOUT MUESTRAS PRIVADO/SISTEMA
```

Los últimos recorridos cotejan los 25 rectángulos de control y las 12 vistas por tamaño. Usar las rutas impresas por `layout.py` y `esperar.py` como `LAYOUT` y `MUESTRAS`. La prueba del DEB en dos entornos aislados comprobó los 223 archivos y enlaces instalados y los ciclos de instalación, reinstalación, retirada, instalación y purga. Se preservó el estado de paquetes del anfitrión.

3. Para cotejar la consola, sustituir `CLI` y `ANTERIOR` por las rutas de los ejecutables extraídos, `probraw.exe` en Windows y `probraw` en Ubuntu. Usar un directorio `PRIVADO` nuevo, Python 3.12 y las dependencias de la [referencia](../../pyproject.toml). Se requiere Rust Anything 6.0.0 en el PATH o mediante `--tool` en las dos últimas órdenes. En Ubuntu se enlazan ExifTool y las consultas de dpkg en un directorio privado. En Windows se usa `PATHEXT` en minúsculas en ambos procesos. Se retiran los directorios con Python de la ruta del programa Rust. El material se genera con certificados y claves temporales, con un servidor de sellado RFC 3161 limitado al equipo local.

```text
python rust/recorridos/material.py CLI PRIVADO/entrada
python rust/recorridos/comparar.py ANTERIOR PRIVADO/entrada PRIVADO/previo
python rust/recorridos/comparar.py CLI PRIVADO/entrada PRIVADO/actual
python rust/recorridos/material.py CLI PRIVADO/entrada2
python rust/recorridos/comparar.py CLI PRIVADO/entrada2 PRIVADO/repeticion
python rust/recorridos/analizar.py PRIVADO/previo PRIVADO/actual PRIVADO/diferencias.json ANTERIOR CLI --repeat PRIVADO/repeticion
python rust/recorridos/ejecutar.py CLI PRIVADO/entrada PRIVADO/ensayo
python rust/recorridos/vincular.py CLI PRIVADO/entrada PRIVADO/ensayo PRIVADO/actual
```

Cada comparación devuelve 1 si encuentra diferencias y escribe antes `direct.json`. El análisis necesita ambos directorios de ejecución. Las fechas y la memoria disponible pueden cambiar de una serie a otra. El último paso contrasta el inventario de la copia local con el de la ejecución aislada y devuelve 1 si queda cobertura pendiente. En fuentes recién extraídas faltarán las grabaciones privadas y por ello puede variar la columna de entradas adicionales. No copiar los resultados del ensayo sobre las grabaciones originales.
