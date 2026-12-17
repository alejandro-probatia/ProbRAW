# Sesiones de ProbRAW

El contrato [session_reference.py](../fixtures/session_reference.py) llama a la normalización original de [session.py](../../src/probraw/session.py) con campos de texto y reloj UTC controlado. El enlace entrega las mismas claves, en el mismo orden, y descarta las fuentes que quedan vacías después de recortar los espacios exteriores. La prueba de este enlace cubre el adaptador, con 786 casos, 1.200 entradas adicionales del generador aleatorio y 200 de la revisión final. Algunas entradas iniciales de PowerShell contienen signos de interrogación en lugar de caracteres acentuados. El ensayo de archivos usa texto Unicode directamente y verifica los bytes.

La integración en Rust se encuentra en [session.rs](../desktop/src/session.rs). En la interfaz se puede crear y reabrir una sesión, consultar la cola, añadir la imagen activa, quitar filas y guardar la receta. La ruta del original se conserva en el formato de la plataforma. Al cargar se mantienen las entradas repetidas. Al añadir, se comprueba la ruta y se da prioridad al perfil del archivo si está registrado en la sesión. La modificación se guarda en un archivo temporal dentro de la carpeta de configuración. Si se detecta que la versión en disco cambió desde la lectura, se rechaza la escritura.

El modelo admite los archivos de sesión de versión 1 de estructura actual y antigua. Evita seguir enlaces externos y rechaza versiones desconocidas y valores complejos en campos de texto. La lista conserva estados, perfiles y resultados anteriores. El procesamiento automático de la cola, sus eventos y el ajuste interactivo de todos los perfiles siguen pendientes.

Desde la raíz del repositorio con el entorno del [escritorio](../desktop/README.md) preparado se puede repetir la verificación.

```powershell
rust-anything build rust/session-rs
rust-anything diff rust/session-rs
rust-anything fuzz rust/session-rs --seed 67212 --cases 600
rust-anything gate rust/session-rs
python -X utf8 rust/desktop/tests/sessions.py
```

La prueba del [escritorio sin pantalla](../desktop/tests/sessions.py) opera solo en carpetas temporales. Comprueba los cinco archivos de sesión completos contra el escritor Python y los vuelve a abrir. Incluye una sesión nueva, una actual, una antigua, directorios externos o de otro sistema y un perfil preferido por archivo. El reloj de Python recibe las fechas observadas dentro del intervalo de ejecución. El comportamiento de este diálogo no acredita la restauración de todos los controles del escritorio original.
