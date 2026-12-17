# ProbRAW de escritorio en Rust

Esta fase cubre Windows y Linux. La validación de macOS se retoma en otra fase.

La [revisión actual](../escala/RESULTADO.md) incluye [comparaciones a escala real de las tres pestañas y las cartas](../target/escala-ddl3s9o/ProbRAW-escala.html) y una [guía de compilación](../monitor/REPRODUCIR.md). En el paquete, `probraw-ui` utiliza la consola `probraw` de la misma carpeta y encuentra las herramientas de consulta de perfiles junto a los ejecutables. Los paquetes autónomos requieren la consola, las bibliotecas y los complementos que los acompañan. Se conserva el lanzador anterior.

En [1:1](../escala/RESULTADO.md), cada panel aplica escala absoluta a la cuadrícula de la imagen activa. Rust calcula el aumento relativo equivalente por separado en cada lado de A/B. El zoom manual sigue compensando el encaje y mantiene sus límites habituales. Si la imagen a tamaño real queda fuera de esos límites, se amplía el extremo afectado para que los controles conserven su dirección.

La [distribución de herramientas](src/viewport.rs) reserva el ancho de los iconos y del porcentaje. El adaptador Qt usa los mismos botones en ambas filas, conserva el orden de Tab y recupera una sola fila al ensanchar la ventana. El indicador de zoom se actualiza al cambiar el encaje. Las dos acciones de caché activan la consulta periódica del resultado hasta que el trabajo termina, también si hay errores.

En ventanas bajas, Tab recorre los campos y desplaza los formularios de Sesión, Nitidez y Muestras hasta el control activo. Las gráficas de Nitidez permanecen fijas si hay altura suficiente. Sin una geometría recuperable, el escritorio solicita empezar maximizado si los 1800 × 1020 iniciales exceden el espacio disponible. Véanse las [capturas de ventanas compactas](../target/escala-ddl3s9o/ProbRAW-compacto.html). Los valores de tamaño mínimo de las pruebas históricas del final de esta página corresponden a las versiones anteriores.

En Nitidez, pulsar «Seleccionar borde» y arrastrar un rectángulo sobre un borde inclinado a escala 1:1. «Copiar datos» lleva el resumen y las curvas al portapapeles. «Exportar CSV» propone un archivo con el nombre de la foto en la carpeta de trabajo de la sesión. Al cambiar de foto se comprueba el origen de la medición. La [prueba del panel](../panel_mtf/RESULTADO.md) explica el ajuste de las filas y qué diferencias siguen en revisión.

Ctrl+S abre «Guardar vista previa PNG» para la selección activa. La salida contiene el RGB de la vista sRGB antes de la transformación del monitor, el giro y el recorte de pantalla. Para obtener el derivado revelado se utiliza la exportación TIFF. Se conserva la carpeta de derivados de la sesión. La [comprobación de guardado](../vista_png/RESULTADO.md) incluye extensiones, nombres Unicode, archivos existentes y cambios rápidos de selección.

Al solicitar el zoom 1:1 tras un ajuste, el visor recupera las dimensiones de la fotografía antes de calcular el aumento. Los histogramas completos y la escala se comprueban por separado. La [prueba del TIFF de anchura impar](../transiciones/RESULTADO.md) verifica el encuadre y los testigos de recorte mediante los píxeles de la propia foto.

Al guardar y reabrir, la receta y los controles visibles corresponden a la misma foto, incluso antes de finalizar la carga de la miniatura. El guardado automático actualiza la sesión cuando consigue escribir la mochila RAW. La [prueba de recuperación](../recuperacion/RESULTADO.md) distingue los ajustes restaurados de los tiempos y el tamaño de la ventana. El [estado funcional](../estado/cobertura.html) recoge las comprobaciones pendientes por grupo.

La consola y el escritorio comparten la lectura de la [memoria disponible](../shared/worker_memory.rs). La cola conserva su estimación previa al revelado. La consola tiene la lista completa de archivos y ajusta la estimación al tamaño, al método de interpolación y a la caché. Los hilos de compresión asignados por imagen forman parte de Proof.

