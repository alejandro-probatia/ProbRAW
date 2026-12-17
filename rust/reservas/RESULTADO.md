# ProbRAW · Protección de originales y versiones de salida

16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2. Se mantiene el soporte previsto para macOS y su validación queda aplazada.

[Comparar los 50 escenarios](archivos.html) · [Comparar las tres pestañas](../target/reservas-c06jdovv/ProbRAW-comparacion.html) · [Paquetes](../README.md) · [Huellas](paquetes.sha256) · [Windows](results/windows) · [Ubuntu](results/linux) · [Entrega anterior](../mandos/RESULTADO.md)

## Resultado

El [manual de ProbRAW](../../docs/MANUAL_USUARIO.es.md#la-imagen-ya-tenía-un-tiff-exportado) establece que las salidas existentes deben conservarse mediante sufijos de versión. Se contrastó esa regla con archivos sintéticos en carpetas privadas. Se usaron la beta, los ejecutables de la entrega anterior y los nuevos paquetes sin recurrir a Python desde Rust.

**El hallazgo más importante afecta al original.** En la prueba `firma-vinculada`, el nombre que iba a ocupar el Proof y el nombre del TIFF de entrada eran enlaces físicos al mismo archivo. La beta terminó con código 0 y escribió el JSON de firma sobre los datos de la foto en ambos sistemas. El Rust anterior se detuvo con código 125. Ahora la consola conserva el archivo y ambos nombres. El TIFF nuevo, su Proof y la auditoría usan la versión `_v002`. Se verificaron sus huellas y la firma frente al original. Se puede consultar este caso al abrir el [comparador](archivos.html). Las imágenes de usuario y las claves de firma personales quedaron fuera del ensayo.

| Comprobación por plataforma | Windows | Ubuntu |
| --- | ---: | ---: |
| Escenarios con entradas intactas y salidas previstas | 25/25 | 25/25 |
| Casos en los que el ejecutable anterior devolvía 125 | 10 | 12 |
| Casos con el mismo código que Python en la edición actual | 25/25 | 25/25 |
| Casos idénticos a la beta en todos los valores registrados | 4/25 | 7/25 |
| Parejas de TIFF final y lineal cotejadas con referencias independientes | 26/26 | 26/26 |
| Firmas Proof verificadas con Python y con Rust | 15/15 | 15/15 |
| Procesos con sus dos archivos antes de reintentar los conflictos | 14/48 | 34/48 |
| Procesos con sus dos archivos después de la corrección | 48/48 | 48/48 |

Cada sistema suma once revelados individuales correctos, dos errores provocados y doce lotes con quince fotos. La comparación directa incluye el código de salida, los bytes de los canales de consola, los nombres, las huellas de archivo y los cambios en entradas previas. Quedan diferencias con Python que requieren revisión. Se han conservado los resultados directos para comprobar cada caso.

## Qué se corrigió

- **Revelado individual.** Si las dos rutas remitían al mismo archivo, la beta declaraba dos salidas y solo se conservaba una. La versión anterior de Rust podía pedir el motor de referencia o dejar una auditoría suelta. Ahora el TIFF final tiene prioridad sobre la auditoría y la segunda salida busca un nombre libre a partir de su propia solicitud. Se comparan los directorios físicos y se conservan las rutas lógicas en el informe. Esto se probó también con `..`, tildes, mayúsculas, extensiones con puntos, nombres previos y enlaces.
- **Errores de destino.** Se bloquearon por separado las carpetas del TIFF y de la auditoría. Coinciden código 2 y mensaje de error con Python. Si el destino bloqueado es el del TIFF, Python deja el lineal. El programa actual evita esa salida parcial. Los dos archivos se preparan junto a sus destinos. Si falla una publicación, la [rutina de escritura](../app/src/publication.rs) trata de retirar únicamente los archivos recién instalados cuyo contenido siga intacto.
- **Lotes.** Antes de lanzar los trabajadores, [batch-develop](../app/src/batch.rs) descarta cada versión donde ya exista el TIFF, su auditoría o su Proof. Un enlace simbólico que apunta a un archivo inexistente también ocupa un nombre. Se ensayaron nombres con la misma raíz y extensiones distintas, tres versiones incompletas y el tratamiento de mayúsculas en los dos sistemas de archivos.
- **Escritores simultáneos.** Se ensayaron doce rondas por sistema, cada una con cuatro procesos separados de [develop](../app/src/develop/outputs.rs), cuatro imágenes distintas y dos versiones ya guardadas en la misma carpeta. Los cuatro procesos solicitaban el mismo destino para las dos salidas. Se conservan [el ensayo intermedio de Windows](results/windows/inicial.json) y [el de Ubuntu](results/linux/inicial.json), donde aún se notificaban colisiones. El cambio final permite hasta 32 reintentos al encontrar un nombre ocupado. No vuelve a revelar la foto y deja visibles los demás errores. Las 96 ejecuciones finales produjeron 192 TIFF con los bytes que Python obtuvo usando nombres separados. Se comprobó el inventario completo de cada carpeta.

El comportamiento corregido requiere revisión expresa. La conservación de archivos se comprobó en los dos entornos indicados. Falta evaluar interrupciones abruptas, discos llenos, unidades de red y varios lotes iniciados independientemente que actualicen un mismo manifiesto. La reversión ante errores controlados tampoco garantiza la recuperación automática tras un corte de alimentación.

## Fechas, consola e interfaz

En una prueba independiente se eligieron solo lotes en los que las dos implementaciones calculan los mismos destinos. Se comparó primero la ejecución normal y después se repitió Python con la fecha de cada Proof de Rust. En un lote de cada sistema, la fecha real cambió el Proof, la huella del contenido firmado, la firma y la referencia a ese Proof en el manifiesto y en la salida de consola. Al igualar exclusivamente las fechas se obtuvieron 19 de 19 archivos idénticos en Windows y 26 de 26 en Ubuntu. La salida estándar también coincidió. En el lote paralelo de Windows permaneció un aviso de Matplotlib en la salida de error de Python. Se incluyen los datos de [Windows](results/windows/reloj.json) y [Ubuntu](results/linux/reloj.json).

El conjunto general de 91 casos de consola se volvió a ejecutar desde los paquetes. Coinciden los 91 códigos de salida y las 91 salidas de error en ambos sistemas. El resultado completo coincide en 86 casos de Windows y 87 de Ubuntu. Siguen abiertas la identificación de la biblioteca C2PA, la consulta y escritura de la política de rendimiento, la fecha de CGATS y, en Windows, los metadatos firmados. Estos 91 casos y los 25 de conservación de archivos son series diferentes.

Se construyeron versiones autónomas y se superaron 52 pruebas de la consola en cada sistema. Clippy terminó sin errores. Se comprobaron también 40 casos de referencia, ocho juegos de cuatro archivos byte a byte y seis sesiones por sistema. La interfaz se volvió a medir con los programas de distribución y con la sonda de Muestras a escala 1. En cada sistema coinciden con Python ocho de las 48 ventanas completas. Se mantienen las cinco diferencias de geometría y las 17 de Muestras en cada tamaño. El área medida del visor y los planos RGB coinciden. Las [galerías de mandos](../mandos/RESULTADO.md), calibración y ventanas compactas son antecedentes. Los ensayos de Qt se realizaron fuera de pantalla o en X11 aislado. Sigue pendiente la valoración en pantallas físicas.

Se comprobaron las aplicaciones de los dos portátiles y del DEB. Se repitieron dos ciclos de instalación del DEB y la prueba desde una cuenta sin privilegios, en entornos aislados. El instalador de Windows se generó y se verificaron su huella y su cabecera. Queda pendiente instalarlo y retirarlo en una máquina limpia.

## Comprobación reproducible

Desde la raíz del proyecto con Python sin optimización, las siguientes órdenes verifican los registros y los paquetes. El modo estricto devuelve 1 por las diferencias aún pendientes en Windows y Ubuntu. El verificador lee las pruebas guardadas. Para repetir el procesamiento hay que ejecutar los ensayos que siguen.

```text
python rust/reservas/comprobar.py
python rust/reservas/comprobar.py --packages
python rust/reservas/comprobar.py --strict
```

Preparar [el entorno de pruebas](../monitor/REPRODUCIR.md) y las [dependencias nativas](../color_nef/RESULTADO.md#comprobación-reproducible). Usar el SDK de Qt y un sistema de archivos local que admita enlaces físicos y simbólicos. En Ubuntu agregar `--bundle-qt` a la primera orden. COMPILACION es el directorio que imprime el constructor. PRUEBA es una carpeta nueva y privada. Usar el ejecutable `probraw` o `probraw.exe` extraído del paquete actual como ACTUAL y el de [la entrega de mandos](../mandos/RESULTADO.md) como ANTERIOR. Usar exclusivamente material sintético y dejar que los ensayos creen sus propias carpetas e identidades temporales.

```text
python rust/build_local.py --standalone
cargo test --offline --locked --manifest-path rust/app/Cargo.toml --release --features standalone --bin probraw-local
cargo clippy --offline --locked --manifest-path rust/app/Cargo.toml --release --features standalone --bin probraw-local -- -D warnings
python rust/manual_nativo/paquete.py COMPILACION PRUEBA/paquete
python rust/distribucion/probar.py PRUEBA/paquete PRUEBA/extraidos
python rust/reservas/probar.py ANTERIOR ACTUAL PRUEBA/rutas
python rust/reservas/competir.py ACTUAL PRUEBA/concurrencia
python rust/reservas/reloj.py ACTUAL PRUEBA/fechas
python rust/recorridos/material.py ACTUAL PRUEBA/entrada
python rust/recorridos/comparar.py ACTUAL PRUEBA/entrada PRUEBA/consola
```

Para los 96 pares repetir el [procedimiento de ventanas y Muestras](../tira/RESULTADO.md#comprobación-reproducible) con los ejecutables de COMPILACION en `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI`. La prueba de Muestras necesita acceso a las bibliotecas de Qt. En Ubuntu, para la sonda, apuntar `PROBRAW_NATIVE_QT_LIB_DIR` a `qt/lib`, `QT_PLUGIN_PATH` a `qt/plugins` y `QT_QPA_PLATFORM_PLUGIN_PATH` a `qt/plugins/platforms` de la compilación. Los comprobadores de consola y Muestras devuelven 1 tras registrar las diferencias. Mantener las pruebas nuevas separadas de los registros originales. Las fechas, las claves temporales, el orden de los procesos y los nombres asignados pueden variar.

[Inventario funcional histórico](../estado/cobertura.html) · [Condiciones de cierre y tareas pendientes](../HANDOFF.md)
