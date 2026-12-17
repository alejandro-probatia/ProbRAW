# ProbRAW 0.4.4 en Rust

Versión local de prueba. Conserve juntos los programas y sus carpetas. Abra «probraw-ui» para usar el escritorio. Desde la carpeta de la aplicación pruebe estos comandos en PowerShell o en un terminal.

```
./probraw --help
./probraw check-tools --strict
./probraw check-c2pa
./probraw check-amaze
```

En Windows puede extraer el ZIP en una carpeta nueva. El instalador ofrece accesos directos independientes de la versión Python. La carpeta de instalación incluye ExifTool para Windows y su intérprete Perl. En Ubuntu 22.04 el paquete DEB declara las dependencias del sistema, entre ellas ExifTool. El archivo comprimido para Linux requiere esas mismas dependencias. Los dos formatos incluyen herramientas y perfiles de ArgyllCMS.

Consulte el manual en docs/MANUAL_USUARIO.md. Los manuales originales describen también cómo desarrollar y distribuir la referencia. Los ejecutables de esta entrega no necesitan Python. El archivo SHA256SUMS enumera los archivos de la aplicación. Una modificación de las bibliotecas nativas puede impedir abrir fotografías o firmar salidas.

Esta compilación está en evaluación. Compruebe la disponibilidad de AMaZE antes de usar esa opción. El diagnóstico C2PA muestra la biblioteca nativa instalada. Conserve los originales y contraste las salidas con la versión de referencia antes de utilizarlas en producción. La validación entre sistemas y la equivalencia visual siguen abiertas.
