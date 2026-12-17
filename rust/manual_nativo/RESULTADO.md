# ProbRAW · Guías de usuario y ejecución en Ubuntu

16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Paquetes actuales](../README.md) · [Inicio](LEEME.md) · [Comparación de Muestras](../lecturas_lab/lecturas.html) · [Comparador de escritorio](../target/manual-99iobxqb/ProbRAW-comparacion.html) · [SHA-256](paquetes.sha256)

**Usar el DEB de esta entrega** con SHA-256 `58ec1563734582fa416944fcc17441cf3ae2e9d0ab53e5ce83e7932dd8c88b34`. El [DEB anterior](../lecturas_lab/paquetes.sha256), con huella que empieza por `b09c0966`, deniega el acceso a la consola y al escritorio desde otra cuenta. Las dos entregas tienen el mismo nombre de archivo y número de versión. Se conservan en directorios separados para permitir el cotejo.

## Fallo de permisos

Al repetir el empaquetado de Ubuntu desde una carpeta privada, dpkg-deb rechazó el directorio de control por su modo 0700. La inspección del paquete anterior mostró también que `probraw` y `probraw-ui` heredaban 0700 y que 26 archivos, entre ellos `qt.conf`, tenían 0600. El DEB asigna los archivos a root. La prueba anterior se ejecutaba como propietario dentro de un espacio de usuario aislado, por lo que el fallo no era visible.

El [empaquetador de esta fase](paquete.py) asigna 0755 a los directorios de la aplicación, los dos programas y los cinco ejecutables de ArgyllCMS. Los demás archivos reciben 0644. Durante la construcción del DEB se usa una máscara 0022 y después se restaura la anterior. Los cambios de modo se aplican a la copia para distribución. Se preservan los perfiles, las carpetas de trabajo y las compilaciones originales.

Se extrajeron ambos DEB respetando sus permisos. La cuenta que hizo la extracción tenía UID 1000. Una segunda cuenta sin privilegios, UID 65534, ejecutó la [prueba de acceso](usuario.py) en contenedores locales de Bubblewrap sin red, con el programa montado en solo lectura. Dentro de cada espacio el proceso obtuvo UID 1200 y los archivos pertenecían a otra identidad. El [registro](results/linux/usuario.json) incluye las huellas de cada paquete y de sus inventarios.

| Operación con la segunda cuenta | DEB anterior | DEB actual |
| --- | --- | --- |
| Consultar la versión | Permiso denegado, errno 13 | Salida 0, probraw 0.4.4 |
| Comprobar herramientas en modo estricto | Permiso denegado, errno 13 | Salida 0, estado ok |
| Revelar una carta de prueba desde el escritorio fuera de pantalla | Permiso denegado, errno 13 | Salida 0, cuatro archivos idénticos por SHA-256 |

El resultado TIFF, los ajustes y los dos volcados RGB coinciden con los de la prueba de extracción original. La carta sintética se conserva intacta. El control de permisos del verificador lee directamente los metadatos del DEB.

En los ensayos de instalación [primero](results/linux/deb1/result.json) y [segundo](results/linux/deb2/result.json) se usó dpkg en entornos aislados. Cada ciclo incluyó instalación, reinstalación, retirada, otra instalación y purga. Se cotejaron 236 archivos y enlaces, los datos de usuario antes y después y el estado de dpkg del anfitrión. Sigue abierta la diferencia visual de Ctrl+R en Ajustar bajo X11. Se mantuvo la salida 1 del comparador.

## Configuración y documentación

Los dos manuales de la beta anunciaban tres idiomas seleccionables al reiniciar. En las pruebas de [Windows](results/windows/report.json) y [Ubuntu](results/linux/report.json) se inició con una preferencia guardada en inglés. Python y Rust presentaron español como única opción, con el selector desactivado. Tras guardar y reabrir se comprobó de nuevo el idioma y se verificaron los ajustes de monitor y firma. Las cinco vistas de Configuración por sistema fueron idénticas a igual tamaño, 760 × 620. Se usaron perfiles y claves temporales. La prueba conservó la configuración ajena al ensayo.

El [generador de documentación](documentos.py) conserva la referencia Python y corrige las copias distribuidas. La guía de inicio y los manuales distinguen los dos idiomas de lectura del idioma disponible en la interfaz. Incluyen instrucciones para las aplicaciones autónomas y explican las correcciones de Muestras. Los manuales enlazaban a 13 ilustraciones ausentes. Se conservaron 12 del proyecto original y se incorporó la captura del diálogo actual de [Windows](results/windows/rust-general.png) o de [Ubuntu](results/linux/rust-general.png) según el paquete. El control de enlaces cubre los 21 destinos de cada manual y los dos del archivo LEEME. No recorre los enlaces de los documentos técnicos secundarios.

## Alcance de la validación

Se comprobaron los 695 archivos del inventario de Windows y los 221 del de Ubuntu. El ZIP, el TAR.GZ y el DEB se extrajeron y probaron con rutas que incluyen espacios y caracteres acentuados, sin Python en la ruta de ejecución de las aplicaciones. Se comprobaron herramientas, C2PA, AMaZE, perfiles, gama y salida del editor. Se construyó el instalador de Windows, se verificaron su huella y la identificación de Inno Setup. Continúa pendiente la instalación completa en Windows.

