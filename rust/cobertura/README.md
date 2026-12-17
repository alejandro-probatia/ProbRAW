# Cobertura de la consola distribuida con el panel de nitidez

**16 de diciembre de 2026.** Repetición del [ensayo de Rust Anything 6.0.0](../contratos/README.md) con los ejecutables extraídos del [ZIP y del DEB actuales](../detalle/paquetes.sha256). Python se conserva como referencia temporal. La repetición de Rust se ejecuta sin Python en la ruta de búsqueda. El segundo pase independiente de la referencia comprueba las llamadas registradas. Las huellas de ambas consolas se contrastan con los manifiestos de los paquetes.

| Medición | [Windows](windows.json) | [Ubuntu en WSL2](linux.json) |
| --- | ---: | ---: |
| Éxitos y errores esperados reproducidos | 20 + 20 | 20 + 20 |
| Delegaciones de Rust a Python | 0 | 0 |
| Grabaciones locales conservadas | 73 | 73 |
| Archivos de los 40 casos cotejados con la nueva grabación | 191 | 191 |
| Entradas del inventario de Rust Anything | 1.306 | 1.306 |
| Reconocidas automáticamente antes de añadir la tabla | 18 | 17 |
| Vínculos documentados para la consola | 84 | 83 |
| Vínculos que ya tenían prueba | 9 | 9 |
| Entradas que se vinculan por primera vez | 75 | 74 |
| **Pendientes en el inventario general** | **1.213** | **1.215** |

El [informe de nitidez](../detalle/RESULTADO.md) registra el inventario previo a este paso. Los vínculos añadidos documentan cuatro comandos, 21 argumentos, seis errores y 44 funciones en Windows o 43 en Ubuntu. La diferencia es la función de Windows que oculta las ventanas de subprocesos. El método distingue las correspondencias declaradas mediante pruebas de las que reconoce automáticamente. Una función que participa en un recorrido correcto puede tener otras ramas pendientes. Se conservan las 33 grabaciones ajenas al ensayo sin atribuirles cobertura adicional.

Los [vínculos de Windows](../contratos/results/windows/obligations-bindings.toml) y [de Ubuntu](../contratos/results/linux/obligations-bindings.toml) reproducen los mismos casos y ubicaciones que la revisión previa. Cada plataforma usa únicamente su propia tabla. Las grabaciones originales y los registros detallados quedan en los directorios privados de cada sistema. El archivo de fuentes incluye las huellas, la lógica de comprobación y el resultado. Se excluyen las grabaciones y la tabla activa de la máquina local, que depende de su presencia.

## Comprobación reproducible

Desde la raíz del [archivo ampliado de fuentes](../target/probraw-0.4.4-rust-fuentes-4zxq_5bl-cobertura.zip), con Python 3.12 y sin optimización, ejecutar las siguientes órdenes.

```text
python rust/contratos/comprobar.py
python rust/cobertura/comprobar.py
python rust/cobertura/comprobar.py --strict
```

La primera comprueba los recorridos y definiciones originales. La segunda comprueba la evidencia vinculada a los ejecutables nuevos. La tercera devuelve 1 por cobertura incompleta y macOS. El [control de paquetes y ventanas](../detalle/RESULTADO.md#comprobación-reproducible) se ejecuta aparte.

En un directorio con las grabaciones locales ya vinculadas, `python rust/cobertura/comprobar.py --local` comprueba además la tabla, los 191 archivos y el inventario activo. Para repetir la medición en un proyecto con las mismas grabaciones previas y sin tabla local, sustituir `CLI` por la ruta del ejecutable extraído del paquete, `PRIVADO` por una carpeta nueva restringida y `SALIDA` por una ruta de archivo libre.

```text
python rust/contratos/ejecutar.py CLI PRIVADO
python rust/cobertura/vincular.py --apply PRIVADO CLI SALIDA
rust-anything obligations . --check --json
```

El primer paso crea la grabación independiente y su resumen. El segundo contrasta la consola, las trazas, las grabaciones y los archivos antes de crear `rust/obligations-bindings.toml` en la copia de trabajo. Rechaza una tabla preexistente. Si no se dispone de las grabaciones privadas se puede repetir el ensayo independiente del primer paso. Las órdenes devuelven 1 mientras queden entradas pendientes. Comprobar que existen el resumen y el archivo de resultado, y que la consola indica el recuento final. No se han aplicado exenciones ni declarado completa ninguna familia.
