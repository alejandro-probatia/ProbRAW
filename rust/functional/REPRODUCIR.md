# Cómo reproducir la verificación funcional

El [informe](INFORME.md) corresponde al 14 de diciembre de 2026. Las tablas y los juicios de aceptación son una revisión de esa ejecución. Al probar otra compilación, guardar los resultados aparte y revisar los textos de [la matriz](matrix.py) antes de emitir un informe nuevo.

## Comprobar las evidencias ya guardadas

Desde la raíz del repositorio, con Python 3.12 y sin iniciar la aplicación, ejecutar

```text
python rust/functional/audit.py
python rust/functional/audit.py --strict
```

El primer comando valida la correspondencia de los comandos del analizador Python y el manifiesto Rust, el inventario de menús y rótulos de botones con sus repeticiones, la identidad de los binarios entre informes, las huellas del código de prueba y la coherencia de los resultados. En esta revisión devuelve 0. El segundo añade condiciones de aceptación. Devuelve **1** por incidencias abiertas. Ninguno de los dos vuelve a ejecutar el revelado. Una captura antigua no describe controles añadidos después de la prueba.

En el directorio de este informe, `sha256sum -c SHA256SUMS` verifica la integridad de los archivos enumerados. El manifiesto es local y carece de firma externa.

## Volver a medir

Preparar un entorno de [compilación y pruebas](../README.md) por sistema. Los binarios ensayados procedían de `rust/target/local-release-m5qsx7eg` en Windows y `rust/target/local-release-f2436vov` en Ubuntu. Cada JSON de comparación contiene las huellas de la consola y del escritorio de referencia para ese ensayo. Qt de escritorio fue 6.8.3 en Windows y 6.2.4 en Ubuntu. Para la medición en Python se usó PySide6 con sus propias bibliotecas.

1. Trabajar en un directorio de pruebas con la misma estructura del repositorio y con `PYTHONPATH` apuntando a su carpeta `src`. Configurar `PYTHONUTF8=1`, `PYTHONDONTWRITEBYTECODE=1`, `QT_QPA_PLATFORM=offscreen`, `ICC_DETERMINISTIC=1` y rutas privadas para `PROBRAW_HOME` y `PROBRAW_SETTINGS_DIR`. Mantener los originales fuera de los directorios de salida. Usar el NEF de prueba con SHA-256 `6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7`.
2. Para la referencia, extraer los archivos versionados del commit indicado en el informe a un directorio temporal vacío. Excluir las mochilas locales ajenas a ese commit. Desde esa copia y con su propio `src`, ejecutar `python -m pytest -o addopts= -q -rs tests --junitxml=pruebas.xml`. Conservar en privado el XML y convertirlo con `python rust/functional/junit_summary.py RUTA_XML SALIDA/python.json` desde el árbol de pruebas. Las omisiones y fallos se conservan.
3. Para las comparaciones, fijar `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` a las rutas absolutas de ambos ejecutables. El entorno de compilación debe localizar Cargo, QMake, las bibliotecas y los complementos de Qt. En Windows se especificó también `PROBRAW_QT_COMPILER` para MinGW. En Linux se usó `PROBRAW_NATIVE_QT_LIB_DIR` para Qt del escritorio. Al ejecutar `reference.py` retirar las rutas del SDK nativo de `LD_LIBRARY_PATH`, `QT_PLUGIN_PATH` y `QT_QPA_PLATFORM_PLUGIN_PATH` para que PySide6 use su propio Qt.
4. Desde la raíz y en cada entorno ejecutar los comandos siguientes. Sustituir `SALIDA` por un directorio privado nuevo y distinto para cada sistema. Reservar espacio para copias del NEF y TIFF de 16 bits. Se generan claves efímeras. Los registros y mensajes de error sin resumir pueden contener rutas locales.

```text
python rust/functional/battery.py SALIDA
python rust/functional/paths.py SALIDA --nef
python rust/functional/controls.py SALIDA
python rust/functional/reference.py SALIDA
python rust/functional/desktop_probe.py SALIDA --nef --export-nef
python rust/functional/desktop_probe.py SALIDA --reuse --seeded
python rust/functional/paths.py SALIDA --nef --recheck --only chart-auto auto-nef malformed nef-ahd nef-camera nef-invalid generic jpeg parallel batch-nef
python rust/functional/paths.py SALIDA/lotes --nef --recheck --only generic jpeg parallel batch-nef
```

5. Reunir los nueve JSON de cada sistema bajo una raíz nueva con subdirectorios `Windows` y `Linux`. El último comando genera `lotes/hybrid.json`. Copiarlo con el nombre `batch-repeat.json`, conservando también `hybrid.json` de la primera repetición. Ejecutar `python rust/functional/audit.py --results NUEVA_RAIZ --strict` con los mismos fuentes usados en las dos plataformas. El conjunto de pruebas mide tanto errores como aciertos. La mera terminación de una medición no implica conformidad.

## Interpretar las pruebas

- [battery.py](battery.py) anota el código de salida, la huella del script y la del registro de cada batería. La prueba de Proof originaria esperaba 125 ante una opción desconocida en la unidad aislada. El programa integrado ya implementa el diagnóstico. Se añadió [el modo opcional de CLI](../fixtures/proof_verify.py#L140) para exigir código 2, ambos canales idénticos y ausencia de clave creada. El modo de unidad conserva su expectativa anterior.
- [paths.py](paths.py) compara procesos en el mismo directorio lógico con copias limpias, entradas con igual contenido y la misma identidad efímera por comparación. Conserva códigos, huellas por canal, archivos, atributos TIFF y cambios de entradas. `matched_error` significa rechazo idéntico. `blocked` indica el código 125. La prueba directa exige un registro de delegación vacío. La repetición permite delegación y anota por separado su resultado. Los casos manual y de muestreo preparan insumos también al seleccionar un subconjunto.
- [controls.py](controls.py) separa la lectura sobre el mismo archivo, la hora UTC y las lecturas alternas de memoria. La [prueba CGATS](../fixtures/cgats_bytecheck.py) acepta el binario ya construido mediante su función de comparación. Se mantuvo la compilación automática al ejecutarla por separado.
- [reference.py](reference.py) observa la selección en la ventana Python oculta. [desktop_probe.py](desktop_probe.py) compila una copia temporal del adaptador con [acciones de prueba](actions.inc) en la vía de comprobación sin pantalla. Emite la selección, acciona botones reales, espera las tareas y utiliza diálogos Qt internos. Los archivos se examinan antes de retirar las copias. Para una compilación nueva hay que volver a generar la sonda antes de usar `--reuse`.
- [render.py](render.py) genera la [matriz local](matriz.html) a partir de las evidencias guardadas y del dictamen manual de esta revisión. Las pestañas de filtro funcionan sin red. Los enlaces a documentación y JSON son relativos al repositorio.
