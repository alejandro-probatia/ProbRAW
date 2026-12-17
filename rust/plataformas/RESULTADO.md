# ProbRAW 0.4.4 · Validación de plataformas y escritorio

15 de diciembre de 2026 · Migración en curso · Referencia Python `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8`

[Windows x64](../target/probraw-0.4.4-rust-windows-x64-aphm8609.zip) · [Linux x64 en WSL2](../target/probraw-0.4.4-rust-wsl2-linux-x64-ctqzypkc.tar.gz) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-aphm8609.zip) · [Comparador](../target/probraw-comparacion-aphm8609.html) · [Reproducción](REPRODUCIR.md) · [Huellas](paquetes.sha256)

La aplicación de prueba ejecuta la consola y el escritorio sin intérprete Python. Rust mantiene el estado, el procesamiento y la persistencia. El adaptador C++ presenta los controles de Qt 6 Widgets mediante CXX. El flujo de compilación y los ensayos diferenciales siguen usando Python. Conservar la referencia y los lanzadores hasta verificar los requisitos de la [matriz funcional](../migration/matriz.html) en los tres sistemas. No se ha instalado ni publicado la aplicación.

## Diseño e interacción

Se contrastaron las implementaciones con los mismos datos, tamaño, escala y perfiles ICC. Se usaron ventanas enteras, sin enmascarar tiempos, barras o controles. El [comparador de 118 parejas](../target/probraw-comparacion-aphm8609.html) abre la carta cargada en X11. La selección de sistema permite ver las tres diferencias iniciales de Windows. Se verificaron los selectores, las flechas, la separación de imágenes y las dimensiones individuales de las 236 imágenes con Playwright.

| Experimento | Windows | Linux en WSL2 |
| --- | --- | --- |
| [Qt fuera de pantalla](results/windows/visual.json) con diseño y paneles | 21/21 | [21/21](results/linux/visual.json) |
| Sonda de Lab, A/B y curva | [12/15 inicialmente](results/windows/visual1.json) y 15/15 al repetir | 15/15 |
| Geometría por tamaño | 25/25 | 25/25 |
| Ventanas normales en [X11 con Xvfb](results/linux/x11.json) | Sin prueba equivalente | 43/43 |

Los tamaños efectivos en Qt fueron 1800 × 1020, 1440 × 900 y 1366 × 890 en Windows o 1366 × 858 en Linux. El mínimo de la ventana impide usar 768 píxeles de alto. Las capturas adicionales en X11 usan las tres alturas reales de Linux. Se probaron las tres pestañas, los siete menús y la selección de una carta TIFF en los tres tamaños. En 1440 × 900 se añadieron A/B, retorno al resultado, color, nitidez, giro, historial, eliminación de ajustes, deshacer, rehacer y menú contextual de miniaturas. Son 21 + 11 + 11 comparaciones. Se verificaron el cambio efectivo del área de imagen, la restauración de la rotación y la conservación del original. Se usó un directorio con herramientas de ArgyllCMS y sin intérprete en el PATH de lanzamiento. Estas pruebas no cubren la interacción en un monitor físico ni todos los cuadros de diálogo.

En la primera ejecución de Windows las vistas Lab vacía, tabla y fichas diferían en 13.180 píxeles cada una a 1800 × 1020. El indicador de carga aún se veía en la referencia. Python también registró un temporizador asociado a una etiqueta Qt ya destruida al cambiar de ventana. La repetición coincidió en 36/36. Se conserva la primera medición.

### Cambios del escritorio

- Se recuperaron los siete menús, sus separadores, atajos y estados de deshacer, rehacer, recorte y A/B. El menú contextual de la barra conserva las herramientas adicionales de Rust. El diálogo de información identifica el motor nativo y permite consultar actualizaciones a petición.
- El explorador de Linux y macOS se limita a la sesión, el proyecto o la carpeta actual. La selección por teclado usa el retardo de 250 ms de Python. El ensayo anterior leía el resultado inmediatamente después de emitir un clic sintético y falló en ambos sistemas. La [sonda actual](lote.py) espera la carga sin modificar el ejecutable de entrega.
- El giro de 90 grados se realiza antes de escalar. La vista encaja la imagen al restaurar ajustes y conserva muestras e historial de salidas. Se envían las acciones de perfil ICC al mismo selector y se revisa el estado de calidad, incluidos los límites de entrenamiento y la caducidad.
- Se ha probado la transferencia parcial y completa entre copias del NEF. Se verifican el rechazo de una huella discordante antes de escribir en otro destino, la conservación de mediciones, muestras y exportaciones, y los originales. Queda por comparar la interacción completa de todas las categorías con Python, las referencias múltiples de carta y los casos de sesión con varios perfiles.
- Se guardan mediciones MTF, se comparan métricas y curvas de dos imágenes y se separa la copia JSON de la exportación CSV. El [caso de formato CSV](mtf.json) incluye seis secciones de curvas y coincide con el formateador de Python. El ensayo de ida y vuelta verifica que una medición no reemplace las muestras. La igualdad numérica de las mediciones, las curvas posteriores a Nyquist y la presentación de todas las variantes siguen pendientes.

