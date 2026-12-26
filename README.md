# ¿Cuándo aplicar los permisos en un sistema RAG?

Un gestor busca el precio de ampliar la potencia eléctrica. Tiene permiso para consultar la cláusula de **152 €**, pero el único documento que sobrevive al filtro habla de un plazo de **19 días hábiles**. En este experimento estudio por qué ocurre y cómo cambia el resultado al modificar el orden de búsqueda y autorización.

[![Abrir la demo interactiva](docs/abrir-demo.svg)](https://andres-olivera.github.io/rag-permisos/visor.html)

![Porcentaje de búsquedas autorizadas que recuperan la cláusula correcta. Con filtro posterior se alcanza el 84,17 % y con filtro previo el 98,89 %.](docs/resultado.svg)

## Explorar el caso en un minuto

El [visor en línea](https://andres-olivera.github.io/rag-permisos/visor.html) se abre en el caso 27. Compara la columna «Objetivo» antes y después de cambiar el límite de candidatos.

- **Caso 27.** La cláusula de precio ocupa el puesto 8 en el conjunto global y el 2 entre las referencias autorizadas. Sube el límite de 5 a 10 para ver cuándo la recupera también el filtro posterior.
- **Casos 1 y 2.** Cambia de soporte a gestor sin modificar la pregunta. Fíjate en el permiso sobre el descuento.
- **Caso 104.** La cláusula está autorizada, pero queda en el puesto 11. El filtro por sí solo deja sin resolver este caso.

**Para usar el visor sin conexión**, descarga y descomprime el proyecto. Abre `visor.html` en un navegador con JavaScript. El archivo incluye todos los datos.

## Reproducir el experimento

Desde la carpeta del proyecto, con **Python 3.10 o posterior** y la biblioteca estándar, ejecuta las pruebas rápidas y la réplica completa.

~~~sh
python -m unittest -v
python reproducir.py
~~~

El segundo comando usa una carpeta temporal. Para conservar los resultados y crear otro visor, ejecuta lo siguiente.

~~~sh
python experimento.py --salida replica --sin-tiempos
python auditoria.py replica
python crear_visor.py replica --salida visor_replica.html
~~~

El comando puede llamarse `python3` o `py` según el equipo. Las verificaciones usan aserciones y requieren la ejecución normal de Python, sin `-O`. Para medir también la duración en tu equipo, usa un directorio nuevo y omite `--sin-tiempos`.

## Cómo se mide

La empresa ficticia Vega Luz tiene 4 filiales y 32 contratos. Genero 384 cláusulas, 24 protocolos y 6 guías. El banco combina 384 objetivos, 3 formulaciones y 5 perfiles. Son **5.760 casos y 576 preguntas textualmente distintas**. Los alias se repiten entre filiales.

Uso el mismo índice léxico TF-IDF, normalización L2, similitud coseno y desempate estable por orden del corpus en los tres métodos. La semilla es 61403. El filtro previo puntúa únicamente el ámbito permitido. El posterior selecciona hasta L candidatos sobre todo el índice y conserva como máximo los cinco primeros autorizados. Solo entran coincidencias positivas.

Un acierto significa que la cláusula de referencia aparece en el contexto final de hasta cinco documentos. Su denominador son los 2.880 casos en los que el perfil puede leerla. Los recuentos de referencias fuera de permiso incluyen los 5.760 casos y admiten repeticiones.

| Configuración | Aciertos | Sin permiso entre candidatos | Sin permiso al final |
| --- | ---: | ---: | ---: |
| Sin filtro | 2.424 | 23.859 | 23.859 |
| Posterior, L = 5 | 2.424 | 23.859 | 0 |
| Posterior, L = 50 | 2.848 | 247.061 | 0 |
| Previo, hasta 5 | 2.848 | 0 | 0 |

Los 424 aciertos adicionales al comparar los dos filtros con límite 5 proceden de las paráfrasis. En esos 960 casos autorizados, el acierto pasa de 504 a 928. Al ampliar la lista global a 50, el filtro posterior iguala el acierto del previo, aunque recibe muchas más referencias de otros ámbitos antes del descarte.

En la [prueba de revocación](resultados/revocacion.csv), tres de cinco referencias pierden su autorización al cambiar la cartera. Revalidar al final las descarta. Actualizar el ámbito antes de puntuar permite elegir cinco documentos válidos.

## Comprobar los resultados

- [Generador y buscador](experimento.py) y [auditoría](auditoria.py). La auditoría contrasta la política con una segunda representación de las autorizaciones, 17.280 trazas, los empates y once condiciones de denegación.
- [Corpus](resultados/corpus.csv), [consultas](resultados/casos.csv) y [trazas](resultados/trazas.csv). Une los dos últimos CSV mediante `caso`. El identificador `objetivo` remite al campo `id` del corpus.
- [Resultados por perfil y variante](resultados/resumen.csv) y [sensibilidad al límite](resultados/sensibilidad.csv). Los seis CSV de referencia se distribuyen en UTF-8.
- [Pruebas rápidas](test_casos.py) y [generador del visor](crear_visor.py). Los botones del visor cambian de caso sobre una copia sintética que ya contiene el corpus completo.

## Alcance

La prueba termina al preparar el contexto. Quedan fuera la generación con un modelo de lenguaje, las respuestas finales y la autenticación real. Las referencias contabilizadas describen un paso de la simulación. No representan incidentes ni usuarios afectados. La frecuencia de alias repetidos y la redacción de las preguntas condicionan el tamaño de la mejora.

**Andrés Olivera Domínguez** · Datos en práctica · 01