Al cambiar de foto, [el editor](src/editor/selection.rs) vincula los controles y perfiles al archivo seleccionado. Mientras la aplicación prepara la imagen, [el revelado directo](src/editor/batch/direct.rs) ya utiliza los valores de ese archivo. La [prueba de selección](../seleccion/probar.py) incluye arrastres, selección múltiple y exportaciones a 0, 75, 140 y 500 ms. Comprueba los TIFF, el informe, la cola y la vista de cada paso.

En [la vista ampliada](src/viewport.inc) la posición y el aumento determinan la región solicitada al [editor](src/editor/tone_histogram.rs). El [ensayo a escala real](../encuadre/color.py) comprueba el movimiento de los dos visores, la representación de «Antes», los ajustes durante el arrastre y los TIFF al cambiar de archivo. El [lector de capturas](../encuadre/paneles.py) contrasta las fotografías de los dos programas píxel a píxel.

El [módulo de nitidez](src/adjustments/detail.rs) comparte los cálculos de enfoque, reducción de ruido y corrección lateral entre la vista y el revelado. El [recorrido de interfaz](../detalle/color.py) comprueba los seis controles, la preferencia de precisión, el historial del arrastre y el regreso a resolución completa. La [prueba numérica](../detalle/precision.py) compara con Python todas las posiciones de cada control.

«Restablecer gradacion» recupera los ocho valores del grupo en una sola operación del historial. «Restablecer tono» conserva la gradación, la intensidad y el balance de blancos. El [recorrido de gradación](../gradacion/color.py) compara el RGB del visor, el panel, la ventana completa, el archivo de ajustes, el informe y cada TIFF. El [ensayo numérico](../gradacion/precision.py) compara la misma transformación que usan el visor y la exportación.

El panel de color usa los blancos de [Kang 2002](src/adjustments.rs) con los coeficientes de la referencia. El [cuentagotas neutro](src/adjustments/neutral.rs) trabaja sobre la imagen decodificada antes de las correcciones manuales. [La edición](src/editor/white.rs) conserva el resto de ajustes, el historial y la geometría. El [ensayo](../blanco/color.py) incluye ratón, teclado, cambio de foto, mochila de ajustes, informe de selección y TIFF firmado.

El [cálculo del visor](src/viewport.rs) ajusta el zoom entre 0,05 y 64 veces el encaje de cada panel, limita el desplazamiento y determina cuándo mostrar la cuadrícula. La [capa Qt](src/viewport.inc) conserva la posición del centro al ampliar y dibuja con coordenadas fraccionarias. Las teclas Ctrl y +, Ctrl y =, Ctrl y − y la rueda actúan sobre la ampliación. Con Espacio se puede arrastrar sin marcar una zona de medida. La [vista interactiva](src/editor/tone_histogram.rs) usa el remuestreo por área en coma flotante cuando corresponde y conserva la fuente para medir o exportar. Los [ensayos](../aumento/RESULTADO.md) incluyen los controles A/B y la comprobación de la imagen al activar la selección MTF.

El [arranque](src/startup.inc) recupera la geometría, los tres separadores, el tamaño de las miniaturas y los dos controles de recorte de luces y sombras. Se leen los ajustes compartidos de ProbRAW y, cuando falta una clave, se consultan los ajustes nativos antiguos de Desktop.ini. La [selección de la carpeta](src/browser.rs) comprueba la existencia de la sesión sin crearla. En una sesión sin límite de hilos TIFF se conserva la selección automática. Los [ensayos de cierre y reapertura](../reinicio/inicio.py) utilizan perfiles temporales con un árbol de carpetas aislado.

En el [navegador de carpetas](src/browser.rs), «Actualizar» vuelve a consultar las unidades. «Recargar» relee los archivos y desactiva la selección. Al entrar en un proyecto se abre la carpeta de originales. En una selección de varias fotos, la última foto activa determina los controles de revelado directo. Ctrl+R conserva la selección y la cola. El [menú contextual y la altura de las rutas largas](../explorador/RESULTADO.md) se han cotejado con la referencia. Al pulsar con el botón derecho sobre una zona vacía se ofrece abrir la carpeta activa. Si se pulsa sobre una fila se ofrece abrir esa carpeta sin recargar la tira de fotografías.

El [catálogo de perfiles](src/session/cameras.rs) resuelve los vínculos con los ajustes de revelado. El [editor](src/editor/camera.rs) conserva el recorte y el giro al cambiar de perfil. El [ensayo](../camara/fotografia.py) verifica los controles, el histograma y la vista de monitor antes de exportar y tras reabrir el RAW.

