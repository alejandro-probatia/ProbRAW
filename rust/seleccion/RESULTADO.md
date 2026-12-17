# Seleccionar, ajustar y revelar sin esperar a la vista previa

**16 de diciembre de 2026 · ProbRAW 0.4.4 en Windows x64 y Ubuntu 22.04 amd64 bajo WSL2.** [Aplicaciones](../README.md) · [Comparador sin conexión](../target/seleccion-zituzlev/ProbRAW-seleccion.html) · [Fuentes](../target/probraw-0.4.4-rust-fuentes-zituzlev.zip) · [Huellas](paquetes.sha256)

## Riesgo de la versión anterior

En la [entrega de encuadre](../encuadre/RESULTADO.md), cambiar de fotografía y aplicar los ajustes a la selección antes de que terminase el temporizador podía transferir valores de la foto anterior. También se podían perder cambios de nitidez hechos en ese intervalo. Si se generaron TIFF así, conservar originales y resultados, repetir el revelado en un destino separado y cotejar los archivos. El informe del lote por sí solo resulta insuficiente para detectar el problema.

La prueba usó un DNG sintético de 1440 × 960 y un TIFF de 138 × 102. En cada sistema, los once informes de los cuatro recorridos iniciales coincidían con Python. Ocho de trece TIFF diferían. El mayor error fue de 57.189 niveles en un canal de 16 bits. Se conservan las mediciones de [Windows](results/windows/antes0.json) y [Ubuntu](results/linux/antes0.json) junto con las series anteriores 1 a 3. Son fotografías de prueba. Estos resultados no permiten determinar qué archivos se generaron en un equipo de usuario.

## Corrección y prueba de regresión

[El editor](../desktop/src/editor/selection.rs) asocia los controles y perfiles al archivo que se acaba de seleccionar. El [lote](../desktop/src/editor/batch/direct.rs) toma los ajustes de esa selección aunque la previsualización esté pendiente. La aplicación conserva el gesto de arrastre hasta soltar el control. El [visor](../desktop/src/widgets.cpp) espera a que lleguen las dimensiones de la nueva fotografía para fijar el encuadre. En una compilación intermedia se detectó una vista al 96 % donde la referencia indicaba 128 %. Al repetir ambos órdenes de navegación coinciden el tamaño y el contenido de la vista.

Se comprueban los cambios de archivo durante la carga, los ajustes de otro RAW y el historial de deshacer. Si un TIFF se sustituye durante la selección, la [prueba del editor](../desktop/src/tests.rs) exige que no herede los cambios pendientes. La identificación por huella lee el archivo al seleccionar. Queda por medir el coste en originales grandes y almacenamiento lento.

| Serie | Acciones entre dos esperas | TIFF anteriores distintos por sistema | TIFF actuales idénticos por sistema | Informes actuales idénticos por sistema |
| --- | --- | --- | --- | --- |
| 0 | Cambiar y aplicar inmediatamente | 3 de 3 | 3 de 3 | 3 de 3 |
| 1 | Aplicar antes y después de soltar el deslizador | 0 de 3 | 3 de 3 | 3 de 3 |
| 2 | Seleccionar y mover el control a los 75 ms | 2 de 2 | 2 de 2 | 2 de 2 |
| 3 | Cambios rápidos y selección múltiple con 75 ms de pausa | 3 de 5 | 5 de 5 | 3 de 3 |
| 4 | Mover el control inmediatamente tras seleccionar | Sin ensayo previo | 2 de 2 | 2 de 2 |
| 5 | Cambiar y aplicar a los 140 ms | Sin ensayo previo | 3 de 3 | 3 de 3 |
| 6 | Selección múltiple inmediata | Sin ensayo previo | 5 de 5 | 3 de 3 |
| 7 | Cambiar y aplicar a los 500 ms | Sin ensayo previo | 3 de 3 | 3 de 3 |

Se siguió la [adaptación de Craft Anything a ProbRAW](../functional/INFORME.md) con acciones sobre controles Qt y resultados observables. En cada caso las tres pasadas usan la misma carpeta temporal por turnos, una identidad de prueba y originales de igual huella. Se comprueba que los siete archivos iniciales, incluido un TIFF de salida ya existente, permanezcan intactos. Se compara el SHA-256 del informe visible codificado en UTF-8 y el del TIFF completo. También se comparan todos los canales, dimensiones, profundidad y verificación de Proof. Los dos informes de selección múltiple incluyen dos salidas cada uno.

