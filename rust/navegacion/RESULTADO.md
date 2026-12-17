# ProbRAW en Rust · Selección durante la lectura de una imagen

16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Portátiles e instaladores](../README.md) · [Comparador de 362 parejas](../target/navegacion-0ff322lr/ProbRAW-navegacion.html) · [56 capturas en ventanas pequeñas](../target/navegacion-0ff322lr/ProbRAW-compacto.html) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-0ff322lr.zip) · [Huellas de los paquetes](paquetes.sha256)

**Resultado.** Ya es posible cambiar de miniatura durante la lectura de un RAW. En los dos sistemas el archivo seleccionado, la ruta del visor y los datos de imagen corresponden a la última pulsación. La primera vista del NEF sigue tardando más que en la beta. El control estricto mantiene abiertas las diferencias y los recorridos sin validar. La validación nativa de macOS se ha aplazado y se excluye del recuento.

## Fallo reproducido y corrección

La [prueba](medir.py) abre la sesión en un perfil privado y envía una pulsación de ratón al centro de la miniatura. Después intenta pulsar otra miniatura a los 550 ms. El [escritorio anterior](../escala/RESULTADO.md) desactivaba toda la ventana durante la lectura y perdía la segunda pulsación. Al intentar pasar de A.NEF a B.tiff aparecía A.NEF. La beta sí permitía cambiar de foto. Se repitió la prueba con el mismo NEF de 8288 × 5520 en una ruta ASCII para separar el [fallo de rutas con tilde](../escala/RESULTADO.md#prueba-de-cámara-y-rutas-con-tilde).

| Del clic inicial al resultado | Windows | Ubuntu |
| --- | ---: | ---: |
| Versión anterior, tiempo con la tira desactivada | 6466 ms | 4695 ms |
| Versión anterior, imagen que se mostró | A.NEF | A.NEF |
| Última compilación, tiempo con la tira desactivada | 0 ms | 0 ms |
| Última compilación, imagen que se mostró | B.tiff | B.tiff |
| Última compilación, tiempo total hasta presentar B.tiff | 978 ms | 1064 ms |
| Repetición, tiempo total hasta presentar B.tiff | 972 ms | 1091 ms |

El [adaptador de Qt](../desktop/src/widgets.cpp) conserva activa la tira y protege los controles de edición durante la lectura. El [editor de Rust](../desktop/src/editor.rs) interrumpe el proceso auxiliar si se está generando una vista lineal temporal para una selección ya sustituida. El hilo de interfaz comprueba cuándo ha terminado el trabajo y descarta incluso un resultado ya decodificado. La apertura desde menú, la edición de cámara, la caché manual y la exportación conservan su ejecución independiente. Hay tres [pruebas unitarias](../desktop/src/tests.rs) que cubren el descarte tardío, la apertura por menú y la espera sin bloquear el hilo gráfico.

Se ensayaron cambios a los 95, 550 y 1050 ms, tres clics consecutivos y la vuelta a una foto ya abierta. Además, se repitieron los cambios a los 550 y 1050 ms y la secuencia de tres clics. La [verificación](revision.py) coteja los datos RGB del monitor y sRGB con la apertura independiente de los tres TIFF de prueba. Al terminar verifica que se puedan usar los controles y que no quede una lectura activa. Los originales se cotejan con SHA-256 antes y después de cada recorrido.

## Latencia y memoria

Mediciones en procesos independientes con Qt fuera de pantalla, factor de escala 1 y perfiles nuevos. Las muestras son observaciones de diagnóstico, con otros trabajos en ejecución. No permiten estimar tiempos garantizados en ordenadores distintos. La primera presentación se registra al cambiar el contenido del visor y poder capturarlo. La aplicación puede seguir calculando una versión de mayor calidad. La memoria es el máximo observado de la suma de las memorias residentes del escritorio y sus subprocesos durante esa fase, con muestreo aproximado cada 30 ms. Puede incluir páginas compartidas repetidas y omitir picos breves.

| Observación en el NEF | Beta Windows | Rust Windows | Beta Ubuntu | Rust Ubuntu |
| --- | ---: | ---: | ---: | ---: |
| Primera presentación tras seleccionar | 1782 ms | 10 398 ms | 570 ms | 7068 ms |
| Fin de la lectura inicial | 2407 ms | 10 398 ms | 1443 ms | 7068 ms |
| Resolución inicial tras la espera | 1800 × 1199 | 8288 × 5520 | 1800 × 1199 | 8288 × 5520 |
| Memoria residente máxima observada durante la apertura | 812 MiB | 1568 MiB | 920 MiB | 1566 MiB |
| Tiempo adicional después de pulsar 1:1 | 9422 ms | 2632 ms | 7379 ms | 2044 ms |
| Memoria residente máxima observada durante 1:1 | 3350 MiB | 1647 MiB | 3471 MiB | 1591 MiB |

Tras pulsar 1:1, la resolución y las huellas de monitor y sRGB coinciden en cada sistema. El [manual](../../docs/MANUAL_USUARIO.es.md) pide una vista rápida al navegar y máxima calidad al comparar, ampliar o trabajar con precisión. Queda por llevar esa política al visor de Rust y comprobar que las copias reducidas no sustituyan los datos de medida o exportación.

## Exportaciones y diseño

En cada sistema se reprodujeron ocho recorridos con 117 acciones y 60 estados, incluyendo arrastres, cambio rápido, selección múltiple, ajustes y exportación. Se comprobaron los ficheros y se mantuvo el derivado preexistente. Los informes de lote y las pruebas de firma se evalúan por separado.

| Comprobación | Windows | Ubuntu |
| --- | ---: | ---: |
| TIFF idénticos byte a byte | 26/26 | 26/26 |
| Informes de lote idénticos | 22/22 | 22/22 |
| Datos RGB internos idénticos | 60/60 | 60/60 |
| Vistas de fotografía idénticas | 59/60 | 59/60 |
| Ventanas completas idénticas durante esos recorridos | 0/60 | 0/60 |
| Ventanas completas idénticas en la comparación de las tres pestañas | 11/48 | 11/48 |
| Superposiciones de cartas idénticas | 13/13 | 13/13 |

En las firmas cambian la hora de generación, la huella del contenido firmado y el valor de firma. Con la misma identidad temporal y la misma hora, los documentos de control coinciden. En la comparación directa se mantienen las diferencias. El ensayo de las tres pestañas tiene escenarios propios. En sus 96 capturas coinciden los rectángulos de imagen. En las ventanas completas difieren el porcentaje, la barra, Nitidez o Muestras.

En el recorrido de arrastre, la única vista de foto distinta por sistema aparece al pasar con 1:1 de un DNG a un TIFF de 138 × 102. Ambos muestran 100 %. Rust representa la fotografía en 138 × 102 y la beta la amplía hasta cubrir el visor con una rejilla. La huella RGB anterior al dibujo es la misma. La comparación conserva toda la vista, incluidos los avisos de recorte. Véase «Imagen · Arrastre y zoom» y el paso «Cambiar» del comparador. El [ensayo independiente de escala](../escala/RESULTADO.md) comprueba el tamaño real sin superposiciones y se ha repetido con 33 mediciones por sistema en TIFF y DNG.

El panel de Nitidez tiene 356 píxeles de ancho. En Windows mide 154 píxeles de alto en la beta y 114 en Rust. En Ubuntu mide 174 y 94. El [comparador de paneles](exportar.py) registra las dimensiones, las diferencias en el área común y todos los píxeles sin correspondencia, sin reescalar. La primera ejecución del comparador anterior se detuvo al detectar tamaños distintos. Las diferencias de diseño permanecen pendientes de revisión.

## Paquetes

Se superaron 118 pruebas de escritorio en Windows y 119 en Ubuntu, incluidas las dos que requieren NEF y ProPhoto. La compilación autónoma pasó los 40 casos de cada sistema sin delegar en Python. Los paquetes de ejecución conservan el adaptador de Qt 6 en C++ y bibliotecas nativas. Solo cambió el ejecutable gráfico en los inventarios respecto a la entrega anterior. Python interviene como referencia temporal y herramienta de pruebas.

En cada sistema coinciden 87 de 91 salidas completas de consola y los 91 códigos de salida y errores estándar. Coinciden los TIFF, PNG e ICM comprobados. Persisten diferencias en el diagnóstico de C2PA, la fecha CGATS y el momento de generación de ajustes. Se observa también el orden de parámetros de un manifiesto firmado en [Windows](results/windows/diferencias.json) y la memoria disponible en [Ubuntu](results/linux/diferencias.json). AMaZE devuelve `missing_gpl3` y código 2 en Ubuntu en ambos programas.

Se probaron el ZIP, el TAR.GZ y el DEB extraídos. En Ubuntu se repitieron dos ciclos de instalación, reinstalación, retirada, instalación y purga en entornos aislados sin cambios en el estado del gestor de paquetes del anfitrión. Se verificaron la estructura y la huella de Inno Setup. Quedan pendientes la instalación completa de Windows, los diálogos nativos y las comprobaciones de pantallas físicas. Ver [pendientes](../HANDOFF.md).

## Comprobación reproducible

Ejecutar desde la raíz de los fuentes extraídos con Python 3.12 sin optimizaciones y Pillow. Copiar los seis archivos de [paquetes.sha256](paquetes.sha256) a `rust/target/navegacion-0ff322lr` para incluir los ejecutables y las galerías. El modo sin opciones comprueba solo fuentes y registros. El modo estricto devuelve 1 por los pendientes de Windows y Linux. El inventario de Rust Anything comprueba que siguen representadas las obligaciones del proyecto. No mide la aceptación funcional.

```text
python rust/navegacion/comprobar.py --packages
python rust/navegacion/comprobar.py --strict
rust-anything obligations . --evidence --json
```

Para reproducir los recorridos reales, preparar el [entorno de Qt](../monitor/REPRODUCIR.md), los [paquetes](../distribucion/REPRODUCIR.md) y psutil 7.2.2 en el entorno de prueba. Definir PROBRAW_NATIVE_GUI y PROBRAW_NATIVE_CLI con rutas absolutas, QT_QPA_PLATFORM=offscreen, PROBRAW_NATIVE_ONLY=1, ICC_DETERMINISTIC=1, PYTHONPATH=src y C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp. Usar un directorio PRUEBA nuevo, privado y en una ruta ASCII. El NEF local utilizado en [medir.py](medir.py) se comprueba por SHA-256 y queda fuera del archivo distribuido. El controlador se compila en una copia temporal de los fuentes de escritorio.

```text
python rust/navegacion/compilar.py
python rust/navegacion/medir.py PRUEBA/ref python control antes durante abrir otras triple volver tarde
python rust/navegacion/medir.py PRUEBA/actual rust control antes durante abrir otras triple volver tarde
python rust/navegacion/medir.py PRUEBA/repetir rust durante triple tarde
python rust/seleccion/compilar.py
python rust/navegacion/exportar.py PRUEBA/export0 cambio
python rust/navegacion/exportar.py PRUEBA/export1 arrastre
python rust/navegacion/exportar.py PRUEBA/export2 controles --delay 75
python rust/navegacion/exportar.py PRUEBA/export3 grupo --delay 75
python rust/navegacion/exportar.py PRUEBA/export4 controles
python rust/navegacion/exportar.py PRUEBA/export5 cambio --delay 140
python rust/navegacion/exportar.py PRUEBA/export6 grupo
python rust/navegacion/exportar.py PRUEBA/export7 cambio --delay 500
```

Cada orden de exportación registra su resultado en `prueba.json` y devuelve 1 si hay diferencias. Ejecutarlas por separado. Para reproducir el fallo con la versión previa, añadir únicamente las herramientas de prueba de navegación a una extracción independiente de [aquella entrega](../target/probraw-0.4.4-rust-fuentes-ddl3s9o.zip) y repetir la compilación del controlador y los casos de lectura. En los registros publicados las mediciones previas y las cuatro primeras de Python se guardan en `tiempos/base`. Las cuatro restantes de Python están en `tiempos/ref`.

En Ubuntu, ejecutar el ensamblado del DEB con máscara 022 dentro de una carpeta privada. La prueba de instalación debe usar en su copia aislada de `rust/monitor/results/linux/packages.json` el inventario `proof.json` obtenido de la extracción de ese paquete. El comprobador rechaza cualquier otra huella antes de instalar. Conservar intacta la evidencia histórica del repositorio.

[Registros de Windows](results/windows/) · [Registros de Ubuntu](results/linux/) · [Cobertura funcional](../estado/cobertura.html)
