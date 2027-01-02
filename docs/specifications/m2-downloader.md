# M2. Adquisición y almacenamiento del HTML

**Desarrollador** · David Cuasquer (B)

**Revisor** · Martin Cusme (A)

## Propósito y entradas

Descargar y conservar los bytes originales de las fichas descubiertas por M1. La entrada de la CLI es [data/raw/m1/urls.csv](../../data/raw/m1/urls.csv), un CSV UTF-8 que sigue el [contrato de M1](m1-crawler.md#salidas-e-interfaz-con-m2). Se leen las fichas en orden de descubrimiento. La CLI admite otro manifiesto y otro directorio de datos para pruebas o capturas separadas.

Antes de hacer solicitudes se valida que el manifiesto tenga las columnas de M1, al menos una ficha y, para cada fila, una URL normalizada dentro del alcance y el `doc_id` correspondiente. Las filas repetidas con la misma URL se cuentan una sola vez.

## Alcance y política de solicitudes

- Se solicitan únicamente fichas HTTPS de Books to Scrape que estén en el manifiesto. Se conservan los parámetros de consulta. Se registran las redirecciones como fallos HTTP y se guarda la URL efectiva cuando se obtuvo respuesta.
- Se aplica la [política de solicitudes del equipo](../architecture.md#política-de-solicitudes). Se usa una sola ejecución por directorio de datos, solicitudes secuenciales, una pausa mínima de un segundo entre solicitudes y un timeout de 15 segundos. Si corresponde una pausa mayor, se establece con `--pausa`.
- Se hacen hasta tres reintentos por ficha para errores de conexión o lectura y para HTTP 408, 429, 500, 502, 503 y 504. La espera crece exponencialmente, respeta la pausa acordada y se amplía cuando `Retry-After` indique una espera mayor. Si se repite un HTTP 429 durante la ejecución, se detiene la captura tras registrar el fallo.
- Solo se guardan fichas con HTTP 200, tipo `text/html` y la estructura mínima observada en Books to Scrape. El `article.product_page` debe contener un `h1` con texto dentro de `.product_main` y una fila de tabla identificada por `UPC`. Los bytes recibidos deben terminar en `</html>`, con espacios finales permitidos. Esta comprobación usa el cierre de la plantilla observado en la captura. La celda del UPC puede estar vacía. M3 extrae los valores de los campos. Se registran los fallos HTTP, de tipo de contenido, de HTML incompleto y de escritura.

## Salidas e interfaz con M3

Por defecto, el directorio de datos es `data/raw/`. Los HTML válidos se guardan en `data/raw/books/<doc_id>.html`. Se escriben en un archivo temporal y se publican con un reemplazo atómico al completar la escritura. El registro en `data/raw/m2/crawl_log.csv` conserva una fila por intento, incluidos los fallos recuperados con reintentos.

| Columna | Tipo y significado |
|---|---|
| `doc_id` | Cadena hexadecimal de 64 caracteres tomada del manifiesto. |
| `source_url` | URL absoluta solicitada, tomada del manifiesto. |
| `final_url` | URL efectiva de la respuesta. Vacía si no hubo respuesta. |
| `status` | `ok` si el HTML quedó guardado, `error` si el intento falló. |
| `http_status` | Código HTTP entero, vacío si no hubo respuesta. |
| `fetched_at` | Fecha y hora del resultado de ese intento, en UTC con sufijo `Z`. |
| `elapsed_ms` | Duración del intento en milisegundos, incluida la escritura si se efectuó. Excluye la pausa anterior. |
| `bytes` | Número de bytes del HTML guardado. Vacío en intentos fallidos. |
| `html_path` | Ruta relativa al directorio de datos, con formato `books/<doc_id>.html`. Vacía en intentos fallidos. |
| `sha256` | SHA-256 hexadecimal de los bytes escritos. Vacío en intentos fallidos. |
| `error` | Motivo del fallo. Vacío en intentos exitosos. |

M3 usa la última fila `ok` de cada `doc_id` cuyo archivo coincide con la ruta, el tamaño y el hash anotados. Una fila `error` posterior conserva el historial de un intento fallido. La copia válida anterior sigue disponible si la actualización falló antes de reemplazarla.

Por ejemplo, la primera ficha del manifiesto genera `books/8496bf8dba16cd78cb4e7d374e85bc7a20453a2f4506d1a96495b5b48b2feaf1.html`. El registro vincula esa ruta con la URL de *A Light in the Attic* y el hash de la ficha guardada.

## Reanudación y cobertura

Al reanudar, se verifica la ruta, el tamaño, el hash y la estructura completa de cada HTML registrado como exitoso. Una copia válida se reutiliza. Los faltantes, archivos alterados e intentos sin copia válida se vuelven a adquirir. `--actualizar` solicita explícitamente una nueva copia también para fichas que ya eran válidas. Al abrir el registro se conserva lo escrito hasta la última fila completa si una interrupción dejó incompleta la última línea.

`data/raw/m2/coverage.json` y la salida de la CLI informan la cobertura, calculada como **fichas válidas disponibles / URLs únicas del manifiesto**. También indican cuántas fichas se guardaron, se reutilizaron, fallaron o quedaron pendientes al detenerse. La CLI devuelve un código distinto de cero si quedan fichas sin copia válida o si la ejecución se detuvo o tuvo fallos terminales.

```bash
python -m src.downloader
python -m pytest -q
```

## Criterios de aceptación

1. Una respuesta de ficha válida produce un HTML idéntico byte a byte y una fila `ok` con procedencia, tamaño y SHA-256 verificables.
2. Un error HTTP, una respuesta no HTML, un HTML incompleto o sin estructura de ficha y un fallo de escritura producen una fila `error`. Las pruebas incluyen cortes antes del título y después del UPC. Los fallos quedan en el registro al reanudar.
3. Se prueban timeout, 404, 429 con `Retry-After`, pausas y máximo de reintentos. Un segundo 429 termina la ejecución y deja disponibles los resultados parciales.
4. Una segunda ejecución reutiliza copias válidas sin consultarlas otra vez. Si una copia está ausente, su hash difiere o su HTML está incompleto, vuelve a solicitarla. Una actualización fallida conserva la copia anterior si seguía siendo válida.
5. La cobertura coincide con el conteo independiente de copias válidas para las URLs únicas del manifiesto. Las pruebas automáticas usan HTML de prueba y respuestas simuladas. Martin aporta casos independientes durante la revisión del PR.
