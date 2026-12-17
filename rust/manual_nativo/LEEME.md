# ProbRAW 0.4.4 · Edición de prueba en Rust

[Manual en español](docs/MANUAL_USUARIO.es.md) · [User manual in English](docs/MANUAL_USUARIO.md)

Descomprime la carpeta completa antes de abrir la aplicación. Conserva juntos los programas, los perfiles y las bibliotecas. La interfaz está en español y los dos manuales se pueden consultar sin conexión. En esta edición se comprueban Windows x64 y Ubuntu 22.04 amd64.

## Abrir el escritorio

- En Windows, abre `probraw-ui.exe` en la carpeta descomprimida. El instalador de prueba ofrece también un acceso directo en el grupo ProbRAW (Rust).
- En Ubuntu, desde la carpeta del TAR.GZ descomprimido ejecuta `./probraw-ui`. Si usas el DEB instalado, busca ProbRAW en el menú de aplicaciones o ejecuta `probraw-ui`. El manual del DEB queda en `/opt/probraw/docs`.

La consola y el escritorio funcionan sin instalar Python. Los dos formatos incluyen las herramientas y los perfiles de ArgyllCMS. Windows incluye ExifTool y su intérprete Perl. En Ubuntu, el DEB declara las bibliotecas del sistema y ExifTool mediante `libimage-exiftool-perl`. El paquete portátil necesita las mismas dependencias.

## Comprobar la consola

Desde la carpeta de la aplicación en PowerShell o en una terminal usa los comandos siguientes. Con el DEB instalado puedes usar `probraw` desde cualquier carpeta.

```text
./probraw --version
./probraw --help
./probraw check-tools --strict
./probraw check-c2pa
./probraw check-amaze
```

En el entorno de prueba de Ubuntu, AMaZE comunica `missing_gpl3` con código 2. Comprueba su disponibilidad antes de elegirlo. El diagnóstico de C2PA identifica la biblioteca nativa del paquete. El archivo `SHA256SUMS` permite revisar la integridad de los archivos.

## Trabajar con Muestras

Al cambiar de referencia, el panel actualiza las diferencias de color. «--» indica que falta una comparación válida. «Eliminar seleccion» elimina todas las filas elegidas en un solo paso. Usa Deshacer para recuperarlas. Mientras aparece «Color Lab: calculando...», espera a que termine el cálculo antes de repetir la edición.

Esta versión está en evaluación. Trabaja sobre copias, conserva los originales y comprueba los resultados antes de usar la aplicación en producción.