Los binarios de consola y escritorio, las bibliotecas y los perfiles tienen las mismas huellas que en la [revisión de Muestras](../lecturas_lab/RESULTADO.md). Se reutiliza su evidencia funcional para esos mismos bytes y se repiten los controles de distribución y Configuración. La corrección de acceso al DEB sustituye la conclusión anterior sobre el arranque desde cuentas distintas. Las otras comparaciones directas siguen abiertas.

| Cotejo con Python | Windows | Ubuntu |
| --- | ---: | ---: |
| Casos de consola idénticos | 86/91 | 87/91 |
| Coincidencia del código de salida y el error estándar | 91/91 | 91/91 |
| Ventanas completas idénticas a igual escala | 8/48 | 8/48 |
| TIFF e informes de ocho secuencias de selección | 26/26 y 22/22 | 26/26 y 22/22 |

El diagnóstico de C2PA, el rendimiento, las fechas CGATS y el orden de parámetros de un manifiesto de Windows requieren revisión. En el escritorio quedan diferencias en el indicador de zoom y en los paneles, además de la revisión de las mejoras de la beta. Se mantienen las pruebas pendientes de otras cámaras y del uso en pantallas físicas. La validación de macOS queda aplazada y se excluye del resultado actual.

## Comprobación reproducible

Desde la raíz del proyecto o de las [fuentes actuales](../target/probraw-0.4.4-rust-fuentes-manual-99iobxqb.zip) usar Python 3.12 sin optimización. Para el control de la entrega, colocar los siete archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/manual-99iobxqb`.

```text
python rust/manual_nativo/comprobar.py
python rust/manual_nativo/comprobar.py --packages
python rust/manual_nativo/comprobar.py --strict
```

Se esperan las salidas 0, 0 y 1. La última conserva las discrepancias sin aceptarlas automáticamente. El inventario de Rust Anything cruza los 1306 identificadores originales. Se mantiene la separación entre las funciones declaradas y la evidencia de los recorridos. Para aplicar Craft Anything se documentó el caso de fallo antes de cambiar el empaquetado y se repitió desde la cuenta afectada.

Para repetir las pruebas con los programas, preparar el [entorno de construcción](../distribucion/REPRODUCIR.md) y la [sonda de Configuración](../configuracion/REPRODUCIR.md). Usar las variables del SDK y un directorio `PRUEBA` nuevo y privado. Los nombres en mayúscula representan rutas. En esta fase el punto de entrada de empaquetado es `rust/manual_nativo/paquete.py`. La sonda de Configuración emplea exclusivamente perfiles desechables fuera de pantalla.

```text
python rust/configuracion/sonda.py
python rust/configuracion/comparar.py PRUEBA/ajustes
python rust/manual_nativo/paquete.py COMPILACION PRUEBA/distribucion
python rust/distribucion/probar.py PRUEBA/distribucion PRUEBA/extraer
```

Los paquetes enlazados se generaron con los archivos de la compilación autónoma previamente montada y la opción `--assembled`, indicando el directorio que contiene `probraw`, `probraw-ui` y `SHA256SUMS`. Se repitió el montaje desde la compilación sin esa opción. En ambas rutas coincidieron los inventarios de aplicación por SHA-256. Los archivos comprimidos y los instaladores de las dos ejecuciones no son idénticos. Las huellas publicadas aquí corresponden a la primera ruta.

En Ubuntu, `DEB` representa el archivo actual y `DEB_ANTERIOR` el de la revisión de Muestras. Usar únicamente los archivos de prueba verificados. Las dos primeras órdenes requieren el entorno de dpkg y Bubblewrap ya descrito en el [ensayo de instalación](../instalacion/README.md). La tercera requiere un directorio de control que todavía no exista.

```text
python rust/panel_icc/debian.py DEB PRUEBA/extraer/proof.json PRUEBA/deb1
python rust/panel_icc/debian.py DEB PRUEBA/extraer/proof.json PRUEBA/deb2
python rust/manual_nativo/usuario.py DEB_ANTERIOR DEB PRUEBA/control
```

La tercera orden deja un directorio temporal de ensayo en `/tmp` durante un máximo de cinco minutos e imprime su ruta. Desde otra cuenta sin privilegios ejecutar en ese directorio `/usr/bin/python3 -B usuario.py --invoke` y conservar el JSON de salida. Se usó WSL con una segunda cuenta local y un espacio de usuario sin red. Al terminar, crear el archivo vacío `PRUEBA/control/done` como propietario de la prueba para que se retire la copia temporal. Los artefactos de prueba contienen una carta sintética y una receta del proyecto. No requieren fotografías de trabajo.

Los controles de entregas anteriores que exigen instantáneas exactas de sus fuentes se ejecutan en el ZIP correspondiente. La validación en curso se limita a Windows y Ubuntu.
