# ProbRAW 0.4.4 en Rust · Beta de Windows

**17 de diciembre de 2026.** La consola y el escritorio Qt funcionan sin intérprete Python en los recorridos verificados en Windows x64. Se instaló esta compilación para el usuario actual junto a la versión Python. La validación funcional sigue abierta. Ubuntu y macOS se han aplazado.

[Proceso y estado de la migración](../docs/MIGRACION_RUST.es.md) · [34 áreas funcionales](beta_windows/COBERTURA.md) · [Próximas comprobaciones](HANDOFF.md) · [Decisiones](DECISIONS.md) · [Manual](../docs/MANUAL_USUARIO.es.md)

## Probar la beta

En Windows, el acceso directo **ProbRAW (Rust)** abre la interfaz. El instalador local se identifica por las [huellas del paquete](apertura_windows/paquetes.sha256). La aplicación de prueba se instala en `%LOCALAPPDATA%\Programs\ProbRAW Rust`. El paquete portátil se utiliza tras extraer el ZIP completo. Esta revisión de Git contiene fuentes, instrucciones y resultados. Los binarios quedan fuera de Git.

Trabajar con copias de las fotos y de la sesión. La aplicación puede guardar ajustes junto al RAW. Comprobar la foto, las muestras y el perfil ICC además del resultado de la verificación de Proof.

## Verificar desde Git

Con Python 3.11 o posterior y las dependencias de desarrollo del proyecto, ejecutar desde la raíz del repositorio. La primera orden revisa los registros públicos, las huellas y las comparaciones de Windows. La segunda coteja las fuentes de las unidades con las registradas. La tercera contrasta el inventario histórico.

```powershell
python rust/beta_windows/verificar.py
python rust/verify_units.py --sources
python rust/estado/generar.py --check
```

Para revisar también los archivos de la instalación predeterminada y ejecutar los 40 casos de consola en directorios de prueba separados, usar las dos órdenes siguientes en Windows.

```powershell
$base = Join-Path $env:LOCALAPPDATA 'Programs\ProbRAW Rust'
python rust/beta_windows/verificar.py --instalacion $base
python rust/fixtures/check_native.py (Join-Path $base 'probraw.exe')
```

