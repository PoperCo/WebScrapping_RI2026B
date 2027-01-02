# M3. Extracción clásica de fichas

**Desarrollador** · Martin Cusme (A)

**Revisor** · David Cuasquer (B)

## Propósito y entradas

Extraer por reglas los diez atributos de cada ficha de Books to Scrape. Se usan `data/raw/m1/urls.csv`, `data/raw/m2/crawl_log.csv` y los HTML de `data/raw/books/`. El programa usa archivos locales y `lxml`. Conserva la URL de la portada como dato y procesa el HTML sin ejecutar JavaScript.

La función `extraer_ficha(contenido, doc_id, url_origen, *, momento=None)` recibe los bytes del HTML y los datos del manifiesto. Devuelve un resultado con la fila y las incidencias por campo. `momento` permite reproducir una fecha de procesamiento en las pruebas. Cuando se omite, se registra la hora UTC del procesamiento.

El proceso por lotes lee las fichas en orden del manifiesto. Por cada `doc_id` usa una copia cuyo origen, ruta, tamaño y SHA-256 coinciden con un intento `ok` y cuyo HTML supera la validación actual de M2, según el [contrato de adquisición](m2-downloader.md#salidas-e-interfaz-con-m3). Una fila `error` posterior puede coexistir con una copia anterior válida. Si no hay un HTML local verificable o la copia está incompleta, se registra una incidencia de `adquisicion` y se continúa con las demás fichas.

## Campos del CSV

| Campo | Tipo y regla |
|---|---|
| `doc_id` | Cadena tomada del manifiesto. |
| `book_id` | Cadena tomada de la fila `UPC` de la tabla. Se preservan los ceros iniciales. |
| `title` | Texto completo del `h1` en `.product_main`. |
| `category` | Texto del enlace a la categoría específica en `ul.breadcrumb`. |
| `description` | Texto del párrafo posterior a `#product_description`, con los espacios normalizados. Puede quedar vacío. |
| `price` | Decimal no negativo, de la fila `Price (incl. tax)`. Se escribe con punto decimal. |
| `currency` | Código ISO identificado en la misma fila. `£` se registra como `GBP`. |
| `rating` | Entero de 1 a 5, según las clases `One` a `Five` de los elementos `p.star-rating` en `.product_main`. Si hay valores distintos, el campo queda vacío y se registra el conflicto. Las repeticiones del mismo valor se aceptan. |
| `available_stock` | Entero no negativo cuando `Availability` indica una cantidad. `In stock` por sí solo deja el campo vacío. |
| `number_of_reviews` | Entero no negativo tomado de `Number of reviews`. |
| `image_url` | URL absoluta HTTP(S) de `#product_gallery img`, resuelta desde la URL de la ficha. |
| `source_url` | URL de la ficha tomada del manifiesto. |
| `scraped_at` | Fecha y hora UTC de la extracción, en ISO 8601 con sufijo `Z`. |

Por ejemplo, en *A Light in the Attic* el UPC es `a897fe39b1053632`, `£51.77` produce `51.77` y `GBP`, e `In stock (22 available)` produce `22`. El atributo `src` relativo de la portada se convierte en una URL absoluta.

## Salidas e interfaz con M4 y M6

`python -m src.classical_batch` escribe los tres archivos UTF-8 en `data/processed/m3/`.

- `books_classical.csv` tiene una fila por ficha local verificada, incluso cuando se pudo extraer solo parte de sus campos. Un dato ausente o inválido se deja vacío. Un cero explícito se escribe como `0`. Los campos de identificación y procedencia se toman del manifiesto.
- `books_classical_errors.csv` identifica las incidencias con `doc_id`, `source_url`, `campo` y `error`. Incluye las omisiones, formatos inválidos y problemas de adquisición. Un cambio que impida reconocer un campo deja ese campo vacío y conserva los demás.
- `books_classical_report.json` indica las fichas del manifiesto, las procesadas, las excluidas por problemas de adquisición, las filas parciales, los nulos por campo y los UPC que se repiten con sus `doc_id`. Los registros con UPC repetido se conservan.

M4 usa las mismas columnas y tipos para `books_llm.csv`. M6 puede unir por `doc_id` y usar `title`, `category` y `description` para el corpus B.

## Criterios de aceptación y pruebas

1. El extractor conserva el título completo, el texto Unicode, los UPC como cadenas y el contenido de la descripción. Se prueban enlaces relativos, cambios en el orden de las filas, clases adicionales y etiquetas equivalentes.
2. Los decimales, las unidades, las reseñas y la valoración respetan los tipos y rangos. Las ausencias, los formatos inválidos, los ceros y las valoraciones contradictorias se comprueban por separado.
3. El CSV tiene una fila por ficha local verificada y ningún `doc_id` duplicado. Los campos parciales y los UPC repetidos quedan visibles en las salidas.
4. Las pruebas del lote usan archivos temporales y una ficha guardada. Verifican un intento fallido posterior, un HTML alterado, un documento sin copia, dos fichas con el mismo UPC y una copia truncada con un registro anterior `ok`.
5. La validación con las 1.000 fichas del repositorio se ejecuta sin red. David aporta sus casos independientes durante la revisión.
