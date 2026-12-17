# Primer ensayo de exportación

El adaptador inicial se conserva en [cgats_reference.py](../cgats_reference.py). Se grabaron 444 casos con el reloj en formato ISO y una copia auxiliar de las coordenadas XYZ. Al alterar independientemente las entradas, la copia podía quedar desincronizada con Lab y la hora dejaba de ser un instante válido. La comprobación adicional de Rust Anything detectó seis diferencias con la semilla 1007197. Se mantienen la grabación y ese diagnóstico sin modificarlos.

El [contrato actual](../cgats_session.py) recibe únicamente los datos de la sesión y el tiempo UTC en microsegundos. Cada implementación deriva sus coordenadas de Lab y formatea su propia hora.