La [compilación local](#compilación-y-pruebas-locales) requiere las bibliotecas nativas. La [guía del instalador](distribucion/REPRODUCIR.md#construcción) contiene ejemplos de una revisión anterior. Hay que usar el directorio que imprima la compilación actual.

## Cambios que conviene revisar

**Abrir, ajustar y revelar.** Al abrir un TIFF, PNG o JPEG sin ajustes, la curva lineal conserva sus valores. Cambiar la exposición o la curva afecta al visor y al archivo exportado. En la cola se puede elegir si se aplican los ajustes. Si se utilizó una versión anterior, revisar los TIFF guardados desde Archivo y los lotes con exposición. Consultar el [contraste de píxeles, ICC y Proof](apertura_windows/RESULTADO.md).

**Exportar la foto seleccionada.** En Archivo, elegir Abrir imagen (Ctrl+Alt+O) o Exportar TIFF (Ctrl+Alt+S). Si la foto se está cargando, esperar al diálogo de guardado. Cambiar la selección o la carpeta cancela la petición pendiente. En entregas anteriores que se guardaran durante un cambio rápido, cotejar el original identificado en Proof con la foto que se quería revelar. Consultar el [ensayo de selección, color y firma](cambio_foto/RESULTADO.md).

**Al reabrir una cola interrumpida**, comprobar el recuento de TIFF verificados y las filas restantes antes de volver a revelar. Si falta un archivo, cambia el perfil asignado o falla la firma, revisar el resultado y su documento Proof. En sesiones de versiones anteriores puede quedar pendiente una foto que ya se exportó. Consultar el destino antes de reintentar.

**Caché del visor.** En Ajustar / Aplicar, el icono de foto prepara la imagen abierta. El icono de carpeta confirma cuántos RAW se procesarán. «Detener caché» o Esc terminan la foto en curso y conservan el trabajo. Pulsar de nuevo la carpeta para continuar. «Ver errores de caché» permite copiar las rutas y los fallos. Si se ha sustituido la foto abierta, volver a abrirla.

## Referencias de las revisiones anteriores

Los informes siguientes conservan las mediciones de cada revisión. Las rutas bajo `target/`, las capturas y sus comparadores corresponden a archivos locales. Los verificadores históricos requieren los archivos de la compilación indicada. Para esta copia de Git, usar las órdenes de [verificación pública](#verificar-desde-git). [Verificación de firmas](contraprueba_windows/RESULTADO.md) · [Caché del visor](cache_visible/RESULTADO.md) · [Recorte](recorte/RESULTADO.md) · [Pruebas de color](color_dng/RESULTADO.md) · [Formulario RAW](target/recorte-fd228owr/ProbRAW-formulario.html) · [Comparar rutas](target/recorte-fd228owr/ProbRAW-rutas.html) · [Explorador y pestañas](diseno/comparar.html) · [Conservación de archivos](reservas/archivos.html) · [Controles](target/recorte-fd228owr/ProbRAW-mandos.html) · [Lecturas](lecturas_lab/lecturas.html) · [Panel ICC](target/recorte-fd228owr/ProbRAW-calibracion.html) · [Comparador anterior](target/recorte-fd228owr/ProbRAW-comparacion.html) · [Matriz inicial](migration/matriz.html)

**Recorte y nivelado.** El TIFF conserva los límites de la segunda selección y el sentido de giro de la pantalla. Encajar mantiene el giro. El nivelado compensa la inclinación indicada. [Comparar los TIFF](recorte/comparar.html) · [Evidencia y diferencias pendientes](recorte/RESULTADO.md). Con el mismo DNG de ensayo sigue habiendo una diferencia de color entre sistemas, también en la beta.

**Zoom y cuentagotas.** En la vista 1:1, cada píxel de la foto ocupa un píxel de la pantalla aunque el escritorio esté ampliado. Se corrige la posición de la muestra al girar y al comparar imágenes. Un segundo recorte conserva las coordenadas de la imagen completa. [Comparar el detalle](pixel_real/comparar.html) · [Mediciones y límites](pixel_real/RESULTADO.md).

**Cola y lotes.** El monitor resume el último intento. «Con errores» indica que hay TIFF guardados y archivos fallidos. «Error» indica que no se entregó ninguno. Al cancelar, espere a que termine el trabajo en curso antes de cerrar. Al reabrir, compruebe los fallos y los pendientes. La cola respeta la compresión seleccionada. [Comparar los resultados](cola_interrumpida/comparar.html) · [Diferencias con Python](cola_interrumpida/RESULTADO.md#decisiones-pendientes).

**Lecturas durante el revelado.** Si cambia la exposición o el procesado, espere a que desaparezca «pendiente» antes de usar una medición. En versiones de Rust anteriores el panel podía seguir mostrando valores antiguos y el archivo adjunto a la foto podía conservarlos como válidos. Revise esas lecturas sobre el original. [Comparar las dos versiones](estado_muestras/comparar.html) · [Comprobación y diferencias con la beta](estado_muestras/RESULTADO.md#decisiones-pendientes).

**Recetas y deshacer.** Cargar o restablecer una receta conserva las muestras y permite recuperar los ajustes anteriores con Ctrl+Z. Ctrl+Y repite el cambio. Al guardar se incluyen la carta y los argumentos de Argyll visibles. Si el nombre ya existe, se crea una salida versionada. En la prueba con DNG, restablecer mantiene el perfil de edición. La receta científica explícita conserva su salida lineal y suspende el guardado en la mochila hasta recuperar la edición. [Diferencias pendientes de revisión](historial_receta/RESULTADO.md#decisiones-pendientes).

**Marcadores de Muestras.** Esta versión de prueba conserva el color elegido en la tabla o las fichas al cambiar de espacio de color y al volver a abrir la foto. Las muestras automáticas se actualizan con la imagen. Las mochilas antiguas no indican si se eligió un color a mano. Para fijarlo hay que volver a elegirlo. El nuevo campo opcional `marker_manual` y el cálculo respecto al conjunto activo [siguen en revisión](marcadores_lab/RESULTADO.md).

**Antes de editar una selección múltiple.** En versiones anteriores de Rust, retirar una toma con Ctrl+clic podía dejarla activa y guardar los ajustes en su mochila. Esta revisión vincula el visor y la edición con la foto que queda seleccionada. Si utilizó esa secuencia, revise ambas mochilas antes de exportar. [Prueba con dos DNG y capturas](archivo_visor/RESULTADO.md#riesgo-al-editar-dos-tomas).

**Identificar la toma.** En la barra del visor, sitúe el puntero sobre el nombre para leer la ruta completa. Con la etiqueta enfocada puede copiarla con Ctrl+C o «Copiar ruta». Al retirar la última selección queda visible la imagen anterior, con los ajustes y el guardado desactivados.

**Comparar la calidad de varias sesiones.** En «Perfil ICC», elegir «Comparar reportes QA…» y seleccionar dos o más JSON. La primera sesión elegida sirve de referencia. La sección «Color / calibración» muestra los estados, los extremos de la media ΔE00 de validación y el informe completo. Se puede seleccionar y copiar el texto aunque no se esté generando un ICC. Diagnóstico conserva la vista ampliada. [Ensayo con cartas DNG](informes_qa/RESULTADO.md#de-la-carta-al-informe) · [Ver el resultado en Ubuntu](informes_qa/results/linux/qa/tres.png).

**Mediciones y original.** Al guardar una medición de Nitidez o muestras de Color, el escritorio vincula la mochila al contenido del archivo mediante SHA-256. Si al reabrirlo la huella difiere, se detiene la carga. Las mochilas antiguas sin huella se pueden abrir. Antes de guardarlas de nuevo, compruebe que corresponden al original. Una huella calculada hoy solo acredita el contenido actual. [Prueba de sustitución del TIFF](teclado_raw/RESULTADO.md#identidad-del-original).

**Teclado.** Con el menú de interpolación RAW abierto, Inicio y Fin llevan a la primera y la última opción disponibles. Intro confirma y Escape conserva la selección anterior. [Pruebas con el desplegable abierto](teclado_raw/RESULTADO.md#selección-del-método-raw).

**Receta y método RAW.** Al reducir el panel, los tres botones de receta acortan sus rótulos y conservan el nombre completo al pasar el puntero. La ruta se puede editar o borrar. El desplegable indica si AMaZE está disponible. [Comparar la beta con las dos revisiones de Rust](target/recorte-fd228owr/ProbRAW-formulario.html).

**Perfiles del paquete.** Conservar la carpeta `tools/argyll/ref` junto a los programas. El escritorio y la consola localizan ahí los perfiles estándar incluso si ArgyllCMS no está en la ruta de búsqueda del sistema. Las carpetas configuradas explícitamente siguen teniendo prioridad. Con Adobe RGB se busca el perfil original antes de recurrir a ClayRGB. [Pruebas con DNG y TIFF](formulario_raw/RESULTADO.md#perfiles-y-guardado).

**Protección de archivos en consola.** Al calcular una región de nitidez, la caché debe tener un nombre distinto de la imagen y de la solicitud JSON. Al ajustar el rendimiento, guardar el informe en una ruta distinta de la política. Si hay un conflicto, el proceso devuelve 2 antes de escribir. Para usar un nombre que empieza por guion, se puede escribir `--out=-resultado.tiff`. La revisión incluye [79 casos específicos y 91 recorridos generales](consola_rutas/RESULTADO.md) por sistema, con las diferencias que requieren revisión.

**Barra de Nitidez.** La fila de siete botones usa símbolos o abreviaturas cuando falta espacio. Para consultar un nombre completo, dejar el puntero sobre el botón. Para cambiar con la rueda el tamaño del sensor o del píxel, seleccionar primero el campo. La copia y el CSV conservan la fecha de la medición. Si se cambia la escala después de medir, pulsar «Actualizar» para repetir el análisis y guardar la nueva medición. «Limpiar» quita la medida de la vista y conserva la última guardada en el archivo asociado a la fotografía. [Pruebas y capturas](barra_mtf/RESULTADO.md).

**Sesión y explorador.** El tamaño del árbol se mantiene con los nombres de carpeta largos. Si la ruta aparece abreviada, se puede consultar completa al pasar el puntero y copiar con Ctrl+C al enfocar la etiqueta o con «Copiar ruta». Sesión permite llegar a todos los campos al reducir la ventana. [Comparar la beta y las dos versiones de Rust](target/recorte-fd228owr/ProbRAW-rutas.html).

**Nitidez.** Al abrir el panel, el escritorio intenta estimar el tamaño de píxel del original y muestra de dónde procede. El valor manual tiene prioridad. Al borrarlo se puede trabajar en ciclos/píxel sin una conversión a lp/mm. Para comprobar la escala, revisar el dato de la cámara y utilizar una región a resolución real. [Mediciones, avisos y límites](sensor/RESULTADO.md).

**Volver a perfilar una sesión.** La consola admite cambios de carta, de toma de validación y de receta al repetir un perfilado. Antes de sustituir mediciones comprueba su huella. Si falta el registro local y la sesión anterior es coherente, puede guardar las nuevas mediciones en una subcarpeta numerada de trabajo. Ante conflictos con originales o cambios externos, conserva los archivos y explica el problema. [34 casos y otras 16 pruebas por sistema](reperfilado/RESULTADO.md) · [Comparación de color entre sistemas](reperfilado/RESULTADO.md#color-entre-sistemas).

**Carpetas antiguas y Ctrl+R.** El explorador vuelve a encontrar imágenes de sesiones que cambiaron de estructura. Si se pulsa Ctrl+R mientras se abre una foto, el escritorio espera a que termine la lectura. Cambiar la selección o fallar la lectura cancela esa orden. [Pruebas y diferencias respecto a la beta](rutas/RESULTADO.md) · [Comparar las tres pestañas](target/recorte-fd228owr/ProbRAW-comparacion.html).

**Muestras de color.** Los cuatro comandos de perfiles y exportación CGATS comparten la lectura de muestras. Admiten canales numéricos guardados como texto e identificadores enteros. Antes de escribir se comprueban los identificadores, los canales usados y las proporciones de píxeles. Al guardar el perfil de revelado se prepara también su receta. [Resultados de 212 pruebas y dos pruebas de conservación por sistema](parches/RESULTADO.md). Las correcciones de fallos de la beta siguen sujetas a revisión.

**Sesiones y vista previa.** El visor verifica la receta completa de decodificación al recuperar un RAW de la caché. Se corrigió el cambio de brillo al navegar, la lectura de multiplicadores guardados como texto y la indicación del balance automático. [Comparar las vistas](restauracion/comparar.html) · [Pruebas del escritorio](restauracion/RESULTADO.md) · [Cotejo anterior](cotejo/RESULTADO.md).

**Balance de blancos.** En modo de perfilado, el aviso de balance automático de LibRaw también se muestra con `auto_wb` y `libraw_auto`. Las recetas JSON y YAML admiten multiplicadores numéricos entre comillas. Para un balance fijo, indicar tres o cuatro valores positivos en orden R, G, B o R, G, B, G. Una receta RAW con un modo desconocido o multiplicadores fijos no válidos se rechaza con código 2. El [cotejo de 31 recetas y 11 lotes por sistema](restauracion/RESULTADO.md) explica las diferencias con la beta.

**Protección de entradas.** La consola comprueba los destinos de nueve órdenes antes de escribir. Si el informe, la vista previa u otra salida puede reemplazar una entrada o coincidir con otra salida, termina con el código 2 y pide elegir otra ruta. También protege las rutas reservadas para Proof en la lectura de fotografías. La consulta de metadatos de un Proof o de un JSON de muestras vuelve a funcionar en los paquetes autónomos. El [informe de pruebas](informes/RESULTADO.md) distingue los defectos reproducidos en la beta de las diferencias que quedan por revisar.

**Actualización del explorador.** «Actualizar» vuelve a leer las unidades y las ramas abiertas del árbol sin volver a cargar la foto. Si desaparece la carpeta activa, se muestra un aviso y se conserva la ruta. «Recargar» vuelve a leer la lista de imágenes. El selector y el botón comparten la fila cuando caben. Las flechas de Ajustes y Diagnóstico quedan visibles al desbordarse las pestañas. El [comparador de las tres versiones](diseno/comparar.html) muestra el explorador y las barras entre el 100 y el 200 % de escala virtual. En la serie principal coinciden 22 de 25 controles y 8 de 48 ventanas completas en cada sistema. Al repetir los [16 casos con cuatro nombres de carpeta](distribucion_ui/RESULTADO.md#prueba-con-cuatro-nombres-de-carpeta) coinciden el árbol y los cinco campos de Sesión medidos en ambos sistemas. En una repetición de Windows la beta recortó la ruta. Se conservan también esas [capturas](restauracion/RESULTADO.md#ventanas-y-controles). La zona del visor coincide en las 96 comparaciones. La revisión continúa abierta.

**Perfiles ICC.** La [prueba con caché vacía](diseno/RESULTADO.md#perfil-icc-con-caché-vacía) reprodujo el fallo de la beta en la primera carta de Ubuntu. Rust protege las muestras antes de iniciar el cálculo. En cada sistema los dos ICC independientes difieren en seis bytes de fecha y hora. Se conservan íntegros para revisión.

**Informes por lote.** La consola deja el informe más reciente en `batch_manifest.json`. Al publicar otro lote en la misma carpeta conserva el informe anterior en el primer nombre libre a partir de `batch_manifest_v002.json`. Las versiones archivadas se numeran en el orden en que se guardan. Para identificar un TIFF hay que consultar las rutas y las huellas de las entradas del informe. Si el manifiesto original es ajeno o no se puede reconocer, el programa lo conserva e informa del conflicto. Los [ensayos de concurrencia e interrupción](manifiestos/RESULTADO.md) muestran qué ocurre si varios lotes comparten un DNG o una carpeta de salida.

**Conservación de los TIFF.** En `develop`, si la salida final y la auditoría lineal coinciden, el TIFF final tiene prioridad y la auditoría recibe un nombre libre. Los dos archivos se preparan antes de publicarlos. Si otro proceso se adelanta, la consola busca otra versión. En `batch-develop`, un Proof existente también reserva su versión aunque falte el TIFF. El [comparador de archivos](reservas/archivos.html) muestra los efectos medidos en las tres versiones.

**Controles y exportación.** En los formularios que admiten desplazamiento, la rueda recorre el panel. Para cambiar un valor con la rueda, seleccionar primero el control con Tab o con un clic. El panel RAW mantiene los botones en una fila cuando caben y evita el desplazamiento horizontal en las 13 anchuras ensayadas. El [comparador actual](target/recorte-fd228owr/ProbRAW-formulario.html) conserva las capturas completas del panel visible. El historial de revelado conserva los ajustes de cada salida y omite un campo vacío que antes se añadía al exportar.

**Comprobación.** En el archivo de fuentes original, la orden `python rust/apertura_windows/comprobar.py --packages` verifica fuentes, pruebas y paquetes locales. El control `--strict` devuelve 1 por diferencias pendientes de revisión. El [informe de lotes](manifiestos/RESULTADO.md) documenta las 50 pruebas de conservación de archivos y los 96 procesos simultáneos agrupados en rondas de cuatro. La [revisión anterior](mandos/RESULTADO.md) contiene los recorridos de teclado, rueda e historial.

**Miniaturas y color.** El explorador conserva una imagen de hasta 220 píxeles sin la conversión de monitor. Al cambiar de tamaño o de perfil vuelve a calcular cada miniatura visible. Admite las cartas TIFF de gris, transparencia y orientación, además de los dos TIFF RGB de 16 bits de 8.288 × 5.520 del [ensayo de miniaturas](miniaturas/RESULTADO.md). Se corrigió la pérdida de tonos del gris de 16 bits de la beta. La primera captura puede mostrar un icono provisional. La [medición de la carga](mandos/RESULTADO.md#carga-de-la-miniatura) separa esa transición de la entrega definitiva.

**Explorador y selección.** Se puede seleccionar cualquier foto compatible, incluidas las que antes quedaban fuera de la lista a partir de 500. Al cambiar el tamaño se conserva la foto seleccionada visible o el centro de la vista. Al cambiar de carpeta la tira arranca al principio. Si desaparece un archivo mientras se cargan miniaturas, las demás conservan sus imágenes. El [ensayo de la tira](tira/RESULTADO.md) incluye dos recorridos con 5.002 archivos por sistema.

**Distribución actual.** En Ubuntu usar el DEB de esta tabla. El DEB histórico de la revisión de Muestras impedía iniciar el programa a quienes no fueran propietarios de los ejecutables. El paquete actual permite el acceso normal y conserva los datos del usuario en las pruebas. En ambos sistemas los manuales incluyen sus 13 capturas y explican que la interfaz solo admite español. Para construir los paquetes de esta fase usar [paquete.py](manual_nativo/paquete.py) según el [procedimiento actual](restauracion/RESULTADO.md#comprobación-reproducible). Los procedimientos anteriores documentan entregas históricas.

**Muestras de color.** Al cambiar el grupo de referencia o reasignar una muestra, la tabla, las fichas y la lectura activa se actualizan juntas. Se pueden eliminar varias muestras en una sola operación y recuperarlas con Deshacer. El [ensayo de Muestras](lecturas_lab/RESULTADO.md) contrasta 258 valores, 86 fichas y 49 resúmenes por sistema con cálculos independientes. Conserva la comparación con la beta para revisión.

**Motor de revelado.** Cuando el decodificador de Windows carece de matriz de cámara y se usa la calibración alternativa, la consola y el escritorio registran en cada salida qué versión de LibRaw intervino y si se reutilizó la caché. El dato queda protegido por la firma Proof. El [ensayo de color y firma](motor_raw/RESULTADO.md) documenta la comparación independiente de AMaZE, el control DNG y los cambios de informe pendientes de revisión.

**Color y calibración.** El panel adapta las etiquetas y los botones al ancho de la ventana. En los once tamaños probados se accede a todos los campos con Tab y Mayús+Tab sin desplazamiento horizontal. El [comparador de calibración](target/recorte-fd228owr/ProbRAW-calibracion.html) conserva la beta y las dos versiones de Rust usadas para validar ese ajuste. Esta corrección modifica el aspecto y requiere revisión. En cada sistema coinciden 8 de las 48 ventanas completas. El [informe](panel_icc/RESULTADO.md) conserva las diferencias directas y los resultados de teclado, ratón y exportación.

**Perfiles de rendimiento.** La entrega separa la política en uso de la recomendación solicitada. Al guardar el perfil conservador sin ajustes manuales se aplican seis hilos en los dos equipos probados. La cola de escritorio respeta el presupuesto por trabajo. El [ensayo de rendimiento](rendimiento/RESULTADO.md) documenta los resultados de la beta y los controles sobre informes, TIFF y firmas. El [comparador actual](target/recorte-fd228owr/ProbRAW-comparacion.html) incluye 96 pares de ventanas. También se verificaron [56 capturas compactas](target/recorte-fd228owr/ProbRAW-compacto.html).

**Muestras y escala.** En Diagnóstico → Muestras, los controles se reparten en filas al estrechar el panel. Tab recorre los botones de las fichas y permite salir de las tablas. «Ver» selecciona una sola lectura. Se conservan las quince columnas de cada tabla. La [comparación de Muestras](target/muestras-4v9j22ui/ProbRAW-fichas.html) recoge la versión de Rust previa a esa corrección y la que introdujo las fichas adaptables. El [informe](muestras_panel/RESULTADO.md) contrasta también el zoom de Ajustar y A/B con el tamaño de imagen dibujado.

**Corrección de color en Windows.** Para el NEF de prueba, la aplicación anterior entregaba RGB de cámara al solicitar ProPhoto lineal. El nuevo motor produce el mismo TIFF ProPhoto lineal que la referencia con LibRaw 0.22.2 en Windows y Ubuntu. Se preservan el TIFF de auditoría y el método AMaZE de Windows. El [control de color](color_nef/RESULTADO.md) separa la comparación con la beta anterior, las firmas, las diferencias debidas al perfil incrustado y los límites de la prueba con una cámara.

**Primera vista RAW.** En la apertura automática de un RAW grande el visor presenta la imagen de la cámara mientras prepara una vista editable. En el NEF de prueba se puede editar a 1800 × 1199 y pasar a 8288 × 5520 para ampliar a 1:1, medir o comparar. La exportación parte del original con la receta activa. El [informe de pruebas](color_nef/RESULTADO.md) recoge tiempos, memoria y diferencias pendientes.

**Navegación durante una lectura.** Al cambiar de foto en la tira de miniaturas se puede elegir otra mientras se procesa la primera. El visor descarta la lectura anterior y conserva la última selección. La [comparación](navegacion/RESULTADO.md) incluye la vuelta a la foto inicial, tres pulsaciones seguidas y la exportación de una selección.

**Escala 1:1.** La lupa conserva el tamaño real de la imagen cuando se modifica el espacio del visor, al cambiar de foto y al comparar antes y después. «Encajar» vuelve a ajustar la imagen a la ventana. Ampliar, reducir y la rueda vuelven al zoom manual. El [ensayo de píxel real](escala/RESULTADO.md) documenta los casos en que la versión anterior cambiaba de escala y las diferencias que subsisten con la beta.

**Barra y caché del visor.** Al estrechar el visor, las 14 herramientas siguen visibles. Con menos de 600 píxeles útiles en el tema probado, las de edición y caché pasan a una segunda fila. El porcentaje sigue la escala de la imagen al cargar, comparar y ocultar los paneles laterales. Se ha corregido un bloqueo tras preparar la caché 1:1. El [análisis de la barra](barra/RESULTADO.md) recoge las pulsaciones, las comparaciones y las diferencias pendientes.

**Pantallas de poca altura.** El escritorio admite 1280 × 700 y 1366 × 768 en las pruebas fuera de pantalla. En Sesión se puede llegar al final del formulario. En Nitidez, cuando falta altura, el gráfico y los ajustes se desplazan juntos. En Muestras se puede recorrer el panel sin comprimir los botones. La [galería de 56 capturas](target/muestras-4v9j22ui/ProbRAW-compacto.html) conserva las dimensiones originales. El [informe de acceso y diseño](altura/RESULTADO.md) distingue las pruebas a tamaño solicitado del cotejo a igual tamaño.

**Nitidez y medición MTF.** Los siete botones se reparten en filas según el ancho disponible. Al exportar se comprueba que la medición pertenezca a la foto elegida y que el CSV respete los originales. El [informe de Nitidez](panel_mtf/RESULTADO.md) detalla los ensayos con dos bordes iguales, los fallos de la beta y las diferencias pendientes de revisar.

**Guardar vista previa PNG.** El menú y Ctrl+S esperan a la foto elegida. Una segunda selección anula el guardado pendiente. Se protege el original y se comprueba el nombre final antes de reemplazar otro archivo. El [informe de pruebas](vista_png/RESULTADO.md) distingue los defectos reproducidos en la beta de los cambios pendientes de revisión. La escala 1:1 se conserva al pasar de una foto grande a una pequeña y al volver.

**Píxeles reales e histograma.** El zoom 1:1 vuelve a la imagen completa después del ajuste de color. La [comprobación independiente](transiciones/RESULTADO.md) incluye un TIFF en el que ambos programas indicaban 100 % sobre una copia reducida. Se conserva el cotejo con la beta y se distingue la corrección del error de la equivalencia literal. La [regla de revisión](RULES.md) exige contrastar los resultados con la función descrita en el manual.

**Recuperación de la sesión.** Se corrigieron los valores antiguos que aparecían al volver a abrir. El guardado automático y el manual conservan los ajustes de la foto activa. En el [ensayo de tres DNG](recuperacion/RESULTADO.md) coinciden los 26 controles en los 14 pasos de cada sistema, tres TIFF y tres informes por sistema. Se registran por separado las diferencias de fechas, firmas, tamaño de ventana al reiniciar y navegación. El [inventario consultable](recorte/cobertura.html) distingue las pruebas de cada recorrido y las entradas técnicas sin correspondencia.

**Revelado simultáneo.** Al omitir el número de trabajadores o solicitar el reparto automático, la consola aplica los límites de CPU, memoria y política guardada. Si una captura está dañada, los trabajos independientes del lote paralelo se completan y el comando comunica el error. Con un solo trabajador se detiene al fallar, como Python. Los [24 recorridos por sistema](paralelismo/RESULTADO.md) comprueban 128 TIFF y 64 firmas. Los informes firmados con reloj real mantienen diferencias.

**Consola y cartas.** Se conserva la rotación automática de la carta ColorChecker, el reconocimiento de recetas RAW y los mensajes de diagnóstico. De las 91 comparaciones directas con la beta, 86 coinciden en Windows y 87 en Ubuntu. En los dos sistemas coinciden los 91 códigos de salida y los 91 resultados de error estándar. El [informe de rendimiento](rendimiento/RESULTADO.md#resultados-de-la-consola) separa la corrección del modo conservador, los datos de instalación, los relojes y las lecturas del sistema. El [ensayo inicial](recorridos/RESULTADO.md) conserva las incidencias anteriores.

**Cambio rápido de fotografía.** Antes de la [corrección de selección](seleccion/RESULTADO.md), pulsar «Aplicar ajustes a selección» al cambiar de foto podía exportar con los ajustes de la foto previa. Si se usó ese recorrido, conservar las salidas y volver a revelarlas desde el original para cotejarlas. El informe del lote podía coincidir aunque cambiase el TIFF. En la revisión de selección coinciden los 52 TIFF y los 44 informes de los [ocho recorridos por sistema](seleccion/RESULTADO.md). Se mantienen visibles las diferencias de mensaje y duración.

**Encuadre y comparación A/B.** Se ha corregido el color de «Antes» y el detalle al arrastrar con la fotografía ampliada. En los [cuatro recorridos por sistema](encuadre/RESULTADO.md) coinciden las 218 imágenes visibles, los 162 paneles, los 16 TIFF y sus 16 informes. La comparación conserva las diferencias de duración, los mensajes, el búfer durante la carga y los documentos fechados.

**Nitidez, ruido y aberración cromática.** En el [recorrido de nitidez](detalle/RESULTADO.md) coinciden los 43 estados de los controles, los 43 paneles y los siete TIFF con sus informes en cada sistema. La foto grande recupera la resolución completa después del arrastre y cada gesto se puede deshacer de una vez. El [comparador de esa etapa](target/detalle-4zxq_5bl/ProbRAW-detalle.html) conserva los tiempos medidos y las dos ejecuciones de la vista A/B en Ubuntu, incluido un mensaje que se mantuvo visible en la primera.

**Gradación de color y tono.** [La prueba de los 19 deslizadores](gradacion/RESULTADO.md) incluye restablecer por grupos, deshacer y rehacer, cambiar de foto y exportar cuatro veces. Los cuatro TIFF de 16 bits y sus informes coinciden en cada sistema. Tras rehacer, Python muestra la vista anterior al volver a graduar. Rust actualiza la imagen que luego se exporta. La diferencia se conserva en las capturas y sigue pendiente de revisión.

**Color y contraste.** En [Ajustar / Aplicar](blanco/RESULTADO.md) se han comprobado los ocho iluminantes, el ajuste fino, el restablecimiento del color y el muestreo de zonas neutras. Con los mismos originales, el TIFF de 16 bits y el informe de selección coinciden byte a byte con Python en cada sistema. Se registran por separado las fechas, las firmas, el tiempo de ajuste y el cursor del control numérico.

**Lectura de fotografías y lotes interrumpidos.** La consola conserva los TIFF terminados antes de un error, identifica imágenes por su contenido y permite consultar información RAW sin ExifTool. En la [comparación de entradas](entradas/RESULTADO.md) coinciden 72 de 74 casos en Windows y los 74 en Ubuntu. Los 20 informes de metadatos de cada sistema coinciden byte a byte. La revisión también incluye los errores de cabecera TIFF y BigTIFF, los nombres con guion inicial y un NEF renombrado con acentos. Las diferencias de ruta, avisos y firmas siguen sometidas a revisión.

**Visor de Ajustar / Aplicar.** La rueda y los botones conservan el punto central. Los paneles A/B comparten el aumento relativo y se pueden desplazar de forma independiente. La barra espaciadora permite mover la imagen con una herramienta activa. En las [pruebas del visor](aumento/RESULTADO.md) coinciden los 80 estados y los 88 pares de imágenes. En la aplicación de Ubuntu las cifras del tiempo de ajuste son distintas en diez capturas de la ventana completa.

**Al volver a abrir la aplicación**, ProbRAW recupera la sesión, la cola y la distribución de los paneles. Si la sesión es ilegible, intenta abrir la última carpeta válida. Los [diez escenarios por plataforma](reinicio/RESULTADO.md) incluyen abrir en Rust los ajustes guardados por Python y viceversa. Las 60 vistas de arranque y los 20 archivos INI son idénticos a la referencia en estas pruebas. La hora de actualización cambia al guardar cada sesión de forma independiente.

**Límites de la entrega.** El adaptador gráfico utiliza Qt 6 y C++. La comprobación de AMaZE da resultado positivo en Windows. En Ubuntu devuelve `missing_gpl3` y código 2. El control estricto conserva las diferencias de fechas, firmas y duración. Las series que se detallan a continuación corresponden a sus respectivas compilaciones.

**Explorador y selección.** El menú contextual permite abrir la carpeta en el explorador del sistema y las rutas largas se ajustan al ancho disponible. Se ha corregido qué fotografía proporciona los ajustes al seleccionar un RAW y un TIFF. En los [siete recorridos](explorador/RESULTADO.md) coinciden los catorce TIFF, los siete informes del panel y los 99 estados. Con relojes independientes difieren los documentos firmados y fechados y el indicador de duración en 21 vistas. Coinciden las 72 vistas de escritorio en tres tamaños y las 46 comparaciones en X11.

## Pruebas de entregas anteriores

**Perfiles ICC de cámara.** Se ha corregido la asignación del ICC, su vínculo con el revelado y el regreso a ProPhoto RGB. En [cinco recorridos por sistema](monitor/RESULTADO.md#icc-de-cámara-en-una-foto-recortada) coinciden los diez TIFF y las 52 imágenes de monitor e histograma. Con tiempos reales coinciden 64 de 76 ventanas y 10 de 72 comparaciones de documentos. El comparador conserva los tiempos reales, los controles con tiempo común y dos repeticiones de Windows. Se han verificado el ZIP y el paquete de Ubuntu, incluidos [dos ciclos de instalación aislada del DEB](instalacion/README.md).

**Identidades Proof.** Se conserva la [corrección de Configuración global](configuracion/RESULTADO.md) para crear claves protegidas desde la interfaz. Las versiones Rust previas a esa corrección podían ignorar la frase al crear una identidad. Las claves existentes conservan su protección original.

Con una [fotografía abierta en el visor](monitor/RESULTADO.md#revelar-con-la-fotografía-abierta), **Ctrl+R** respeta el perfil de la toma y actualiza la vista al terminar. En Windows y Ubuntu se han cotejado el recorte, el giro, el zoom, los ajustes, la caché y la cola. Coinciden los cuatro TIFF, los cuatro informes del panel y las veinte ventanas de esta serie. La comparación con relojes reales conserva las diferencias de firma y fecha.

En **Ajustar / Aplicar**, las acciones sobre la selección y la carpeta mantienen la cola pendiente. El [recorrido de prueba](monitor/RESULTADO.md#aplicar-a-la-selección-y-a-la-carpeta) compara los ajustes actuales y un perfil activo. Coinciden los 24 TIFF nuevos y los 12 informes JSON del panel entre ambas plataformas. Se protegen las salidas existentes y se informa de los originales dañados.

La cola agrupa por perfil, da prioridad a los ajustes de cada imagen y permite revelar varias fotografías a la vez. Al cancelar, completa los trabajos iniciados y conserva los pendientes y los errores. El reintento protege las salidas anteriores. Los NEF revelados en cola conservan los ajustes y el perfil ICC de la sesión. La auditoría lineal adicional se puede activar con `PROBRAW_BATCH_AUDIT=1` en la interfaz. Se corrigió la doble aplicación de la curva de salida en imágenes ya reveladas. La [revisión de sesiones](sesiones/RESULTADO.md) describe la recuperación de carpetas, receta y perfiles, el uso de hilos en TIFF y el error de RAW ausente.

Las [pruebas de perfiles de ajuste](monitor/RESULTADO.md#perfiles-de-ajuste) recorren los cinco botones y el selector de cada panel, con dos RAW distintos. El perfil de color deja el recorte en la foto de origen. Se conservan las mediciones de destino y las dos entradas de la cola. Coinciden los cuatro TIFF de esta prueba y los 46 estados de pantalla. Con relojes independientes se mantienen diferencias en los documentos fechados y las firmas.

En la [revisión anterior](monitor/RESULTADO.md) coinciden las 290 parejas de ventanas de la regresión general a escala 1 y las 60 escrituras de TIFF de la prueba de compresión. En la comparación final de ocho DNG en serie y en paralelo coinciden los 32 TIFF de ambas plataformas. Se ha registrado un fallo de acceso compartido en una primera ejecución de Python en Windows y diferencias de orden en los avisos de progreso. En Windows también se registraron dos fallos al cerrar la referencia Python. El comparador incluye una repetición adicional con una diferencia en el orden de carpetas entre doce vistas y 150 parejas históricas con 111 diferencias. Los informes Proof de la cola coinciden al reproducir los instantes de emisión, pero difieren con relojes independientes. El control estricto sigue abierto.

La [revisión de lectura](lectura/RESULTADO.md) documenta la compatibilidad con JPEG, PNG, TIFF y RAW, la limpieza de caché y las emisiones repetidas con las mismas claves. Se mantienen pendientes la equivalencia de informes y firmas, el diagnóstico de C2PA y los ensayos físicos.

La consola permite repetir un lote sin perder los TIFF anteriores, recuperar el historial de revelado y volver a evaluar el perfil. Se comprobaron 20 repeticiones por sistema y seis pares de perfiles con ArgyllCMS sin caché. El [informe de resultados](opciones/RESULTADO.md) distingue las comparaciones directas de las realizadas con fechas comunes. El [motor MTF](mtf/src/lib.rs) incluye el ajuste automático de nitidez, los informes y la recuperación de mediciones. La verificación abarca 25 casos, 244 candidatos y 736 comparaciones de gráficas por plataforma. La [prueba del ratón](interaccion/RESULTADO.md) verifica la selección del borde en el editor, la nitidez, los errores y la persistencia. Coinciden las 43 ventanas generales en X11. En la nueva prueba de nitidez coinciden 10 de 18 vistas con hora real y 13 de 18 con hora fija. Las diferencias se localizan en el tiempo transcurrido y el mensaje de guardado. El [comparador anterior](target/probraw-comparacion-aphm8609.html) da acceso a 118 parejas de capturas, incluidas las diferencias de la primera pasada de Windows y las 43 ventanas del ensayo X11. El escritorio incorpora los siete menús originales, el historial de ajustes, el menú de miniaturas y la consulta de mediciones MTF guardadas. Se conserva el [informe de la revisión de consola](consola/RESULTADO.md). Consultar el [informe de revelado](revelado/RESULTADO.md) para el alcance real de las comprobaciones y los [resultados de firma anteriores](signing/RESULTADO.md) para la prueba de C2PA y Proof.

La [CLI](app/src/main.rs) reconoce 22 subcomandos. La revisión de argumentos y ayuda incluye 1.492 comprobaciones con el analizador Python y 32 comparaciones entre procesos por sistema. Se reconocen las opciones con espacios detrás del signo igual, los dígitos decimales Unicode y las coordenadas de esquinas de la carta. Ejecutar `python rust/restauracion/comprobar.py --packages` y `python rust/restauracion/comprobar.py --strict`. El segundo mantiene abierta la migración. En los paquetes autónomos una operación fuera de cobertura devuelve 125. El [escritorio](desktop/README.md) utiliza Rust con el adaptador C++ de Qt 6 Widgets. Las compilaciones de desarrollo sin `standalone` aún permiten contrastar las rutas antiguas con Python. El escritorio utiliza siempre `PROBRAW_NATIVE_ONLY=1`. La referencia Python y sus lanzadores se conservan durante la validación funcional y visual. La revisión actual se limita a Windows y Linux.

## Comprobaciones anteriores por componente

[Escritorio y consola del 14 de diciembre](migration/RESULTADO.md) · [Segunda revisión](functional/closure/RESULTADO.md) · [Primera revisión](functional/INFORME.md) · [Archivo anterior a la nueva migración](target/probraw-044-before-native.zip)

| Comprobación | Windows x86-64 | Ubuntu 22.04 x86-64 bajo WSL2 |
| --- | ---: | ---: |
| Grupos seleccionados de Python | 101/101 | 101/101 |
| Batería completa de Python | 559 correctas, 1 omitida | 557 correctas, 2 omitidas, 1 fallo |
| Interfaz Python sin pantalla | 275/275 | 274/275, 1 omitida |
| Reproducción de la CLI de Python | 73/73 | 73/73 |
| Reproducción de la CLI Rust sin delegación | 73/73 | 73/73 |
| Éxitos y errores esperados en esa grabación | 30 y 43 | 29 y 44 |
| Casos dirigidos de esa grabación, sin `python` en PATH | 40/40 | 40/40 |
| Ayuda y errores de argumentos | 190/190 | 190/190 |
| Pruebas Rust de integración con el NEF | 7/7 | 7/7 |
| Lectura TIFF y PNG, revelado y auditoría | 42/42 | 42/42 |
| Validación de ICC con Argyll | 19/19 | 19/19 |
| Lotes TIFF con Proof y errores | 9/9 | 9/9 |
| Escritorio Qt sin pantalla, archivos y búferes cotejados | 40/40 | 40/40 |
| Informes del inspector | 5/5 | 5/5 |
| Sesiones actuales, antiguas y nuevas, incluidos los ajustes guardados | 6/6 | 6/6 |
| Pruebas unitarias de escritorio | 11/11 | 11/11 |
| Posición y tamaño de 25 controles en tres tamaños de ventana | 75/75 | 75/75 |
| Carta sintética, búfer del monitor y búfer sRGB en tres tamaños | 6/6 | 6/6 |

Los conteos se solapan. Los 40 casos dirigidos incluyen 20 éxitos y 20 errores. Hay ejemplos sin imagen o con argumentos incompletos entre los otros 33. El conjunto permite detectar regresiones aunque no ejercita todas las funciones. El modo sin delegación controla la ejecución del intérprete. La compilación de referencia y algunos recursos binarios siguen dependiendo del entorno Python instalado.

En Linux falla [test_check_latest_release_payload](../tests/test_update.py#L29) en la referencia. La prueba ofrece un instalador `.exe` y espera que se seleccione en Linux, donde [el selector](../src/probraw/update.py#L181) lo descarta. Las omisiones corresponden a rutas de otra plataforma. La última comprobación del escritorio usa Qt 6.11.0 en Windows y Linux, con un control adicional en Qt 6.2.4 bajo WSL2. Todas las pruebas de interfaz se ejecutaron fuera de pantalla. Queda por comprobar el resultado en pantalla física. La comprobación cruzada de la primera versión de la CLI para ambos destinos de Apple es anterior a las dependencias nativas actuales.

### Pruebas adicionales

La [comparación del escritorio](desktop/tests/layout.py) abre las tres pestañas en dos procesos Qt sin pantalla. Guarda las capturas completas, las diferencias de píxeles, la posición y las dimensiones de cada control y las huellas de los dos búferes de la carta. Las imágenes de las ventanas conservan diferencias, especialmente en los paneles de herramientas. El [alcance del visor](desktop/README.md#alcance) detalla qué operaciones están disponibles.

- Las 18 unidades pasaron las 20 comprobaciones de `gate` en Windows. Se igualaron 11.942 casos de sus contratos, 11.156 correspondientes a la CLI y 786 a las sesiones del escritorio. [El resumen](units.json) distingue líneas ejecutadas, entradas adicionales, contratos y huellas de los fuentes. Trece contratos usan adaptadores de datos y cinco invocan módulos directamente. Como ejemplo, la unidad de utilidades cubre 59 de las 181 líneas de Python y Proof cubre 210 de 418. Los accesos a archivos y los algoritmos que quedan fuera del enlace tienen pruebas independientes.
- [Lectura](fixtures/check_formats.py) comprueba TIFF monocromo, RGB y RGBA intercalados en 8 o 16 bits sin signo o flotantes de 32 bits finitos, con varias tiras y cuatro tipos de compresión, además de seis variantes PNG. [Escritura](fixtures/check_raster.py) comprueba 12 TIFF con perfil incrustado y nueve transformaciones de píxeles. Estos ensayos históricos excluyen JPEG y TIFF multipágina. La [serie de entradas](imagenes/RESULTADO.md) añade JPEG de 8 bits.
- [Lotes](fixtures/check_batch.py) verifica cuatro errores, cuatro compresiones y una colisión de nombres con tres entradas. Se crea una clave efímera, se usa un ICC explícito, `--workers 1` y `--no-c2pa`. Para cada archivo la prueba comprueba que la hora real de Rust queda dentro del intervalo de ejecución y la facilita al reloj de Python. Compara los archivos completos, incluidas firmas y huellas. No cambia las salidas observadas. Esta rama no actualiza un manifiesto preexistente. Los lotes RAW, la selección automática de identidad y la firma C2PA de nuevos archivos siguen en Python.
- Para [geometría](fixtures/chart_verify.py) coincidieron 520 detecciones manuales por plataforma. [Metadatos](fixtures/metadata_verify.py) tuvo 25 coincidencias y dos casos de derivación previa a la escritura por entorno. En la revisión de firma se admite el informe completo aunque el SDK cambie el orden de las claves. Se mantiene la derivación de la consulta de metadatos C2PA en JSON. [Verificación C2PA](fixtures/c2pa_verify.py) tuvo 23 comparaciones en Windows y 22 en Linux, incluidas firmas locales sin servicio de sellado. Se deshabilitó el acceso remoto desde el lector.
- [Creación de perfiles](fixtures/builder_verify.py) verificó 11 casos por plataforma, incluidos intercambios de caché. [Dos ejecuciones independientes](fixtures/builder_variance.py) de Argyll desde el original pueden dar ICC con bytes distintos por las fechas de creación. Esa variación queda abierta. [Validación](fixtures/profile_check.py) incluye 17 informes completos y dos errores.
- [Escritorio](desktop/tests/verify.py) compara por cada entrada dos búferes de imagen, la receta y el TIFF. Incluye tamaño impar, ruta Unicode, PNG, varias compresiones y el NEF completo con dos balances. [Inspector](desktop/tests/inspector.py) compara dos diagnósticos Proof con Python y tres informes con la CLI nativa. En Windows se repone la hora de acceso en la copia temporal del TIFF antes de la segunda consulta de ExifTool, para que ambas consultas reciban el mismo dato. Los informes se cotejan sin editar.
- Las [sesiones](desktop/tests/sessions.py) se comparan byte a byte con el escritor de referencia y se vuelven a abrir con Python. Se comprobaron la conservación de perfiles y el estado, los nombres en Unicode y las carpetas del formato antiguo. En [la prueba de reversión](fixtures/check_release.py) se fuerza la ruta de retorno de los 22 comandos, se comprueban los registros y se verifica que el modo nativo rechace el retorno solicitado.
- La medida de rendimiento de `bench` se limita a las funciones enlazadas y, en su caso, al cruce PyO3. No se ha acreditado una ganancia general de velocidad. Las limitaciones de medición con rutas están descritas en [QA](qa-rs/README.md) y [Proof](proof-rs/README.md).

### Qué se ha registrado

Se siguió [el método de Rust Anything 6.0.0](https://github.com/erkamyaman/rust-anything/blob/main/docs/whole-apps.md). El análisis completo está en [analysis.md](analysis.md). Se generó la entrada mediante `app front-door` con los 22 subcomandos de [cli.py](../src/probraw/cli.py). Se mantuvo el nombre de prueba `probraw-local`.

- Se ejecutó dos veces cada caso de referencia. La herramienta extrajo 33 ejemplos. Algunos son fragmentos de documentación, invocaciones incompletas o acciones con archivos ausentes. Se añadieron [40 casos dirigidos](fixtures/cli.jsonl). Esta pasada acotada usó `--no-traps`. Las mutaciones de argumentos de la aplicación siguen pendientes. Las comprobaciones de cada unidad incluyen entradas adicionales generadas por la herramienta.
- Se comparan salida estándar, errores, estado y archivos con `ICC_DETERMINISTIC=1`. En los dos ejemplos de `proof-keygen`, Rust Anything aplica comodines a los valores aleatorios de la salida y los PEM. [verify.py](verify.py) rechaza otros campos variables. Comprueba cuatro parejas temporales Ed25519 con y sin contraseña, carga los PEM, verifica firmas y coteja la huella pública y la salida completa. La identidad de claves aleatorias entre ejecuciones no se puede demostrar.
- La grabación local se conserva en `app-cases/`, excluida de Git por las rutas de la máquina y los ejemplos de claves. [windows.json](fixtures/windows.json) y [linux.json](fixtures/linux.json) contienen las huellas de los 40 casos dirigidos por entorno. El verificador exige la misma cobertura y las mismas huellas antes de reproducirlos. Los ejemplos restantes dependen del equipo y se capturan localmente.
- Los casos `linear`, `gamma`, `exposure`, `srgb`, `negative-ev` y `manual-chart` usan deliberadamente en la repetición el nombre sin carpeta, que provoca un error de archivo ausente. Se conservaron al descubrir el error de ruta en la primera captura. Los casos con prefijo `tiff-` abren la [imagen correcta](fixtures/images/ramp.tiff). La verificación exige su éxito.
- La [rampa RGB de 16 bits](fixtures/make_ramp.py) contiene 24 × 16 píxeles. Permite distinguir el TIFF lineal de los cambios de exposición y curva. La [prueba Rust](app/tests/contract.rs) verifica bytes, conservación de la auditoría, versionado, saturación de neutros, carta manual y rutas con tildes. Los TIFF que ya había en `testdata` comparten el mismo contenido.
- El NEF de prueba se reveló con [la receta científica](../testdata/recipes/scientific_recipe.yml). El TIFF y su auditoría son RGB de 8.288 × 5.520, 16 bits por canal, SHA-256 `8fda6121e46938ee5b71f464db286d7260f9ab06f7c8254ddc8acffebcb2df5d`. Los 137.249.280 valores de canal coincidieron entre Windows y Linux en este ensayo. La prueba comprueba también las huellas del NEF y la receta.

### Diferencias de la referencia original

Se compara cada versión con su propio original. Un cambio en la referencia detiene la verificación. El inventario corresponde al entorno de referencia de cada compilación. Véase la [decisión de dependencias](DECISIONS.md#adr-005-inventario-y-dependencias).

| Componente | Windows | Ubuntu bajo WSL2 |
| --- | --- | --- |
| Python | 3.12.4 | 3.12.12 |
| Motor | LibRaw 0.18.7 de rawpy-demosaic 0.10.1 y LibRaw 0.22.2 para la corrección de color | rawpy 0.28.0 y LibRaw 0.22.2 |
| `check-amaze` | Disponible | Sin el paquete de demosaico GPL3, código 2 |
| NumPy, tifffile | 2.4.6 y 2026.5.15 | 2.4.6 y 2026.5.15 |
| imagecodecs | 2026.5.10 | 2026.11.11 |

En `neutrals-0`, `neutrals-1` y `neutral-options-first` hay diferencias en los últimos decimales de `density_error_log10`. También varían rutas, versiones y texto de ayuda de argparse. En `roi-worker` coincidieron las matrices de imagen y metadatos, pero difieren los bytes del NPZ. No se ha aplicado redondeo ni se han autorizado excepciones.

[La prueba del escritor TIFF](fixtures/reference_tiff.py) compara con [huellas fijas](fixtures/tiff.json) los archivos, las muestras decodificadas y la cuantización en torno al umbral de cuatro millones de valores. Comprueba además la conservación de bytes de una etiqueta ICC de prueba y [66 entradas de compresión](fixtures/compression.jsonl), incluidos 26 errores. Ambos sistemas produjeron los mismos resultados.

| TIFF de la rampa con etiqueta ICC | Bits por muestra | Valores distintos de los 1.152 de entrada cuantizados |
| --- | ---: | ---: |
| RGB sin compresión, ZIP, LZW y Zstd | 16 | 0 en cada modalidad |
| JPEG en YCbCr | 12 | 1.137 |

El JPEG del original se decodifica como `uint16`. Su profundidad efectiva y sus píxeles se comprueban por separado. Conservar esta evidencia permite detectar cambios de comportamiento en el futuro.


## Compilación y pruebas locales

Usar la raíz del repositorio, un entorno de Python con las dependencias de ProbRAW, Cargo 1.97 con rustfmt y Clippy, CMake, Ninja, NASM para libjpeg-turbo en x64, ExifTool, ArgyllCMS con perfiles de referencia y Qt 6 Widgets. Rust Anything 6.0.0 está en `tmp/ra/bin` en este equipo. Para instalar únicamente la herramienta en una copia nueva se puede ejecutar `cargo install --root tmp/ra --locked --version 6.0.0 rust-anything`.

```powershell
$env:RUSTUP_TOOLCHAIN = "1.97.0-x86_64-pc-windows-gnu"
$env:QMAKE = "G:\Qt\6.11.0\mingw_64\bin\qmake.exe"
$env:PROBRAW_QT_COMPILER = "G:\Qt\Tools\mingw1310_64\bin"
$env:Path = "$PWD\.venv\Scripts;$PWD\tmp\ra\bin;$env:Path"
$env:PYTHONPATH = "$PWD\src"
$env:PYO3_PYTHON = "$PWD\.venv\Scripts\python.exe"
$env:PYTHONUTF8 = "1"
$env:Path = "$env:PROBRAW_QT_COMPILER;$env:Path"
python rust/build_native_deps.py
python rust/verify_units.py --sources
python rust/build_local.py --standalone
```

En Ubuntu añadir `--bundle-qt` a la compilación autónoma. El ZIP de fuentes contiene las grabaciones de consola y el generador de una carta DNG. La comprobación exige que el TIFF revelado coincida byte a byte con la referencia. Para ampliar el ensayo con la fotografía NEF original, disponible por separado, añadir `--nef`. [Reproducir desde las fuentes](informes_qa/RESULTADO.md#compilación-desde-el-zip).

Para la batería opcional con el NEF, ejecutar `python rust/verify.py --native-only --nef`. En una copia nueva, revisar las órdenes de ejemplo de la documentación antes de permitir que la herramienta las ejecute y añadir `--record` a la primera invocación de `verify.py`. Se rechaza sobrescribir grabaciones. El programa verifica los hashes de referencia de Windows o Linux. Un cambio de dependencias, ruta o versión puede alterar los resultados. Para incluir toda la batería original, añadir `--full-python`. Se detiene si falla una prueba. Ejecutar `verify_units.py` sin argumentos para revisar los registros locales de las unidades y `--sources` para cotejar únicamente los fuentes Rust del resumen. [Guía de continuación](HANDOFF.md).

En Linux se usaron las dependencias [del proyecto](../pyproject.toml) con `dev`, `gui` y `c2pa`, OpenCV 4.13.0.92, colour-science 0.4.7, PySide6 6.11.0, `argyll` y `argyll-ref` 2.2.0. Activar el entorno y usar las mismas órdenes Python con `QMAKE` apuntando a qmake6. En WSL se utilizó un SDK Qt privado, con `LD_LIBRARY_PATH` y `QT_PLUGIN_PATH` de ese SDK.

`build_local.py` deja un directorio nuevo bajo `rust/target/` e imprime la ruta tras verificar ambos binarios. El fichero `SHA256SUMS` contiene las huellas de los archivos de esa carpeta. Son compilaciones para el equipo en que se crearon. Windows incluye las bibliotecas de Qt y los complementos necesarios para las pruebas. La CLI obtiene en la compilación rutas concretas de LibRaw y OpenBLAS. Los paquetes actuales incluyen su SDK nativo C2PA con verificación de huella. Para distribuir una prueba local usar la compilación con `--standalone` y el [ensamblador](distribucion/REPRODUCIR.md). Este verifica las bibliotecas, añade las herramientas y restaura los nombres públicos.

En la compilación de Windows, el enlazador MinGW emitió avisos sobre la sección `.drectve` y Perl sobre la configuración regional. Ninguno impidió superar la verificación. Las sesiones no activan automáticamente todos los ajustes del programa de referencia. La identidad de firma incluida en un documento Proof no basta para atribuirlo a una persona.

En una compilación de desarrollo, para la vuelta al original, preparar `python -m probraw` en el mismo entorno y usar `RUST_ANYTHING_MODE=old` o un interruptor de [unidad](app/rust-anything.json). Desactivar `PROBRAW_NATIVE_ONLY` para permitir el retorno. Las delegaciones se anotan con el nombre del comando sin rutas ni contraseñas.

## Condición de retirada

`rust-anything obligations . --check` mantiene bloqueada la retirada. Véase [el recuento y las prioridades](HANDOFF.md). No se han autorizado diferencias, exenciones ni cierres manuales. Los instaladores de producción y los lanzadores actuales siguen intactos.
