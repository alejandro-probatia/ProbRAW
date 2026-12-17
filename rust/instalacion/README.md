# Instalación de ProbRAW en Ubuntu

**16 de diciembre de 2026.** El DEB de ProbRAW 0.4.4~rust1 amd64 se instaló, reinstaló, retiró, volvió a instalar y purgó en un entorno desechable de Ubuntu 22.04 bajo WSL2. Las cinco operaciones de dpkg terminaron con código 0 y salida de error vacía. La base de paquetes del equipo conservó su huella. No quedó instalado ProbRAW en el equipo.

[Registro completo](evidencia/result.json) · [Prueba de instalación](debian.py) · [Verificación local](comprobar.py) · [Balance de la aplicación](../monitor/RESULTADO.md) · [Huellas](SHA256SUMS)

## Qué se comprobó

* Se compararon los 223 archivos y enlaces instalados con el DEB. Incluyen 208 archivos de la aplicación, su manifiesto, los dos lanzadores, la entrada del menú, la documentación y los iconos. Los enlaces de `/usr/bin` resuelven a los ejecutables de `/opt/probraw`. Se comprobó el contenido antes y después del uso, al reinstalar y al instalar después de la retirada.
* Se ejecutaron los dos lanzadores instalados. Coincidieron con el ensayo sobre el paquete extraído la versión, la ayuda, las herramientas, la biblioteca C2PA, los volúmenes de los perfiles ICC, las dos imágenes RGB, los ajustes JSON y el TIFF del editor. El diagnóstico de AMaZE devuelve código 2 y `missing_gpl3`. Este paquete carece de ese complemento opcional.
* El [control de teclado](../aplicar/teclado.py) usó el programa de escritorio instalado y la referencia Python en un servidor X11 virtual privado. Se pulsaron Ctrl+R sin selección y Esc en las tres pestañas. Se cotejaron las ventanas completas de 1440 × 900 a escala 1 y 96 ppp. Las tres parejas coincidieron en RGB. Cada aviso de información midió 350 × 110. El escritorio nativo no cargó libpython ni PySide. Esta prueba adicional se contabiliza aparte de las 452 parejas del comparador.
* Se comprobaron las huellas de una carta TIFF sintética y un fichero de configuración de prueba después de cada operación. Desde la reinstalación también se comprobó el TIFF revelado en la primera instalación. Todos se conservaron tras la purga. Se comprobó la ausencia del paquete en dpkg y la retirada de los 223 archivos y enlaces.

| Vista | Python | Rust |
| --- | --- | --- |
| Sesión | [Imagen](evidencia/teclado/python-sesion.png) | [Imagen](evidencia/teclado/rust-sesion.png) |
| Ajustar / Aplicar | [Imagen](evidencia/teclado/python-ajustar.png) | [Imagen](evidencia/teclado/rust-ajustar.png) |
| Cola de Revelado | [Imagen](evidencia/teclado/python-cola.png) | [Imagen](evidencia/teclado/rust-cola.png) |

En la [repetición desde las fuentes extraídas](repeticion/result.json) se reprodujeron las cinco operaciones y las tres coincidencias visuales. Los dos registros coinciden salvo en las capturas del teclado. Las rutas temporales cambian entre ejecuciones y aparecen en Sesión y Ajustar / Aplicar. La comparación empareja Python y Rust dentro de cada ejecución, sin ocultar esas rutas.

## Reproducción

Para comprobar el registro guardado basta Python 3.12 con Pillow. Desde la raíz de la copia de trabajo, ejecutar la primera orden. La segunda coteja además el contenido del DEB sin instalarlo y se puede ejecutar en Windows. Sustituir la ruta del DEB si se usa una copia extraída del ZIP de fuentes.

```text
python rust/instalacion/comprobar.py
python rust/instalacion/comprobar.py --deb rust/target/carpetas-tux5baj7/probraw_0.4.4~rust1_amd64.deb
```

Para repetir la instalación se necesita una cuenta ordinaria en Ubuntu 22.04 amd64 con espacios de usuario disponibles, Bubblewrap, dpkg, Xvfb, xauth, xdotool, las dependencias del DEB y el entorno de la [referencia Python](../monitor/REPRODUCIR.md). Se requiere una base de paquetes coherente sin ProbRAW instalado y memoria suficiente para las copias temporales. Trabajar desde un directorio de Linux, con un destino nuevo, sin sudo.

```sh
deb="$PWD/rust/target/carpetas-tux5baj7/probraw_0.4.4~rust1_amd64.deb"
python rust/instalacion/debian.py "$deb" PRIVADO/prueba-deb
python rust/instalacion/comprobar.py --deb "$deb" --results PRIVADO/prueba-deb
```

El ensayo valida la huella del DEB antes de ejecutarlo. Bubblewrap separa la red, los procesos y el sistema de archivos. Solo se usa UID 0 dentro del espacio de usuario privado. La base de dpkg se copia desde el sistema y los directorios a los que escribe el instalador son temporales. El único montaje con escritura en el anfitrión recoge los resultados en una carpeta temporal. La referencia de color busca xicclu en el directorio de Argyll incluido en el producto. Las comprobaciones de consola y editor limitan PATH a la copia local del enlace de ExifTool.

## Límites

Al preparar la prueba se corrigieron la resolución del intérprete Python, los grupos de dpkg, los permisos de la carpeta de documentación y el acceso de la referencia a xicclu. El primer ciclo completo solo revisaba el código de dpkg. Al exigir también una salida de error vacía se detectó un aviso por el montaje de `/opt`. Se repitió la prueba con un directorio ordinario dentro de la raíz temporal. La versión de la aplicación se mantuvo intacta.

El ensayo utiliza las bibliotecas de Ubuntu ya presentes y la base de paquetes del entorno de prueba. Quedan por validar la resolución de dependencias en un equipo limpio, la sesión gráfica de un usuario en un escritorio físico y los instaladores de las otras plataformas. El resultado amplía las pruebas de distribución y mantiene abierto el control de equivalencia de la migración.
