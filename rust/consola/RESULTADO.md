# ProbRAW 0.4.4 · Consola y escritorio en Rust

15 de diciembre de 2026 · [Comparador de las interfaces](../target/probraw-comparacion-v_nbmmgr.html) · [Reproducción](REPRODUCIR.md) · [Matriz de funciones](../migration/matriz.html) · [Continuación](../HANDOFF.md)

**La migración sigue en validación.** Las dos compilaciones autónomas procesan las operaciones ensayadas sin delegar en Python. En las tres pestañas principales, los paneles de ajustes, el comparador A/B, la curva y las vistas Lab coinciden las 72 capturas tomadas con Qt 6.11.0 en modo sin pantalla. El control de equivalencia estricta sigue devolviendo 1. Se conserva la referencia de Python y la instalación existente.

| Paquete local | Uso |
| --- | --- |
| [Windows x64](../target/probraw-0.4.4-rust-windows-x64-v_nbmmgr.zip) | Extraer todo en una carpeta nueva. `probraw-desktop.exe` abre la interfaz y `probraw-local.exe` ejecuta la consola. Incluye Qt. |
| [Ubuntu x64 bajo WSL2](../target/probraw-0.4.4-rust-wsl2-linux-x64-sxb8478c.tar.gz) | Conservar las bibliotecas junto a `probraw-desktop` y `probraw-local`. Necesita Qt 6 y sus complementos. Para reproducir la comparación usar Qt 6.11.0. |
| [Código y resultados](../target/probraw-0.4.4-rust-fuentes-v_nbmmgr.zip) | [SHA-256 de los fuentes](../target/probraw-0.4.4-rust-fuentes-v_nbmmgr.zip.sha256) y [huellas de los dos paquetes y del comparador](paquetes.sha256). |

La lógica de la consola y del escritorio utiliza Rust. El adaptador gráfico utiliza C++ con Qt 6 Widgets. Las funciones que lo requieren siguen utilizando ExifTool o ArgyllCMS. Python interviene en la compilación, la referencia y las pruebas. No se han instalado ni publicado los paquetes.

## Errores, ayuda y argumentos

Las 22 órdenes utilizan las mismas definiciones para comprobar las opciones antes de efectuar su trabajo. La compilación guarda en el ejecutable las reglas de la referencia y la ayuda formateada. Al ejecutar se elige la disposición según `COLUMNS`, con 80 columnas por defecto. Se conservan las diferencias entre versiones de argparse al decidir el orden de los errores ambiguos, tratar el separador `--` y leer coordenadas negativas. Se comparó Python 3.12.4 en Windows y 3.12.12 en Linux.

| Comprobación | Windows | Ubuntu en WSL2 |
| --- | ---: | ---: |
| Invocaciones diferentes con la compilación anterior | [257/546](results/windows/previous.json) | [236/546](results/linux/previous.json) |
| De ellas, retornos internos con código 125 | 233 | 233 |
| Mismas invocaciones tras la corrección | 546/546 | 546/546 |
| Ayuda y error en seis anchos más | 276/276 | 276/276 |
| Comparaciones exactas con el analizador Python | [822/822](results/windows/arguments.json) | [822/822](results/linux/arguments.json) |
| Parejas de procesos completos con los nuevos argumentos | [20/20](results/windows/processes.json) | [20/20](results/linux/processes.json) |

La primera serie compara el código de salida y las huellas SHA-256 de las dos salidas de texto. Se incluyen abreviaturas válidas, opciones ambiguas, números negativos, valores unidos mediante `=`, esquinas incompletas, parámetros desconocidos y el separador de nombres de archivo. El segundo ensayo ejecuta los dos programas completos en carpetas separadas. Comprueba 11 éxitos y nueve errores previstos, los archivos producidos y la conservación de cada entrada. Se verifican el TIFF y la auditoría lineal, los informes QA, la detección manual, las muestras y el rechazo de una calibración con parches saturados. La prueba cubre los casos enumerados. El código 125 sigue reservado para la ruta de referencia deshabilitada y para operaciones o dependencias no disponibles.

## Pruebas sobre los paquetes