## Pruebas sobre los paquetes

| Prueba | Windows | Linux en WSL2 |
| --- | --- | --- |
| [Argumentos y ayuda](results/windows/arguments.json) | 822/822 | [822/822](results/linux/arguments.json) |
| [Procesos con consola, errores y ficheros](results/windows/processes.json) | 20/20 | [20/20](results/linux/processes.json) |
| [Grabaciones dirigidas](results/windows/exercise.json) | 40/40 | [40/40](results/linux/exercise.json) |
| [Recetas de cámara](results/windows/camera.json) | 19/19 | [19/19](results/linux/camera.json) |
| [Balance de blancos sobre NEF completo](results/windows/balance.json) | 3/3 | [3/3](results/linux/balance.json) |
| [Sonda de cola con y sin ajustes](results/windows/batch.json) | 2/2 | [2/2](results/linux/batch.json) |
| [Lectura de caché entre motores](results/windows/cross.json) | 14/14 | [14/14](results/linux/cross.json) |
| [Verificaciones cruzadas de firma](results/windows/cases.json) | 46/54 al inicio y [8/8 al repetir](results/windows/attempts.json) | [54/54](results/linux/cases.json) |

También coincidieron los cuatro ficheros por caso en las ocho pruebas del editor, los cinco informes del inspector y las seis sesiones de cada sistema. La prueba independiente comprobó el revelado sin Python y el fallo controlado ante la ausencia de las bibliotecas nativas. Cargo ejecutó 37 pruebas de consola por sistema, incluida la prueba especial del NEF. El escritorio pasó 41 pruebas en Windows y 40 en Linux contando la transferencia de ajustes sobre copias del NEF. Formato y Clippy completados. El enlazador de Windows emitió una advertencia sobre la sección `.drectve` de la biblioteca de píxeles.

## Equivalencia estricta pendiente

| Serie directa completa | Windows | Linux en WSL2 |
| --- | --- | --- |
| [Caché y lotes](results/windows/cache.json) | 9/19 | [12/19](results/linux/cache.json) |
| [Perfilado y revelado](results/windows/profiles.json) | 0/12 | [3/12](results/linux/profiles.json) |
| [ICC generado de forma independiente](results/windows/icc.json) | 3/3 matrices RGB, 0/3 archivos | [3/3 matrices RGB, 0/3 archivos](results/linux/icc.json) |
| Firma y errores, comparación directa | 8/19 comparables y un intento fallido de Python | 10/20 |

Las comparaciones de perfilado con condiciones temporales controladas coinciden en 12/12 por sistema. En las comparaciones directas de esa serie hay diferencias de consola e informes, sin cambios de TIFF o ICC. En la serie independiente cambian la fecha del encabezado ICC y el registro temporal de los datos de carta, lo que cambia también los bytes del TIFF que incorpora el perfil. El comprobador calcula y contrasta las posiciones exactas. No se ha eliminado ningún campo variable de la comparación directa.

En Windows la referencia devolvió 2 en el caso Unicode de la caché y Rust devolvió 0. La primera firma en paralelo falló en Python con WinError 32. Al repetirla por separado terminó y pasaron las ocho verificaciones cruzadas. Las firmas y sellos usan claves temporales y una autoridad de tiempo local. Validar una firma no prueba igualdad binaria. La prueba conserva la discrepancia.

## Mac y cierre

Se adaptó la detección de recursos del equipo, el enlace de Qt, la validación del ABI de LibRaw y la carga desde los subdirectorios de bibliotecas de macOS. El [informe de inspección](results/inspection.json) verifica seis entradas y 14 bibliotecas Mach-O sin ejecutarlas. Arm64 incluye 17 símbolos de LibRaw, siete de BLAS y 18 de C2PA. Intel incluye BLAS y C2PA y el código fuente de LibRaw. El módulo de detección de recursos compiló como objeto Mach-O para ambas arquitecturas. Faltan la compilación completa y los ensayos en un Mac con SDK nativo.

Rust Anything mantiene [1.288 entradas en Windows](results/windows/obligations.json) y [1.289 en Linux](results/linux/obligations.json) sin cobertura reconocida. Incluyen detectores que clasifican archivos de traducción y utilidades de mantenimiento. Las cifras son entradas del inventario y pueden solaparse con las pruebas anteriores. No se ha registrado ninguna dispensa ni aceptación. Se conserva el objetivo activo y el verificador estricto devuelve 1.