El controlador de prueba de escritorio se monta en una copia de la aplicación. La primera medición de la versión anterior registró la ruta interna de la foto abierta. La actual lee el nombre asociado al indicador visible de selección. Se comparan las salidas y las secuencias de acciones con la referencia en cada ejecución. El código de prueba y las claves temporales quedan fuera de los binarios entregados.

## Diseño, estados y comparación estricta

Se guardan las dos pasadas directas y un control adicional de Python. El control reutiliza la fecha de emisión Proof observada en Rust y el tiempo mostrado por Rust cuando Python ya dispone de una medición. La ejecución directa conserva cada fecha, cada firma y cada duración. Se usan las imágenes completas a igual escala sin enmascarar elementos. El comparador permite consultar los originales, el panel, la ventana y la diferencia RGB.

| Comparaciones del visor HTML | RGB idéntico | Total |
| --- | ---: | ---: |
| Tres pestañas y ventanas en tres tamaños, dos sistemas | 72 | 72 |
| Aplicación y atajo de teclado en X11 | 46 | 46 |
| Visor ampliado en X11 | 1 | 11 |
| Selección, controles y exportación, medición directa | 256 | 360 |
| Encuadre 1:1 y A/B, medición directa | 204 | 274 |
| Navegación en los dos órdenes, medición directa | 44 | 56 |
| **Medición directa de la entrega** | **623** | **819** |
| Ventanas con tiempo común | 256 | 258 |
| Reproducción del defecto en la versión anterior | 74 | 180 |
| **Total del comparador** | **953** | **1.257** |

- En las ocho series de selección coinciden el búfer RGB, el panel de detalle y la fotografía de cada uno de los 60 pasos por sistema. La cola, el contenido de la sesión, la selección, el zoom y los valores finales también coinciden. En la medición directa solo coinciden 8 de 60 ventanas completas por sistema, por el indicador de duración. En el control coinciden 59 en Windows y 60 en Ubuntu. Al ampliar en [Windows](results/windows/serie1.json), Python mantiene «-- ms» y Rust muestra 208 ms.
- Al medir justo después de cada acción, en Windows hay seis diferencias de mensaje o del indicador interno de cambio pendiente en 117 eventos. Ver [selección de grupo con demora](results/windows/serie3.json), [140 ms](results/windows/serie5.json), [selección de grupo inmediata](results/windows/serie6.json) y [500 ms](results/windows/serie7.json). Entre las dos ejecuciones de Python también varía la transición. En Ubuntu coinciden los 117 eventos directos. El control de tiempo se aplica después de las acciones.
- En la repetición de encuadre con espera, las 110 fotografías de vista individual y A/B, los 82 paneles, los ocho TIFF y los ocho informes coinciden. Al [soltar el deslizador en A/B](results/windows/doblepausa.json), Python todavía muestra «Vista previa cargada» y Rust ya ha borrado el mensaje. La diferencia se conserva en las dos mediciones de Windows.
- En cada plataforma, 51 de 60 documentos de edición de las pruebas de selección presentan diferencias en la fecha de actualización o la de revelado. Los 26 Proof se verifican. Con relojes independientes cambian la fecha firmada, la huella de la carga firmada y la firma. Con la misma fecha coinciden también los 26 Proof. Esto no sustituye la comparación directa.
- Las pruebas de X11 se ejecutaron en un servidor virtual privado. Dos ensayos simultáneos dieron errores en el enfoque de ventana y en la secuencia de capturas de la referencia. Se repitieron por separado. El [recorrido completo](results/linux/pantalla.json) tiene once vistas distintas y diez diferencias limitadas al tiempo de ajuste. Los [dos](results/linux/deb1/result.json) [ciclos](results/linux/deb2/result.json) aislados de instalación, reinstalación, retirada, instalación y purga pasaron sin cambiar el estado de paquetes del anfitrión.

## Aplicación y dependencias

Los dos formatos de Windows y los dos de Ubuntu llevan la consola y el escritorio autónomos. El manifiesto de Windows tiene 678 archivos y el de Ubuntu, 208. El núcleo y las operaciones de selección son de Rust. El escritorio utiliza un adaptador C++ para Qt. Los ensayos conservan Python como referencia. Se extrajeron y comprobaron localmente el ZIP, el TAR.GZ y el DEB. Para el instalador de Windows se verificaron la compilación, la cabecera de Inno Setup y la huella SHA-256. Queda por probar su instalación en Windows.