### Perfiles de ajuste

En «Ajustar / Aplicar» se puede guardar una configuración de color y contraste, nitidez o exportación RAW. Seleccionar un perfil de la lista carga sus valores. «Aplicar a controles» permite recuperarlos después de editar. Para asignarlo a varios RAW se seleccionan sus miniaturas y se pulsa «Aplicar a selección». Para transferir únicamente la categoría de una foto se usan «Copiar de imagen» y «Pegar a imagen». El perfil de la otra foto y sus mediciones se conservan.

La apertura de un proyecto desde la interfaz inicializa los campos de configuración que faltan. La aplicación comprueba la copia que leyó antes de escribir en la sesión o las mochilas. La exposición del panel de color se ajusta entre −2 y +2 EV en pasos de 0,01 EV y es independiente de la exposición base RAW. El [ensayo de dos DNG](../monitor/RESULTADO.md#perfiles-de-ajuste) incluye la selección de perfiles, la pegada por categoría y la exportación de las dos fotos.

Al abrir una fotografía RAW, el [visor](../monitor/RESULTADO.md#revelar-con-la-fotografía-abierta) recupera los perfiles guardados que estén registrados en la sesión. Al aplicar la selección vuelve a cargar los ajustes de la toma revelada. El recorte se muestra sobre las coordenadas de la imagen y se calcula sobre las dimensiones de salida al exportar. La caché permite conservar la imagen lineal si no cambian la receta ni el perfil. La precarga incluye dos fotografías vecinas cuando están disponibles.

En **Sesión**, abrir un proyecto recupera las carpetas de entrada y salida, la receta, el perfil de destino y las opciones de salida. **Añadir RAW de sesión** añade las imágenes compatibles del primer nivel de la carpeta de entrada una sola vez. **Hilos TIFF** admite valores de 0 a 64. El valor cero selecciona el reparto automático. La cola conserva la compresión y el límite de hilos elegidos al iniciarla.

En **Ajustar / Aplicar** puede elegir **RAW / exportación** y desplegar **Exportar derivados**. **Aplicar a selección** y la acción de menú **Ctrl+R** trabajan sobre las miniaturas seleccionadas. **Aplicar a carpeta** usa el directorio indicado en el panel. Se conservan las entradas pendientes de la cola. Si ya existe el nombre de destino se asigna un sufijo. El panel muestra las salidas, el perfil y las incidencias del lote en JSON.

En **Cola de Revelado** se ven la fase y el porcentaje de cada imagen. Al terminar se retiran los resultados correctos. Las entradas fallidas conservan el mensaje y se pueden volver a procesar cuando el archivo esté disponible. **Cancelar tras esta imagen** espera a las imágenes ya iniciadas y conserva las pendientes. Reabrir la sesión desde la lista de recientes permite continuar. Los TIFF, JPEG y PNG de la cola se leen como imágenes ya reveladas.

En **Configuración global → Vista previa / monitor**, **Limpiar caché** pide confirmación. Incluye ahora las vistas lineales de JPEG, PNG y TIFF. Cancelar permite reutilizarlas. Al confirmar, la siguiente apertura vuelve a leer los originales. Se conservan las mediciones MTF.

La cola agrupa por perfil en orden de primera aparición. Una receta guardada junto a un RAW tiene prioridad sobre el perfil de la fila. Si solo se han guardado mediciones, se usa el perfil asignado. El número de fotos simultáneas depende de la memoria disponible y de la configuración de rendimiento. Se puede fijar con <code>PROBRAW_BATCH_WORKERS</code>. El control de hilos TIFF se aplica a la compresión de cada fotografía. Los nombres de destino quedan reservados antes de empezar cada trabajo. Al iniciar dos tareas con la misma identidad local, la creación de las claves se realiza una sola vez.

## Menús y miniaturas

**Archivo** permite crear, abrir y guardar sesiones. **Ctrl+R** aplica los ajustes a la selección de una sesión y **Ctrl+S** guarda la vista previa PNG. En **Editar**, **Eliminar ajustes** admite deshacer con **Ctrl+Z** y rehacer con **Ctrl+Y**. El menú **Ajustes de imagen** refleja el estado del recorte. **Vista** sincroniza la comparación con el botón A/B. Un clic secundario en la barra de menús abre las herramientas adicionales de la versión Rust, entre ellas **Opciones de la receta** y **Exportar TIFF**.

El clic secundario en las miniaturas permite guardar y copiar ajustes de RAW, pegar por categoría, seleccionar referencias de carta, comparar dos mediciones MTF guardadas o añadir a la cola. Los perfiles de la sesión mantienen sus botones en el panel. Las mediciones se guardan en la mochila de la imagen. Se pueden copiar en formato JSON o exportar a CSV. Consultar el [alcance probado](../plataformas/RESULTADO.md) antes de utilizar las mediciones o los perfiles en un trabajo pericial.

## Implementación

El modelo [editor.rs](src/editor.rs) carga JPEG de ocho bits, PNG y TIFF intercalados de una página en gris, RGB o RGBA, abre recetas YAML y JSON, calcula la imagen y el histograma, gestiona el historial y coordina las tareas. Lee NEF compatibles a través de `probraw-local develop` en un directorio temporal. Pide una imagen lineal sin exposición adicional y aplica la curva y la exposición una vez. La exportación vuelve al original y emplea los ajustes vigentes al iniciar la tarea.

[widgets.cpp](src/widgets.cpp) adapta los controles de Qt 6 Widgets y el bucle de eventos mediante [CXX](src/main.rs). Usa el icono de ProbRAW y la hoja de estilos de [gui.py](../../src/probraw/gui.py). El visor copia cada fila RGB888 con su paso real antes de liberar el búfer Rust. La carga y la exportación trabajan en segundo plano. Al mover un ajuste, el visor descarta imágenes calculadas para ajustes anteriores. Los últimos 80 cambios admiten deshacer y rehacer.

El escritorio solicita `PROBRAW_NATIVE_ONLY=1` al CLI. Una operación que necesita Python devuelve un error al escritorio. El visor y el CLI no requieren PySide6 ni enlazan la extensión de pruebas. El proceso conserva el archivo original y propone una versión nueva al encontrar un destino ocupado.

## Funciones añadidas en esta compilación

- **Revelado** consulta la capacidad del motor local, ofrece los métodos disponibles y vuelve a revelar al cambiarlos. El historial recupera el método anterior. La caché 1:1 valida los hashes de la imagen, la receta y el motor. La exportación lee la fuente.
- **Ajustes de imagen** permite recortar y nivelar. El panel de color incorpora curvas editables. Hay perfiles de color, detalle y exportación, copia de ajustes y aplicación a la selección.
- **Perfil ICC** incluye la comparación de dos superficies Lab D50. El plano 2D se mueve con L*. La vista 3D se gira arrastrando. El porcentaje cuenta muestras de la superficie de A dentro de B y viceversa. Los ICC personalizados requieren que ArgyllCMS pueda interpretar el archivo.
- **Nitidez** mide un borde inclinado y muestra curvas, frecuencias y aberración cromática. El ajuste automático evalúa la resolución efectiva, el realce y el halo de cada combinación. La [comparación con Python](../mediciones/RESULTADO.md) incluye curvas, tablas, JSON, CSV y dos búsquedas de nitidez.
- **Configuración global** mantiene el idioma español de la referencia, las identidades Proof, la configuración C2PA y el modo de monitor. Para crear una clave privada protegida, escribir la frase antes de pulsar **Generar identidad local Proof**. Las frases de desbloqueo se mantienen en memoria y se vuelven a introducir tras reiniciar. Una identidad existente conserva su cifrado anterior. Las versiones Rust previas podían crear la clave sin cifrar aunque se hubiera indicado una frase.
- **Vista previa / monitor** alterna entre el sistema y un ICC manual. La ruta permanece guardada al volver al modo del sistema. **Limpiar caché** solicita confirmación y conserva archivos ajenos a la vista previa y las miniaturas.
- **Ayuda** incorpora el diagnóstico y la consulta de publicaciones. El programa pide confirmación para descargar o abrir el instalador.

## Explorador, revelado e inspección

Sin argumentos, el programa abre **1. Sesión**. Con una ruta de imagen entra en **2. Ajustar / Aplicar**. La cabecera, el indicador de tareas, los menús y la barra de estado son comunes a las tres pestañas. **Vista → Restablecer distribución** recupera el reparto de paneles original. La posición de la ventana, los separadores, el tamaño de miniaturas y los avisos de recorte se guardan en ajustes propios del escritorio nativo.

El explorador lateral permite cambiar de carpeta. La tira inferior enumera TIFF, PNG, JPEG y RAW compatibles. Las miniaturas de TIFF, PNG y JPEG se calculan en segundo plano. Los complementos de Qt leen la orientación de JPEG y PNG. Una imagen NEF recibe su miniatura al abrirla. Se puede cambiar de archivo con un clic, con los botones **Anterior** y **Siguiente** de Diagnóstico o con `Alt+←` y `Alt+→`. Al cambiar se cierra el informe del archivo anterior. Si falla la lectura se conserva el documento activo.

La caché de miniaturas admite hasta 4.096 archivos y 512 MiB. La caché del visor para TIFF, PNG y JPEG limita el conjunto a 48 entradas y 2 GiB. La comprobación de la imagen se repite al recuperar la caché. Los archivos temporales se usan para la vista y se vuelve a leer el original al exportar.

El botón **A/B** muestra simultáneamente **Antes** y **Despues** con zoom y desplazamiento compartidos. Es posible ocultar las columnas, encajar la imagen, consultar píxeles a escala real o girar la vista. Los giros afectan a la vista. Los iconos de [la barra](src/viewer_icons.h) se dibujan a la escala de Qt siguiendo el [programa original](../../src/probraw/ui/window/layout.py). Qt proporciona los iconos estándar.

**Color / calibración** permite consultar perfiles, seleccionar el espacio de la imagen en el visor y el TIFF final y revisar cartas JSON con coordenadas Lab numéricas. [screen.rs](src/screen.rs) usa LittleCMS con intención colorimétrica relativa para la vista de monitor y el sRGB del histograma. Al cargar un TIFF RGB de 16 bits simula la selección del byte alto por Pillow en la vista previa reducida. Para la carta sintética se contrastan ambas imágenes con el original. El panel Estado ICC avisa si falta el perfil de origen. En ausencia de perfil de monitor se destina la conversión a sRGB. El perfil de monitor y las superposiciones se mantienen fuera del TIFF exportado. El archivo final lleva el ICC de imagen.

Para una receta de balance fijo, el campo **Multiplicadores R, G, B, G** admite tres o cuatro números positivos separados por comas y con punto decimal. Con tres números se repite el canal verde al revelar. Al pulsar **Aplicar balance fijo**, un NEF compatible se vuelve a revelar en segundo plano. En un TIFF ya revelado se actualiza la receta y se mantienen sus píxeles. Se puede deshacer o rehacer el cambio.

Los [paneles de ajuste](src/panels.h) conservan las secciones desplegables de la ventana original. En **Color y contraste**, el control de exposición de **Claro** se guarda en la fotografía como `brightness_ev`. La exposición de **Revelado base** se guarda en la receta. El editor de curva permite elegir luminosidad o un canal RGB, elegir un preajuste, variar el negro y el blanco y crear o mover puntos con el ratón. Un clic derecho quita un punto interior. Es posible editar la curva con la casilla de aplicación desactivada. **Restablecer curva** conserva el resto del tono. **Restablecer tono** incluye la exposición de la fotografía. La edición numérica sigue en **Archivo → Opciones de la receta**. El balance fijo, la curva y gamma están en **Revelado base**. En **RAW / exportación** se puede cargar, guardar o restablecer la receta y elegir la carpeta propuesta para el TIFF. La aplicación muestra los archivos que se han exportado.

**Nitidez** incluye las pestañas ESF, LSF, MTF, CA lateral, métricas y contexto técnico. Al indicar las dimensiones físicas del sensor, el cálculo en Rust estima el tamaño de píxel a partir del ancho y alto de la imagen cargada. Cada eje aporta una estimación válida entre 0,1 y 50 µm. Si ambos son válidos se muestra su media. Este cálculo presupone que la imagen corresponde al sensor completo. Los ejes de los gráficos se rellenan al realizar la medición MTF. Con **Seleccionar borde**, arrastra un rectángulo de al menos 24 × 24 píxeles sobre el borde inclinado. El marco azul marca la zona que se mide. **Nitidez automática** ajusta cantidad y radio. En el [recorrido interactivo](../interaccion/RESULTADO.md) se contrastan la selección, los errores, las curvas, la ampliación y la persistencia.

Al abrir una fotografía se habilitan temperatura, matiz, intensidad, saturación, tono, gradación, nitidez, ruido y aberración cromática lateral. Los ajustes efectivos comparten el tratamiento de la vista y la exportación. La exactitud de todas las combinaciones sigue pendiente. Los perfiles de ajuste almacenados en la sesión se pueden consultar. La prueba de [sesiones](tests/sessions.py) incluye su lectura y conservación al guardar.

### Flujo por fotografía

Al abrir un RAW sin receta explícita se lee su mochila compatible y se comprueba la huella del original si figura en ella. Sin ajustes se comienza en 0 EV, balance de cámara y ProPhoto RGB. Los cambios en RAW se guardan en el archivo adyacente <code>.probraw.json</code>. Se detiene la escritura si cambian el original o la mochila. Para TIFF, PNG y JPEG los cambios se conservan en memoria durante la sesión. Para resultados reproducibles, trabajar con copias y conservar los perfiles seleccionados.

En **Color / calibración** se puede elegir el espacio estándar, un ICC existente o la generación por carta. Para generar el perfil se necesita una imagen RAW o DNG de la carta, su referencia, ArgyllCMS y un destino nuevo. Marcar cuatro esquinas en orden empezando arriba a la izquierda. Las acciones **Mostrar rejilla en el visor** y **Limpiar rejilla** están en **Perfil ICC**. Usar la rejilla a cuadro completo solo cuando corresponda. Tras el segundo muestreo, revisar los archivos del directorio de mediciones. El control de error sobre la misma carta no valida su empleo en otras capturas.

Las pestañas **Diagnóstico** y **Metadatos**, y los menús **Ajustes de imagen** y **Perfil ICC**, permiten solicitar consultas de solo lectura al CLI nativo. El panel inferior ofrece un resumen y el informe JSON con búsqueda. La conversión de pantalla consulta el perfil del monitor al inicializarse.

- **Metadatos** abre Resumen, EXIF, GPS, C2PA y Todo. La consulta rápida omite C2PA. **Leer metadatos** y **Ctrl+I** consultan también el manifiesto incrustado. **JSON completo** abre la pestaña Todo. EXIF y GPS requieren ExifTool.
- **Verificar Proof** contrasta el documento de firma seleccionado con el TIFF o NEF abierto. Comprueba la firma con la clave incluida. La identidad del firmante necesita una comprobación independiente. Un archivo distinto conserva el informe del fallo para poder examinarlo.
- **Perfil de monitor** consulta el ICC detectado o indica la alternativa sRGB. **Entorno de color** permite examinar los avisos y las herramientas detectadas.

## Sesiones y cola

**1. Sesión** permite crear o abrir el proyecto, editar el nombre y las notas de iluminación y toma, revisar las rutas y las estadísticas, abrir sesiones recientes y guardar la receta. Se leen `00_configuraciones/session.json` y `config/session.json`. Si otro proceso modifica la sesión, se rechaza la escritura hasta volver a abrirla. [Alcance y pruebas de sesiones](../session-rs/README.md).

**3. Cola de Revelado** contiene la tabla de seis columnas y el monitor de tareas. Se puede añadir una selección de imágenes o los RAW de la sesión, asignar el perfil de ajuste activo, quitar varias filas o vaciar la cola. Los cambios de una selección se escriben juntos. Un doble clic abre el archivo correspondiente. **Revelar cola** procesa las filas en segundo plano. La casilla **Aplicar ajustes básicos y de nitidez** se lee al iniciar el lote. Al desactivarla se omiten los ajustes de fotografía, incluido el recorte, y se conserva la receta base. Se genera un TIFF con ICC y un archivo de firma por éxito. Para una toma RAW se guarda además la mochila con la receta, el perfil y los ajustes. Si se inicia el escritorio con `PROBRAW_BATCH_AUDIT=1`, las tomas RAW generan también un TIFF lineal de auditoría y el manifiesto del lote. Un error por imagen se muestra en su fila. Se puede detener la ejecución sin iniciar nuevas filas.

La exportación individual y la de cola incorporan C2PA cuando se puede firmar. La firma Proof se calcula sobre el TIFF definitivo. En **Configuración global → Firma / C2PA** se pueden indicar el certificado, la clave privada y el servidor de sellado. Los datos de desbloqueo se conservan en la sesión. La lectura no solicita información externa. La firma sí puede contactar con el servidor configurado. Consultar los [ensayos y límites de confianza](../signing/RESULTADO.md).

Se puede configurar una clave de firma con <code>PROBRAW_PROOF_KEY</code> y su clave pública con <code>PROBRAW_PROOF_PUBLIC_KEY</code>. Si no se configura una clave privada, la primera firma crea una pareja local en el subdirectorio <code>proof</code> de <code>PROBRAW_HOME</code> o, en su ausencia, de <code>~/.probraw</code>. Mantener el material privado fuera de las entregas. La identidad del firmante exige comprobación independiente.

## Comprobación en Windows

Desde la raíz con el entorno de desarrollo de ProbRAW disponible. Compilar antes [el CLI](../app/) con los requisitos de LibRaw y ExifTool para NEF. El ejemplo asume Qt 6.11.0, el MinGW del SDK y Rust GNU de 64 bits. Se puede adaptar la ubicación del SDK.

```powershell
$qt = 'G:\Qt\6.11.0\mingw_64'
$env:QMAKE = "$qt\bin\qmake.exe"
$env:PATH = "$qt\bin;G:\Qt\Tools\mingw1310_64\bin;$env:PATH"
$env:RUSTUP_TOOLCHAIN = '1.97.0-x86_64-pc-windows-gnu'
$env:PROBRAW_NATIVE_CLI = (Resolve-Path rust/app/target/debug/probraw-local.exe).Path
$env:QT_QPA_PLATFORM = 'offscreen'
$env:QT_PLUGIN_PATH = "$qt\plugins"
$env:QT_QPA_PLATFORM_PLUGIN_PATH = "$qt\plugins\platforms"
cargo build --locked --manifest-path rust/desktop/Cargo.toml
cargo test --locked --manifest-path rust/desktop/Cargo.toml
cargo clippy --locked --manifest-path rust/desktop/Cargo.toml --all-targets -- -D warnings
.venv\Scripts\python.exe -X utf8 rust/desktop/tests/verify.py --nef --balance
.venv\Scripts\python.exe -X utf8 rust/desktop/tests/inspector.py
.venv\Scripts\python.exe -X utf8 rust/desktop/tests/sessions.py
.venv\Scripts\python.exe -X utf8 rust/desktop/tests/layout.py
```

En Linux usar `QMAKE` de Qt 6, por ejemplo `/usr/bin/qmake6`, y `PROBRAW_NATIVE_CLI` con la ruta absoluta de `probraw-local`. Se requiere el complemento `offscreen` de Qt. Si se usa un SDK extraído sin instalar, apuntar `LD_LIBRARY_PATH` y `QT_PLUGIN_PATH` a sus bibliotecas y complementos. La consulta `qmake6 -query QT_INSTALL_HEADERS` debe devolver el directorio de cabeceras del mismo SDK.

[verify.py](tests/verify.py) usa un directorio temporal por imagen y elimina Python del PATH del proceso nativo. En modo `--check-offscreen` el programa comprueba que Qt use el complemento sin pantalla y nunca llama a `show()`. Ejercita los controles de exposición, gamma, sRGB, historial, zoom, rejillas y A/B. Coteja byte a byte los dos búferes de QImage con `rgb_float_to_u8`, la receta con `save_recipe` y el TIFF con `develop_controlled`. Incluye imágenes de ancho impar y ruta Unicode, PNG, TIFF con ZIP, LZW y Zstd. Se admite TIFF de 8 o 16 bits sin signo y flotante de 32 bits finito. PNG se expande a muestras de ocho bits por canal. La opción `--nef` añade la captura de prueba de 8288 × 5520.

La opción adicional `--balance` conserva las pruebas anteriores y repite la rampa TIFF y, si se seleccionó, el NEF con multiplicadores `1.25, 1, 1.5, 1`. [inspector.py](tests/inspector.py) prepara una firma y una clave efímeras, navega entre dos TIFF y coteja ambos informes de verificación con la implementación Python original. En NTFS el segundo proceso recibe la misma hora de acceso de la copia temporal que el primero. Compara los informes de metadatos, monitor y color que presenta Qt con las respuestas del CLI y comprueba que las entradas quedan intactas. Ambos programas admiten `PROBRAW_NATIVE_GUI` para comprobar otra compilación del visor. En WSL las pruebas acreditan el funcionamiento local sin pantalla. La comprobación de un monitor físico y del escritorio Linux instalado requiere el entorno correspondiente.

## Comparación visual

[layout.py](tests/layout.py) compara PySide6 y el ejecutable nativo sin mostrar ventanas. Requiere el entorno de referencia y un perfil ProPhoto RGB disponible para ambos programas. Se puede configurar `PROBRAW_STANDARD_ICC_DIR`. En Linux con un SDK Qt privado, usar `PROBRAW_NATIVE_QT_LIB_DIR` para indicar sus bibliotecas al proceso nativo y dejar que PySide6 cargue las suyas. Para comprobar un paquete, fijar `PROBRAW_NATIVE_GUI` y `PROBRAW_NATIVE_CLI` a las rutas absolutas de sus dos ejecutables.

La prueba crea una carpeta temporal con una copia de la [carta sintética](../../testdata/charts/synthetic_colorchecker.tiff). Comprueba 25 rectángulos entre las tres pestañas y los paneles de ajuste, la imagen del monitor, el sRGB del histograma, la comparación simultánea y la restauración de columnas. Los informes y las capturas se guardan en `rust/target/qa/visual-*/`. Cada `comparacion.png` reúne las tres vistas de ambas aplicaciones. El fichero `comparison.json` recoge también los píxeles distintos de las ventanas completas, incluidos los paneles secundarios. Se conserva el tamaño que realmente admite la ventana aunque supere el solicitado.

Para reproducir el comparador, copiar los tres directorios de tamaños de cada sistema dentro de una carpeta de resultados, bajo `Windows/` y `Linux/` respectivamente. Ejecutar `python rust/desktop/tests/compare.py CARPETA_DE_RESULTADOS`. El programa genera `comparar.html` y `SHA256SUMS` en esa carpeta. La página usa capturas locales y permite recorrer siete vistas con un divisor ajustable.

| Tamaño pedido | Windows, Qt 6.11.0 | Ubuntu en WSL, Qt 6.2.4 |
| --- | --- | --- |
| 1800 × 1020 | 1800 × 1020 | 1800 × 1020 |
| 1440 × 900 | 1440 × 900 | 1440 × 900 |
| 1366 × 768 | 1366 × 890 | 1366 × 858 |

En cada sistema coincidieron los 25 rectángulos en cada tamaño y los 1.036.800 valores de cada uno de los dos búferes de la carta de 720 × 480. Estos resultados se refieren a la comparación local de cada versión con Python. Con Qt 6.11.0 las 36 capturas de cada plataforma coinciden íntegramente. Se conservan las diferencias con Qt 6.2.4 en Ubuntu. El [comparador anterior](../target/probraw-comparacion-aphm8609.html) incluye cinco vistas adicionales por tamaño.

## Alcance

Para uso interactivo del prototipo, el binario acepta `probraw-desktop [imagen [receta]]` en una sesión gráfica. Busca el CLI junto al ejecutable o en la ruta absoluta indicada. Las opciones lineal y perfilado conservan los campos de la receta y sus advertencias. La curva tonal determina la transferencia de salida.

El icono Lab conserva el panel abierto. En Diagnóstico, la agrupación Lab admite tabla y fichas. El gráfico de conjuntos se puede ampliar y los colores de marcadores se conservan al recuperar el historial. Las muestras registran el ICC del perfil estándar copiado en la sesión. En caso de conflicto de contenido se conserva el ICC previo y se muestra el error. El resumen de grupo cambia con la referencia. Las últimas tres columnas conservan la última lectura hasta refrescar la tabla. El encabezado identifica la referencia y el atajo de actualización. La generación de firmas Proof y C2PA ya tiene pruebas cruzadas. Quedan la validación íntegra de filtros, perfiles y recetas RAW, la igualdad de los archivos firmados y los textos traducidos. La comprobación automática del asistente se limita al análisis de datos de prueba. Faltan ensayos de instalación, más cámaras, monitores físicos y Linux de escritorio. El [informe de revelado](../revelado/RESULTADO.md) delimita las pruebas y la cobertura.
