# ProbRAW 0.4.4 · Ejecución con Rust Anything 6.0.0

**16 de diciembre de 2026.** La consola autónoma de los [paquetes de lectura](../entradas/RESULTADO.md) ha reproducido 40 casos de Python en Windows x64 y los mismos 40 en Ubuntu 22.04 amd64 en WSL2. En cada sistema hay 20 éxitos, 20 errores esperados, cero excepciones de comparación, cero casos omitidos y cero delegaciones al intérprete.

| Ensayo aislado con los 40 casos | Windows | Ubuntu |
| --- | ---: | ---: |
| Grabaciones reproducidas con Rust | 40/40 | 40/40 |
| Repeticiones de Python con registro de llamadas | 40/40 | 40/40 |
| Operaciones nuevas identificadas por comando | 4 | 4 |
| Argumentos identificados | 21 | 21 |
| Funciones públicas ejecutadas en recorridos correctos | 48 | 47 |
| Excepciones vinculadas al fallo observado | 8 | 8 |
| Elementos sin vínculo antes de la medición | 1.302 | 1.302 |
| Elementos sin vínculo después de la medición | [1.221](results/windows/resultado.json) | [1.222](results/linux/resultado.json) |

### Qué demuestra

[Los 40 casos](../fixtures/cli.jsonl) son reproducibles y utilizan una [rampa TIFF sintética](../fixtures/images/ramp.tiff). El grabador se ejecuta en una carpeta nueva. Se descartan grabaciones inestables o con patrones abiertos. El [ejecutor](ejecutar.py) retira Python de la ruta de búsqueda al ejecutar la versión Rust y exige el mismo resultado de los 40 casos. Después ejecuta la referencia por separado para cada caso. El [registro](registro_probraw.py) recoge entradas a funciones y excepciones mediante `sys.monitoring` de Python 3.12. La repetición instrumentada debe reproducir exactamente la grabación. El registro conserva ubicaciones de código y tipos de excepción sin argumentos de ejecución ni contenido de las fotografías.

[Los vínculos](vinculos.py) cruzan el archivo y la línea de definición con el árbol sintáctico de Python. Cada excepción requiere también el tipo, la instrucción que la lanzó, el inicio del mensaje emitido y la salida 2. Cada argumento requiere una ejecución correcta y el valor esperado. Rust Anything ya reconocía tres de los siete comandos vinculados y la variable de entorno de ejecución determinista. Se añadieron `develop`, `detect-chart`, `sample-chart` y `build-develop-profile`. En Windows se ejecuta asimismo la función `hidden_subprocess_kwargs` para crear subprocesos en segundo plano.

Una función vinculada ha intervenido en un recorrido cuyo resultado completo coincide. Puede tener otras ramas pendientes. La prueba de `manual-chart` incluye la sustitución del directorio de trabajo temporal que emplea Rust Anything. Se mantiene la comparación independiente de archivos, salidas y códigos del [ensayo de entradas](../entradas/RESULTADO.md).

| Sistema | Recorridos | Vínculos que utiliza Rust Anything |
| --- | --- | --- |
| Windows | [Ubicaciones y huellas](results/windows/casos.json) | [84 correspondencias](results/windows/obligations-bindings.toml) |
| Ubuntu | [Ubicaciones y huellas](results/linux/casos.json) | [83 correspondencias](results/linux/obligations-bindings.toml) |

El inventario tiene los mismos 1.306 identificadores que el proyecto de referencia. Se compara la misma copia aislada antes y después de registrar sus vínculos. La carpeta de trabajo general mantiene las 73 grabaciones locales anteriores y sus pruebas por unidad. Sus cifras se documentan aparte en [entradas](../entradas/RESULTADO.md). Los vínculos de esta carpeta pertenecen a los 40 casos de esta prueba. Se evita instalar una tabla de vínculos sin sus grabaciones o sustituir las que ya tenga el usuario. No se han aplicado exenciones ni declarado completa ninguna familia. El inventario sigue abierto en los dos sistemas.

### Reproducción

Ejecutar desde la raíz con Python 3.12 y las dependencias de la referencia. Para el ensayo nuevo se necesita Rust Anything 6.0.0. Sustituir `CLI` por la ruta del ejecutable autónomo y `PRIVADO` por una carpeta nueva en un directorio restringido. En Windows se admite `probraw.exe` y en Ubuntu `probraw`. También se admiten los binarios correspondientes `probraw-local`. El argumento opcional `--tool` permite especificar la ruta del ejecutable de Rust Anything.

```text
python rust/contratos/comprobar.py
python rust/contratos/comprobar.py --strict
python rust/contratos/ejecutar.py CLI PRIVADO
rust-anything obligations PRIVADO/project --check --json
rust-anything obligations PRIVADO/project --evidence --json
```

La primera orden comprueba el registro entregado. El control estricto devuelve 1 por las obligaciones restantes y macOS. El ejecutor guarda en `PRIVADO/resumen` las huellas, la tabla TOML y el resultado cuando todas las comprobaciones del ensayo pasan. También devuelve 1 porque quedan obligaciones abiertas. En caso de fallo antes de generar el resumen, consultar los registros privados. Se conserva Python como referencia temporal y siguen pendientes las diferencias de la [comparación funcional y visual](../entradas/RESULTADO.md).

[Fuentes, pruebas y registros de ambas revisiones](../target/probraw-0.4.4-rust-fuentes-3850ov1d-contratos.zip) · [SHA-256 del archivo](../target/probraw-0.4.4-rust-fuentes-3850ov1d-contratos.zip.sha256)