Pasaron 105 pruebas del escritorio en Windows y 106 en Ubuntu, además de 46 pruebas de la aplicación y 5 de cartas por sistema. Se comprobaron la compilación con Clippy, 40 comparaciones de consola por sistema con 20 errores esperados, los dos revelados NEF y los cuatro archivos de cada uno. Se repitieron las firmas, el diagnóstico de dependencias y las pruebas de navegación. La configuración de prueba evita el envío de fotografías y las consultas a un servicio público de sellado.

[Rust Anything](../contratos/README.md) reprodujo los 40 casos por sistema con el ejecutable extraído y cero delegaciones. El registro aislado de esos casos y el [inventario local acumulado](../cobertura/README.md) corresponden a conjuntos distintos. En el segundo, de 1.306 entradas quedan por acreditar 1.213 en Windows y 1.215 en Ubuntu. Son entradas del análisis automático, que incluyen funciones internas, opciones y caminos de error. No son un recuento de funciones de usuario averiadas.

La migración sigue abierta. Falta ejecutar en macOS, resolver la disponibilidad de AMaZE en Ubuntu y revisar las discrepancias documentadas de [entradas y mensajes](../entradas/RESULTADO.md), [vista tras rehacer](../gradacion/RESULTADO.md), [diagnóstico de C2PA](../monitor/RESULTADO.md) y [diseño e interacción](../HANDOFF.md). Los casos anteriores corresponden a sus respectivas compilaciones. Se conserva la referencia sin retirar ni modificar el lanzamiento de Python.

## Comprobación reproducible

1. Desde la raíz de las fuentes, colocar los cuatro paquetes y el comparador bajo `rust/target/seleccion-zituzlev` con los nombres de [paquetes.sha256](paquetes.sha256). Ejecutar las dos órdenes por separado.

```text
python rust/seleccion/comprobar.py --packages
python rust/seleccion/comprobar.py --strict
```

La primera verifica las huellas, la distribución, las mediciones y cada par PNG del HTML. La segunda debe terminar con código 1 por las diferencias pendientes y la ausencia de macOS. El registro de huellas enlaza con la [revisión de encuadre](../encuadre/sources.json). Los registros de casos privados y las claves de firma quedan fuera del archivo de fuentes.

2. Para repetir los recorridos, seguir la [preparación de Windows y Ubuntu](../monitor/REPRODUCIR.md). Usar el SDK de Qt correspondiente y disponer del archivo NEF de prueba para la compilación con `--nef`. En Ubuntu añadir `--bundle-qt`. Definir `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con los ejecutables compilados y crear perfiles temporales. Activar `PROBRAW_NATIVE_ONLY=1`, `QT_QPA_PLATFORM=offscreen`, `PROBRAW_QA_VISOR=1`, `PYTHONPATH=src`, `ICC_DETERMINISTIC=1` y `C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp`. Usar carpetas nuevas. Las comparaciones directas escriben sus resultados antes de devolver 1 si hay alguna diferencia. Ejecutar por separado.

```text
python rust/build_local.py --standalone --nef
python rust/seleccion/compilar.py
python rust/seleccion/probar.py rust/target/serie0 cambio --control
python rust/seleccion/probar.py rust/target/serie1 arrastre --control
python rust/seleccion/probar.py rust/target/serie2 controles --delay 75 --control
python rust/seleccion/probar.py rust/target/serie3 grupo --delay 75 --control
python rust/seleccion/probar.py rust/target/serie4 controles --control
python rust/seleccion/probar.py rust/target/serie5 cambio --delay 140 --control
python rust/seleccion/probar.py rust/target/serie6 grupo --control
python rust/seleccion/probar.py rust/target/serie7 cambio --delay 500 --control
python rust/encuadre/compilar.py
python rust/encuadre/color.py --control --settled rust/target/pausa
python rust/encuadre/color.py --control --dual --settled rust/target/doblepausa
rust-anything obligations . --check --json
```

Para reproducir el defecto, usar las fuentes anteriores en otra carpeta, añadir allí la carpeta de pruebas `rust/seleccion`, compilar contra ese escritorio y repetir las cuatro primeras series sin `--control`. Contrastar los TIFF, sus muestras y los informes. Para consultar las mediciones ya tomadas basta el HTML local. Los tamaños de las ventanas, las huellas y las áreas de diferencia se pueden inspeccionar en los registros de [Windows](results/windows/) y [Ubuntu](results/linux/).
