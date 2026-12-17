# Cobertura funcional de ProbRAW en Windows

**Beta 0.4.4 · 17 de diciembre de 2026 · `apertura-windows-3n10u7sh`**

[Informe de migración](../../docs/MIGRACION_RUST.es.md) · [Manual](../../docs/MANUAL_USUARIO.es.md) · [Comprobación de los registros](../README.md#verificar-desde-git)

Esta matriz distingue los recorridos repetidos en la última campaña del escritorio y las pruebas de revisiones anteriores. Cada fila representa un grupo del [inventario del manual](../estado/recorridos.txt). Un mismo recorrido puede aportar evidencia a varios grupos. El número de filas no permite calcular un porcentaje de migración.

## 16 grupos con recorridos repetidos en esta compilación

Las acciones de Qt se ensayaron fuera de pantalla. Los enlaces conducen a pruebas o mediciones. Los nombres `actual`, `antes` y `python` designan esta compilación, la revisión Rust de selección rápida y la beta de referencia respectivamente.

| N.º | Grupo | Resultado observado | Qué falta comprobar |
| ---: | --- | --- | --- |
| 1 | Sesión y rutas | [Dos sesiones de lote](../apertura_windows/results/windows/actual/con_ajustes.json) conservaron el origen de la foto. | Traslado de sesiones antiguas y perfiles externos. |
| 2 | Carpetas, recientes y estadísticas | [El cambio de carpeta](../apertura_windows/results/windows/regresion/carpeta.json) anuló una orden pendiente y distinguió dos archivos homónimos. | Desconexión de unidades, recientes y recuentos en carpetas mixtas. |
| 3 | Imágenes y miniaturas | Se eligieron la primera y las últimas fotos de [512 TIFF](../apertura_windows/results/windows/regresion/grande.json) y se comprobó la recuperación tras una lectura fallida. | Respuesta con tarjetas y RAW de gran tamaño. |
| 4 | Ajustes por imagen y mochila | [Reabrir la foto](../apertura_windows/results/windows/actual/detalles.json) recuperó su nitidez. Reemplazarla con otro archivo del mismo nombre descartó la anterior. | Ajustes antiguos, cambios externos simultáneos y rutas compartidas. |
| 6 | Recetas | [Importar sRGB](../apertura_windows/results/windows/actual/importar.json) produjo el mismo ICC y las mismas muestras que abrir la imagen con esa receta. | Recetas antiguas y uso de RGB de cámara sobre imágenes procesadas. |
| 7 | Deshacer y rehacer exposición | [Sumar 1 EV](../apertura_windows/results/windows/actual/historial.json), deshacer y rehacer recuperó los dos resultados. También se cotejaron 42 estados del historial. | Secuencias largas, cambio de sesión y conflictos de guardado. |
| 8 | Pestañas y paneles | [Cuatro tamaños](../apertura_windows/results/windows/parejas.json) mantuvieron las posiciones de 25 controles frente a Rust anterior. Persisten tres diferencias geométricas por tamaño con Python. | Foco, escalado y monitores físicos. |
| 10 | Guardar vista PNG | Las 20 vistas coincidieron con el visor sRGB. Las cinco comparables con Python coincidieron byte a byte. [Mediciones](../apertura_windows/results/windows/actual/png.json). | Otras dimensiones, transparencia y gestión de pantalla. |
| 12 | Color, tono, detalle y ruido | La [curva y la exposición](../apertura_windows/results/windows/actual/curva.json) producen el mismo resultado por menú y miniatura. | Combinaciones con ruido, detalle y perfiles de entrada. |
| 18 | Consulta y aplicación del ICC | [sRGB, Adobe RGB y ProPhoto RGB](../apertura_windows/results/windows/actual/espacios.json) se asignaron conservando las muestras. | Distinguir en uso real la asignación del perfil y la conversión de color. |
| 22 | TIFF final sin carta | Las 60 entregas individuales identifican la foto elegida. En cinco entradas coinciden las tres vías de apertura antes de la firma. [Contraste](../apertura_windows/results/windows/contraste.json). | Archivos completos, nombres propuestos y nuevas cámaras. |
| 23 | Gestionar la cola | [Cancelación y reintento](../apertura_windows/results/windows/cola/cancelar.json) conservaron las entregas previas. | Repetir los cierres forzados de la revisión anterior. |
| 24 | Revelar cola y derivados | [Activar](../apertura_windows/results/windows/actual/con_ajustes.json) los ajustes entregó −1 EV. [Desactivarlos](../apertura_windows/results/windows/actual/sin.json) entregó 0 EV. La cola mixta informó de tres TIFF y dos errores antes de la reparación. | Revisar compresión, mensajes, tiempos y sesiones antiguas. |
| 25 | Protección de originales y versiones | [Sustituir el original](../apertura_windows/results/windows/actual/cambio.json) impidió guardar hasta restituirlo. | Pérdida de conexión y revocación de permisos durante la escritura. |
| 27 | Identidades y Proof | Se verificaron localmente 62 entregas. En cuatro de cinco controles, Python comunicó un fallo de color después de firmar. [Ejemplo DNG](../apertura_windows/results/windows/python/dng.json). | Historial, tiempos, rutas de ICC y confianza de la identidad externa. |
| 28 | C2PA | [Sin biblioteca de firma](../apertura_windows/results/windows/cola/sin-firma.json) se detuvo la entrega y se identificó el componente. | Cadena externa y sello de tiempo real. |

## 18 grupos pendientes de repetir o ampliar de principio a fin

Hay comprobaciones parciales recientes, como el diagnóstico de herramientas al instalar. Se conserva la clasificación original de la campaña para distinguirlas de los recorridos completos.

| N.º | Grupo y referencia | Prueba pendiente en Windows |
| ---: | --- | --- |
| 5 | [Guardar perfiles y copiar ajustes](../ajustes_windows/sonda.py) | Guardar durante el cambio de miniatura. Pegar solo nitidez en varios RAW y comprobar tras reabrir que cada uno mantiene su ICC, el resto de ajustes y su historial. |
| 9 | [Vista, zoom y comparación](../aumento/RESULTADO.md) | Medir el tiempo hasta la imagen definitiva y revisar la comparación A/B y el desplazamiento al cambiar rápidamente de RAW. |
| 11 | [Recorte y nivelado](../recorte/RESULTADO.md) | Encadenar dos recortes, giro, nivelado, cambio de ICC, reinicio y exportación. Comparar coordenadas, bordes y píxeles. |
| 13 | [Nitidez y medición MTF](../mediciones/RESULTADO.md) | Medir más cámaras con ruido y aberración cromática. Cotejar la región, el CSV, el gráfico y el TIFF. |
| 14 | [Revelado RAW y balance](../entradas/RESULTADO.md) | Ampliar a más sensores, métodos de interpolación, balances manuales y rutas Unicode. |
| 15 | [Carta, esquinas y parches](../parches/RESULTADO.md) | Contrastar detección automática y selección manual con cartas fotografiadas en condiciones difíciles. |
| 16 | [Calibración e ICC de sesión](../perfiles/RESULTADO.md) | Repetir el perfilado con originales y recetas diferentes en el mismo destino. Comprobar reutilización, fechas, informes y revelado. |
| 17 | [Intercambio CGATS](../recorridos/RESULTADO.md) | Comparar el archivo entero con tiempo real y controlado. Revisar la línea `CREATED`. |
| 19 | [Monitor e histograma](../monitor/RESULTADO.md) | Cambiar el perfil en un monitor calibrado y contrastar el histograma y la vista tras reiniciar. |
| 20 | [Gamut, muestras Lab y ΔE](../lecturas_lab/RESULTADO.md) | Cambiar la referencia, volver a un TIFF editado y cotejar muestras, coordenadas y valores guardados. |
| 21 | [Informes de calidad](../informes_qa/RESULTADO.md) | Completar el recorrido desde una carta real hasta la comparación de informes con errores, límites y datos incompletos. |
| 26 | [Metadatos](../recorridos/RESULTADO.md) | Contrastar el orden y los valores originales de las claves C2PA, las fechas y los errores con nombres especiales. |
| 29 | [Caché del visor](../cache_visible/RESULTADO.md) | Repetir generación, cancelación, limpieza y recuperación con una carpeta mixta, archivos dañados y cambios de receta. |
| 30 | [Rendimiento](../paralelismo/RESULTADO.md) | Medir lotes prolongados, límites de memoria y respuesta de la interfaz bajo carga. |
| 31 | [Herramientas](instalacion.json) | Repetir en una máquina limpia con componentes presentes, ausentes y dañados. Verificar los mensajes y códigos de salida. |
| 32 | [Configuración global e idioma](../configuracion/RESULTADO.md) | Aclarar las opciones de idioma del manual frente a la interfaz en español y comprobar persistencia y mensajes. |
| 33 | [Actualización asistida](../desktop/src/update.h) | Ensayar selección, descarga, SHA-256, cancelación y actualización en un entorno desechable cuando exista un paquete publicado. |
| 34 | [Información y salida](../reinicio/RESULTADO.md) | Comprobar información de versión, cierre con trabajo pendiente, reinicio y recuperación en un escritorio físico. |

Los [resultados anteriores](../functional/INFORME.md) se leen con su fecha y su compilación. Para cerrar una fila se debe identificar la entrada utilizada, la acción, el resultado esperado, los archivos y mensajes obtenidos, la prueba de regresión y cualquier diferencia pendiente de revisión.