| Recorrido | Windows | Ubuntu en WSL2 |
| --- | ---: | ---: |
| Consola, 20 éxitos y 20 errores | [40/40](results/windows/exercise.json) | [40/40](results/linux/exercise.json) |
| DNG, controles de cámara y método inválido | [19/19](results/windows/camera.json) | [19/19](results/linux/camera.json) |
| Balance del mismo NEF a resolución completa | [3/3](results/windows/balance.json) | [3/3](results/linux/balance.json) |
| Lotes del editor con los ajustes activados y desactivados | [2/2](results/windows/batch.json) | [2/2](results/linux/batch.json) |
| Caché, lectura en las dos direcciones | [14/14](results/windows/cross.json) | [14/14](results/linux/cross.json) |
| Caché y lotes, comparación directa de todos los archivos y mensajes | [9/19](results/windows/cache.json) | [12/19](results/linux/cache.json) |
| Lotes válidos con hora compartida | 8/8 | 8/8 |
| Perfilado, comparación directa | [0/12](results/windows/profiles.json) | [6/12](results/linux/profiles.json) |
| Perfilado con hora y caché de ArgyllCMS compartidas | 12/12 | 12/12 |
| ICC generados por separado, píxeles idénticos de los TIFF | [3/3](results/windows/icc.json) | [3/3](results/linux/icc.json) |
| ICC generados por separado, archivos TIFF idénticos | 0/3 | 0/3 |
| Firma y comprobaciones de alteración en la primera serie | [46/54](results/windows/cases.json) | [54/54](results/linux/cases.json) |
| Escenarios completos de firma idénticos en la primera serie | 8/20 | 10/20 |
| Capturas completas a escala 1 con Qt 6.11.0 | [36/36](results/windows/visual.json) | [36/36](results/linux/visual.json) |

La serie anterior de diagnóstico y ayuda pasó 190 de 190 comparaciones en cada sistema. Parte de sus casos están también en la nueva matriz. En cada sistema pasaron 27 pruebas unitarias de la consola, ocho de integración ordinarias y el contrato NEF por separado. El TIFF final y el de auditoría de este último tienen la misma huella de referencia. Se verificaron también los 32 archivos de edición, cinco informes del inspector y seis sesiones. La compilación se comprobó con el intérprete ausente de la ruta para el revelado y también con el intérprete disponible al forzar el retorno deshabilitado. Los controles de formato y Clippy de la consola pasaron.

## Diferencias pendientes de revisión

- **Revelado y caché.** La referencia de Windows no abre `niño 1.dng` y Rust sí. La limpieza de Rust solo retira archivos con nombre y subcarpeta de caché válidos para proteger otros archivos NumPy. Los detalles de reutilización, el límite de integridad del formato y los resultados con varios trabajadores están en el [informe de revelado](../revelado/RESULTADO.md#caché-de-demosaico-y-perfilado).
- **Perfiles y firmas.** Al generar cada perfil desde cero, todas las diferencias del ICC de estas muestras corresponden a fechas de cabecera y de la tabla de medidas. Cambian entre cinco y ocho bytes en las seis comparaciones directas. Las huellas del contenido anterior y posterior al ICC incrustado y las de los valores RGB de 16 bits coinciden. El TIFF completo, las huellas derivadas y las firmas conservan las diferencias. Persisten también avisos de Colour en Windows.
- **Lote paralelo.** En Windows la referencia falló al acceder al perfil sRGB en la primera serie. Las tres primeras repeticiones devolvieron un error de acceso a un archivo en uso. La cuarta completó las ocho comprobaciones restantes. Los [cinco intentos](results/windows/attempts.json) se conservan por separado. Continúan pendientes las diferencias registradas en [credenciales y firma](../revelado/RESULTADO.md#firma-y-credenciales), incluido el mensaje ASN.1 intermitente.
- **Diseño e interacción.** Se cotejaron 25 controles y dos búferes RGB por tamaño. Siete capturas por tamaño proceden del escritorio de distribución y cinco de una copia instrumentada. A 1366 × 768 se alcanzó la altura mínima de 890 en Windows y 858 en Linux en ambos programas. Quedan la prueba en monitor, la latencia, la revisión de las diferencias de interacción y la comprobación de otras versiones de Qt. En la [prueba anterior](../revelado/RESULTADO.md) el escritorio de Linux con Qt 6.2.4 difería de la referencia con Qt 6.11.0 en las 36 vistas.
- **Cobertura.** Rust Anything mantiene [1.288 entradas en Windows](results/windows/obligations.json) y [1.289 en Linux](results/linux/obligations.json) sin cobertura reconocida. Incluye herramientas y catálogos de traducción. No se aplicaron exenciones. Craft Anything se ha aplicado siguiendo el recorrido desde la entrada hasta la salida y el estado de la interfaz. Siguen pendientes funciones de la matriz, Linux de escritorio, macOS y los instaladores. Ninguna discrepancia se considera aceptada.
