# Decisiones de migración

## ADR-001 Alcance

Alcance confirmado por el usuario el 14 de diciembre de 2026.

Trasladar el motor, los 22 comandos y el escritorio de ProbRAW a Rust sin perder funciones, formatos ni compatibilidad en Windows, Linux y macOS. Conservar Python como referencia temporal.

La evaluación de la tecnología de escritorio se recoge en ADR-004.

## ADR-002 Equivalencia

Equivalencia estricta confirmada por el usuario el 14 de diciembre de 2026.

Comparar exactamente salida, errores, código de retorno, presencia de archivos, nombres, bytes y efectos de cada ejecución. Comprobar en paralelo los datos del TIFF y los hashes completos. No modificar etiquetas de autoría ni identificar componentes Python como ejecutados por Rust para forzar una coincidencia. Las divergencias de procedencia, formato o aritmética se presentan para revisión antes de admitir cualquier excepción.

En la referencia local, las dos invocaciones de generación de claves producen valores variables que Rust Anything detectó automáticamente. Se comprueban mediante cuatro parejas efímeras, firma, verificación y comparación de la salida con su huella pública. No se han autorizado excepciones, tolerancias, cierres manuales ni declaraciones de cobertura.

El mismo original genera distintas salidas según las bibliotecas y la plataforma. [Las mediciones](README.md#diferencias-de-la-referencia-original) conservan cada referencia por separado. La comparación exigida es contra el original en el mismo entorno. El hallazgo de JPEG de 12 bits en el TIFF del original queda registrado para revisión antes de cambiar su comportamiento.

## ADR-003 Primera unidad

El usuario pidió completar el plan el 14 de diciembre de 2026. Se aprueba el orden de trabajo y el carácter temporal de los enlaces.

Comenzar por `core`, separando las funciones de datos de las llamadas al sistema y cubriendo las matrices NumPy a través de operaciones de archivo verificables. Usar PyO3 temporalmente (`--end-state scaffold`). Mantener la aplicación Python utilizable, comparar cada unidad antes de conectarla y reservar el cambio de instalación para una decisión posterior.

El inventario inicial identifica 17 de 44 exportaciones de `core` compatibles con el enlace automático. Antes de conectar una orden completa deberán quedar cubiertos los tipos no representables, las funciones que consultan el entorno y los efectos en disco. El mapa de progreso debe conservar los huecos de cobertura.

## ADR-004 Escritorio

Decisión técnica provisional del 14 de diciembre de 2026. El estado, el revelado, el historial y la coordinación de tareas se implementan en Rust. El adaptador CXX usa Qt 6 Widgets en C++ para mantener los controles y recursos Qt. El editor utiliza el ejecutable vecino para decodificar NEF y para exportar, con `PROBRAW_NATIVE_ONLY=1`. Se conserva el original y se propone otra ruta de salida si la anterior está ocupada. La comprobación sin pantalla no acredita la apariencia, la fidelidad del monitor ni la paridad funcional del escritorio.

## ADR-005 Inventario y dependencias

La compilación local obtiene de [reference_env.py](app/reference_env.py) el inventario del entorno original, las definiciones de argparse y sus textos de ayuda, la estructura de cabecera TIFF y las rutas de las bibliotecas nativas. Usa la API C de LibRaw y del SDK C2PA, OpenBLAS para las proyecciones y cálculos de perfiles, ExifTool para leer metadatos y ArgyllCMS para construir o comprobar perfiles. Se conserva la línea de comandos Python como referencia temporal. El informe de dependencias describe ese entorno de compatibilidad. Las cadenas históricas del TIFF y las trazas de revelado no son una certificación independiente de qué binarios intervinieron. No usar estas compilaciones en producción pericial hasta acordar y verificar la atribución de cada componente.

Los enlaces PyO3 sirven para comparar las funciones registradas. Los ejecutables de prueba no importan la biblioteca de Python. El inventario todavía depende de la instalación de referencia para compilar y localizar algunas bibliotecas. Se requiere empaquetar y probar las versiones, licencias, recursos y rutas por plataforma antes de considerar una distribución autónoma.

## ADR-006 Retorno y evidencia

Se conserva el retorno al original de Rust Anything para invocaciones pendientes. El modo estricto de pruebas devuelve 125 cuando el caso exigiría ese retorno. No se modifica el original ni se publica un instalador. Las entradas que necesitan claves usan material efímero en los ensayos y el registro de delegación no recibe argumentos sensibles.

Se comparan las dos implementaciones bajo sus mismas condiciones de entrada. Para probar datos firmados con fecha se aporta al reloj de la referencia el instante observado en la ejecución nativa, previa comprobación del intervalo. Se registra la variación de dos perfiles ICC generados sin caché y del orden de ciertas claves C2PA. No se descartan campos de salida. Toda aceptación de diferencias requiere decisión expresa del usuario.

## ADR-007 Distribución del escritorio y color de pantalla

El usuario pidió conservar el aspecto de la aplicación. La ventana de referencia arranca en Sesión y mantiene Ajustar / Aplicar y Cola de Revelado como pestañas principales. Se reproducen esos contenedores, su paleta, los separadores y los iconos con Qt Widgets. Los ajustes de ventana del ejecutable de prueba se guardan por separado de Python.

El visor conserva por separado los valores de la receta, el RGB de pantalla y el sRGB para análisis. La reducción a ocho bits de la vista previa de un TIFF RGB de 16 bits sigue el camino de Pillow en la referencia. LittleCMS convierte con intención colorimétrica relativa. Esta reducción y la transformación al monitor no se utilizan para escribir el TIFF.

Se comprueba la geometría de controles concretos y la igualdad de ambos búferes con la carta de prueba. También se guardan las diferencias de las ventanas completas. La coincidencia de los valores RGB de esa imagen no acredita la equivalencia de todas las operaciones ni del monitor físico.
